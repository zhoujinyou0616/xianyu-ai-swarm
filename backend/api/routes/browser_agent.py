"""Browser executor pairing and task orchestration routes."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.api.routes.config import get_current_ai_config
from backend.conversation_control import get_conversation_control_payload, refresh_conversation_control
from backend.websocket.handler import manager
from database import BrowserAgentDevice, BrowserAgentTask, Customer, Message as DBMessage, SessionLocal
from backend.xianyu.service import ingest_sync_payload_to_local_db

router = APIRouter(tags=["browser-agents"])

PAIR_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
PAIR_CODE_TTL_MINUTES = 10
SUPPORTED_TASK_TYPES = {
    "open_goofish_im",
    "check_login_state",
    "capture_snapshot",
    "navigate",
    "sync_recent_messages",
}


class PairingCreatePayload(BaseModel):
    label: Optional[str] = None


class PairingClaimPayload(BaseModel):
    pair_code: str
    label: Optional[str] = None
    platform: Optional[str] = None
    app_version: Optional[str] = None
    capabilities: Dict[str, Any] = Field(default_factory=dict)


class HeartbeatPayload(BaseModel):
    current_url: Optional[str] = None
    page_title: Optional[str] = None
    login_state: Optional[str] = None
    last_error: Optional[str] = None
    screenshot_path: Optional[str] = None
    capabilities: Optional[Dict[str, Any]] = None


class TaskCreatePayload(BaseModel):
    task_type: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class TaskResultPayload(BaseModel):
    status: str = Field(pattern="^(completed|failed)$")
    result: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None
    current_url: Optional[str] = None
    page_title: Optional[str] = None
    login_state: Optional[str] = None
    screenshot_path: Optional[str] = None


class AgentSyncMessagesPayload(BaseModel):
    login_profile: Dict[str, Any] = Field(default_factory=dict)
    web_profile: Dict[str, Any] = Field(default_factory=dict)
    sessions: List[Dict[str, Any]] = Field(default_factory=list)
    messages_by_session: Dict[str, List[Dict[str, Any]]] = Field(default_factory=dict)
    item_details_by_id: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    current_url: Optional[str] = None
    page_title: Optional[str] = None
    login_state: Optional[str] = None
    request_context: Dict[str, Any] = Field(default_factory=dict)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _utcnow() -> datetime:
    return datetime.utcnow()


def _hash_agent_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _generate_pair_code() -> str:
    return "".join(secrets.choice(PAIR_CODE_ALPHABET) for _ in range(6))


def _serialize_task(task: BrowserAgentTask) -> Dict[str, Any]:
    return {
        "id": task.id,
        "device_id": task.device_id,
        "task_type": task.task_type,
        "payload": task.payload or {},
        "status": task.status,
        "result": task.result or {},
        "error": task.error,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "claimed_at": task.claimed_at.isoformat() if task.claimed_at else None,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


def _serialize_device(device: BrowserAgentDevice, db: Session) -> Dict[str, Any]:
    pending_tasks = db.query(BrowserAgentTask).filter(
        BrowserAgentTask.device_id == device.id,
        BrowserAgentTask.status.in_(["pending", "in_progress"]),
    ).count()
    latest_tasks = (
        db.query(BrowserAgentTask)
        .filter(BrowserAgentTask.device_id == device.id)
        .order_by(BrowserAgentTask.created_at.desc())
        .limit(5)
        .all()
    )
    return {
        "id": device.id,
        "label": device.label,
        "pair_code": device.pair_code if device.status == "pairing" else None,
        "pair_code_expires_at": device.pair_code_expires_at.isoformat() if device.pair_code_expires_at else None,
        "status": device.status,
        "platform": device.platform,
        "app_version": device.app_version,
        "capabilities": device.capabilities or {},
        "account_id": device.account_id,
        "current_url": device.current_url,
        "page_title": device.page_title,
        "login_state": device.login_state,
        "last_error": device.last_error,
        "screenshot_path": device.screenshot_path,
        "paired_at": device.paired_at.isoformat() if device.paired_at else None,
        "last_seen_at": device.last_seen_at.isoformat() if device.last_seen_at else None,
        "created_at": device.created_at.isoformat() if device.created_at else None,
        "updated_at": device.updated_at.isoformat() if device.updated_at else None,
        "pending_tasks": pending_tasks,
        "recent_tasks": [_serialize_task(task) for task in latest_tasks],
    }


def _require_device(db: Session, device_id: str) -> BrowserAgentDevice:
    device = db.query(BrowserAgentDevice).filter(BrowserAgentDevice.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="浏览器执行器不存在")
    return device


def _require_task(db: Session, task_id: str) -> BrowserAgentTask:
    task = db.query(BrowserAgentTask).filter(BrowserAgentTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


def _require_agent_device(
    db: Session,
    x_agent_token: Optional[str],
) -> BrowserAgentDevice:
    if not x_agent_token:
        raise HTTPException(status_code=401, detail="缺少 X-Agent-Token")
    token_hash = _hash_agent_token(x_agent_token)
    device = db.query(BrowserAgentDevice).filter(BrowserAgentDevice.agent_token_hash == token_hash).first()
    if not device:
        raise HTTPException(status_code=401, detail="Agent Token 无效")
    return device


@router.post("/pairings")
async def create_pairing(payload: PairingCreatePayload, db: Session = Depends(get_db)):
    now = _utcnow()
    device = BrowserAgentDevice(
        id=str(uuid4()),
        label=payload.label or "商家浏览器执行器",
        pair_code=_generate_pair_code(),
        pair_code_expires_at=now + timedelta(minutes=PAIR_CODE_TTL_MINUTES),
        status="pairing",
        login_state="unknown",
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return {
        "message": "配对码已生成，请在电脑执行器输入该配对码",
        "device": _serialize_device(device, db),
    }


@router.get("/devices")
async def list_devices(db: Session = Depends(get_db)):
    devices = (
        db.query(BrowserAgentDevice)
        .order_by(BrowserAgentDevice.updated_at.desc(), BrowserAgentDevice.created_at.desc())
        .all()
    )
    return {"devices": [_serialize_device(device, db) for device in devices]}


@router.get("/devices/{device_id}")
async def get_device(device_id: str, db: Session = Depends(get_db)):
    device = _require_device(db, device_id)
    return {"device": _serialize_device(device, db)}


@router.post("/devices/{device_id}/tasks")
async def create_device_task(device_id: str, payload: TaskCreatePayload, db: Session = Depends(get_db)):
    if payload.task_type not in SUPPORTED_TASK_TYPES:
        raise HTTPException(status_code=400, detail=f"不支持的任务类型：{payload.task_type}")
    device = _require_device(db, device_id)
    task = BrowserAgentTask(
        id=str(uuid4()),
        device_id=device.id,
        task_type=payload.task_type,
        payload=payload.payload,
        status="pending",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {
        "message": "任务已下发到浏览器执行器",
        "task": _serialize_task(task),
        "device": _serialize_device(device, db),
    }


@router.get("/devices/{device_id}/tasks")
async def list_device_tasks(device_id: str, db: Session = Depends(get_db)):
    _require_device(db, device_id)
    tasks = (
        db.query(BrowserAgentTask)
        .filter(BrowserAgentTask.device_id == device_id)
        .order_by(BrowserAgentTask.created_at.desc())
        .limit(20)
        .all()
    )
    return {"tasks": [_serialize_task(task) for task in tasks]}


@router.post("/agent/claim")
async def claim_pairing(payload: PairingClaimPayload, db: Session = Depends(get_db)):
    pair_code = payload.pair_code.strip().upper()
    if not pair_code:
        raise HTTPException(status_code=400, detail="配对码不能为空")

    now = _utcnow()
    device = (
        db.query(BrowserAgentDevice)
        .filter(BrowserAgentDevice.pair_code == pair_code)
        .order_by(BrowserAgentDevice.created_at.desc())
        .first()
    )
    if not device:
        raise HTTPException(status_code=404, detail="配对码不存在")
    if device.status != "pairing":
        raise HTTPException(status_code=409, detail="该配对码已经使用过")
    if device.pair_code_expires_at and device.pair_code_expires_at < now:
        raise HTTPException(status_code=410, detail="配对码已过期，请重新生成")

    agent_token = secrets.token_urlsafe(32)
    device.agent_token_hash = _hash_agent_token(agent_token)
    device.status = "online"
    device.label = payload.label or device.label
    device.platform = payload.platform
    device.app_version = payload.app_version
    device.capabilities = payload.capabilities
    device.paired_at = now
    device.last_seen_at = now
    device.updated_at = now
    db.commit()
    db.refresh(device)

    return {
        "message": "浏览器执行器配对成功",
        "device": _serialize_device(device, db),
        "agent_token": agent_token,
        "poll_interval_seconds": 3,
        "default_target_url": "https://www.goofish.com/im",
    }


@router.post("/agent/heartbeat")
async def agent_heartbeat(
    payload: HeartbeatPayload,
    db: Session = Depends(get_db),
    x_agent_token: Optional[str] = Header(default=None),
):
    device = _require_agent_device(db, x_agent_token)
    device.status = "online"
    device.last_seen_at = _utcnow()
    if payload.current_url is not None:
        device.current_url = payload.current_url
    if payload.page_title is not None:
        device.page_title = payload.page_title
    if payload.login_state is not None:
        device.login_state = payload.login_state
    if payload.last_error is not None:
        device.last_error = payload.last_error
        if payload.last_error:
            device.status = "error"
    if payload.screenshot_path is not None:
        device.screenshot_path = payload.screenshot_path
    if payload.capabilities is not None:
        device.capabilities = payload.capabilities
    db.commit()
    db.refresh(device)
    return {"message": "heartbeat received", "device": _serialize_device(device, db)}


@router.get("/agent/tasks/next")
async def next_agent_task(
    db: Session = Depends(get_db),
    x_agent_token: Optional[str] = Header(default=None),
):
    device = _require_agent_device(db, x_agent_token)
    now = _utcnow()
    if device.status == "pairing":
        device.status = "online"
    device.last_seen_at = now
    task = (
        db.query(BrowserAgentTask)
        .filter(
            BrowserAgentTask.device_id == device.id,
            BrowserAgentTask.status == "pending",
        )
        .order_by(BrowserAgentTask.created_at.asc())
        .first()
    )
    if not task:
        db.commit()
        return {"task": None}

    task.status = "in_progress"
    task.claimed_at = now
    task.updated_at = now
    db.commit()
    db.refresh(task)
    return {"task": _serialize_task(task)}


@router.post("/agent/tasks/{task_id}/result")
async def complete_agent_task(
    task_id: str,
    payload: TaskResultPayload,
    db: Session = Depends(get_db),
    x_agent_token: Optional[str] = Header(default=None),
):
    device = _require_agent_device(db, x_agent_token)
    task = _require_task(db, task_id)
    if task.device_id != device.id:
        raise HTTPException(status_code=403, detail="任务不属于当前执行器")

    now = _utcnow()
    task.status = payload.status
    task.result = payload.result
    task.error = payload.error
    task.completed_at = now
    task.updated_at = now

    device.last_seen_at = now
    device.status = "online" if payload.status == "completed" else "error"
    if payload.current_url is not None:
        device.current_url = payload.current_url
    if payload.page_title is not None:
        device.page_title = payload.page_title
    if payload.login_state is not None:
        device.login_state = payload.login_state
    if payload.screenshot_path is not None:
        device.screenshot_path = payload.screenshot_path
    if payload.error is not None:
        device.last_error = payload.error
    elif payload.status == "completed":
        device.last_error = None

    db.commit()
    db.refresh(task)
    db.refresh(device)
    return {
        "message": "任务结果已回传",
        "task": _serialize_task(task),
        "device": _serialize_device(device, db),
    }


@router.post("/agent/sync/messages")
async def sync_agent_messages(
    payload: AgentSyncMessagesPayload,
    db: Session = Depends(get_db),
    x_agent_token: Optional[str] = Header(default=None),
):
    import logging
    logger = logging.getLogger(__name__)
    device = _require_agent_device(db, x_agent_token)
    now = _utcnow()
    had_previous_sync = bool((device.capabilities or {}).get("last_sync_summary"))
    try:
        summary = ingest_sync_payload_to_local_db(
            db,
            login_profile_payload=payload.login_profile,
            web_profile_payload=payload.web_profile,
            sessions=payload.sessions,
            messages_by_session=payload.messages_by_session,
            item_details_by_id=payload.item_details_by_id,
        )
    except Exception as exc:
        import traceback
        error_details = f"ingest_sync_payload_to_local_db failed: {type(exc).__name__}: {exc}\n{traceback.format_exc()}"
        logger.error(error_details)
        raise HTTPException(status_code=500, detail=error_details) from exc
    notifications: List[Dict[str, Any]] = []
    auto_reply_targets: List[DBMessage] = []

    for session_meta in summary.get("sessions", []):
        conversation_id = str(session_meta.get("session_id") or "")
        if not conversation_id:
            continue

        state, transition = refresh_conversation_control(db, conversation_id, now=now)
        latest_customer = transition.get("latest_customer_message")
        control_payload = get_conversation_control_payload(db, conversation_id, now=now)

        if (
            had_previous_sync
            and latest_customer
            and transition.get("new_cycle")
            and state.last_notified_message_id != latest_customer.id
        ):
            unread_count = db.query(DBMessage).filter(
                DBMessage.chat_id == conversation_id,
                DBMessage.direction == "inbound",
                DBMessage.sentiment == None,
            ).count()
            customer = (
                db.query(Customer).filter(Customer.id == latest_customer.customer_id).first()
                if latest_customer.customer_id
                else None
            )
            notifications.append(
                {
                    "chat_id": conversation_id,
                    "customer_name": customer.name if customer and customer.name else session_meta.get("title") or "新客户",
                    "customer_level": "VIP" if customer and customer.clv_score and customer.clv_score >= 1000 else "新客户",
                    "unread_count": unread_count,
                    "message_id": latest_customer.id,
                    "content": latest_customer.content,
                    "automation": control_payload,
                }
            )
            state.last_notified_message_id = latest_customer.id

        if (
            had_previous_sync
            and latest_customer
            and transition.get("changed")
            and state.status == "ai_reenabled"
            and get_current_ai_config().get("auto_reply")
        ):
            auto_reply_targets.append(latest_customer)

    device.last_seen_at = now
    device.status = "online"
    if payload.current_url is not None:
        device.current_url = payload.current_url
    if payload.page_title is not None:
        device.page_title = payload.page_title
    if payload.login_state is not None:
        device.login_state = payload.login_state
    device.last_error = None
    capabilities = dict(device.capabilities or {})
    capabilities["last_sync_summary"] = {
        "sessions_total": summary["sessions_total"],
        "messages_total": summary["messages_total"],
        "products_total": summary.get("products_total", 0),
        "synced_at": now.isoformat(),
    }
    if payload.request_context:
        capabilities["last_request_context"] = payload.request_context
    device.capabilities = capabilities
    db.commit()
    db.refresh(device)

    # 通知并广播新消息到所有订阅的客户端
    for session_meta in summary.get("sessions", []):
        conversation_id = str(session_meta.get("session_id") or "")
        if not conversation_id:
            continue

        # 获取该会话的最新消息用于广播
        messages = db.query(DBMessage).filter(
            DBMessage.chat_id == conversation_id
        ).order_by(DBMessage.created_at.desc()).limit(10).all()

        for msg in reversed(messages):  # 按时间正序发送
            await manager.broadcast_to_chat(
                conversation_id,
                {
                    "type": "new_message",
                    "chat_id": conversation_id,
                    "message": {
                        "id": msg.id,
                        "conversation_id": conversation_id,
                        "sender_type": "customer" if msg.direction == "inbound" else "ai",
                        "content": msg.content,
                        "create_time": msg.created_at.isoformat(),
                        "is_read": msg.sentiment is not None
                    }
                }
            )

    for notification in notifications:
        await manager.notify_conversation_alert(**notification)

    for target in auto_reply_targets:
        from backend.orchestrator.service import get_workflow_service
        await get_workflow_service().execute_auto_reply(db, target, force=False)

    return {
        "message": "浏览器执行器消息同步成功",
        "summary": summary,
        "device": _serialize_device(device, db),
    }

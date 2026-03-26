"""消息路由 - 连接真实数据库"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.gateway import ensure_gateway_connected, get_gateway_client, get_gateway_status_for_account
from database import Account, Customer, Message as DBMessage, SessionLocal
from backend.api.routes.config import get_current_ai_config
from backend.websocket.handler import manager
from backend.conversation_control import get_conversation_control_payload, refresh_conversation_control
from backend.message_runtime import (
    MANUAL_REVIEW_LABELS,
    build_customer_payload,
    needs_manual_review,
    pick_customer_level,
)
from backend.orchestrator import get_workflow_service

router = APIRouter()


class Message(BaseModel):
    id: str
    conversation_id: str
    sender_type: str
    content: str
    create_time: datetime
    is_read: bool = False


class Conversation(BaseModel):
    id: str
    customer_id: str
    customer_name: str
    customer_level: str
    last_message: str
    unread_count: int
    last_time: datetime


class SendMessage(BaseModel):
    conversation_id: str
    content: str


class AssistantResponse(BaseModel):
    customer_type: str
    negotiation_space: str
    suggested_reply: str
    confidence: float = 0.8
    source: str = "template"
    template_id: Optional[str] = None
    customer: Optional[Dict[str, Any]] = None
    manual_review_reason: Optional[str] = None
    manual_review_label: Optional[str] = None
    workflow_run_id: Optional[str] = None
    workflow_status: Optional[str] = None
    workflow_trace: Optional[List[Dict[str, Any]]] = None
    conversation_control: Optional[Dict[str, Any]] = None


class AutoReplyRequest(BaseModel):
    force: bool = False


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _latest_bound_account(db: Session) -> Optional[Account]:
    return db.query(Account).order_by(Account.updated_at.desc()).first()


def _resolve_peer_user_id(
    *,
    db: Session,
    conversation_id: str,
    latest_msg: Optional[DBMessage],
) -> Optional[str]:
    customer: Optional[Customer] = None
    if latest_msg and latest_msg.customer_id:
        customer = db.query(Customer).filter(Customer.id == latest_msg.customer_id).first()

    if customer and customer.xianyu_id:
        return customer.xianyu_id

    if latest_msg and latest_msg.customer_id:
        return str(latest_msg.customer_id)
    return None


def _is_real_customer_record(customer: Optional[Customer]) -> bool:
    if not customer:
        return True
    xianyu_id = str(customer.xianyu_id or "")
    if customer.name == "未知会话" and xianyu_id.startswith("session:"):
        return False
    preferences = customer.preferences or {}
    if preferences.get("xianyu_session_id") or preferences.get("raw_session"):
        return True
    if xianyu_id.startswith("session:"):
        return True
    if xianyu_id.startswith("xianyu_"):
        return False
    return True


async def _build_assistant_payload(msg: DBMessage, db: Session) -> Dict[str, Any]:
    service = get_workflow_service()
    workflow = await service.build_preview(db, msg)
    customer = db.query(Customer).filter(Customer.id == msg.customer_id).first()
    conversation_control = get_conversation_control_payload(db, msg.chat_id or msg.customer_id or msg.id)
    payload = AssistantResponse(
        customer_type=pick_customer_level(customer),
        negotiation_space=workflow.metadata.get("negotiation_space", "最高 10%"),
        suggested_reply=workflow.action.get("suggested_reply", ""),
        confidence=float(workflow.action.get("confidence", 0.8)),
        source=str(workflow.action.get("source", "coordinator")),
        template_id=workflow.action.get("template_id"),
        customer=build_customer_payload(customer),
        manual_review_reason=workflow.manual_review_reason,
        manual_review_label=workflow.manual_review_label,
        workflow_run_id=workflow.run_id,
        workflow_status=workflow.status,
        workflow_trace=[item.model_dump(mode="json") for item in workflow.trace],
        conversation_control=conversation_control,
    )
    return payload.model_dump()


@router.get("/conversations")
async def get_conversations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """获取会话列表"""
    ordered_messages = db.query(DBMessage).order_by(DBMessage.created_at.desc()).all()
    conversations = []
    seen_chat_ids: set[str] = set()

    for latest_msg in ordered_messages:
        chat_id = latest_msg.chat_id or latest_msg.customer_id or latest_msg.id
        if not chat_id or chat_id in seen_chat_ids:
            continue
        seen_chat_ids.add(chat_id)

        customer = None
        if latest_msg.customer_id:
            customer = db.query(Customer).filter(Customer.id == latest_msg.customer_id).first()
        if not _is_real_customer_record(customer):
            continue

        unread = db.query(DBMessage).filter(
            DBMessage.chat_id == chat_id,
            DBMessage.direction == "inbound",
            DBMessage.sentiment == None,
        ).count()

        conversations.append(
            {
                "id": chat_id,
                "customer_id": customer.xianyu_id if customer else str(latest_msg.customer_id or chat_id),
                "customer_name": customer.name if customer and customer.name else "匿名用户",
                "customer_level": pick_customer_level(customer),
                "last_message": latest_msg.content[:50] if latest_msg.content else "暂无消息",
                "unread_count": unread,
                "last_time": latest_msg.created_at,
            }
        )

    if not conversations:
        customers = [customer for customer in db.query(Customer).all() if _is_real_customer_record(customer)]
        total = len(customers)
        customers = customers[(page - 1) * page_size:(page - 1) * page_size + page_size]
        for customer in customers:
            latest_msg = (
                db.query(DBMessage)
                .filter(DBMessage.customer_id == customer.id)
                .order_by(DBMessage.created_at.desc())
                .first()
            )
            conversations.append(
                {
                    "id": latest_msg.chat_id if latest_msg and latest_msg.chat_id else customer.id,
                    "customer_id": customer.xianyu_id,
                    "customer_name": customer.name or "匿名用户",
                    "customer_level": pick_customer_level(customer),
                    "last_message": latest_msg.content[:50] if latest_msg else "暂无消息",
                    "unread_count": 0,
                    "last_time": latest_msg.created_at if latest_msg else customer.created_at,
                }
            )
        return {
            "conversations": conversations,
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    total = len(conversations)
    start = (page - 1) * page_size
    end = start + page_size
    return {
        "conversations": conversations[start:end],
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.get("/conversations/{conversation_id}/messages")
async def get_messages(
    conversation_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """获取会话消息列表"""
    db.query(DBMessage).filter(
        DBMessage.chat_id == conversation_id,
        DBMessage.direction == "inbound",
        DBMessage.sentiment == None,
    ).update({"sentiment": "read"}, synchronize_session=False)
    db.commit()

    messages = db.query(DBMessage).filter(
        DBMessage.chat_id == conversation_id
    ).order_by(DBMessage.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    
    total = db.query(DBMessage).filter(DBMessage.chat_id == conversation_id).count()
    
    return {
        "messages": [
            {
                "id": m.id,
                "conversation_id": m.chat_id,
                "sender_type": "customer" if m.direction == "inbound" else "ai",
                "content": m.content,
                "create_time": m.created_at,
                "is_read": True
            }
            for m in messages
        ],
        "total": total,
        "has_more": total > page * page_size
    }


@router.post("/send")
async def send_message(message: SendMessage, db: Session = Depends(get_db)):
    """发送消息"""
    latest_msg = (
        db.query(DBMessage)
        .filter(DBMessage.chat_id == message.conversation_id)
        .order_by(DBMessage.created_at.desc())
        .first()
    )
    customer = None
    if latest_msg and latest_msg.customer_id:
        customer = db.query(Customer).filter(Customer.id == latest_msg.customer_id).first()
    elif message.conversation_id:
        customer = db.query(Customer).filter(Customer.id == message.conversation_id).first()

    delivery = "demo_store"
    gateway_client = get_gateway_client()
    bound_account = _latest_bound_account(db)
    peer_user_id = _resolve_peer_user_id(
        db=db,
        conversation_id=message.conversation_id,
        latest_msg=latest_msg,
    )

    if gateway_client.enabled and bound_account and peer_user_id:
        await ensure_gateway_connected(bound_account, auto_start_live=False)
        gateway_result = await gateway_client.send_message(
            account_id=bound_account.id,
            conversation_id=message.conversation_id,
            peer_user_id=peer_user_id,
            content=message.content,
        )
        delivery = str(gateway_result.get("delivery") or "gateway")

    # 创建消息记录
    new_msg = DBMessage(
        id=str(uuid4()),
        chat_id=message.conversation_id,
        customer_id=customer.id if customer else (latest_msg.customer_id if latest_msg else message.conversation_id),
        direction="outbound",
        content=message.content,
        intent="human_manual_reply",
        created_at=datetime.utcnow()
    )
    db.add(new_msg)
    db.commit()
    db.refresh(new_msg)
    refresh_conversation_control(db, message.conversation_id)
    db.commit()

    # WebSocket 广播新消息到所有订阅该会话的客户端
    await manager.broadcast_to_chat(
        message.conversation_id,
        {
            "type": "new_message",
            "chat_id": message.conversation_id,
            "message": {
                "id": new_msg.id,
                "conversation_id": message.conversation_id,
                "sender_type": "ai",
                "content": message.content,
                "create_time": new_msg.created_at.isoformat(),
                "is_read": True
            }
        }
    )

    return {
        "message_id": new_msg.id,
        "status": "sent",
        "delivery": delivery,
        "content": message.content,
        "create_time": new_msg.created_at
    }


@router.post("/send-real")
async def send_real_message(message: SendMessage, db: Session = Depends(get_db)):
    """强制走闲鱼真实发送链路"""
    gateway_client = get_gateway_client()
    if not gateway_client.enabled:
        raise HTTPException(status_code=503, detail="闲鱼网关未配置")

    bound_account = _latest_bound_account(db)
    if not bound_account:
        raise HTTPException(status_code=404, detail="还没有绑定闲鱼账号")

    latest_msg = (
        db.query(DBMessage)
        .filter(DBMessage.chat_id == message.conversation_id)
        .order_by(DBMessage.created_at.desc())
        .first()
    )
    customer = None
    if latest_msg and latest_msg.customer_id:
        customer = db.query(Customer).filter(Customer.id == latest_msg.customer_id).first()

    peer_user_id = _resolve_peer_user_id(
        db=db,
        conversation_id=message.conversation_id,
        latest_msg=latest_msg,
    )
    if not peer_user_id:
        raise HTTPException(status_code=400, detail="无法识别该会话的买家 ID")

    await ensure_gateway_connected(bound_account, auto_start_live=False)
    gateway_result = await gateway_client.send_message(
        account_id=bound_account.id,
        conversation_id=message.conversation_id,
        peer_user_id=peer_user_id,
        content=message.content,
    )

    new_msg = DBMessage(
        id=str(uuid4()),
        chat_id=message.conversation_id,
        customer_id=customer.id if customer else (latest_msg.customer_id if latest_msg else message.conversation_id),
        direction="outbound",
        content=message.content,
        intent="human_manual_reply",
        created_at=datetime.utcnow()
    )
    db.add(new_msg)
    db.commit()
    db.refresh(new_msg)
    refresh_conversation_control(db, message.conversation_id)
    db.commit()

    # WebSocket 广播新消息到所有订阅该会话的客户端
    await manager.broadcast_to_chat(
        message.conversation_id,
        {
            "type": "new_message",
            "chat_id": message.conversation_id,
            "message": {
                "id": new_msg.id,
                "conversation_id": message.conversation_id,
                "sender_type": "ai",
                "content": message.content,
                "create_time": new_msg.created_at.isoformat(),
                "is_read": True
            }
        }
    )

    return {
        "message_id": new_msg.id,
        "status": "sent",
        "delivery": gateway_result.get("delivery"),
        "content": message.content,
        "create_time": new_msg.created_at,
    }


@router.get("/{message_id}")
async def get_message(message_id: str, db: Session = Depends(get_db)):
    """获取消息详情"""
    msg = db.query(DBMessage).filter(DBMessage.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="消息不存在")
    
    return {
        "id": msg.id,
        "conversation_id": msg.chat_id,
        "sender_type": "customer" if msg.direction == "inbound" else "ai",
        "content": msg.content,
        "create_time": msg.created_at,
        "is_read": True
    }


@router.get("/{message_id}/ai-assistant")
async def get_ai_assistant(message_id: str, db: Session = Depends(get_db)):
    """获取 AI 建议回复"""
    msg = db.query(DBMessage).filter(DBMessage.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="消息不存在")

    return await _build_assistant_payload(msg, db)


@router.post("/{message_id}/auto-reply")
async def auto_reply_message(
    message_id: str,
    payload: Optional[AutoReplyRequest] = None,
    db: Session = Depends(get_db),
):
    """执行 AI 自动回复并写入消息记录"""
    request_payload = payload or AutoReplyRequest()

    msg = db.query(DBMessage).filter(DBMessage.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="消息不存在")
    if msg.direction != "inbound":
        raise HTTPException(status_code=400, detail="仅支持对客户来信执行自动回复")

    ai_config = get_current_ai_config()
    workflow = await get_workflow_service().execute_auto_reply(
        db,
        msg,
        force=request_payload.force,
    )

    if workflow.status == "disabled":
        return {
            "status": "disabled",
            "message": "AI 自动回复未开启",
            "auto_reply_enabled": False,
            "workflow_run_id": workflow.run_id,
        }
    if workflow.status == "manual_review":
        return {
            "status": "manual_review",
            "message": "该消息命中转人工规则，建议商家手动确认后再回复",
            "auto_reply_enabled": bool(ai_config.get("auto_reply")),
            "manual_review_reason": workflow.manual_review_reason,
            "manual_review_label": workflow.manual_review_label,
            "workflow_run_id": workflow.run_id,
            "conversation_control": workflow.metadata.get("conversation_control"),
        }
    if workflow.status == "waiting_human":
        return {
            "status": "waiting_human",
            "message": "当前对话已进入人工处理窗口，5 分钟内 AI 不会介入",
            "auto_reply_enabled": bool(ai_config.get("auto_reply")),
            "assistant": workflow.action,
            "workflow_run_id": workflow.run_id,
            "conversation_control": workflow.metadata.get("conversation_control"),
        }
    if workflow.status == "manual_control":
        return {
            "status": "manual_control",
            "message": "人工已在当前对话介入，本轮 AI 已停止接管",
            "auto_reply_enabled": bool(ai_config.get("auto_reply")),
            "assistant": workflow.action,
            "workflow_run_id": workflow.run_id,
            "conversation_control": workflow.metadata.get("conversation_control"),
        }
    if workflow.status == "already_sent":
        return {
            "status": "already_sent",
            "message": "该消息已生成自动回复",
            "auto_reply_enabled": bool(ai_config.get("auto_reply")),
            "reply": workflow.metadata.get("reply"),
            "workflow_run_id": workflow.run_id,
            "conversation_control": workflow.metadata.get("conversation_control"),
        }

    return {
        "status": workflow.status,
        "message": "AI 自动回复已发送",
        "auto_reply_enabled": bool(ai_config.get("auto_reply")),
        "assistant": workflow.action,
        "reply": workflow.metadata.get("reply"),
        "workflow_run_id": workflow.run_id,
        "conversation_control": workflow.metadata.get("conversation_control"),
    }


@router.get("/live/status")
async def get_live_status(db: Session = Depends(get_db)):
    account = _latest_bound_account(db)
    return await get_gateway_status_for_account(account)


@router.post("/live/start")
async def start_live_sync(db: Session = Depends(get_db)):
    account = _latest_bound_account(db)
    if not account:
        raise HTTPException(status_code=404, detail="还没有绑定闲鱼账号")
    gateway_client = get_gateway_client()
    if not gateway_client.enabled:
        raise HTTPException(status_code=503, detail="闲鱼网关未配置")
    await ensure_gateway_connected(account, auto_start_live=False)
    return await gateway_client.start_live(account.id)


@router.post("/live/stop")
async def stop_live_sync(db: Session = Depends(get_db)):
    account = _latest_bound_account(db)
    if not account:
        raise HTTPException(status_code=404, detail="还没有绑定闲鱼账号")
    gateway_client = get_gateway_client()
    if not gateway_client.enabled:
        raise HTTPException(status_code=503, detail="闲鱼网关未配置")
    return await gateway_client.stop_live(account.id)

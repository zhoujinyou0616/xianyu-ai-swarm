"""Merchant-owned Xianyu account binding routes."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.gateway import (
    ensure_gateway_connected,
    get_gateway_client,
    get_gateway_status_for_account,
    load_account_cookie,
)
from backend.security import encrypt_secret
from backend.xianyu import inspect_binding_cookie, sync_binding_to_local_db
from backend.xianyu.service import inspect_cookie
from database import Account, SessionLocal

router = APIRouter(tags=["accounts"])


class AccountBindingPayload(BaseModel):
    xianyu_id: Optional[str] = None
    nickname: Optional[str] = None
    cookie: str


class BindingSyncPayload(BaseModel):
    fetch_sessions: int = 10
    messages_per_session: int = 20
    preview_only: bool = False


class GatewayConnectPayload(BaseModel):
    auto_start_live: bool = True


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _serialize_account(account: Optional[Account]) -> Dict[str, object]:
    if not account:
        return {
            "bound": False,
            "account": None,
        }

    validation = inspect_cookie(load_account_cookie(account))
    return {
        "bound": True,
        "account": {
            "id": account.id,
            "xianyu_id": account.xianyu_id,
            "nickname": account.nickname,
            "status": account.status,
            "health_score": account.health_score,
            "last_active": account.last_active.isoformat() if account.last_active else None,
            "cookie_summary": {
                "stored": True,
                "cookie_keys": validation["cookie_keys"],
                "missing_keys": validation["missing_keys"],
            },
        },
    }


def _latest_account(db: Session) -> Optional[Account]:
    return db.query(Account).order_by(Account.updated_at.desc()).first()


@router.get("/binding")
async def get_binding(db: Session = Depends(get_db)):
    account = _latest_account(db)
    return _serialize_account(account)


@router.post("/binding/check")
async def check_binding(payload: AccountBindingPayload):
    return await inspect_binding_cookie(
        payload.cookie,
        expected_xianyu_id=payload.xianyu_id,
        expected_nickname=payload.nickname,
    )


@router.put("/binding")
async def bind_account(payload: AccountBindingPayload, db: Session = Depends(get_db)):
    validation = await inspect_binding_cookie(
        payload.cookie,
        expected_xianyu_id=payload.xianyu_id,
        expected_nickname=payload.nickname,
    )
    now = datetime.utcnow()

    account = db.query(Account).first()
    encrypted_cookie = encrypt_secret(payload.cookie)
    profile = validation.get("profile") or {}
    resolved_xianyu_id = (
        payload.xianyu_id
        or profile.get("resolved_xianyu_id")
        or profile.get("main_user_id")
        or profile.get("user_id")
    )
    if not resolved_xianyu_id:
        raise HTTPException(status_code=400, detail="无法从 Cookie 中识别闲鱼账号，请补充闲鱼 ID")
    resolved_nickname = (
        payload.nickname
        or profile.get("resolved_nickname")
        or profile.get("display_name")
        or profile.get("display_nick")
    )

    if account:
        account.xianyu_id = str(resolved_xianyu_id)
        account.nickname = resolved_nickname
        account.cookie = encrypted_cookie
        account.status = str(validation["status"])
        account.health_score = float(validation["health_score"])
        account.last_active = now
    else:
        account = Account(
            id=str(uuid4()),
            xianyu_id=str(resolved_xianyu_id),
            nickname=resolved_nickname,
            cookie=encrypted_cookie,
            status=str(validation["status"]),
            health_score=float(validation["health_score"]),
            last_active=now,
        )
        db.add(account)

    db.commit()
    db.refresh(account)

    gateway_status: Optional[Dict[str, Any]] = None
    gateway_error: Optional[str] = None
    gateway_client = get_gateway_client()
    if gateway_client.enabled and validation.get("ok"):
        try:
            gateway_result = await gateway_client.connect_account(
                account_id=account.id,
                raw_cookie=payload.cookie,
                xianyu_id=account.xianyu_id,
                nickname=account.nickname,
                auto_start_live=True,
            )
            gateway_status = gateway_result.get("status")
        except HTTPException as exc:
            gateway_error = str(exc.detail)

    return {
        "message": "闲鱼账号绑定已保存" if validation.get("ok") else validation.get("message", "闲鱼账号绑定已保存"),
        "validation": validation,
        "gateway_status": gateway_status,
        "gateway_error": gateway_error,
        **_serialize_account(account),
    }


@router.post("/binding/sync")
async def sync_binding(payload: BindingSyncPayload, db: Session = Depends(get_db)):
    account = _latest_account(db)
    if not account:
        raise HTTPException(status_code=404, detail="还没有绑定闲鱼账号")

    cookie = load_account_cookie(account)
    if not cookie:
        raise HTTPException(status_code=400, detail="绑定信息里没有可用 Cookie")

    gateway_client = get_gateway_client()
    if gateway_client.enabled and not payload.preview_only:
        try:
            await ensure_gateway_connected(account, auto_start_live=False, raw_cookie=cookie)
            result = await gateway_client.sync_recent(
                account.id,
                fetch_sessions=max(1, min(payload.fetch_sessions, 30)),
                messages_per_session=max(1, min(payload.messages_per_session, 50)),
            )
            status = result.get("status") or {}
            account.status = "active" if status.get("connected") else account.status
            account.health_score = 0.99 if status.get("connected") else float(account.health_score or 0.8)
            account.last_active = datetime.utcnow()
            db.commit()
            db.refresh(account)
            return {
                **result,
                **_serialize_account(account),
            }
        except HTTPException:
            pass

    try:
        result = await sync_binding_to_local_db(
            db,
            cookie,
            fetch_sessions=max(1, min(payload.fetch_sessions, 30)),
            messages_per_session=max(1, min(payload.messages_per_session, 50)),
            preview_only=payload.preview_only,
        )
    except Exception as exc:
        account.status = "degraded"
        account.health_score = min(float(account.health_score or 0.6), 0.6)
        account.last_active = datetime.utcnow()
        db.commit()
        raise HTTPException(status_code=502, detail=f"闲鱼同步失败：{exc}") from exc

    profile = result.get("profile") or {}
    account.xianyu_id = str(
        profile.get("main_user_id") or profile.get("user_id") or account.xianyu_id
    )
    account.nickname = (
        profile.get("display_name")
        or profile.get("display_nick")
        or account.nickname
    )
    account.status = "active"
    account.health_score = 0.99
    account.last_active = datetime.utcnow()
    db.commit()
    db.refresh(account)

    return {
        **result,
        **_serialize_account(account),
    }


@router.post("/binding/connect")
async def connect_binding(
    payload: GatewayConnectPayload,
    db: Session = Depends(get_db),
):
    account = _latest_account(db)
    if not account:
        raise HTTPException(status_code=404, detail="还没有绑定闲鱼账号")

    gateway_client = get_gateway_client()
    if not gateway_client.enabled:
        raise HTTPException(status_code=503, detail="闲鱼网关未配置")

    status = await ensure_gateway_connected(account, auto_start_live=payload.auto_start_live)
    return {
        "message": "闲鱼网关已连接",
        "status": status,
        **_serialize_account(account),
    }


@router.get("/binding/status")
async def get_binding_status(db: Session = Depends(get_db)):
    account = _latest_account(db)
    return {
        "bound": bool(account),
        "gateway": await get_gateway_status_for_account(account),
    }


@router.post("/binding/live/start")
async def start_binding_live(db: Session = Depends(get_db)):
    account = _latest_account(db)
    if not account:
        raise HTTPException(status_code=404, detail="还没有绑定闲鱼账号")
    gateway_client = get_gateway_client()
    if not gateway_client.enabled:
        raise HTTPException(status_code=503, detail="闲鱼网关未配置")
    await ensure_gateway_connected(account, auto_start_live=False)
    return await gateway_client.start_live(account.id)


@router.post("/binding/live/stop")
async def stop_binding_live(db: Session = Depends(get_db)):
    account = _latest_account(db)
    if not account:
        raise HTTPException(status_code=404, detail="还没有绑定闲鱼账号")
    gateway_client = get_gateway_client()
    if not gateway_client.enabled:
        raise HTTPException(status_code=503, detail="闲鱼网关未配置")
    return await gateway_client.stop_live(account.id)

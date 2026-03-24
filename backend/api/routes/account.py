"""Merchant-owned Xianyu account binding routes."""
from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.security import decrypt_secret, encrypt_secret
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


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _load_cookie_value(raw_value: str) -> str:
    if not raw_value:
        return ""
    try:
        return decrypt_secret(raw_value)
    except Exception:
        return raw_value


def _serialize_account(account: Optional[Account]) -> Dict[str, object]:
    if not account:
        return {
            "bound": False,
            "account": None,
        }

    validation = inspect_cookie(_load_cookie_value(account.cookie))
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


@router.get("/binding")
async def get_binding(db: Session = Depends(get_db)):
    account = db.query(Account).order_by(Account.updated_at.desc()).first()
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

    return {
        "message": "闲鱼账号绑定已保存" if validation.get("ok") else validation.get("message", "闲鱼账号绑定已保存"),
        "validation": validation,
        **_serialize_account(account),
    }


@router.post("/binding/sync")
async def sync_binding(payload: BindingSyncPayload, db: Session = Depends(get_db)):
    account = db.query(Account).order_by(Account.updated_at.desc()).first()
    if not account:
        raise HTTPException(status_code=404, detail="还没有绑定闲鱼账号")

    cookie = _load_cookie_value(account.cookie)
    if not cookie:
        raise HTTPException(status_code=400, detail="绑定信息里没有可用 Cookie")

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

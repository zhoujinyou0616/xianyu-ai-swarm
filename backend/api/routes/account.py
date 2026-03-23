"""Merchant-owned Xianyu account binding routes."""
from __future__ import annotations

from datetime import datetime
from typing import Dict, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.security import decrypt_secret, encrypt_secret
from database import Account, SessionLocal

router = APIRouter(tags=["accounts"])


class AccountBindingPayload(BaseModel):
    xianyu_id: str
    nickname: Optional[str] = None
    cookie: str


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _extract_cookie_keys(cookie: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    for chunk in cookie.split(";"):
        if "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key:
            result[key] = value
    return result


def _validate_cookie(cookie: str) -> Dict[str, object]:
    keys = _extract_cookie_keys(cookie)
    required_keys = ["cookie2", "t", "_tb_token_"]
    missing = [key for key in required_keys if key not in keys]
    score = max(0.0, min(1.0, len(keys) / 12))
    if not missing:
        score = max(score, 0.85)
    status = "active" if not missing else "degraded"
    return {
        "status": status,
        "health_score": round(score, 2),
        "missing_keys": missing,
        "cookie_keys": sorted(keys.keys()),
    }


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

    validation = _validate_cookie(_load_cookie_value(account.cookie))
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
    validation = _validate_cookie(payload.cookie)
    return {
        "ok": validation["status"] == "active",
        "message": "Cookie 关键字段校验通过" if validation["status"] == "active" else "Cookie 缺少关键字段",
        **validation,
    }


@router.put("/binding")
async def bind_account(payload: AccountBindingPayload, db: Session = Depends(get_db)):
    validation = _validate_cookie(payload.cookie)
    now = datetime.utcnow()

    account = db.query(Account).first()
    encrypted_cookie = encrypt_secret(payload.cookie)
    if account:
        account.xianyu_id = payload.xianyu_id
        account.nickname = payload.nickname
        account.cookie = encrypted_cookie
        account.status = str(validation["status"])
        account.health_score = float(validation["health_score"])
        account.last_active = now
    else:
        account = Account(
            id=str(uuid4()),
            xianyu_id=payload.xianyu_id,
            nickname=payload.nickname,
            cookie=encrypted_cookie,
            status=str(validation["status"]),
            health_score=float(validation["health_score"]),
            last_active=now,
        )
        db.add(account)

    db.commit()
    db.refresh(account)

    return {
        "message": "闲鱼账号绑定已保存",
        **_serialize_account(account),
    }

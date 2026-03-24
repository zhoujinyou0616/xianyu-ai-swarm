"""Runtime helpers for resilient gateway usage from the main API."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import HTTPException

from backend.gateway.client import get_gateway_client
from backend.security import decrypt_secret
from database import Account


def load_account_cookie(account: Account) -> str:
    if not account.cookie:
        return ""
    try:
        return decrypt_secret(account.cookie)
    except Exception:
        return account.cookie


def disconnected_gateway_status(message: str, *, enabled: bool = True) -> Dict[str, Any]:
    return {
        "enabled": enabled,
        "connected": False,
        "live_active": False,
        "live_mode": "idle" if enabled else "disabled",
        "last_error": message,
    }


async def get_gateway_status_for_account(account: Optional[Account]) -> Dict[str, Any]:
    gateway_client = get_gateway_client()
    if not account:
        return disconnected_gateway_status("还没有绑定闲鱼账号", enabled=gateway_client.enabled)
    if not gateway_client.enabled:
        return disconnected_gateway_status("闲鱼网关未配置", enabled=False)

    try:
        status = await gateway_client.get_status(account.id)
    except HTTPException as exc:
        message = "闲鱼实时通道尚未连接，可在账号页重新连接" if exc.status_code == 404 else str(exc.detail)
        return {
            "enabled": True,
            "account_id": account.id,
            "xianyu_id": account.xianyu_id,
            "nickname": account.nickname,
            "connected": False,
            "live_active": False,
            "live_mode": "idle",
            "last_error": message,
        }
    return {"enabled": True, **status}


async def ensure_gateway_connected(
    account: Account,
    *,
    auto_start_live: bool = False,
    raw_cookie: Optional[str] = None,
) -> Dict[str, Any]:
    gateway_client = get_gateway_client()
    if not gateway_client.enabled:
        raise HTTPException(status_code=503, detail="闲鱼网关未配置")

    try:
        status = await gateway_client.get_status(account.id)
        if status.get("connected"):
            if auto_start_live and not status.get("live_active"):
                live_result = await gateway_client.start_live(account.id)
                return live_result.get("status") or status
            return status
    except HTTPException as exc:
        if exc.status_code != 404:
            raise

    cookie_value = raw_cookie if raw_cookie is not None else load_account_cookie(account)
    if not cookie_value:
        raise HTTPException(status_code=400, detail="绑定信息里没有可用 Cookie")

    connect_result = await gateway_client.connect_account(
        account_id=account.id,
        raw_cookie=cookie_value,
        xianyu_id=account.xianyu_id,
        nickname=account.nickname,
        auto_start_live=auto_start_live,
    )
    return connect_result.get("status") or {}

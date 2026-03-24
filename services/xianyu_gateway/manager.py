"""Stateful manager for the xianyu-gateway sidecar."""
from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import HTTPException
from loguru import logger

from backend.xianyu.service import inspect_binding_cookie, sync_binding_to_local_db
from database import SessionLocal
from services.xianyu_gateway.protocol import (
    GoofishLiveClient,
    GoofishMtopClient,
    GatewayProtocolError,
    GatewaySessionExpired,
    make_device_id,
)


def _utcnow_iso() -> str:
    return datetime.utcnow().isoformat()


@dataclass
class GatewayAccountState:
    account_id: str
    raw_cookie: str
    xianyu_id: Optional[str] = None
    nickname: Optional[str] = None
    seller_user_id: Optional[str] = None
    display_name: Optional[str] = None
    display_nick: Optional[str] = None
    device_id: Optional[str] = None
    connected: bool = False
    live_active: bool = False
    live_mode: str = "idle"
    last_sync_at: Optional[str] = None
    last_error: Optional[str] = None
    last_signal_at: Optional[str] = None
    connected_at: Optional[str] = None
    profile: Dict[str, Any] = field(default_factory=dict)
    live_task: Optional[asyncio.Task] = None
    live_client: Optional[GoofishLiveClient] = None
    sync_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "account_id": self.account_id,
            "xianyu_id": self.xianyu_id,
            "nickname": self.nickname,
            "connected": self.connected,
            "live_active": self.live_active,
            "live_mode": self.live_mode,
            "last_sync_at": self.last_sync_at,
            "last_error": self.last_error,
            "last_signal_at": self.last_signal_at,
            "connected_at": self.connected_at,
            "profile": self.profile,
        }


class XianyuGatewayManager:
    def __init__(self) -> None:
        self.states: Dict[str, GatewayAccountState] = {}

    async def connect_account(
        self,
        *,
        account_id: str,
        raw_cookie: str,
        xianyu_id: Optional[str],
        nickname: Optional[str],
        auto_start_live: bool,
    ) -> Dict[str, Any]:
        validation = await inspect_binding_cookie(
            raw_cookie,
            expected_xianyu_id=xianyu_id,
            expected_nickname=nickname,
            fetch_sessions=5,
        )
        if not validation.get("ok"):
            raise HTTPException(status_code=400, detail=validation.get("message", "闲鱼登录态不可用"))

        profile = validation.get("profile") or {}
        seller_user_id = (
            profile.get("main_user_id")
            or profile.get("user_id")
            or xianyu_id
            or account_id
        )
        state = GatewayAccountState(
            account_id=account_id,
            raw_cookie=raw_cookie,
            xianyu_id=profile.get("resolved_xianyu_id") or xianyu_id,
            nickname=profile.get("resolved_nickname") or nickname,
            seller_user_id=seller_user_id,
            display_name=profile.get("display_name"),
            display_nick=profile.get("display_nick"),
            device_id=make_device_id(str(seller_user_id)),
            connected=True,
            connected_at=_utcnow_iso(),
            live_mode="idle",
            profile=profile,
        )
        self.states[account_id] = state
        logger.info("gateway connected account {}", account_id)

        if auto_start_live:
            await self.start_live(account_id)

        return {
            "message": "闲鱼网关已连接",
            "validation": validation,
            "status": state.as_dict(),
        }

    def get_state(self, account_id: str) -> GatewayAccountState:
        state = self.states.get(account_id)
        if state is None:
            raise HTTPException(status_code=404, detail="闲鱼网关尚未连接该账号")
        return state

    async def get_status(self, account_id: str) -> Dict[str, Any]:
        return self.get_state(account_id).as_dict()

    async def sync_recent(
        self,
        account_id: str,
        *,
        fetch_sessions: int,
        messages_per_session: int,
    ) -> Dict[str, Any]:
        state = self.get_state(account_id)
        result = await self._sync_recent_state(
            state,
            fetch_sessions=fetch_sessions,
            messages_per_session=messages_per_session,
        )
        return {"status": state.as_dict(), **result}

    async def _sync_recent_state(
        self,
        state: GatewayAccountState,
        *,
        fetch_sessions: int,
        messages_per_session: int,
    ) -> Dict[str, Any]:
        async with state.sync_lock:
            db = SessionLocal()
            try:
                result = await sync_binding_to_local_db(
                    db,
                    state.raw_cookie,
                    fetch_sessions=fetch_sessions,
                    messages_per_session=messages_per_session,
                    preview_only=False,
                )
            finally:
                db.close()

            profile = result.get("profile") or {}
            state.profile = {**state.profile, **profile}
            state.last_sync_at = _utcnow_iso()
            state.last_signal_at = state.last_sync_at
            state.connected = True
            state.last_error = None
            if profile.get("main_user_id") or profile.get("user_id"):
                state.seller_user_id = profile.get("main_user_id") or profile.get("user_id")
            return result

    async def start_live(self, account_id: str) -> Dict[str, Any]:
        state = self.get_state(account_id)
        if state.live_task and not state.live_task.done():
            state.live_active = True
            return {"message": "闲鱼实时同步已在运行", "status": state.as_dict()}

        state.live_active = True
        state.live_mode = "starting"
        state.last_error = None
        state.live_task = asyncio.create_task(self._live_loop(state))
        return {"message": "闲鱼实时同步已启动", "status": state.as_dict()}

    async def stop_live(self, account_id: str) -> Dict[str, Any]:
        state = self.get_state(account_id)
        state.live_active = False
        state.live_mode = "idle"
        if state.live_task and not state.live_task.done():
            state.live_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await state.live_task
        state.live_task = None
        state.live_client = None
        return {"message": "闲鱼实时同步已停止", "status": state.as_dict()}

    async def send_message(
        self,
        *,
        account_id: str,
        conversation_id: str,
        peer_user_id: str,
        content: str,
    ) -> Dict[str, Any]:
        state = self.get_state(account_id)

        try:
            if state.live_client:
                await state.live_client.send_message(
                    conversation_id=conversation_id,
                    peer_user_id=peer_user_id,
                    content=content,
                )
                return {
                    "status": "sent",
                    "delivery": "live_channel",
                    "conversation_id": conversation_id,
                }

            async with GoofishMtopClient(state.raw_cookie) as mtop:
                live_token = await mtop.fetch_live_token(state.device_id or make_device_id(str(state.seller_user_id or account_id)))
                seller_user_id = state.seller_user_id or str(state.profile.get("main_user_id") or state.profile.get("user_id") or account_id)

            async with GoofishLiveClient(
                raw_cookie=state.raw_cookie,
                live_token=live_token,
                seller_user_id=seller_user_id,
                on_sync_signal=lambda: self._sync_signal(state),
            ) as live_client:
                await live_client.send_message(
                    conversation_id=conversation_id,
                    peer_user_id=peer_user_id,
                    content=content,
                )

            return {
                "status": "sent",
                "delivery": "ephemeral_live_channel",
                "conversation_id": conversation_id,
            }
        except GatewaySessionExpired as exc:
            state.connected = False
            state.last_error = str(exc)
            raise HTTPException(status_code=401, detail="闲鱼登录态已失效，请重新绑定") from exc
        except Exception as exc:
            state.last_error = str(exc)
            logger.exception("gateway send failed")
            raise HTTPException(status_code=502, detail=f"闲鱼实时发送失败：{exc}") from exc

    async def _live_loop(self, state: GatewayAccountState) -> None:
        poll_task: Optional[asyncio.Task] = None
        while state.live_active:
            try:
                async with GoofishMtopClient(state.raw_cookie) as mtop:
                    if not state.device_id:
                        state.device_id = make_device_id(str(state.seller_user_id or state.account_id))
                    live_token = await mtop.fetch_live_token(state.device_id)
                seller_user_id = str(state.seller_user_id or state.account_id)
                state.live_mode = "websocket"
                async with GoofishLiveClient(
                    raw_cookie=state.raw_cookie,
                    live_token=live_token,
                    seller_user_id=seller_user_id,
                    on_sync_signal=lambda: self._sync_signal(state),
                ) as live_client:
                    state.live_client = live_client
                    state.connected = True
                    state.connected_at = state.connected_at or _utcnow_iso()
                    await self._sync_recent_state(state, fetch_sessions=8, messages_per_session=20)
                    poll_task = asyncio.create_task(self._poll_loop(state))
                    await live_client.listen_forever()
            except asyncio.CancelledError:
                raise
            except GatewaySessionExpired as exc:
                state.connected = False
                state.live_mode = "expired"
                state.last_error = str(exc)
                break
            except Exception as exc:
                state.last_error = str(exc)
                state.connected = False
                state.live_mode = "reconnecting"
                logger.warning("gateway live loop reconnecting: {}", exc)
                await asyncio.sleep(4)
            finally:
                if poll_task and not poll_task.done():
                    poll_task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await poll_task
                poll_task = None
                state.live_client = None
        state.live_mode = "idle" if state.live_active is False else state.live_mode

    async def _poll_loop(self, state: GatewayAccountState) -> None:
        while state.live_active:
            await asyncio.sleep(8)
            try:
                await self._sync_recent_state(state, fetch_sessions=6, messages_per_session=20)
            except Exception as exc:
                state.last_error = str(exc)
                logger.warning("gateway polling sync failed: {}", exc)

    async def _sync_signal(self, state: GatewayAccountState) -> None:
        state.last_signal_at = _utcnow_iso()
        try:
            await self._sync_recent_state(state, fetch_sessions=6, messages_per_session=20)
        except Exception as exc:
            state.last_error = str(exc)
            logger.warning("gateway sync hint failed: {}", exc)


_manager: Optional[XianyuGatewayManager] = None


def get_gateway_manager() -> XianyuGatewayManager:
    global _manager
    if _manager is None:
        _manager = XianyuGatewayManager()
    return _manager

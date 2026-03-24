"""Internal client for talking to the xianyu-gateway sidecar."""
from __future__ import annotations

from typing import Any, Dict, Optional

import aiohttp
from fastapi import HTTPException

from backend.settings import GATEWAY_TIMEOUT_SECONDS, GATEWAY_TOKEN, GATEWAY_URL


class XianyuGatewayClient:
    def __init__(self, base_url: str, token: str, timeout_seconds: float = 12) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout_seconds = timeout_seconds

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.token)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not self.enabled:
            raise HTTPException(status_code=503, detail="闲鱼网关未配置")

        timeout = aiohttp.ClientTimeout(total=self.timeout_seconds)
        headers = {
            "Content-Type": "application/json",
            "X-Gateway-Token": self.token,
        }
        url = f"{self.base_url}{path}"

        try:
            async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
                async with session.request(method, url, json=payload) as response:
                    data = await response.json(content_type=None)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"闲鱼网关不可用：{exc}") from exc

        if response.status >= 400:
            detail = data.get("detail") if isinstance(data, dict) else None
            raise HTTPException(status_code=response.status, detail=detail or "闲鱼网关请求失败")
        if not isinstance(data, dict):
            raise HTTPException(status_code=502, detail="闲鱼网关返回格式异常")
        return data

    async def connect_account(
        self,
        *,
        account_id: str,
        raw_cookie: str,
        xianyu_id: Optional[str] = None,
        nickname: Optional[str] = None,
        auto_start_live: bool = False,
    ) -> Dict[str, Any]:
        return await self._request(
            "POST",
            "/internal/connect",
            payload={
                "account_id": account_id,
                "raw_cookie": raw_cookie,
                "xianyu_id": xianyu_id,
                "nickname": nickname,
                "auto_start_live": auto_start_live,
            },
        )

    async def get_status(self, account_id: str) -> Dict[str, Any]:
        return await self._request("GET", f"/internal/status/{account_id}")

    async def start_live(self, account_id: str) -> Dict[str, Any]:
        return await self._request("POST", f"/internal/live/{account_id}/start")

    async def stop_live(self, account_id: str) -> Dict[str, Any]:
        return await self._request("POST", f"/internal/live/{account_id}/stop")

    async def sync_recent(
        self,
        account_id: str,
        *,
        fetch_sessions: int,
        messages_per_session: int,
    ) -> Dict[str, Any]:
        return await self._request(
            "POST",
            f"/internal/sync/{account_id}",
            payload={
                "fetch_sessions": fetch_sessions,
                "messages_per_session": messages_per_session,
            },
        )

    async def send_message(
        self,
        *,
        account_id: str,
        conversation_id: str,
        peer_user_id: str,
        content: str,
    ) -> Dict[str, Any]:
        return await self._request(
            "POST",
            f"/internal/send/{account_id}",
            payload={
                "conversation_id": conversation_id,
                "peer_user_id": peer_user_id,
                "content": content,
            },
        )


_gateway_client: Optional[XianyuGatewayClient] = None


def get_gateway_client() -> XianyuGatewayClient:
    global _gateway_client
    if _gateway_client is None:
        _gateway_client = XianyuGatewayClient(
            base_url=GATEWAY_URL,
            token=GATEWAY_TOKEN,
            timeout_seconds=GATEWAY_TIMEOUT_SECONDS,
        )
    return _gateway_client

"""Clean-room Goofish gateway protocol helpers."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import json
import random
import time
from dataclasses import dataclass
from http.cookies import SimpleCookie
from typing import Any, Awaitable, Callable, Dict, Optional
from uuid import uuid4

import aiohttp
from yarl import URL


GOOFISH_ORIGIN = "https://www.goofish.com"
GOOFISH_IM_REFERER = "https://www.goofish.com/im"
GOOFISH_MTOP_BASE = "https://h5api.m.goofish.com"
GOOFISH_WS_URL = "wss://wss-goofish.dingtalk.com/"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
MTOP_APP_KEY = "34839810"
MTOP_JSV = "2.7.2"
LIVE_APP_KEY = "444e9908a51d1cb236a27862abc769c9"


def parse_cookie_map(raw_cookie: str) -> Dict[str, str]:
    simple = SimpleCookie()
    result: Dict[str, str] = {}
    try:
        simple.load(raw_cookie)
    except Exception:
        simple = SimpleCookie()

    for key, morsel in simple.items():
        value = morsel.value.strip()
        if value:
            result[key.strip()] = value

    if result:
        return result

    for chunk in raw_cookie.split(";"):
        if "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key and value:
            result[key] = value
    return result


def make_mid() -> str:
    timestamp = int(time.time() * 1000)
    return f"{random.randint(100, 999)}{timestamp} 0"


def make_uuid() -> str:
    return f"-{int(time.time() * 1000)}{random.randint(1000, 9999)}"


def make_device_id(user_id: str) -> str:
    return f"{uuid4()}-{user_id}"


def make_h5_sign(token: str, timestamp_ms: str, payload_json: str) -> str:
    data = f"{token}&{timestamp_ms}&{MTOP_APP_KEY}&{payload_json}"
    return hashlib.md5(data.encode("utf-8")).hexdigest()


class GatewayProtocolError(RuntimeError):
    pass


class GatewaySessionExpired(GatewayProtocolError):
    pass


@dataclass
class LiveToken:
    access_token: str
    device_id: str


class GoofishMtopClient:
    def __init__(self, raw_cookie: str):
        self.raw_cookie = raw_cookie
        self.cookie_map = parse_cookie_map(raw_cookie)
        self.session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self) -> "GoofishMtopClient":
        jar = aiohttp.CookieJar(unsafe=True)
        if self.cookie_map:
            jar.update_cookies(self.cookie_map, response_url=URL(GOOFISH_ORIGIN))
            jar.update_cookies(self.cookie_map, response_url=URL(GOOFISH_MTOP_BASE))
        self.session = aiohttp.ClientSession(
            cookie_jar=jar,
            headers={
                "Origin": GOOFISH_ORIGIN,
                "Referer": GOOFISH_IM_REFERER,
                "User-Agent": DEFAULT_USER_AGENT,
                "Accept": "application/json, text/plain, */*",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            timeout=aiohttp.ClientTimeout(total=20),
        )
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self.session:
            await self.session.close()
            self.session = None

    def _require_session(self) -> aiohttp.ClientSession:
        if not self.session:
            raise RuntimeError("session not initialized")
        return self.session

    async def _bootstrap_h5_token(self, api: str, version: str, payload_json: str) -> None:
        session = self._require_session()
        async with session.get(
            f"{GOOFISH_MTOP_BASE}/h5/{api}/{version}/",
            params={
                "jsv": MTOP_JSV,
                "appKey": MTOP_APP_KEY,
                "api": api,
                "v": version,
                "type": "originaljson",
                "dataType": "json",
                "data": payload_json,
            },
        ) as response:
            await response.text()

    def _current_h5_token(self) -> Optional[str]:
        session = self._require_session()
        cookies = session.cookie_jar.filter_cookies(GOOFISH_MTOP_BASE)
        token = cookies.get("_m_h5_tk")
        if token and token.value:
            return token.value.split("_", 1)[0]
        return None

    async def call(self, api: str, *, version: str = "1.0", data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        session = self._require_session()
        payload_json = json.dumps(data or {}, ensure_ascii=False, separators=(",", ":"))

        for _ in range(2):
            token = self._current_h5_token()
            if not token:
                await self._bootstrap_h5_token(api, version, payload_json)
                token = self._current_h5_token()
            if not token:
                raise GatewayProtocolError("无法获取 H5 Token")

            timestamp_ms = str(int(time.time() * 1000))
            sign = make_h5_sign(token, timestamp_ms, payload_json)
            async with session.post(
                f"{GOOFISH_MTOP_BASE}/h5/{api}/{version}/",
                params={
                    "jsv": MTOP_JSV,
                    "appKey": MTOP_APP_KEY,
                    "t": timestamp_ms,
                    "sign": sign,
                    "api": api,
                    "v": version,
                    "type": "originaljson",
                    "dataType": "json",
                    "timeout": "20000",
                    "needLogin": "true",
                    "sessionOption": "AutoLoginOnly",
                    "ecode": "0",
                    "data": payload_json,
                },
                data="",
            ) as response:
                text = await response.text()

            payload = json.loads(text or "{}")
            ret = payload.get("ret") or []
            if any("FAIL_SYS_SESSION_EXPIRED" in item for item in ret):
                raise GatewaySessionExpired("闲鱼登录态已过期")
            if any("FAIL_SYS_TOKEN_EMPTY" in item or "FAIL_SYS_TOKEN_EXOIRED" in item for item in ret):
                await self._bootstrap_h5_token(api, version, payload_json)
                continue
            if not any(str(item).startswith("SUCCESS") for item in ret):
                raise GatewayProtocolError(f"{api} 调用失败: {ret}")
            return payload
        raise GatewayProtocolError(f"{api} 调用失败：令牌刷新异常")

    async def fetch_profile(self) -> Dict[str, Any]:
        login_payload = await self.call("mtop.taobao.idlemessage.pc.loginuser.get", data={})
        nav_payload = await self.call("mtop.idle.web.user.page.nav", data={})
        login_data = login_payload.get("data") or {}
        base = ((nav_payload.get("data") or {}).get("module") or {}).get("base") or {}
        return {
            "user_id": str(login_data.get("userId") or "").split("@", 1)[0] or None,
            "main_user_id": str(login_data.get("mainUserId") or "").split("@", 1)[0] or None,
            "display_name": base.get("displayName"),
            "display_nick": base.get("displayNick"),
            "avatar": base.get("avatar"),
        }

    async def fetch_live_token(self, device_id: str) -> LiveToken:
        payload = await self.call(
            "mtop.taobao.idlemessage.pc.login.token",
            data={"appKey": LIVE_APP_KEY, "deviceId": device_id},
        )
        data = payload.get("data") or {}
        access_token = str(data.get("accessToken") or "").strip()
        if not access_token:
            raise GatewayProtocolError("未获取到实时通道 access token")
        return LiveToken(access_token=access_token, device_id=device_id)


class GoofishLiveClient:
    def __init__(
        self,
        *,
        raw_cookie: str,
        live_token: LiveToken,
        seller_user_id: str,
        on_sync_signal: Callable[[], Awaitable[None]],
    ) -> None:
        self.raw_cookie = raw_cookie
        self.live_token = live_token
        self.seller_user_id = seller_user_id
        self.on_sync_signal = on_sync_signal
        self.cookie_map = parse_cookie_map(raw_cookie)
        self.session: Optional[aiohttp.ClientSession] = None
        self.websocket: Optional[aiohttp.ClientWebSocketResponse] = None
        self.last_heartbeat_at = 0.0
        self.last_heartbeat_response_at = 0.0
        self._heartbeat_task: Optional[asyncio.Task[None]] = None

    async def __aenter__(self) -> "GoofishLiveClient":
        jar = aiohttp.CookieJar(unsafe=True)
        if self.cookie_map:
            jar.update_cookies(self.cookie_map, response_url=URL(GOOFISH_ORIGIN))
        self.session = aiohttp.ClientSession(
            cookie_jar=jar,
            headers={
                "Origin": GOOFISH_ORIGIN,
                "Referer": GOOFISH_IM_REFERER,
                "User-Agent": DEFAULT_USER_AGENT,
            },
            timeout=aiohttp.ClientTimeout(total=40),
        )
        self.websocket = await self.session.ws_connect(
            GOOFISH_WS_URL,
            headers={
                "Connection": "Upgrade",
                "Pragma": "no-cache",
                "Cache-Control": "no-cache",
                "Accept-Language": "zh-CN,zh;q=0.9",
            },
            heartbeat=None,
            autoclose=False,
        )
        await self._register()
        self.last_heartbeat_at = time.time()
        self.last_heartbeat_response_at = time.time()
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._heartbeat_task
        if self.websocket and not self.websocket.closed:
            await self.websocket.close()
        if self.session:
            await self.session.close()

    async def _register(self) -> None:
        ws = self._require_ws()
        await ws.send_json(
            {
                "lwp": "/reg",
                "headers": {
                    "cache-header": "app-key token ua wv",
                    "app-key": LIVE_APP_KEY,
                    "token": self.live_token.access_token,
                    "ua": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36 DingTalk(2.1.5)"
                    ),
                    "dt": "j",
                    "wv": "im:3,au:3,sy:6",
                    "sync": "0,0;0;0;",
                    "did": self.live_token.device_id,
                    "mid": make_mid(),
                },
            }
        )
        await asyncio.sleep(0.8)
        await ws.send_json(
            {
                "lwp": "/r/SyncStatus/ackDiff",
                "headers": {"mid": make_mid()},
                "body": [
                    {
                        "pipeline": "sync",
                        "tooLong2Tag": "PNM,1",
                        "channel": "sync",
                        "topic": "sync",
                        "highPts": 0,
                        "pts": int(time.time() * 1000) * 1000,
                        "seq": 0,
                        "timestamp": int(time.time() * 1000),
                    }
                ],
            }
        )

    async def _heartbeat_loop(self) -> None:
        while True:
            await asyncio.sleep(1)
            now = time.time()
            if now - self.last_heartbeat_at >= 15:
                await self._send_heartbeat()
            if now - self.last_heartbeat_response_at > 20:
                raise GatewayProtocolError("上游实时通道心跳超时")

    async def _send_heartbeat(self) -> None:
        ws = self._require_ws()
        await ws.send_json({"lwp": "/!", "headers": {"mid": make_mid()}})
        self.last_heartbeat_at = time.time()

    def _require_ws(self) -> aiohttp.ClientWebSocketResponse:
        if not self.websocket:
            raise RuntimeError("websocket not initialized")
        return self.websocket

    async def send_message(self, *, conversation_id: str, peer_user_id: str, content: str) -> None:
        ws = self._require_ws()
        text_payload = {
            "contentType": 1,
            "text": {
                "text": content,
            },
        }
        encoded_text = base64.b64encode(
            json.dumps(text_payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ).decode("utf-8")
        await ws.send_json(
            {
                "lwp": "/r/MessageSend/sendByReceiverScope",
                "headers": {"mid": make_mid()},
                "body": [
                    {
                        "uuid": make_uuid(),
                        "cid": f"{conversation_id}@goofish",
                        "conversationType": 1,
                        "content": {
                            "contentType": 101,
                            "custom": {
                                "type": 1,
                                "data": encoded_text,
                            },
                        },
                        "redPointPolicy": 0,
                        "extension": {"extJson": "{}"},
                        "ctx": {"appVersion": "1.0", "platform": "web"},
                        "mtags": {},
                        "msgReadStatusSetting": 1,
                    },
                    {
                        "actualReceivers": [
                            f"{peer_user_id}@goofish",
                            f"{self.seller_user_id}@goofish",
                        ]
                    },
                ],
            }
        )

    async def listen_forever(self) -> None:
        ws = self._require_ws()
        async for message in ws:
            if message.type != aiohttp.WSMsgType.TEXT:
                continue
            try:
                payload = json.loads(message.data)
            except json.JSONDecodeError:
                continue
            await self._ack_message(payload)
            if self._is_heartbeat_response(payload):
                self.last_heartbeat_response_at = time.time()
                continue
            if self._is_sync_signal(payload):
                await self.on_sync_signal()

    async def _ack_message(self, payload: Dict[str, Any]) -> None:
        headers = payload.get("headers") or {}
        mid = headers.get("mid")
        if not mid:
            return
        ack = {
            "code": 200,
            "headers": {
                "mid": mid,
                "sid": headers.get("sid", ""),
            },
        }
        for key in ("app-key", "ua", "dt"):
            if key in headers:
                ack["headers"][key] = headers[key]
        await self._require_ws().send_json(ack)

    @staticmethod
    def _is_heartbeat_response(payload: Dict[str, Any]) -> bool:
        return bool(payload.get("code") == 200 and (payload.get("headers") or {}).get("mid"))

    @staticmethod
    def _is_sync_signal(payload: Dict[str, Any]) -> bool:
        body = payload.get("body") or {}
        sync_push = body.get("syncPushPackage") or {}
        data = sync_push.get("data")
        return isinstance(data, list) and bool(data)

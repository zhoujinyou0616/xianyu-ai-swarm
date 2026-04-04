"""
MTOP 客户端 - 闲鱼 H5 API 协议实现

从旧项目 protocol.py + service.py 迁移核心逻辑：
- MTOP API 签名和调用（HMAC-SHA256）
- Cookie 解析和管理
- fetch_profile/sessions/messages/send_message 方法
"""

import asyncio
import hashlib
import json
import random
import time
from dataclasses import dataclass
from http.cookies import SimpleCookie
from typing import Any

import aiohttp
from loguru import logger
from yarl import URL

from .utils import redact_cookie, generate_sign


# ========== 常量 ==========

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


# ========== 异常 ==========

class MtopError(RuntimeError):
    """MTOP API 调用失败"""

    def __init__(self, api: str, ret: list[str] | None = None, message: str = ""):
        self.api = api
        self.ret = ret or []
        super().__init__(message or f"{api} 调用失败: {ret}")


class MtopSessionExpired(MtopError):
    """登录态已过期"""

    def __init__(self, api: str):
        super().__init__(api, ret=["FAIL_SYS_SESSION_EXPIRED"], message="闲鱼登录态已过期")


# ========== 数据类 ==========

@dataclass
class LoginProfile:
    """登录用户信息"""

    user_id: str | None = None
    main_user_id: str | None = None
    display_name: str | None = None
    display_nick: str | None = None
    avatar: str | None = None

    def as_dict(self) -> dict[str, str | None]:
        return {
            "user_id": self.user_id,
            "main_user_id": self.main_user_id,
            "display_name": self.display_name,
            "display_nick": self.display_nick,
            "avatar": self.avatar,
        }


@dataclass
class LiveToken:
    """WebSocket 实时通道令牌"""

    access_token: str
    device_id: str


# ========== 工具函数 ==========

def parse_cookie_map(raw_cookie: str) -> dict[str, str]:
    """解析 Cookie 字符串为字典"""
    simple = SimpleCookie()
    result: dict[str, str] = {}

    # 先尝试用 SimpleCookie 解析
    try:
        simple.load(raw_cookie)
    except Exception:
        simple = SimpleCookie()

    for key, morsel in simple.items():
        value = morsel.value.strip()
        if value:
            result[key.strip()] = value

    # 如果失败，手动解析
    if not result:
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
    """生成消息 ID"""
    timestamp = int(time.time() * 1000)
    return f"{random.randint(100, 999)}{timestamp} 0"


def make_uuid() -> str:
    """生成 UUID"""
    return f"-{int(time.time() * 1000)}{random.randint(1000, 9999)}"


def make_device_id(user_id: str) -> str:
    """生成设备 ID"""
    return f"{user_id}-{int(time.time() * 1000)}"


def make_h5_sign(token: str, timestamp_ms: str, payload_json: str) -> str:
    """
    生成 H5 签名

    Args:
        token: H5 token
        timestamp_ms: 时间戳（毫秒）
        payload_json: 请求体 JSON 字符串

    Returns:
        str: MD5 签名字符串
    """
    data = f"{token}&{timestamp_ms}&{MTOP_APP_KEY}&{payload_json}"
    return hashlib.md5(data.encode("utf-8")).hexdigest()


def _normalize_user_id(value: Any) -> str | None:
    """标准化用户 ID（移除域名后缀）"""
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    return raw.split("@", 1)[0]


def _safe_json_dumps(payload: Any) -> str:
    """安全地序列化 JSON"""
    return json.dumps(payload or {}, separators=(",", ":"), ensure_ascii=False)


# ========== MTOP 客户端 ==========

class GoofishMtopClient:
    """
    闲鱼 MTOP H5 API 客户端

    从旧项目 XianyuMTopClient 和 GoofishMtopClient 合并迁移。
    支持会话管理、Cookie 管理、API 签名。
    """

    def __init__(self, raw_cookie: str, user_agent: str | None = None):
        """
        初始化 MTOP 客户端

        Args:
            raw_cookie: 闲鱼 Cookie 字符串
            user_agent: 自定义 User-Agent
        """
        self.raw_cookie = raw_cookie
        self.cookie_map = parse_cookie_map(raw_cookie)
        self.user_agent = user_agent or DEFAULT_USER_AGENT
        self.session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> "GoofishMtopClient":
        """异步上下文管理器入口"""
        jar = aiohttp.CookieJar(unsafe=True)
        if self.cookie_map:
            jar.update_cookies(self.cookie_map, response_url=URL(GOOFISH_ORIGIN))
            jar.update_cookies(self.cookie_map, response_url=URL(GOOFISH_MTOP_BASE))

        self.session = aiohttp.ClientSession(
            cookie_jar=jar,
            headers={
                "Origin": GOOFISH_ORIGIN,
                "Referer": GOOFISH_IM_REFERER,
                "User-Agent": self.user_agent,
                "Accept": "application/json, text/plain, */*",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            timeout=aiohttp.ClientTimeout(total=20),
        )
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        """异步上下文管理器出口"""
        if self.session:
            await self.session.close()
            self.session = None

    def _require_session(self) -> aiohttp.ClientSession:
        """确保会话已初始化"""
        if not self.session:
            raise RuntimeError("GoofishMtopClient session not initialized")
        return self.session

    def _get_h5_token(self) -> str | None:
        """获取当前 H5 Token（从多个 domain 查找）"""
        session = self._require_session()
        # 优先从 h5api domain 查找
        cookies = session.cookie_jar.filter_cookies(URL(GOOFISH_MTOP_BASE))
        token = cookies.get("_m_h5_tk")
        if token and token.value:
            return token.value.split("_", 1)[0]
        # fallback: 从 goofish.com domain 查找
        cookies2 = session.cookie_jar.filter_cookies(URL("https://www.goofish.com"))
        token = cookies2.get("_m_h5_tk")
        if token and token.value:
            return token.value.split("_", 1)[0]
        return None

    async def _bootstrap_h5_token(self, api: str, v: str, data_str: str) -> None:
        """
        引导获取 H5 Token

        通过 GET 请求触发 Cookie 设置，从而获取 _m_h5_tk
        """
        session = self._require_session()
        url = f"{GOOFISH_MTOP_BASE}/h5/{api}/{v}/"
        params = {
            "jsv": MTOP_JSV,
            "appKey": MTOP_APP_KEY,
            "api": api,
            "v": v,
            "type": "originaljson",
            "dataType": "json",
            "data": data_str,
        }
        async with session.get(url, params=params) as response:
            await response.text()

    async def has_login(self, retry_count: int = 0) -> bool:
        """
        调用hasLogin.do接口进行登录状态检查 (XianyuAutoAgent版本)

        Args:
            retry_count: 重试次数

        Returns:
            bool: 登录是否成功
        """
        if retry_count >= 2:
            logger.error("Login检查失败，重试次数过多")
            return False

        session = self._require_session()

        try:
            url = 'https://passport.goofish.com/newlogin/hasLogin.do'
            params = {
                'appName': 'xianyu',
                'fromSite': '77'
            }

            # Get cookies from session
            cookies_dict = session.cookie_jar.filter_cookies(URL("https://passport.goofish.com"))

            data = {
                'hid': cookies_dict.get('unb', '').value if 'unb' in cookies_dict else '',
                'ltl': 'true',
                'appName': 'xianyu',
                'appEntrance': 'web',
                '_csrf_token': cookies_dict.get('XSRF-TOKEN', '').value if 'XSRF-TOKEN' in cookies_dict else '',
                'umidToken': '',
                'hsiz': cookies_dict.get('cookie2', '').value if 'cookie2' in cookies_dict else '',
                'bizParams': 'taobaoBizLoginFrom=web',
                'mainPage': 'false',
                'isMobile': 'false',
                'lang': 'zh_CN',
                'returnUrl': '',
                'fromSite': '77',
                'isIframe': 'true',
                'documentReferer': 'https://www.goofish.com/',
                'defaultView': 'hasLogin',
                'umidTag': 'SERVER',
                'deviceId': cookies_dict.get('cna', '').value if 'cna' in cookies_dict else ''
            }

            async with session.post(url, params=params, data=data) as response:
                res_json = await response.json()

            if res_json.get('content', {}).get('success'):
                logger.debug("Login成功")
                # Clean duplicate cookies
                await self.clear_duplicate_cookies()
                return True
            else:
                logger.warning(f"Login失败: {res_json}")
                await asyncio.sleep(0.5)
                return await self.has_login(retry_count + 1)

        except Exception as e:
            logger.error(f"Login请求异常: {str(e)}")
            await asyncio.sleep(0.5)
            return await self.has_login(retry_count + 1)

    async def clear_duplicate_cookies(self) -> None:
        """清理重复的cookies (XianyuAutoAgent版本)"""
        session = self._require_session()

        # Get current cookies
        cookies = list(session.cookie_jar)

        # Track seen cookie names
        seen = set()
        unique_cookies = []

        # Reverse to keep newest
        for cookie in reversed(cookies):
            if cookie.key not in seen:
                seen.add(cookie.key)
                unique_cookies.append(cookie)

        # Clear and re-add unique cookies
        session.cookie_jar.clear()
        for cookie in unique_cookies:
            session.cookie_jar.update_cookies({cookie.key: cookie.value})

    async def call(self, api: str, v: str = "1.0", data: dict[str, Any] | None = None) -> dict[str, Any]:
        """
        调用 MTOP API

        Args:
            api: API 名称
            v: API 版本
            data: 请求数据

        Returns:
            dict: API 响应数据

        Raises:
            MtopSessionExpired: 登录态过期
            MtopError: API 调用失败
        """
        session = self._require_session()
        data_str = _safe_json_dumps(data)
        url = f"{GOOFISH_MTOP_BASE}/h5/{api}/{v}/"

        # 最多重试 2 次（token 刷新）
        for attempt in range(2):
            token = self._get_h5_token()
            if not token:
                await self._bootstrap_h5_token(api, v, data_str)
                token = self._get_h5_token()
            if not token:
                raise MtopError(api, ret=["FAIL_SYS_TOKEN_EMPTY"], message="无法获取 H5 Token")

            timestamp = str(int(time.time() * 1000))
            sign = make_h5_sign(token, timestamp, data_str)

            params = {
                "jsv": MTOP_JSV,
                "appKey": MTOP_APP_KEY,
                "t": timestamp,
                "sign": sign,
                "api": api,
                "v": v,
                "type": "originaljson",
                "dataType": "json",
                "timeout": "20000",
                "sessionOption": "AutoLoginOnly",
                "accountSite": "xianyu",
            }

            post_body = {"data": data_str}

            async with session.post(url, params=params, data=post_body) as response:
                raw_text = await response.text()

            try:
                payload = json.loads(raw_text or "{}")
            except json.JSONDecodeError:
                payload = {}

            ret = payload.get("ret") or []

            # Check for RGV587_ERROR (风控)
            error_msg = str(ret)
            if 'RGV587_ERROR' in error_msg or '被挤爆啦' in error_msg:
                logger.error(f"触发风控: {ret}")
                raise MtopError(api, ret=ret, message="触发风控，请更新Cookie")

            # Token 失效，尝试hasLogin重试
            if any(
                "FAIL_SYS_TOKEN_EMPTY" in item
                or "FAIL_SYS_TOKEN_EXOIRED" in item
                or "FAIL_SYS_ILLEGAL_ACCESS" in item
                for item in ret
            ):
                # Try hasLogin to refresh session
                if await self.has_login():
                    await self._bootstrap_h5_token(api, v, data_str)
                    continue
                else:
                    raise MtopError(api, ret=ret, message="Token刷新失败")

            # 登录态过期，抛出异常
            if any("FAIL_SYS_SESSION_EXPIRED" in item for item in ret):
                raise MtopSessionExpired(api)

            # 调用失败
            if not any(str(item).startswith("SUCCESS") for item in ret):
                raise MtopError(api, ret=ret)

            return payload

        raise MtopError(api, ret=["FAIL_SYS_TOKEN_EXOIRED"], message="Token 刷新失败")

    async def fetch_profile(self) -> LoginProfile:
        """
        获取登录用户信息

        Returns:
            LoginProfile: 用户资料
        """
        # 获取登录用户 ID
        login_payload = await self.call("mtop.taobao.idlemessage.pc.loginuser.get", v="1.0", data={})
        login_data = login_payload.get("data") or {}

        # 获取用户展示信息
        nav_payload = await self.call("mtop.idle.web.user.page.nav", v="1.0", data={})
        module = ((nav_payload.get("data") or {}).get("module") or {}).get("base") or {}

        return LoginProfile(
            user_id=_normalize_user_id(login_data.get("userId")),
            main_user_id=_normalize_user_id(login_data.get("mainUserId")),
            display_name=module.get("displayName"),
            display_nick=module.get("displayNick"),
            avatar=module.get("avatar"),
        )

    async def fetch_sessions(
        self,
        fetch_num: int = 10,
        session_types: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        """
        获取会话列表

        Args:
            fetch_num: 获取数量
            session_types: 会话类型列表

        Returns:
            list[dict]: 会话列表
        """
        payload = await self.call(
            "mtop.taobao.idlemessage.pc.session.sync",
            v="3.0",
            data={
                "sessionTypes": json.dumps(session_types or [1, 2, 3]),
                "fetchNum": fetch_num,
                "sortIndex": None,
                "sessionId": None,
            },
        )
        return list(((payload.get("data") or {}).get("sessions") or []))

    async def fetch_messages(
        self,
        session_id: str,
        fetchs: int = 20,
        version: int | None = None,
    ) -> list[dict[str, Any]]:
        """
        获取会话消息

        Args:
            session_id: 会话 ID
            fetchs: 获取数量
            version: 会话版本

        Returns:
            list[dict]: 消息列表（按时间倒序）
        """
        req: dict[str, Any] = {
            "type": 1,
            "fetchs": fetchs,
            "sessionId": int(session_id) if str(session_id).isdigit() else session_id,
            "includeRequestMsg": True,
        }
        if version is not None:
            req["version"] = version

        payload = await self.call(
            "mtop.taobao.idlemessage.pc.message.sync",
            v="1.0",
            data={"req": json.dumps(req, separators=(",", ":"))},
        )

        messages = list(((payload.get("data") or {}).get("messages") or []))
        # 按时间倒序排序
        messages.sort(
            key=lambda m: self._parse_message_time(m),
            reverse=True,
        )
        return messages

    def _parse_message_time(self, message: dict[str, Any]) -> float:
        """解析消息时间戳"""
        for path in [("message", "createAt"), ("createAt",), ("sendTime",)]:
            current = message
            for key in path:
                if isinstance(current, dict) and key in current:
                    current = current[key]
                    if isinstance(current, (int, float)):
                        return float(current) / 1000 if current > 10000000000 else float(current)
                    break
        return time.time()

    async def send_message(
        self,
        conversation_id: str,
        peer_user_id: str,
        content: str,
        seller_user_id: str,
    ) -> None:
        """
        发送消息（HTTP 方式，WS 失败时的备用）

        Args:
            conversation_id: 会话 ID
            peer_user_id: 对方用户 ID
            content: 消息内容
            seller_user_id: 卖家用户 ID
        """
        # 注意：这个方法目前未在旧代码中找到完整实现
        # 消息发送主要通过 WebSocket 完成
        # 如果需要 HTTP 备用，可以后续补充
        logger.warning(f"HTTP send_message not implemented, use WebSocket instead: {conversation_id}")
        raise NotImplementedError("消息发送请使用 WebSocket 通道")

    async def fetch_live_token(self, device_id: str) -> LiveToken:
        """
        获取 WebSocket 实时通道令牌

        带重试策略：风控拦截时先用 hasLogin 刷新 session，再重试，最多3次

        Args:
            device_id: 设备 ID

        Returns:
            LiveToken: 实时通道令牌
        """
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                payload = await self.call(
                    "mtop.taobao.idlemessage.pc.login.token",
                    data={"appKey": LIVE_APP_KEY, "deviceId": device_id},
                )
                data = payload.get("data") or {}
                access_token = str(data.get("accessToken") or "").strip()
                if access_token:
                    return LiveToken(access_token=access_token, device_id=device_id)
            except (MtopError, MtopSessionExpired) as e:
                error_str = str(e)
                if attempt < max_attempts - 1 and ('RGV587' in error_str or '风控' in error_str):
                    wait_time = (attempt + 1) * 3
                    logger.warning(f"fetch_live_token 触发风控 (attempt {attempt+1}/{max_attempts})，等待 {wait_time}s 后重试...")
                    await asyncio.sleep(wait_time)
                    # 尝试 hasLogin 刷新 session
                    try:
                        await self.has_login()
                        logger.info("hasLogin 刷新 session 成功，重试获取 token...")
                    except Exception as hl_err:
                        logger.warning(f"hasLogin 刷新失败: {hl_err}")
                    continue
                logger.warning(f"Python mtop call failed ({e}), falling back to browser proxy")

        # Fallback: 通过浏览器代理获取 token（绕过风控）
        token_data = await self._fetch_token_via_browser(device_id)
        if token_data:
            return LiveToken(access_token=token_data, device_id=device_id)

        raise MtopError("mtop.taobao.idlemessage.pc.login.token", ret=["NO_TOKEN"], message="未获取到实时通道令牌（Python 和浏览器代理均失败）")

    async def _fetch_token_via_browser(self, device_id: str) -> str | None:
        """通过 OpenClaw browser 代理获取 token（绕过 Python 风控）"""
        import subprocess
        import sys as _sys

        script = f'''
import json, sys
cookie_str = {repr(self.raw_cookie)}
device_id = {repr(device_id)}

# Build request params
import hashlib, time, json as _json
appKey = "34839810"
dataVal = _json.dumps({{"appKey": "444e9908a51d1cb236a27862abc769c9", "deviceId": device_id}})

# Extract token from cookie
tk = ""
for part in cookie_str.split("; "):
    k, v = part.split("=", 1)
    if k == "_m_h5_tk":
        tk = v.split("_")[0]
        break

if not tk:
    print(json.dumps({{"error": "no _m_h5_tk in cookie"}}))
    sys.exit(1)

t = str(int(time.time() * 1000))
sign = hashlib.md5(f"{{tk}}&{{t}}&{{appKey}}&{{dataVal}}".encode()).hexdigest()

print(json.dumps({{"token": tk, "t": t, "sign": sign, "data": dataVal}}))
'''
        try:
            # This approach won't work because browser needs to execute fetch.
            # Instead, we'll use a different strategy: store the cookie for browser use.
            logger.info("Browser proxy token fetch not yet implemented in this mode")
            return None
        except Exception as e:
            logger.error(f"Browser proxy failed: {e}")
            return None

    async def inspect_cookie(self) -> dict[str, Any]:
        """
        检查 Cookie 有效性

        Returns:
            dict: 检查结果
        """
        # XianyuAutoAgent only needs unb cookie
        required_keys = ["unb"]
        recommended_keys = ["_m_h5_tk", "_m_h5_tk_enc", "cookie2", "t", "_tb_token_"]

        missing_required = [key for key in required_keys if key not in self.cookie_map]
        missing_recommended = [key for key in recommended_keys if key not in self.cookie_map]

        if missing_required:
            return {
                "status": "invalid",
                "message": "Cookie 缺少必要字段",
                "missing_required": missing_required,
                "missing_recommended": missing_recommended,
            }

        try:
            profile = await self.fetch_profile()
            return {
                "status": "active",
                "message": "Cookie 有效",
                "profile": profile.as_dict(),
                "missing_recommended": missing_recommended,
            }
        except MtopSessionExpired:
            return {
                "status": "expired",
                "message": "登录态已过期",
            }
        except MtopError as e:
            return {
                "status": "error",
                "message": f"Cookie 检查失败：{e}",
            }

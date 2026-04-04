"""Real Xianyu web adapter built on goofish mtop H5 APIs."""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from typing import Any, Dict, Iterable, List, Optional, Sequence
from uuid import uuid4

import aiohttp
from loguru import logger
from sqlalchemy.orm import Session
from yarl import URL

from database import Customer, Message as DBMessage, Product

GOOFISH_ORIGIN = "https://www.goofish.com"
GOOFISH_IM_REFERER = "https://www.goofish.com/im"
GOOFISH_MTOP_BASE = "https://h5api.m.goofish.com"
MTOB_APP_KEY = "34839810"
MTOB_JSV = "2.7.2"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

TEXT_CONTENT_TYPE = 1
CONTENT_TYPE_LABELS = {
    2: "[图片]",
    3: "[语音]",
    4: "[视频]",
    5: "[位置]",
    6: "[卡片]",
    7: "[链接]",
    8: "[@消息]",
    9: "[文件]",
    10: "[回复]",
    11: "[转发]",
    101: "[自定义消息]",
}
ITEM_ID_KEYS = {"itemid", "item_id", "itemId"}


class XianyuAPIError(RuntimeError):
    def __init__(
        self,
        api: str,
        ret: Sequence[str] | None = None,
        payload: Any | None = None,
        *,
        response_status: int | None = None,
        response_content_type: str | None = None,
        raw_excerpt: str | None = None,
    ):
        self.api = api
        self.ret = list(ret or [])
        self.payload = payload
        self.response_status = response_status
        self.response_content_type = response_content_type
        self.raw_excerpt = raw_excerpt
        super().__init__(self.ret[0] if self.ret else f"{api} 调用失败")


class XianyuSessionExpired(XianyuAPIError):
    """Raised when the upstream login session is expired."""


@dataclass
class LoginProfile:
    user_id: Optional[str] = None
    main_user_id: Optional[str] = None
    display_name: Optional[str] = None
    display_nick: Optional[str] = None
    avatar: Optional[str] = None

    def as_dict(self) -> Dict[str, Optional[str]]:
        return {
            "user_id": self.user_id,
            "main_user_id": self.main_user_id,
            "display_name": self.display_name,
            "display_nick": self.display_nick,
            "avatar": self.avatar,
        }


def get_request_context(user_agent: Optional[str] = None) -> Dict[str, str]:
    return {
        "origin": GOOFISH_ORIGIN,
        "referer": GOOFISH_IM_REFERER,
        "mtop_base": GOOFISH_MTOP_BASE,
        "user_agent": user_agent or DEFAULT_USER_AGENT,
    }


def extract_cookie_map(raw_cookie: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    simple = SimpleCookie()
    try:
        simple.load(raw_cookie)
    except Exception:
        simple = SimpleCookie()

    if simple:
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


def inspect_cookie(raw_cookie: str) -> Dict[str, Any]:
    keys = extract_cookie_map(raw_cookie)
    required_keys = ["cookie2", "t", "_tb_token_"]
    recommended_keys = ["_m_h5_tk", "_m_h5_tk_enc"]
    missing_required = [key for key in required_keys if key not in keys]
    missing_recommended = [key for key in recommended_keys if key not in keys]

    score = min(0.92, 0.35 + len(keys) * 0.04)
    if not missing_required:
        score = max(score, 0.82)
    if not missing_recommended:
        score = max(score, 0.9)

    return {
        "status": "active" if not missing_required else "degraded",
        "health_score": round(max(0.0, min(1.0, score)), 2),
        "missing_keys": missing_required,
        "missing_recommended_keys": missing_recommended,
        "cookie_keys": sorted(keys.keys()),
    }


def _normalize_user_id(value: Any) -> Optional[str]:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    return raw.split("@", 1)[0]


def _get_nested(payload: Any, path: Sequence[str]) -> Any:
    current = payload
    for key in path:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return None
    return current


def _pick_first(payload: Any, paths: Iterable[Sequence[str]], default: Any = None) -> Any:
    for path in paths:
        value = _get_nested(payload, path)
        if value not in (None, "", [], {}):
            return value
    return default


def _safe_json_dumps(payload: Any) -> str:
    return json.dumps(payload or {}, separators=(",", ":"), ensure_ascii=False)


def _coerce_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if value is None:
        return datetime.utcnow()
    try:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return datetime.utcnow()
            if stripped.isdigit():
                value = int(stripped)
            else:
                return datetime.fromisoformat(stripped.replace("Z", "+00:00")).astimezone(
                    timezone.utc
                ).replace(tzinfo=None)
        if isinstance(value, (int, float)):
            numeric = float(value)
            if numeric > 10_000_000_000:
                numeric /= 1000.0
            return datetime.fromtimestamp(numeric, tz=timezone.utc).replace(tzinfo=None)
    except Exception:
        return datetime.utcnow()
    return datetime.utcnow()


def _extract_strings(payload: Any, bucket: List[str]) -> None:
    if payload is None:
        return
    if isinstance(payload, str):
        text = payload.strip()
        if text:
            bucket.append(text)
        return
    if isinstance(payload, dict):
        for key in (
            "text",
            "content",
            "title",
            "summary",
            "desc",
            "description",
            "name",
            "data",
            "prompt",
        ):
            if key in payload:
                _extract_strings(payload.get(key), bucket)
        for value in payload.values():
            _extract_strings(value, bucket)
        return
    if isinstance(payload, list):
        for item in payload:
            _extract_strings(item, bucket)


def _collect_item_ids(payload: Any, bucket: set[str]) -> None:
    if payload is None:
        return
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key in ITEM_ID_KEYS:
                text = str(value).strip()
                if text and len(text) >= 8:
                    bucket.add(text)
            _collect_item_ids(value, bucket)
        return
    if isinstance(payload, list):
        for item in payload:
            _collect_item_ids(item, bucket)


def _extract_message_text(raw_message: Dict[str, Any]) -> str:
    content = _pick_first(
        raw_message,
        [
            ("message", "content"),
            ("content",),
        ],
        default={},
    )
    content_type = _pick_first(
        raw_message,
        [
            ("message", "content", "contentType"),
            ("content", "contentType"),
        ],
        default=TEXT_CONTENT_TYPE,
    )
    bucket: List[str] = []
    _extract_strings(content, bucket)
    if not bucket:
        summary = _pick_first(raw_message, [("summary",), ("message", "summary")], default="")
        if isinstance(summary, str) and summary.strip():
            bucket.append(summary.strip())

    if bucket:
        for item in bucket:
            cleaned = item.strip()
            if cleaned and not cleaned.startswith("{"):
                return cleaned[:500]

    try:
        numeric_type = int(content_type)
    except Exception:
        numeric_type = TEXT_CONTENT_TYPE
    return CONTENT_TYPE_LABELS.get(numeric_type, "[消息]")


def _build_fallback_message_id(
    *,
    session_id: str,
    sender_uid: Optional[str],
    create_time: datetime,
    content: str,
) -> str:
    fingerprint = "|".join(
        [
            session_id,
            sender_uid or "",
            create_time.isoformat(),
            content.strip(),
        ]
    )
    digest = hashlib.sha1(fingerprint.encode("utf-8")).hexdigest()[:24]
    return f"{session_id}:{digest}"


def _extract_session_title(session: Dict[str, Any]) -> str:
    title = _pick_first(
        session,
        [
            ("session", "userInfo", "fishNick"),
            ("session", "ownerInfo", "fishNick"),
            ("title",),
            ("session", "title"),
            ("userInfo", "nick"),
            ("userInfo", "displayName"),
            ("userInfo", "title"),
            ("session", "userInfo", "nick"),
            ("session", "userInfo", "displayName"),
            ("ownerInfo", "nick"),
            ("ownerInfo", "displayName"),
            ("session", "ownerInfo", "nick"),
            ("session", "ownerInfo", "displayName"),
            ("summary",),
        ],
        default="未知会话",
    )
    return str(title).strip() or "未知会话"


def _extract_session_version(session: Dict[str, Any]) -> Optional[int]:
    value = _pick_first(
        session,
        [
            ("session", "version"),
            ("version",),
            ("lastMessage", "version"),
        ],
    )
    if value is None:
        return None
    try:
        return int(str(value))
    except Exception:
        return None


def _extract_session_id(session: Dict[str, Any]) -> Optional[str]:
    value = _pick_first(session, [("session", "sessionId"), ("sessionId",), ("id",)])
    return str(value) if value is not None else None


def _extract_peer_user_id(session: Dict[str, Any]) -> Optional[str]:
    value = _pick_first(
        session,
        [
            ("userInfo", "userId"),
            ("userInfo", "uid"),
            ("ownerInfo", "userId"),
            ("ownerInfo", "uid"),
            ("session", "userInfo", "userId"),
            ("session", "userInfo", "uid"),
            ("session", "ownerInfo", "userId"),
            ("session", "ownerInfo", "uid"),
            ("session", "targetId"),
            ("targetId",),
            ("session", "peerUserId"),
            ("peerUserId",),
        ],
    )
    return _normalize_user_id(value)


def _display_name_from_party(party: Dict[str, Any]) -> str:
    for key in ("fishNick", "displayName", "nick", "title"):
        value = str((party or {}).get(key) or "").strip()
        if value:
            return value
    return ""


def _session_participants(session: Dict[str, Any]) -> List[Dict[str, Any]]:
    participants: List[Dict[str, Any]] = []
    for candidate in (
        _pick_first(session, [("session", "userInfo")], default={}) or {},
        _pick_first(session, [("session", "ownerInfo")], default={}) or {},
        _pick_first(session, [("userInfo",)], default={}) or {},
        _pick_first(session, [("ownerInfo",)], default={}) or {},
    ):
        if isinstance(candidate, dict) and candidate:
            participants.append(candidate)
    return participants


def _select_peer_party(session: Dict[str, Any], login_user_ids: set[str]) -> Optional[Dict[str, Any]]:
    participants = _session_participants(session)
    if not participants:
        return None

    for participant in participants:
        user_id = _normalize_user_id(participant.get("userId") or participant.get("uid"))
        if user_id and user_id not in login_user_ids and str(participant.get("type") or "") != "10":
            return participant

    seller_user_id = _normalize_user_id(
        _pick_first(session, [("session", "itemInfo", "sellerInfo", "userId"), ("itemInfo", "sellerInfo", "userId")])
    )
    if seller_user_id:
        for participant in participants:
            user_id = _normalize_user_id(participant.get("userId") or participant.get("uid"))
            if user_id == seller_user_id:
                return participant

    return participants[0]


def _is_system_session(session: Dict[str, Any]) -> bool:
    user_info = _pick_first(session, [("session", "userInfo"), ("userInfo",)], default={}) or {}
    user_id = _normalize_user_id(
        _pick_first(session, [("session", "userInfo", "userId"), ("userInfo", "userId")])
    )
    user_type = _pick_first(session, [("session", "userInfo", "type"), ("userInfo", "type")], default=0)
    nick = str(
        _pick_first(session, [("session", "userInfo", "nick"), ("userInfo", "nick")], default="")
    ).strip()
    return bool(
        user_info
        and (
            user_id == "100"
            or "系统消息" in nick
            or str(user_type) == "10"
        )
    )


class XianyuMTopClient:
    def __init__(self, raw_cookie: str, user_agent: Optional[str] = None):
        self.raw_cookie = raw_cookie
        self.session: Optional[aiohttp.ClientSession] = None
        self.cookie_map = extract_cookie_map(raw_cookie)
        self.user_agent = user_agent or DEFAULT_USER_AGENT

    async def __aenter__(self) -> "XianyuMTopClient":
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
        if self.session:
            await self.session.close()
            self.session = None

    def _require_session(self) -> aiohttp.ClientSession:
        if not self.session:
            raise RuntimeError("XianyuMTopClient session not initialized")
        return self.session

    def _get_h5_token(self) -> Optional[str]:
        session = self._require_session()
        cookies = session.cookie_jar.filter_cookies(GOOFISH_MTOP_BASE)
        token = cookies.get("_m_h5_tk")
        if token and token.value:
            return token.value.split("_", 1)[0]
        return None

    async def _bootstrap_h5_token(self, api: str, v: str, data_str: str) -> None:
        session = self._require_session()
        url = f"{GOOFISH_MTOP_BASE}/h5/{api}/{v}/"
        params = {
            "jsv": MTOB_JSV,
            "appKey": MTOB_APP_KEY,
            "api": api,
            "v": v,
            "type": "originaljson",
            "dataType": "json",
            "data": data_str,
        }
        async with session.get(url, params=params) as response:
            await response.text()

    async def call(self, api: str, v: str = "1.0", data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        session = self._require_session()
        data_str = _safe_json_dumps(data)
        url = f"{GOOFISH_MTOP_BASE}/h5/{api}/{v}/"

        for attempt in range(2):
            token = self._get_h5_token()
            if not token:
                await self._bootstrap_h5_token(api, v, data_str)
                token = self._get_h5_token()
            if not token:
                raise XianyuAPIError(api, ["FAIL_SYS_TOKEN_EMPTY::令牌为空"])

            timestamp = str(int(time.time() * 1000))
            sign = hashlib.md5(f"{token}&{timestamp}&{MTOB_APP_KEY}&{data_str}".encode("utf-8")).hexdigest()
            params = {
                "jsv": MTOB_JSV,
                "appKey": MTOB_APP_KEY,
                "t": timestamp,
                "sign": sign,
                "api": api,
                "v": v,
                "type": "originaljson",
                "dataType": "json",
                "timeout": "20000",
                "needLogin": "true",
                "sessionOption": "AutoLoginOnly",
                "ecode": "0",
                "data": data_str,
            }
            async with session.post(url, params=params, data="") as response:
                raw_text = await response.text()
                response_status = response.status
                response_content_type = response.headers.get("content-type")
            payload = json.loads(raw_text or "{}")
            ret = payload.get("ret") or []
            if any("FAIL_SYS_TOKEN_EMPTY" in item or "FAIL_SYS_TOKEN_EXOIRED" in item or "FAIL_SYS_ILLEGAL_ACCESS" in item for item in ret):
                await self._bootstrap_h5_token(api, v, data_str)
                continue
            if any("FAIL_SYS_SESSION_EXPIRED" in item for item in ret):
                raise XianyuSessionExpired(
                    api,
                    ret,
                    payload,
                    response_status=response_status,
                    response_content_type=response_content_type,
                    raw_excerpt=raw_text[:300],
                )
            if not any(str(item).startswith("SUCCESS") for item in ret):
                raise XianyuAPIError(
                    api,
                    ret,
                    payload,
                    response_status=response_status,
                    response_content_type=response_content_type,
                    raw_excerpt=raw_text[:300],
                )
            return payload

        raise XianyuAPIError(api, ["FAIL_SYS_TOKEN_EXOIRED::令牌刷新失败"])

    async def get_login_user_info(self) -> LoginProfile:
        payload = await self.call("mtop.taobao.idlemessage.pc.loginuser.get", v="1.0", data={})
        data = payload.get("data") or {}
        return LoginProfile(
            user_id=_normalize_user_id(data.get("userId")),
            main_user_id=_normalize_user_id(data.get("mainUserId")),
        )

    async def get_web_profile(self) -> LoginProfile:
        payload = await self.call("mtop.idle.web.user.page.nav", v="1.0", data={})
        module = ((payload.get("data") or {}).get("module") or {}).get("base") or {}
        return LoginProfile(
            user_id=None,
            main_user_id=None,
            display_name=module.get("displayName"),
            display_nick=module.get("displayNick"),
            avatar=module.get("avatar"),
        )

    async def get_sessions(
        self,
        fetch_num: int = 10,
        session_types: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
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

    async def get_messages(
        self,
        session_id: str,
        fetchs: int = 20,
        version: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        # 尝试获取最新消息 - 不设置 start 参数或使用特定值
        req: Dict[str, Any] = {
            "type": 1,
            "fetchs": fetchs,
            "sessionId": int(session_id) if str(session_id).isdigit() else session_id,
            # 不设置 start，让 API 返回最新消息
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
        # 按时间倒序排序，确保最新消息在前
        messages.sort(
            key=lambda m: _coerce_datetime(
                _pick_first(m, [("message", "createAt"), ("createAt",), ("sendTime",)])
            ),
            reverse=True
        )
        return messages

    async def get_item_detail(self, item_id: str) -> Dict[str, Any]:
        payload = await self.call(
            "mtop.taobao.idle.pc.detail",
            v="1.0",
            data={"itemId": str(item_id)},
        )
        return dict(payload.get("data") or {})


async def inspect_binding_cookie(
    raw_cookie: str,
    expected_xianyu_id: Optional[str] = None,
    expected_nickname: Optional[str] = None,
    fetch_sessions: int = 5,
) -> Dict[str, Any]:
    cookie_health = inspect_cookie(raw_cookie)
    result: Dict[str, Any] = {
        "ok": False,
        "message": "Cookie 关键字段校验未通过",
        "status": cookie_health["status"],
        "health_score": cookie_health["health_score"],
        "missing_keys": cookie_health["missing_keys"],
        "missing_recommended_keys": cookie_health["missing_recommended_keys"],
        "cookie_keys": cookie_health["cookie_keys"],
        "profile": None,
        "sessions_preview": [],
        "unread_total": 0,
        "upstream_api": None,
        "upstream_ret": [],
        "upstream_status": None,
        "upstream_content_type": None,
        "upstream_excerpt": None,
        "request_context": get_request_context(),
    }

    try:
        async with XianyuMTopClient(raw_cookie) as client:
            login_profile = await client.get_login_user_info()
            web_profile = await client.get_web_profile()
            sessions = await client.get_sessions(fetch_num=fetch_sessions)
    except XianyuSessionExpired as exc:
        result.update(
            {
                "message": "Cookie 已失效或闲鱼登录态过期",
                "status": "expired",
                "health_score": min(result["health_score"], 0.45),
                "upstream_api": exc.api,
                "upstream_ret": exc.ret,
                "upstream_status": exc.response_status,
                "upstream_content_type": exc.response_content_type,
                "upstream_excerpt": exc.raw_excerpt,
            }
        )
        return result
    except XianyuAPIError as exc:
        logger.warning(
            "xianyu binding inspection failed: api={} status={} ret={} excerpt={}",
            exc.api,
            exc.response_status,
            exc.ret,
            exc.raw_excerpt,
        )
        result.update(
            {
                "message": f"Cookie 已保存，但真实闲鱼校验失败：{exc}",
                "status": "degraded",
                "health_score": min(result["health_score"], 0.6),
                "upstream_api": exc.api,
                "upstream_ret": exc.ret,
                "upstream_status": exc.response_status,
                "upstream_content_type": exc.response_content_type,
                "upstream_excerpt": exc.raw_excerpt,
            }
        )
        return result
    except Exception as exc:
        logger.warning("xianyu binding inspection failed: {}", exc)
        result.update(
            {
                "message": f"Cookie 已保存，但真实闲鱼校验失败：{exc}",
                "status": "degraded",
                "health_score": min(result["health_score"], 0.6),
            }
        )
        return result

    merged_profile = LoginProfile(
        user_id=login_profile.user_id,
        main_user_id=login_profile.main_user_id,
        display_name=web_profile.display_name,
        display_nick=web_profile.display_nick,
        avatar=web_profile.avatar,
    )
    resolved_xianyu_id = merged_profile.main_user_id or merged_profile.user_id or expected_xianyu_id
    resolved_nickname = (
        expected_nickname
        or merged_profile.display_name
        or merged_profile.display_nick
    )

    preview = []
    unread_total = 0
    for session in sessions:
        session_id = _extract_session_id(session)
        title = _extract_session_title(session)
        unread = int(_pick_first(session, [("unread",), ("session", "unread")], default=0) or 0)
        unread_total += unread
        preview.append(
            {
                "session_id": session_id,
                "title": title,
                "unread": unread,
                "version": _extract_session_version(session),
            }
        )

    result.update(
        {
            "ok": True,
            "message": "已通过真实闲鱼登录态校验",
            "status": "active",
            "health_score": max(result["health_score"], 0.98),
            "profile": {
                **merged_profile.as_dict(),
                "resolved_xianyu_id": resolved_xianyu_id,
                "resolved_nickname": resolved_nickname,
            },
            "sessions_preview": preview,
            "unread_total": unread_total,
        }
    )
    return result


def _upsert_customer(
    db: Session,
    session_payload: Dict[str, Any],
    session_id: str,
    login_user_ids: set[str],
) -> Customer:
    peer_party = _select_peer_party(session_payload, login_user_ids)
    peer_id = _normalize_user_id((peer_party or {}).get("userId") or (peer_party or {}).get("uid"))
    peer_name = _display_name_from_party(peer_party or {})
    peer_id = peer_id or _extract_peer_user_id(session_payload) or f"session:{session_id}"
    peer_name = peer_name or _extract_session_title(session_payload)
    customer = db.query(Customer).filter(Customer.xianyu_id == peer_id).first()
    if not customer:
        customer = Customer(
            id=str(uuid4()),
            xianyu_id=peer_id,
            name=peer_name,
            behavior={},
            preferences={},
            purchase_history=[],
        )
        db.add(customer)
    else:
        customer.name = peer_name

    customer.preferences = {
        **(customer.preferences or {}),
        "xianyu_session_id": session_id,
        "raw_session": session_payload,
    }
    return customer


def _upsert_message(
    db: Session,
    raw_message: Dict[str, Any],
    session_id: str,
    customer: Customer,
    login_user_ids: set[str],
    keep_unread: bool = False,
) -> bool:
    message_id = _pick_first(
        raw_message,
        [
            ("messageId",),
            ("message", "messageId"),
            ("uuid",),
            ("message", "uuid"),
        ],
    )
    sender_uid = _normalize_user_id(
        _pick_first(
            raw_message,
            [
                ("message", "sender", "uid"),
                ("message", "sender"),
                ("sender", "uid"),
                ("sender",),
            ],
        )
    )
    direction = "outbound" if sender_uid and sender_uid in login_user_ids else "inbound"

    create_time = _coerce_datetime(
        _pick_first(raw_message, [("message", "createAt"), ("createAt",), ("sendTime",)])
    )
    content = _extract_message_text(raw_message)
    if message_id is None:
        message_id = _build_fallback_message_id(
            session_id=session_id,
            sender_uid=sender_uid,
            create_time=create_time,
            content=content,
        )
    message_id = str(message_id)

    record = db.query(DBMessage).filter(DBMessage.id == message_id).first()
    created = False
    if not record:
        record = DBMessage(
            id=message_id,
            chat_id=session_id,
            customer_id=customer.id,
            direction=direction,
            content=content,
            created_at=create_time,
        )
        db.add(record)
        created = True
    else:
        record.chat_id = session_id
        record.customer_id = customer.id
        record.direction = direction
        record.content = content
        record.created_at = create_time

    if direction == "outbound":
        record.sentiment = "read"
    elif created:
        record.sentiment = None if keep_unread else "read"
    elif keep_unread:
        # Preserve an already-read local state even if the upstream unread count
        # still includes this message.
        record.sentiment = record.sentiment if record.sentiment else None
    else:
        record.sentiment = "read"
    return created


def _normalize_session_messages(
    db: Session,
    *,
    session_id: str,
    customer: Customer,
    session_unread: int,
) -> None:
    db.flush()
    for outbound in (
        db.query(DBMessage)
        .filter(
            DBMessage.chat_id == session_id,
            DBMessage.direction == "outbound",
        )
        .all()
    ):
        outbound.customer_id = customer.id
        outbound.sentiment = "read"

    unread_remaining = max(int(session_unread or 0), 0)
    inbound_messages = (
        db.query(DBMessage)
        .filter(
            DBMessage.chat_id == session_id,
            DBMessage.direction == "inbound",
        )
        .order_by(DBMessage.created_at.desc(), DBMessage.id.desc())
        .all()
    )
    for inbound in inbound_messages:
        inbound.customer_id = customer.id
        if inbound.sentiment == "processed":
            continue
        if unread_remaining > 0:
            if inbound.sentiment == "read":
                unread_remaining -= 1
                continue
            inbound.sentiment = None
            unread_remaining -= 1
            continue
        inbound.sentiment = "read"


def _deduplicate_session_messages(db: Session, *, session_id: str) -> None:
    seen: set[tuple[str, str, str, str]] = set()
    duplicates: List[str] = []
    messages = (
        db.query(DBMessage)
        .filter(DBMessage.chat_id == session_id)
        .order_by(DBMessage.created_at.asc(), DBMessage.id.asc())
        .all()
    )
    for message in messages:
        key = (
            str(message.direction or ""),
            str(message.customer_id or ""),
            str(message.created_at.isoformat() if message.created_at else ""),
            str(message.content or ""),
        )
        if key in seen:
            duplicates.append(message.id)
            continue
        seen.add(key)
    if duplicates:
        db.query(DBMessage).filter(DBMessage.id.in_(duplicates)).delete(
            synchronize_session=False
        )


def _cleanup_placeholder_customers(db: Session) -> None:
    db.flush()
    placeholders = (
        db.query(Customer)
        .filter(
            Customer.xianyu_id.like("session:%"),
            Customer.name == "未知会话",
        )
        .all()
    )
    for customer in placeholders:
        has_messages = (
            db.query(DBMessage.id)
            .filter(DBMessage.customer_id == customer.id)
            .first()
        )
        if not has_messages:
            db.delete(customer)


def _cleanup_system_customers(db: Session) -> None:
    db.flush()
    placeholders = (
        db.query(Customer)
        .filter(Customer.xianyu_id.like("session:%"))
        .all()
    )
    for customer in placeholders:
        preferences = customer.preferences or {}
        raw_session = preferences.get("raw_session") or {}
        if not raw_session or not _is_system_session(raw_session):
            continue
        db.query(DBMessage).filter(DBMessage.customer_id == customer.id).delete(
            synchronize_session=False
        )
        db.delete(customer)


def _upsert_product_from_item_detail(db: Session, item_id: str, item_detail: Dict[str, Any]) -> bool:
    item_do = (item_detail or {}).get("itemDO") or {}
    if not item_do:
        return False

    title = str(item_do.get("title") or item_do.get("name") or "").strip()
    if not title:
        return False

    raw_price = (
        item_do.get("soldPrice")
        or item_do.get("price")
        or item_do.get("reservePrice")
        or 0
    )
    try:
        price = float(raw_price)
    except Exception:
        price = 0.0

    status_raw = str(item_do.get("itemStatus") or item_do.get("status") or "active").lower()
    status = "active" if status_raw not in {"sold", "end", "inactive"} else "sold"
    category = (
        item_do.get("categoryName")
        or item_do.get("catName")
        or item_do.get("category")
        or "未分类"
    )
    description = item_do.get("desc") or item_do.get("subtitle") or ""

    product = db.query(Product).filter(Product.xianyu_id == str(item_id)).first()
    created = False
    if not product:
        product = Product(
            id=str(uuid4()),
            xianyu_id=str(item_id),
            title=title,
        )
        db.add(product)
        created = True

    product.title = title
    product.description = description
    product.category = str(category)
    product.price = price
    product.status = status
    product.stock = int(product.stock or 1)
    return created


def ingest_sync_payload_to_local_db(
    db: Session,
    *,
    login_profile_payload: Optional[Dict[str, Any]] = None,
    web_profile_payload: Optional[Dict[str, Any]] = None,
    sessions: Optional[List[Dict[str, Any]]] = None,
    messages_by_session: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    item_details_by_id: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    login_profile = LoginProfile(
        user_id=_normalize_user_id((login_profile_payload or {}).get("user_id")),
        main_user_id=_normalize_user_id((login_profile_payload or {}).get("main_user_id")),
    )
    web_profile = LoginProfile(
        display_name=(web_profile_payload or {}).get("display_name"),
        display_nick=(web_profile_payload or {}).get("display_nick"),
        avatar=(web_profile_payload or {}).get("avatar"),
    )
    profile = LoginProfile(
        user_id=login_profile.user_id,
        main_user_id=login_profile.main_user_id,
        display_name=web_profile.display_name,
        display_nick=web_profile.display_nick,
        avatar=web_profile.avatar,
    )
    login_user_ids = {
        value
        for value in (_normalize_user_id(profile.user_id), _normalize_user_id(profile.main_user_id))
        if value
    }

    preview_sessions: List[Dict[str, Any]] = []
    imported_messages = 0
    imported_products = 0
    touched_customer_ids: set[str] = set()
    normalized_messages = {
        str(key): value or []
        for key, value in (messages_by_session or {}).items()
    }

    for session_payload in sessions or []:
        session_id = _extract_session_id(session_payload)
        if not session_id or _is_system_session(session_payload):
            continue
        session_unread = int(
            _pick_first(session_payload, [("unread",), ("session", "unread"), ("message", "summary", "unread")], default=0)
            or 0
        )
        preview_sessions.append(
            {
                "session_id": session_id,
                "title": _display_name_from_party(_select_peer_party(session_payload, login_user_ids) or {}) or _extract_session_title(session_payload),
                "unread": session_unread,
                "version": _extract_session_version(session_payload),
            }
        )
        customer = _upsert_customer(db, session_payload, session_id, login_user_ids)
        touched_customer_ids.add(customer.id)

        session_messages = list(normalized_messages.get(str(session_id), []))
        session_messages.sort(
            key=lambda raw: _coerce_datetime(
                _pick_first(raw, [("message", "createAt"), ("createAt",), ("sendTime",)])
            ),
            reverse=True,
        )
        unread_remaining = max(session_unread, 0)

        for raw_message in session_messages:
            sender_uid = _normalize_user_id(
                _pick_first(
                    raw_message,
                    [
                        ("message", "sender", "uid"),
                        ("message", "sender"),
                        ("sender", "uid"),
                        ("sender",),
                    ],
                )
            )
            is_inbound = not sender_uid or sender_uid not in login_user_ids
            keep_unread = bool(is_inbound and unread_remaining > 0)
            if _upsert_message(
                db,
                raw_message,
                session_id,
                customer,
                login_user_ids,
                keep_unread=keep_unread,
            ):
                imported_messages += 1
            if keep_unread:
                unread_remaining -= 1

        _normalize_session_messages(
            db,
            session_id=session_id,
            customer=customer,
            session_unread=session_unread,
        )
        _deduplicate_session_messages(db, session_id=session_id)

    for item_id, item_detail in (item_details_by_id or {}).items():
        if _upsert_product_from_item_detail(db, item_id, item_detail):
            imported_products += 1

    _cleanup_placeholder_customers(db)
    _cleanup_system_customers(db)

    db.commit()

    return {
        "message": "已完成浏览器执行器消息同步",
        "imported": True,
        "profile": profile.as_dict(),
        "sessions_total": len(preview_sessions),
        "customers_total": len(touched_customer_ids),
        "messages_total": imported_messages,
        "products_total": imported_products,
        "sessions": preview_sessions,
    }


async def sync_binding_to_local_db(
    db: Session,
    raw_cookie: str,
    fetch_sessions: int = 10,
    messages_per_session: int = 20,
    preview_only: bool = False,
) -> Dict[str, Any]:
    async with XianyuMTopClient(raw_cookie) as client:
        login_profile = await client.get_login_user_info()
        web_profile = await client.get_web_profile()
        sessions = await client.get_sessions(fetch_num=fetch_sessions)

        profile = LoginProfile(
            user_id=login_profile.user_id,
            main_user_id=login_profile.main_user_id,
            display_name=web_profile.display_name,
            display_nick=web_profile.display_nick,
            avatar=web_profile.avatar,
        )
        preview_sessions: List[Dict[str, Any]] = []
        for session in sessions:
            if _is_system_session(session):
                continue
            preview_sessions.append(
                {
                    "session_id": _extract_session_id(session),
                    "title": _extract_session_title(session),
                    "unread": int(_pick_first(session, [("unread",), ("session", "unread")], default=0) or 0),
                    "version": _extract_session_version(session),
                }
            )

        if preview_only:
            return {
                "message": "已获取真实闲鱼会话预览",
                "imported": False,
                "profile": profile.as_dict(),
                "sessions_total": len(preview_sessions),
                "customers_total": 0,
                "messages_total": 0,
                "sessions": preview_sessions,
            }

        messages_by_session: Dict[str, List[Dict[str, Any]]] = {}
        item_ids: set[str] = set()
        for session_payload in sessions:
            session_id = _extract_session_id(session_payload)
            if not session_id or _is_system_session(session_payload):
                continue
            _collect_item_ids(session_payload, item_ids)
            try:
                messages_by_session[str(session_id)] = await client.get_messages(
                    session_id=session_id,
                    version=_extract_session_version(session_payload),
                    fetchs=messages_per_session,
                )
                for raw_message in messages_by_session[str(session_id)]:
                    _collect_item_ids(raw_message, item_ids)
            except Exception as exc:
                logger.warning("failed to sync xianyu messages for session {}: {}", session_id, exc)
                messages_by_session[str(session_id)] = []

        item_details_by_id: Dict[str, Dict[str, Any]] = {}
        for item_id in list(item_ids)[:12]:
            try:
                item_details_by_id[item_id] = await client.get_item_detail(item_id)
            except Exception as exc:
                logger.warning("failed to sync xianyu product {}: {}", item_id, exc)

        return ingest_sync_payload_to_local_db(
            db,
            login_profile_payload=login_profile.as_dict(),
            web_profile_payload=web_profile.as_dict(),
            sessions=sessions,
            messages_by_session=messages_by_session,
            item_details_by_id=item_details_by_id,
        )

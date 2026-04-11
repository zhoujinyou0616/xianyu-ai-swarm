"""
Account Manager - 多账号状态管理

从旧项目 XianyuGatewayManager 迁移核心逻辑：
- AccountSlot 类（单账号运行时状态）
- AccountManager 类（管理所有账号）
- 与 ws_connection、mtop_client 集成
"""

import asyncio
import contextlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from loguru import logger
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .cookie_guard import CookieGuard, CookieStatus
from .config import get_settings
from .utils import redact_cookie
from .db import Account, Customer, Message
from .mtop_client import GoofishMtopClient, LoginProfile, make_device_id
from .utils import generate_device_id_xianyu
from .ws_connection import GoofishWSConnection, LiveToken, XianyuMessage


@dataclass
class AccountSlot:
    """
    单个闲鱼账号的运行时状态

    从旧项目 GatewayAccountState 迁移。
    """

    account_id: str
    raw_cookie: str
    xianyu_id: str | None = None
    nickname: str | None = None
    seller_user_id: str | None = None
    device_id: str | None = None

    # 连接状态
    connected: bool = False
    live_active: bool = False

    # 客户端实例
    mtop: GoofishMtopClient | None = None
    ws: GoofishWSConnection | None = None

    # 时间戳
    last_connected_at: datetime | None = None
    last_sync_at: datetime | None = None
    last_session_sync_at: datetime | None = None
    last_error: str | None = None

    # 手动接管集合（手动接管的会话 ID）
    manual_conversations: set[str] = field(default_factory=set)
    session_product_bindings: dict[str, dict[str, Any]] = field(default_factory=dict)

    # 策略配置（从 DB 加载）
    auto_mode: str = "auto"  # auto / manual

    # 锁（防止并发操作）
    sync_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def as_dict(self) -> dict[str, Any]:
        """转换为字典（用于 API 返回）"""
        return {
            "account_id": self.account_id,
            "xianyu_id": self.xianyu_id,
            "nickname": self.nickname,
            "connected": self.connected,
            "live_active": self.live_active,
            "last_connected_at": self.last_connected_at.isoformat() if self.last_connected_at else None,
            "last_sync_at": self.last_sync_at.isoformat() if self.last_sync_at else None,
            "last_error": self.last_error,
            "manual_conversations": list(self.manual_conversations),
            "auto_mode": self.auto_mode,
        }

    async def send_message(self, conversation_id: str, peer_user_id: str, content: str) -> None:
        """
        发送消息

        Args:
            conversation_id: 会话 ID
            peer_user_id: 对方用户 ID
            content: 消息内容
        """
        if not self.ws:
            raise RuntimeError(f"Account {self.account_id} WebSocket 未连接")

        await self.ws.send_message(conversation_id, peer_user_id, content)
        logger.debug(f"Message sent: {conversation_id} - {content[:50]}")

    @staticmethod
    def _extract_session_product_binding(session_payload: dict[str, Any]) -> tuple[str | None, dict[str, Any] | None]:
        """Extract conversation-level product binding from a session payload."""
        session_data = session_payload.get("session") or session_payload
        conversation_id = str(
            session_data.get("sessionId")
            or session_data.get("id")
            or ""
        ).strip()
        if not conversation_id:
            return None, None

        attribute_map = session_data.get("attributeMap") or {}
        item_info = session_data.get("itemInfo") or {}

        raw_item_id = (
            attribute_map.get("itemId")
            or attribute_map.get("auctionId")
            or item_info.get("itemId")
            or item_info.get("auctionId")
            or session_data.get("itemId")
            or session_data.get("auctionId")
        )
        item_id = str(raw_item_id).strip() if raw_item_id is not None else ""
        if not item_id:
            return conversation_id, None

        title = str(
            item_info.get("title")
            or item_info.get("itemTitle")
            or session_data.get("title")
            or ""
        ).strip() or None
        seller_info = item_info.get("sellerInfo") or {}
        owner_info = session_data.get("ownerInfo") or {}
        seller_user_id = str(
            seller_info.get("userId")
            or owner_info.get("userId")
            or ""
        ).strip() or None

        return conversation_id, {
            "conversation_id": conversation_id,
            "item_id": item_id,
            "title": title,
            "seller_user_id": seller_user_id,
        }

    @staticmethod
    def _extract_session_peer_identity(
        session_payload: dict[str, Any],
        *,
        seller_user_id: str | None = None,
    ) -> tuple[str | None, dict[str, Any] | None]:
        """Extract peer identity from a session payload for nickname backfill."""
        session_data = session_payload.get("session") or session_payload
        conversation_id = str(
            session_data.get("sessionId")
            or session_data.get("id")
            or ""
        ).strip()
        if not conversation_id:
            return None, None

        seller_id = str(seller_user_id or "").strip()
        owner_info = session_data.get("ownerInfo") or {}
        user_info = session_data.get("userInfo") or {}

        owner_id = str(owner_info.get("userId") or "").strip()
        user_id = str(user_info.get("userId") or "").strip()

        candidates: list[dict[str, Any]] = []
        if seller_id and owner_id == seller_id:
            candidates.append(user_info)
        elif seller_id and user_id == seller_id:
            candidates.append(owner_info)
        else:
            candidates.extend([user_info, owner_info])

        for info in candidates:
            peer_user_id = str(info.get("userId") or "").strip()
            if not peer_user_id or peer_user_id == seller_id or peer_user_id == "100":
                continue
            nickname = str(info.get("fishNick") or info.get("nick") or "").strip() or None
            return conversation_id, {
                "conversation_id": conversation_id,
                "peer_user_id": peer_user_id,
                "nickname": nickname,
                "avatar_url": info.get("logo"),
            }

        return conversation_id, None

    async def fetch_sessions_with_fallback(
        self,
        *,
        fetch_num: int = 100,
        session_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch live sessions, preferring the in-process MTOP client and falling back to browser MTOP."""
        if self.mtop:
            try:
                return await self.mtop.fetch_sessions(fetch_num=fetch_num, session_id=session_id)
            except Exception as exc:
                logger.warning(
                    f"Primary session.sync failed for {self.account_id} (target={session_id or 'all'}): {exc}"
                )

        from .browser_mtop import browser_fetch_sessions

        return await browser_fetch_sessions(
            fetch_num=fetch_num,
            session_id=session_id,
            raw_cookie=self.raw_cookie,
        )

    async def refresh_session_product_bindings(
        self,
        *,
        fetch_num: int = 100,
        session_id: str | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Refresh cached conversation -> product bindings from MTOP sessions."""
        async with self.sync_lock:
            sessions = await self.fetch_sessions_with_fallback(
                fetch_num=fetch_num,
                session_id=session_id,
            )
            matched = 0
            for session_payload in sessions:
                conversation_id, binding = self._extract_session_product_binding(session_payload)
                if conversation_id and binding:
                    self.session_product_bindings[conversation_id] = binding
                    matched += 1

            self.last_session_sync_at = datetime.now(timezone.utc)
            logger.debug(
                "Refreshed session bindings for "
                f"{self.account_id}: fetched={len(sessions)}, bound={matched}, target={session_id or 'all'}"
            )
            return dict(self.session_product_bindings)

    async def get_session_product_binding(
        self,
        conversation_id: str,
        *,
        force_refresh: bool = False,
    ) -> dict[str, Any] | None:
        """Resolve product binding for a conversation from live session metadata."""
        normalized_id = str(conversation_id or "").strip()
        if not normalized_id:
            return None

        cached = self.session_product_bindings.get(normalized_id)
        if cached and not force_refresh:
            return cached

        try:
            await self.refresh_session_product_bindings(fetch_num=1, session_id=normalized_id)
        except Exception as exc:
            logger.warning(
                f"Failed targeted session refresh for {normalized_id} on {self.account_id}: {exc}"
            )

        cached = self.session_product_bindings.get(normalized_id)
        if cached:
            return cached

        try:
            await self.refresh_session_product_bindings(fetch_num=200)
        except Exception as exc:
            logger.warning(
                f"Failed broad session refresh for {self.account_id} while resolving {normalized_id}: {exc}"
            )

        return self.session_product_bindings.get(normalized_id)

    async def start(
        self,
        on_message: Callable[[XianyuMessage], Awaitable[None]],
        on_self_message: Callable[[XianyuMessage], Awaitable[None]] | None = None,
    ) -> None:
        """
        启动账号（MTOP + WebSocket）

        启动策略：
        1. 优先通过浏览器代理（绕过阿里风控）
        2. 浏览器失败则回退到 Python aiohttp（可能被拦截）
        3. 全部失败则报错

        Args:
            on_message: 消息回调函数
        """
        logger.info(f"Starting account: {self.account_id}")

        # 0. 尝试从 OpenClaw 浏览器自动刷新 Cookie
        try:
            from .cookie_extractor import extract_full_cookie_from_browser
            fresh_cookie = await extract_full_cookie_from_browser()
            if fresh_cookie and 'cookie2' in fresh_cookie and 'unb' in fresh_cookie:
                if fresh_cookie != self.raw_cookie:
                    logger.info("检测到 OpenClaw 浏览器有新鲜 Cookie，自动更新")
                    self.raw_cookie = fresh_cookie
                    # 同步更新数据库
                    try:
                        from .db import Account as DBAccount
                        from .config import get_settings
                        from sqlalchemy import create_engine
                        from sqlalchemy.orm import Session as DBSession
                        _settings = get_settings()
                        _db_url = _settings.db_path
                        if not _db_url.startswith("sqlite"):
                            _db_url = f"sqlite:///{_db_url}"
                        _eng = create_engine(_db_url)
                        with DBSession(_eng) as _db:
                            _acct = _db.query(DBAccount).filter_by(id=self.account_id).first()
                            if _acct:
                                _acct.set_raw_cookie(fresh_cookie)
                                _db.commit()
                                logger.info("数据库 Cookie 已更新")
                        _eng.dispose()
                    except Exception as db_err:
                        logger.warning(f"更新数据库 Cookie 失败（不影响启动）: {db_err}")
                else:
                    logger.info("浏览器 Cookie 与当前一致，无需更新")
            else:
                logger.info("未从浏览器获取到有效 Cookie，使用当前 Cookie")
        except Exception as e:
            logger.info(f"自动刷新 Cookie 跳过（浏览器未启动？）: {e}")

        # 1. 确保 Cookie 有效（本地验证）
        guard = CookieGuard()
        local_health = guard.validate_cookie(self.raw_cookie)
        if local_health.status == CookieStatus.INVALID:
            raise RuntimeError(f"Cookie 无效：{local_health.message}")

        # 2. 获取用户信息 & WebSocket 令牌
        #    混合路径：Python aiohttp 拿 profile（稳定）+ browser_mtop 拿 token（绕风控）
        profile = None
        live_token = None

        # --- Step A: Python aiohttp 拿 profile（通常不被风控）---
        try:
            self.mtop = GoofishMtopClient(self.raw_cookie)
            await self.mtop.__aenter__()
            mtop_profile = await self.mtop.fetch_profile()
            self.xianyu_id = mtop_profile.main_user_id or mtop_profile.user_id or self.xianyu_id
            self.nickname = mtop_profile.display_nick or mtop_profile.display_name or self.nickname
            self.seller_user_id = self.xianyu_id or self.seller_user_id
            self.device_id = self.device_id or generate_device_id_xianyu(str(self.seller_user_id or self.account_id))
            logger.info(f"Profile 获取成功: {self.xianyu_id} - {self.nickname}")
        except Exception as e:
            logger.warning(f"Python aiohttp 获取 profile 失败: {e}")
            # 尝试 browser_mtop 拿 profile
            try:
                from .browser_mtop import browser_fetch_profile
                bp = await browser_fetch_profile(raw_cookie=self.raw_cookie)
                self.xianyu_id = bp.main_user_id or bp.user_id or self.xianyu_id
                self.nickname = bp.display_nick or bp.display_name or self.nickname
                self.seller_user_id = self.xianyu_id or self.seller_user_id
                self.device_id = self.device_id or generate_device_id_xianyu(str(self.seller_user_id or self.account_id))
                logger.info(f"浏览器代理 profile 获取成功: {self.xianyu_id}")
            except Exception as e2:
                raise RuntimeError(f"无法获取用户信息（Python 和浏览器均失败）: {e} / {e2}")

        # --- Step B: 优先 browser_mtop 拿 token（login.token 是最敏感 API）---
        try:
            from .browser_mtop import browser_fetch_live_token
            logger.info("尝试通过浏览器代理获取 WS 令牌...")
            token_result = await browser_fetch_live_token(
                self.device_id,
                raw_cookie=self.raw_cookie,
            )
            live_token = LiveToken(access_token=token_result.access_token, device_id=token_result.device_id)
            logger.info("浏览器代理: WS 令牌获取成功")
        except Exception as e:
            logger.warning(f"浏览器代理获取 token 失败: {e}，回退 Python aiohttp...")

        # --- Step C: browser_mtop 失败时回退 Python aiohttp 拿 token ---
        if not live_token:
            try:
                if not self.mtop:
                    self.mtop = GoofishMtopClient(self.raw_cookie)
                    await self.mtop.__aenter__()
                live_token = await self.mtop.fetch_live_token(self.device_id)
                logger.info("Python aiohttp: WS 令牌获取成功")
            except Exception as e:
                raise RuntimeError(
                    f"启动失败：WS 令牌获取被风控拦截。\n"
                    f"请确保 OpenClaw 浏览器已打开并登录闲鱼。\n"
                    f"错误: {e}"
                )

        logger.info(f"Account {self.account_id} profile: {self.xianyu_id} - {self.nickname}")

        # 3. 初始化 WebSocket
        self.ws = GoofishWSConnection(
            raw_cookie=self.raw_cookie,
            live_token=live_token,
            seller_user_id=self.seller_user_id,
            on_message=on_message,
            on_self_message=on_self_message,
        )
        await self.ws.connect()

        # 4. 从 DB 加载策略配置
        from .db import Account
        from .config import get_settings
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session as DBSession
        _settings = get_settings()
        _db_url = _settings.db_path
        if not _db_url.startswith("sqlite"):
            _db_url = f"sqlite:///{_db_url}"
        _engine = create_engine(_db_url)
        with DBSession(_engine) as _db:
            _acct = _db.query(Account).filter_by(id=self.account_id).first()
            if _acct:
                self.auto_mode = _acct.auto_mode or "auto"
                logger.info(f"Account mode: {self.auto_mode}")
        _engine.dispose()

        # 5. 更新状态
        self.connected = True
        self.live_active = True
        self.last_connected_at = datetime.now(timezone.utc)
        self.last_error = None

        logger.info(f"Account {self.account_id} started successfully")

    async def stop(self) -> None:
        """停止账号"""
        logger.info(f"Stopping account: {self.account_id}")

        # 停止 WebSocket
        if self.ws:
            try:
                await self.ws.stop()
            except Exception as e:
                logger.warning(f"Error stopping WebSocket: {e}")
            self.ws = None

        # 关闭 MTOP
        if self.mtop:
            try:
                await self.mtop.__aexit__(None, None, None)
            except Exception as e:
                logger.warning(f"Error closing MTOP: {e}")
            self.mtop = None

        # 更新状态
        self.connected = False
        self.live_active = False

        logger.info(f"Account {self.account_id} stopped")

    async def reload(self, new_cookie: str) -> None:
        """
        重新加载 Cookie

        Args:
            new_cookie: 新的 Cookie
        """
        logger.info(f"Reloading account: {self.account_id}")

        # 停止旧连接
        was_connected = self.connected
        if was_connected:
            await self.stop()

        # 更新 Cookie
        self.raw_cookie = new_cookie

        # 重新启动
        if was_connected:
            # 注意：需要重新传入 on_message，这里暂时跳过
            # 实际使用时应该在 AccountManager 层处理
            logger.warning(f"Account {self.account_id} reloaded but not auto-restarted")
        else:
            logger.info(f"Account {self.account_id} reloaded (was not connected)")


class AccountManager:
    """
    多账号管理器

    管理所有闲鱼账号的连接状态、消息处理。
    """

    def __init__(self):
        """初始化账号管理器"""
        self.slots: dict[str, AccountSlot] = {}
        self.message_callback: Callable[[str, XianyuMessage], Awaitable[None]] | None = None
        self.self_message_callback: Callable[[str, XianyuMessage], Awaitable[None]] | None = None
        self._cookie_check_task: asyncio.Task[None] | None = None
        self._last_errors: dict[str, str] = {}  # account_id -> last error message

    def set_message_callback(self, callback: Callable[[str, XianyuMessage], Awaitable[None]]) -> None:
        """
        设置消息回调函数

        Args:
            callback: 回调函数，接收 (account_id, message)
        """
        self.message_callback = callback

    def set_self_message_callback(self, callback: Callable[[str, XianyuMessage], Awaitable[None]]) -> None:
        """设置自己发出的消息回调函数。"""
        self.self_message_callback = callback

    async def start_account(
        self,
        account_id: str,
        raw_cookie: str,
        xianyu_id: str | None = None,
        nickname: str | None = None,
    ) -> AccountSlot:
        """
        启动账号

        Args:
            account_id: 账号 ID
            raw_cookie: Cookie 字符串
            xianyu_id: 闲鱼用户 ID
            nickname: 昵称

        Returns:
            AccountSlot: 账号槽
        """
        if account_id in self.slots:
            logger.warning(f"Account {account_id} already exists, stopping first")
            await self.stop_account(account_id)

        # 检查 Cookie 完整性：缺少 cookie2 则自动从浏览器提取
        if 'cookie2' not in raw_cookie:
            logger.info(f"Cookie 缺少 cookie2 (httpOnly)，尝试从浏览器提取完整 Cookie...")
            from .cookie_extractor import extract_full_cookie_from_browser
            full_cookie = await extract_full_cookie_from_browser()
            if full_cookie and 'cookie2' in full_cookie:
                raw_cookie = full_cookie
                logger.info("已从浏览器提取完整 Cookie（含 httpOnly）")
            else:
                logger.warning("从浏览器提取 Cookie 失败，使用原始 Cookie（MTOP API 可能失败）")

        # 创建账号槽
        slot = AccountSlot(
            account_id=account_id,
            raw_cookie=raw_cookie,
            xianyu_id=xianyu_id,
            nickname=nickname,
        )

        # 创建消息回调包装器
        async def on_message_wrapper(message: XianyuMessage) -> None:
            if self.message_callback:
                await self.message_callback(account_id, message)
            else:
                logger.warning(f"No message callback set, message from {account_id} ignored")

        async def on_self_message_wrapper(message: XianyuMessage) -> None:
            if self.self_message_callback:
                await self.self_message_callback(account_id, message)

        # 启动
        await slot.start(on_message_wrapper, on_self_message_wrapper)

        # 保存
        self.slots[account_id] = slot
        self._last_errors.pop(account_id, None)  # 清除之前的错误

        logger.info(f"Account {account_id} started and registered")
        return slot

    async def stop_account(self, account_id: str) -> None:
        """
        停止账号

        Args:
            account_id: 账号 ID
        """
        slot = self.slots.get(account_id)
        if not slot:
            logger.warning(f"Account {account_id} not found")
            return

        await slot.stop()
        del self.slots[account_id]

        logger.info(f"Account {account_id} stopped and removed")

    async def reload_account(self, account_id: str, new_cookie: str) -> None:
        """
        重新加载账号 Cookie

        Args:
            account_id: 账号 ID
            new_cookie: 新的 Cookie
        """
        slot = self.slots.get(account_id)
        if not slot:
            raise RuntimeError(f"Account {account_id} not found")

        was_connected = slot.connected
        await slot.reload(new_cookie)

        # 如果之前是连接状态，重新启动
        if was_connected:
            async def on_message_wrapper(message: XianyuMessage) -> None:
                if self.message_callback:
                    await self.message_callback(account_id, message)

            async def on_self_message_wrapper(message: XianyuMessage) -> None:
                if self.self_message_callback:
                    await self.self_message_callback(account_id, message)

            await slot.start(on_message_wrapper, on_self_message_wrapper)

    def get_slot(self, account_id: str) -> AccountSlot:
        """
        获取账号槽

        Args:
            account_id: 账号 ID

        Returns:
            AccountSlot: 账号槽
        """
        slot = self.slots.get(account_id)
        if not slot:
            raise RuntimeError(f"Account {account_id} not found")
        return slot

    def get_all_slots(self) -> list[AccountSlot]:
        """获取所有账号槽"""
        return list(self.slots.values())

    def get_status(self, account_id: str | None = None) -> dict[str, Any]:
        """
        获取状态

        Args:
            account_id: 账号 ID，如果为 None 则返回所有账号状态

        Returns:
            dict: 状态信息
        """
        if account_id:
            slot = self.slots.get(account_id)
            if not slot:
                return {"error": "Account not found"}
            return slot.as_dict()

        return {
            "total_accounts": len(self.slots),
            "connected_accounts": sum(1 for s in self.slots.values() if s.connected),
            "accounts": [slot.as_dict() for slot in self.slots.values()],
        }

    async def backfill_customer_nicknames(
        self,
        account_id: str,
        db: Session,
        *,
        fetch_num: int = 200,
    ) -> dict[str, Any]:
        """Backfill missing historical customer nicknames from live session metadata."""
        account = db.query(Account).filter_by(id=account_id).first()
        if not account:
            raise RuntimeError(f"Account {account_id} not found")

        slot = self.slots.get(account_id)
        if slot:
            work_slot = slot
        else:
            work_slot = AccountSlot(
                account_id=account.id,
                raw_cookie=account.get_raw_cookie(),
                xianyu_id=account.xianyu_id,
                nickname=account.nickname,
                seller_user_id=account.seller_user_id or account.xianyu_id,
            )

        seller_user_id = str(
            work_slot.seller_user_id
            or account.seller_user_id
            or work_slot.xianyu_id
            or account.xianyu_id
            or ""
        ).strip()
        if seller_user_id and not account.seller_user_id:
            account.seller_user_id = seller_user_id

        customers = (
            db.query(Customer)
            .filter(Customer.account_id == account_id)
            .filter(or_(Customer.nickname.is_(None), Customer.nickname == ""))
            .all()
        )
        inspected_customers = len(customers)
        if not customers:
            db.commit()
            return {
                "account_id": account_id,
                "inspected_customers": 0,
                "updated_customers": 0,
                "unresolved_customers": 0,
                "examples": [],
                "message": "No customers require nickname backfill",
            }

        customers_by_user_id: dict[str, Customer] = {}
        for customer in customers:
            peer_user_id = str(customer.xianyu_user_id or "").strip()
            if peer_user_id:
                customers_by_user_id[peer_user_id] = customer

        known_local_identities: dict[str, dict[str, Any]] = {}
        for known_account in db.query(Account).all():
            known_user_id = str(known_account.xianyu_id or "").strip()
            known_nickname = str(known_account.nickname or "").strip()
            if known_user_id and known_nickname and known_user_id in customers_by_user_id:
                known_local_identities[known_user_id] = {
                    "peer_user_id": known_user_id,
                    "nickname": known_nickname,
                    "avatar_url": None,
                }

        for known_customer in db.query(Customer).all():
            known_user_id = str(known_customer.xianyu_user_id or "").strip()
            known_nickname = str(known_customer.nickname or "").strip()
            known_avatar = str(known_customer.avatar_url or "").strip() or None
            if not known_user_id or known_user_id not in customers_by_user_id:
                continue
            if not known_nickname and not known_avatar:
                continue

            existing = known_local_identities.get(known_user_id)
            if known_nickname or not existing:
                known_local_identities[known_user_id] = {
                    "peer_user_id": known_user_id,
                    "nickname": known_nickname or (existing or {}).get("nickname"),
                    "avatar_url": known_avatar or (existing or {}).get("avatar_url"),
                }

        conversation_candidates: dict[str, list[str]] = {}
        message_pairs = (
            db.query(Message.conversation_id, Message.peer_user_id)
            .filter(Message.account_id == account_id)
            .distinct()
            .all()
        )
        for conversation_id, peer_user_id in message_pairs:
            conv_id = str(conversation_id or "").strip()
            peer_id = str(peer_user_id or "").strip()
            if not conv_id or peer_id not in customers_by_user_id:
                continue
            conversation_candidates.setdefault(peer_id, []).append(conv_id)

        resolved_by_user_id: dict[str, dict[str, Any]] = dict(known_local_identities)
        seen_conversation_ids: set[str] = set()
        targeted_lookup_errors: list[str] = []
        targeted_lookup_count = 0
        avatar_only_updates = 0

        def absorb_sessions(session_payloads: list[dict[str, Any]]) -> None:
            for session_payload in session_payloads:
                conversation_id, peer = work_slot._extract_session_peer_identity(
                    session_payload,
                    seller_user_id=seller_user_id,
                )
                if conversation_id:
                    seen_conversation_ids.add(conversation_id)
                if not peer:
                    continue

                peer_user_id = str(peer.get("peer_user_id") or "").strip()
                if not peer_user_id:
                    continue

                existing = resolved_by_user_id.get(peer_user_id)
                nickname = str(peer.get("nickname") or "").strip()
                if nickname or not existing:
                    resolved_by_user_id[peer_user_id] = peer

        try:
            broad_sessions = await work_slot.fetch_sessions_with_fallback(
                fetch_num=max(20, int(fetch_num)),
            )
        except Exception as exc:
            raise RuntimeError(f"Failed to fetch sessions for nickname backfill: {exc}") from exc

        absorb_sessions(broad_sessions)

        unresolved_user_ids = [
            peer_user_id
            for peer_user_id in customers_by_user_id
            if not str((resolved_by_user_id.get(peer_user_id) or {}).get("nickname") or "").strip()
        ]

        for peer_user_id in unresolved_user_ids:
            for conversation_id in conversation_candidates.get(peer_user_id, []):
                if conversation_id in seen_conversation_ids:
                    continue
                try:
                    session_payloads = await work_slot.fetch_sessions_with_fallback(
                        fetch_num=1,
                        session_id=conversation_id,
                    )
                    targeted_lookup_count += 1
                except Exception as exc:
                    targeted_lookup_errors.append(f"{conversation_id}: {exc}")
                    continue

                absorb_sessions(session_payloads)
                peer = resolved_by_user_id.get(peer_user_id) or {}
                if str(peer.get("nickname") or "").strip():
                    break

        updated_examples: list[dict[str, str]] = []
        unresolved_examples: list[dict[str, str]] = []
        updated_count = 0

        for peer_user_id, customer in customers_by_user_id.items():
            peer = resolved_by_user_id.get(peer_user_id) or {}
            nickname = str(peer.get("nickname") or "").strip()
            avatar_url = str(peer.get("avatar_url") or "").strip() or None
            changed = False

            if nickname and customer.nickname != nickname:
                customer.nickname = nickname
                changed = True
                updated_count += 1
                updated_examples.append(
                    {
                        "peer_user_id": peer_user_id,
                        "nickname": nickname,
                    }
                )

            if avatar_url and customer.avatar_url != avatar_url:
                customer.avatar_url = avatar_url
                changed = True
                if not nickname:
                    avatar_only_updates += 1

            if not changed and not nickname:
                unresolved_examples.append(
                    {
                        "peer_user_id": peer_user_id,
                        "fallback_display": f"买家{peer_user_id[-4:]}" if peer_user_id else "买家",
                    }
                )

        db.commit()

        return {
            "account_id": account_id,
            "inspected_customers": inspected_customers,
            "updated_customers": updated_count,
            "avatar_only_updates": avatar_only_updates,
            "unresolved_customers": len(unresolved_examples),
            "local_identity_matches": sum(1 for peer_user_id in customers_by_user_id if peer_user_id in known_local_identities),
            "fetched_sessions": len(broad_sessions),
            "targeted_lookup_count": targeted_lookup_count,
            "examples": updated_examples[:10],
            "unresolved_examples": unresolved_examples[:10],
            "targeted_lookup_errors": targeted_lookup_errors[:10],
        }

    async def start_all(self, db: Session) -> None:
        """
        从数据库加载并启动所有 active 账号

        Args:
            db: 数据库会话
        """
        accounts = db.query(Account).filter(Account.status == "active").all()

        logger.info(f"Loading {len(accounts)} active accounts from database")

        for account in accounts:
            try:
                await self.start_account(
                    account_id=account.id,
                    raw_cookie=account.get_raw_cookie(),  # 解密 Cookie
                    xianyu_id=account.xianyu_id,
                    nickname=account.nickname,
                )
            except Exception as e:
                logger.error(f"Failed to start account {account.id}: {e}")
                self._last_errors[account.id] = str(e)
                # 不改状态为 error，保持 active 以便下次心跳重试

    async def stop_all(self) -> None:
        """停止所有账号"""
        logger.info("Stopping all accounts...")

        account_ids = list(self.slots.keys())
        for account_id in account_ids:
            try:
                await self.stop_account(account_id)
            except Exception as e:
                logger.error(f"Error stopping account {account_id}: {e}")

        logger.info("All accounts stopped")

    async def start_cookie_check(self, interval_hours: int = 6) -> None:
        """
        启动 Cookie 定时检查任务

        Args:
            interval_hours: 检查间隔（小时）
        """
        if self._cookie_check_task and not self._cookie_check_task.done():
            logger.warning("Cookie check task already running")
            return

        settings = get_settings()
        interval = interval_hours or settings.cookie_check_interval_hours

        async def check_loop():
            while True:
                try:
                    await asyncio.sleep(interval * 3600)
                    await self._check_all_cookies()
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error(f"Cookie check loop error: {e}")

        self._cookie_check_task = asyncio.create_task(check_loop())
        logger.info(f"Cookie check task started (interval: {interval}h)")

    async def stop_cookie_check(self) -> None:
        """停止 Cookie 检查任务"""
        if self._cookie_check_task:
            self._cookie_check_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._cookie_check_task
            self._cookie_check_task = None
            logger.info("Cookie check task stopped")

    async def _check_all_cookies(self) -> None:
        """检查所有账号的 Cookie 健康状态"""
        guard = CookieGuard()
        settings = get_settings()

        for account_id, slot in self.slots.items():
            try:
                health = await guard.validate_with_api(slot.raw_cookie)

                if health.status == CookieStatus.EXPIRED:
                    logger.error(f"Account {account_id} Cookie expired, stopping...")
                    await self.stop_account(account_id)
                    # TODO: 写入 pending_events（cookie_warning）

                elif health.status == CookieStatus.EXPIRING_SOON:
                    logger.warning(
                        f"Account {account_id} Cookie expiring soon: {health.days_until_expiry} days"
                    )
                    # TODO: 写入 pending_events（cookie_warning）

                elif health.status == CookieStatus.ERROR:
                    logger.warning(f"Account {account_id} Cookie check error: {health.message}")

            except Exception as e:
                logger.error(f"Error checking Cookie for account {account_id}: {e}")

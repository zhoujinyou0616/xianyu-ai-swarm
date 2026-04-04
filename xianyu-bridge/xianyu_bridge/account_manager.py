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
from sqlalchemy.orm import Session

from .cookie_guard import CookieGuard, CookieStatus
from .config import get_settings
from .utils import redact_cookie
from .db import Account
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
    last_error: str | None = None

    # 手动接管集合（手动接管的会话 ID）
    manual_conversations: set[str] = field(default_factory=set)

    # 策略配置（从 DB 加载）
    auto_mode: str = "auto"  # auto / manual
    negotiation_strategy: str = "gentle"  # gentle / aggressive / expert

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
            "negotiation_strategy": self.negotiation_strategy,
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

    async def start(self, on_message: Callable[[XianyuMessage], Awaitable[None]]) -> None:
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
                bp = await browser_fetch_profile()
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
            token_result = await browser_fetch_live_token(self.device_id)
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
                self.negotiation_strategy = _acct.negotiation_strategy or "gentle"
                logger.info(f"Account strategy: auto_mode={self.auto_mode}, strategy={self.negotiation_strategy}")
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
        self._cookie_check_task: asyncio.Task[None] | None = None
        self._last_errors: dict[str, str] = {}  # account_id -> last error message

    def set_message_callback(self, callback: Callable[[str, XianyuMessage], Awaitable[None]]) -> None:
        """
        设置消息回调函数

        Args:
            callback: 回调函数，接收 (account_id, message)
        """
        self.message_callback = callback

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

        # 启动
        await slot.start(on_message_wrapper)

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

            await slot.start(on_message_wrapper)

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

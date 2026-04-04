"""
自动恢复模块 — 风控解除后自动重连

策略：
1. 启动失败后进入自动重试队列
2. 初始间隔 5 分钟，每次失败翻倍，最长 30 分钟
3. 重试成功后通知前端（通过 SSE events）
4. 用户手动"刷新Cookie"后立即触发重试
"""

import asyncio
import time
from loguru import logger


class AutoRecovery:
    """风控自动恢复管理器"""

    def __init__(self, account_manager, notify_callback=None):
        self.account_manager = account_manager
        self.notify_callback = notify_callback  # async fn(account_id, status, message)
        self._tasks: dict[str, asyncio.Task] = {}
        self._retry_counts: dict[str, int] = {}
        self._last_retry: dict[str, float] = {}

    def schedule_recovery(self, account_id: str):
        """安排账号自动恢复重试"""
        if account_id in self._tasks and not self._tasks[account_id].done():
            return  # 已在重试中

        self._retry_counts[account_id] = self._retry_counts.get(account_id, 0)
        self._tasks[account_id] = asyncio.create_task(
            self._recovery_loop(account_id)
        )
        logger.info(f"Auto-recovery scheduled for account {account_id}")

    def cancel_recovery(self, account_id: str):
        """取消自动恢复"""
        if account_id in self._tasks and not self._tasks[account_id].done():
            self._tasks[account_id].cancel()
        self._retry_counts.pop(account_id, None)
        self._last_retry.pop(account_id, None)

    def get_status(self, account_id: str) -> dict:
        """获取恢复状态"""
        retry_count = self._retry_counts.get(account_id, 0)
        last_retry = self._last_retry.get(account_id, 0)
        is_running = account_id in self._tasks and not self._tasks[account_id].done()

        # 计算下次重试时间
        next_retry = 0
        if is_running and last_retry > 0:
            interval = min(5 * (2 ** min(retry_count, 3)), 30) * 60  # 秒
            next_retry = last_retry + interval

        return {
            "auto_recovery": is_running,
            "retry_count": retry_count,
            "next_retry_at": next_retry,
        }

    async def _recovery_loop(self, account_id: str):
        """自动恢复循环"""
        from .db import get_db_session
        from .db import Account

        while True:
            count = self._retry_counts.get(account_id, 0)
            # 间隔：5分钟 → 10分钟 → 20分钟 → 最长30分钟
            interval = min(5 * (2 ** min(count, 3)), 30) * 60

            logger.info(f"Auto-recovery: account {account_id}, retry #{count+1}, waiting {interval}s")

            await self._notify(account_id, "waiting",
                f"自动恢复中：第{count+1}次重试将在{interval//60}分钟后执行")

            await asyncio.sleep(interval)

            self._last_retry[account_id] = time.time()
            self._retry_counts[account_id] = count + 1

            try:
                # 获取最新 Cookie
                from .cookie_extractor import extract_full_cookie_from_browser
                new_cookie = await extract_full_cookie_from_browser()

                if not new_cookie:
                    await self._notify(account_id, "failed", "无法提取Cookie，请确保浏览器已登录闲鱼")
                    continue

                # 更新 DB 中的 Cookie
                db = next(get_db_session())
                try:
                    account = db.query(Account).filter_by(id=account_id).first()
                    if not account:
                        return
                    account.set_raw_cookie(new_cookie)
                    db.commit()

                    # 尝试启动
                    await self.account_manager.start_account(
                        account_id=account.id,
                        raw_cookie=new_cookie,
                        xianyu_id=account.xianyu_id,
                        nickname=account.nickname,
                    )

                    # 成功！
                    logger.info(f"Auto-recovery SUCCESS for account {account_id}")
                    await self._notify(account_id, "connected", "自动恢复成功，WS已连接！")
                    self.cancel_recovery(account_id)
                    return

                finally:
                    db.close()

            except Exception as e:
                error_str = str(e)
                if "RGV587" in error_str:
                    await self._notify(account_id, "blocked",
                        f"仍然被风控拦截（已重试{count+1}次），将继续自动重试")
                else:
                    await self._notify(account_id, "failed", f"启动失败：{error_str[:100]}")

    async def _notify(self, account_id: str, status: str, message: str):
        """通知前端状态变化"""
        logger.info(f"Auto-recovery notify: {account_id} -> {status}: {message}")
        if self.notify_callback:
            try:
                await self.notify_callback(account_id, status, message)
            except Exception:
                pass

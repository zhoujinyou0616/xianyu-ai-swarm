"""
Sender - 回复发送和记录

发送消息、记录到数据库、检查 pending_events。
"""

import asyncio
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Awaitable, Callable

from loguru import logger
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import PendingEvent
from .memory import MemoryHandler


@dataclass
class ReplyResult:
    """回复结果"""

    text: str
    track: str
    confidence: float
    negotiation_round: int | None = None
    counter_price: float | None = None
    processing_time_ms: int | None = None


class SenderHandler:
    """
    发送处理器

    负责通过 WS 发送回复、记录数据库、创建待处理事件。
    """

    def __init__(
        self,
        db_engine: create_engine,
        send_message_fn: Callable[[str, str, str], Awaitable[None]] | None = None,
    ):
        """
        初始化发送处理器

        Args:
            db_engine: 数据库引擎
            send_message_fn: WS 发送消息回调 (conversation_id, peer_user_id, content) -> Awaitable[None]
        """
        self.db_engine = db_engine
        self.send_message_fn = send_message_fn
        settings = get_settings()
        self.delay_min = settings.auto_reply_delay_min_ms / 1000
        self.delay_max = settings.auto_reply_delay_max_ms / 1000

    async def send_and_record(
        self,
        account_id: str,
        reply: ReplyResult,
        original_message,
        memory: MemoryHandler,
    ) -> None:
        """
        发送回复并记录

        Args:
            account_id: 账号 ID
            reply: 回复结果
            original_message: 原始消息（XianyuMessage）
            memory: 记忆处理器
        """
        # 1. Deep Track → AI 先安抚回复 + 创建待处理事件
        if reply.track == "deep":
            # 先发送安抚回复（如有）
            if reply.text:
                delay = random.uniform(self.delay_min, self.delay_max)
                await asyncio.sleep(delay)
                if self.send_message_fn:
                    try:
                        await self.send_message_fn(
                            original_message.conversation_id,
                            original_message.peer_user_id,
                            reply.text,
                        )
                        logger.info(
                            f"Deep track: sent安抚回复: {original_message.conversation_id}"
                        )
                    except Exception as e:
                        logger.error(f"Deep track send failed: {e}")
                # 记录 AI 回复
                await memory.record_message(
                    account_id=account_id,
                    conversation_id=original_message.conversation_id,
                    peer_user_id=original_message.peer_user_id,
                    content=reply.text,
                    direction="outbound",
                    sender_type="ai",
                    processing_track="deep",
                    ai_confidence=reply.confidence,
                    processing_time_ms=reply.processing_time_ms,
                    item_id=original_message.item_id,
                )

            # 再创建待处理事件（通知卖家介入）
            self._create_pending_event(
                account_id=account_id,
                original_message=original_message,
                reply=reply,
            )
            logger.info(
                f"Deep track message: AI已安抚 + 创建卖家待处理事件: "
                f"{original_message.conversation_id}"
            )
            return

        if not reply.text:
            logger.warning("Empty reply text, skipping send")
            return

        # 2. 模拟人类延迟
        delay = random.uniform(self.delay_min, self.delay_max)
        logger.debug(f"Simulating human delay: {delay:.1f}s")
        await asyncio.sleep(delay)

        # 3. 通过 WS 发送消息
        if self.send_message_fn:
            try:
                await self.send_message_fn(
                    original_message.conversation_id,
                    original_message.peer_user_id,
                    reply.text,
                )
                logger.info(
                    f"WS message sent: {original_message.conversation_id} - "
                    f"{reply.text[:50]}..."
                )
            except Exception as e:
                logger.error(f"WS send failed: {e}")
        else:
            logger.warning("No send_message_fn configured, message only recorded to DB")

        # 4. 记录到数据库
        await memory.record_message(
            account_id=account_id,
            conversation_id=original_message.conversation_id,
            peer_user_id=original_message.peer_user_id,
            content=reply.text,
            direction="outbound",
            sender_type="ai",
            processing_track=reply.track,
            ai_confidence=reply.confidence,
            processing_time_ms=reply.processing_time_ms,
            item_id=original_message.item_id,
        )

    def _create_pending_event(
        self,
        account_id: str,
        original_message,
        reply: ReplyResult,
    ) -> None:
        """
        创建待处理事件（Deep Track）

        Args:
            account_id: 账号 ID
            original_message: 原始消息
            reply: 回复结果
        """
        import json
        from uuid import uuid4

        with Session(self.db_engine) as db:
            event = PendingEvent(
                id=str(uuid4()),
                account_id=account_id,
                event_type="deep_message",
                payload=json.dumps({
                    "conversation_id": original_message.conversation_id,
                    "peer_user_id": original_message.peer_user_id,
                    "content": original_message.content,
                    "suggested_reply": reply.text,
                    "track": reply.track,
                    "confidence": reply.confidence,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }, ensure_ascii=False),
                status="pending",
            )
            db.add(event)
            db.commit()

            logger.info(f"Created pending event: {event.id}")

    async def create_cookie_warning_event(
        self,
        account_id: str,
        message: str,
        days_until_expiry: int | None = None,
    ) -> None:
        """
        创建 Cookie 过期预警事件

        Args:
            account_id: 账号 ID
            message: 警告消息
            days_until_expiry: 距离过期天数
        """
        import json
        from uuid import uuid4

        with Session(self.db_engine) as db:
            event = PendingEvent(
                id=str(uuid4()),
                account_id=account_id,
                event_type="cookie_warning",
                payload=json.dumps({
                    "message": message,
                    "days_until_expiry": days_until_expiry,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }, ensure_ascii=False),
                status="pending",
            )
            db.add(event)
            db.commit()

            logger.info(f"Created cookie warning event: {event.id}")

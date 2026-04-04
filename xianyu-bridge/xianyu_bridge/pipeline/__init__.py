"""
Pipeline - 消息处理流水线

串联所有处理器，实现完整的消息处理流程。
"""

import time
from typing import Any, Awaitable, Callable

from loguru import logger
from sqlalchemy import create_engine

from ..config import get_settings
from ..db import PendingEvent
from ..llm.provider import LLMProvider
from ..ws_connection import XianyuMessage
from .router import Router, IntentResult
from .memory import MemoryHandler, CustomerProfile, ProductKnowledge
from .fast_reply import FastReplyHandler, MessageContext as FastContext, ReplyResult as FastReplyResult
from .negotiation import NegotiationHandler, MessageContext as NegContext, ReplyResult as NegReplyResult
from .sender import SenderHandler, ReplyResult as SenderReplyResult


class MessagePipeline:
    """
    消息处理流水线

    串联所有处理器，实现完整的消息处理流程：
    1. 记录收到的消息
    2. 检查是否手动接管
    3. 路由（意图识别）
    4. 获取上下文
    5. 处理（Fast/Negotiation/Deep）
    6. 发送
    7. 更新客户画像
    """

    def __init__(
        self,
        db_engine: create_engine,
        llm: LLMProvider,
        get_account_slot: Callable[[str], Any],  # account_id -> AccountSlot
    ):
        """
        初始化消息流水线

        Args:
            db_engine: 数据库引擎
            llm: LLM Provider
            get_account_slot: 获取账号槽的函数
        """
        self.db_engine = db_engine
        self.llm = llm
        self.get_account_slot = get_account_slot

        # 初始化处理器
        self.router = Router(llm)
        self.memory = MemoryHandler(db_engine)
        self.fast_reply = FastReplyHandler(llm)
        self.negotiation = NegotiationHandler(llm)

        self.sender = SenderHandler(
            db_engine=db_engine,
            send_message_fn=None,  # 将在 process 中动态绑定
        )
        self._get_account_slot = get_account_slot

    async def process(self, account_id: str, message: XianyuMessage) -> None:
        """
        处理消息（主流程）

        Args:
            account_id: 账号 ID
            message: 闲鱼消息
        """
        start = time.time()

        try:
            # 1. 记录收到的消息
            await self.memory.record_message(
                account_id=account_id,
                conversation_id=message.conversation_id,
                peer_user_id=message.peer_user_id,
                content=message.content,
                direction="inbound",
                sender_type="customer",
            )

            # 2. 检查是否手动接管
            slot = self.get_account_slot(account_id)
            if message.conversation_id in slot.manual_conversations:
                self._create_manual_event(account_id, message)
                logger.info(
                    f"Manual takeover conversation: {message.conversation_id}"
                )
                return

            # 3. 路由（意图识别）
            route_result = self.router.route(message.content)

            # 4. 获取上下文
            customer = await self.memory.get_or_create_customer(
                account_id=account_id,
                xianyu_user_id=message.peer_user_id,
            )
            products = await self.memory.get_relevant_products(
                account_id=account_id,
                query_text=message.content,
                conversation_id=message.conversation_id,
                limit=5,
            )
            conversation_history = await self.memory.get_conversation_history(
                account_id=account_id,
                conversation_id=message.conversation_id,
            )

            # 5. 检查自动回复模式
            if slot.auto_mode == "manual":
                logger.info(f"Manual mode: skipping auto-reply for {message.conversation_id}")
                return

            # 6. 处理
            reply = None

            if route_result.track == "fast":
                # Fast Track
                context = FastContext(
                    message_text=message.content,
                    intent=route_result.intent,
                    customer=customer,
                    products=products,
                    conversation_history=conversation_history,
                )
                reply = await self.fast_reply.handle(context)

            elif route_result.track == "negotiation":
                # Negotiation Track
                negotiation = await self.memory.get_or_create_negotiation(
                    account_id=account_id,
                    conversation_id=message.conversation_id,
                    product_id=products[0].id if products else None,
                )

                context = NegContext(
                    message_text=message.content,
                    conversation_id=message.conversation_id,
                    customer=customer,
                    products=products,
                    conversation_history=conversation_history,
                    account_strategy=slot.negotiation_strategy or "gentle",
                )
                reply = await self.negotiation.handle(context, negotiation)

                # 更新议价记录
                if reply.counter_price:
                    # 从消息中提取买家出价
                    import re
                    offered = None
                    for pattern in [r"(\d+(?:\.\d+)?)\s*元", r"(\d+(?:\.\d+)?)\s*块", r"(\d+)"]:
                        match = re.search(pattern, message.content)
                        if match:
                            try:
                                offered = float(match.group(1))
                                break
                            except ValueError:
                                continue
                    await self.memory.update_negotiation(
                        negotiation_id=negotiation.id,
                        offered_price=offered,
                        counter_price=reply.counter_price,
                    )

            elif route_result.track == "deep":
                # Deep Track — 投诉/售后：先用 AI 安抚，再通知卖家
                soothing_text = await self._generate_deep_reply(
                    message=message,
                    customer=customer,
                    products=products,
                    conversation_history=conversation_history,
                    route_result=route_result,
                )
                self._create_deep_event(
                    account_id=account_id,
                    message=message,
                    route_result=route_result,
                )
                logger.info(
                    f"Deep track message: {message.conversation_id} - "
                    f"{route_result.intent}"
                )
                reply = SenderReplyResult(
                    text=soothing_text,
                    track="deep",
                    confidence=route_result.confidence,
                )

            # 6. 发送
            if reply and reply.text:
                # 动态绑定 WS send_message 回调
                if not self.sender.send_message_fn and slot and slot.ws:
                    self.sender.send_message_fn = slot.send_message

                await self.sender.send_and_record(
                    account_id=account_id,
                    reply=reply,
                    original_message=message,
                    memory=self.memory,
                )
            else:
                # LLM 失败或无回复 → 创建待处理事件，通知卖家介入
                logger.warning(
                    f"LLM回复失败（reply为空），创建待处理事件通知卖家: "
                    f"{message.conversation_id}"
                )
                self._create_llm_failed_event(
                    account_id=account_id,
                    message=message,
                    route_result=route_result,
                )

            # 7. 更新客户画像
            await self.memory.update_after_message(customer.id)

            processing_time = (time.time() - start) * 1000
            logger.info(
                f"Processed: {message.conversation_id} - "
                f"{route_result.intent} → {reply.track if reply else 'none'} "
                f"in {processing_time:.0f}ms"
            )

        except Exception as e:
            logger.error(f"Pipeline processing error: {e}")
            import traceback
            traceback.print_exc()

    def _create_llm_failed_event(
        self,
        account_id: str,
        message: XianyuMessage,
        route_result: IntentResult,
    ) -> None:
        """LLM 回复失败时创建待处理事件，通知卖家手动回复"""
        import json
        from uuid import uuid4
        from sqlalchemy.orm import Session

        with Session(self.db_engine) as db:
            event = PendingEvent(
                id=str(uuid4()),
                account_id=account_id,
                event_type="llm_failed",
                payload=json.dumps({
                    "conversation_id": message.conversation_id,
                    "peer_user_id": message.peer_user_id,
                    "content": message.content,
                    "intent": route_result.intent,
                    "reason": "LLM调用失败，自动回复已跳过",
                    "created_at": message.created_at,
                }, ensure_ascii=False),
                status="pending",
            )
            db.add(event)
            db.commit()
        logger.info(f"LLM失败事件已创建: {message.conversation_id}")

    def _create_manual_event(self, account_id: str, message: XianyuMessage) -> None:
        """创建手动接管事件"""
        import json
        from uuid import uuid4
        from sqlalchemy.orm import Session

        with Session(self.db_engine) as db:
            event = PendingEvent(
                id=str(uuid4()),
                account_id=account_id,
                event_type="manual_message",
                payload=json.dumps({
                    "conversation_id": message.conversation_id,
                    "peer_user_id": message.peer_user_id,
                    "content": message.content,
                    "created_at": message.created_at,
                }, ensure_ascii=False),
                status="pending",
            )
            db.add(event)
            db.commit()

    async def _generate_deep_reply(
        self,
        message: XianyuMessage,
        customer: CustomerProfile,
        products: list[ProductKnowledge],
        conversation_history: list[dict],
        route_result: IntentResult,
    ) -> str:
        """Deep Track 生成安抚回复"""
        from pathlib import Path

        prompts_dir = Path(__file__).parent.parent / "llm" / "prompts"
        template_path = prompts_dir / "complaint.txt"

        if template_path.exists():
            template = template_path.read_text(encoding="utf-8")
        else:
            template = (
                "你是闲鱼卖家，收到买家投诉。态度诚恳地回复，先安抚情绪，简短（2-3句）。\n"
                "买家消息：{buyer_message}\n\n请直接给出回复："
            )

        # 对话历史
        history_text = ""
        if conversation_history:
            for msg in conversation_history[-5:]:
                direction_str = "买家" if msg["direction"] == "inbound" else "卖家"
                history_text += f"{direction_str}: {msg['content']}\n"

        product = products[0] if products else None

        prompt = template.format(
            product_title=product.title if product else "商品",
            product_price=product.price if product else "待议",
            customer_nickname=customer.nickname or "朋友",
            conversation_history=history_text if history_text else "（无历史消息）",
            buyer_message=message.content,
        )

        try:
            reply = await self.llm.generate_fast(
                [{"role": "user", "content": prompt}],
                max_tokens=200,
                timeout=8,
            )
            return reply.strip()
        except Exception as e:
            logger.error(f"Deep reply generation failed: {e}")
            return ""  # 返回空字符串，Pipeline 会创建待处理事件

    def _create_deep_event(
        self,
        account_id: str,
        message: XianyuMessage,
        route_result: IntentResult,
    ) -> None:
        """创建 Deep Track 事件"""
        import json
        from uuid import uuid4
        from sqlalchemy.orm import Session

        with Session(self.db_engine) as db:
            event = PendingEvent(
                id=str(uuid4()),
                account_id=account_id,
                event_type="deep_message",
                payload=json.dumps({
                    "conversation_id": message.conversation_id,
                    "peer_user_id": message.peer_user_id,
                    "content": message.content,
                    "intent": route_result.intent,
                    "created_at": message.created_at,
                }, ensure_ascii=False),
                status="pending",
            )
            db.add(event)
            db.commit()

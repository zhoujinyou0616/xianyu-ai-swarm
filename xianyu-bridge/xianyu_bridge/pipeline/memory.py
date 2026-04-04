"""
Memory - 客户画像和商品知识

从数据库查询客户画像、商品知识、最近消息。
"""

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from loguru import logger
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from ..db import Customer, Message, Product, Negotiation


@dataclass
class CustomerProfile:
    """客户画像"""

    id: str
    xianyu_user_id: str
    nickname: str | None
    tags: list[str]
    message_count: int
    purchase_count: int
    total_spent: float
    risk_level: str
    notes: str | None


@dataclass
class ProductKnowledge:
    """商品知识"""

    id: str
    title: str
    price: float | None
    cost_price: float | None
    description: str | None
    knowledge: str | None  # 商品知识 FAQ


class MemoryHandler:
    """
    记忆处理器

    从数据库查询客户画像、商品知识、最近消息。
    """

    def __init__(self, db_engine: create_engine):
        """
        初始化记忆处理器

        Args:
            db_engine: 数据库引擎
        """
        self.db_engine = db_engine

    async def get_or_create_customer(
        self,
        account_id: str,
        xianyu_user_id: str,
    ) -> CustomerProfile:
        """
        获取或创建客户画像

        Args:
            account_id: 账号 ID
            xianyu_user_id: 闲鱼用户 ID

        Returns:
            CustomerProfile: 客户画像
        """
        with Session(self.db_engine) as db:
            customer = db.query(Customer).filter_by(
                account_id=account_id,
                xianyu_user_id=xianyu_user_id,
            ).first()

            if not customer:
                # 创建新客户
                customer = Customer(
                    account_id=account_id,
                    xianyu_user_id=xianyu_user_id,
                    nickname=None,
                    tags="[]",
                    message_count=0,
                    purchase_count=0,
                    total_spent=0.0,
                    risk_level="LOW",
                    notes=None,
                )
                db.add(customer)
                db.commit()
                logger.info(f"Created new customer: {xianyu_user_id}")

            # 解析 tags
            try:
                tags = json.loads(customer.tags) if isinstance(customer.tags, str) else []
            except json.JSONDecodeError:
                tags = []

            return CustomerProfile(
                id=customer.id,
                xianyu_user_id=customer.xianyu_user_id,
                nickname=customer.nickname,
                tags=tags,
                message_count=customer.message_count,
                purchase_count=customer.purchase_count,
                total_spent=customer.total_spent,
                risk_level=customer.risk_level,
                notes=customer.notes,
            )

    async def get_relevant_products(
        self,
        account_id: str,
        query_text: str | None = None,
        conversation_id: str | None = None,
        limit: int = 3,
    ) -> list[ProductKnowledge]:
        """
        获取相关商品

        优先级：
        1. 按标题模糊匹配 query_text
        2. 从对话历史中匹配已讨论的商品
        3. 如果都匹配不到，返回账号下所有活跃商品
        """
        with Session(self.db_engine) as db:
            products = []

            # 尝试按 query_text 匹配
            if query_text:
                matched = (
                    db.query(Product)
                    .filter_by(account_id=account_id, status="active")
                    .filter(Product.title.ilike(f"%{query_text}%"))
                    .limit(limit)
                    .all()
                )
                products = matched

            # 匹配不到 → 尝试从对话历史中的商品名匹配
            if not products and conversation_id:
                history = await self.get_conversation_history(
                    account_id=account_id,
                    conversation_id=conversation_id,
                    limit=20,
                )
                all_products = (
                    db.query(Product)
                    .filter_by(account_id=account_id, status="active")
                    .all()
                )
                for p in all_products:
                    # 检查历史消息中是否提到过这个商品
                    for msg in history:
                        content = msg.get("content", "")
                        # 用商品标题的关键词匹配
                        title_words = [w for w in p.title if len(w) > 1][:5]
                        if any(w in content for w in title_words):
                            products.append(p)
                            break
                    if len(products) >= limit:
                        break

            # 仍然匹配不到 → 返回价格最密集区间的商品（避免返回不相关类型）
            if not products:
                all_products = (
                    db.query(Product)
                    .filter_by(account_id=account_id, status="active")
                    .all()
                )
                # 排除没有价格的商品
                priced = [p for p in all_products if p.price]
                if priced:
                    priced.sort(key=lambda p: p.price)
                    # 按百元区间分组，取最多商品的那组
                    from collections import defaultdict
                    price_groups: dict[int, list] = defaultdict(list)
                    for p in priced:
                        bracket = int(p.price // 100)
                        price_groups[bracket].append(p)
                    biggest = max(price_groups.values(), key=len)
                    products = biggest[:limit]
                # 兜底
                if not products:
                    products = [p for p in all_products if p.price][:limit]

            return [
                ProductKnowledge(
                    id=p.id,
                    title=p.title,
                    price=p.price,
                    cost_price=p.cost_price,
                    description=p.description,
                    knowledge=p.knowledge,
                )
                for p in products
            ]

    async def get_conversation_history(
        self,
        account_id: str,
        conversation_id: str,
        limit: int = 10,
    ) -> list[dict]:
        """
        获取对话历史

        Args:
            account_id: 账号 ID
            conversation_id: 会话 ID
            limit: 返回数量

        Returns:
            list[dict]: 消息列表
        """
        with Session(self.db_engine) as db:
            messages = (
                db.query(Message)
                .filter_by(
                    account_id=account_id,
                    conversation_id=conversation_id,
                )
                .order_by(Message.created_at.desc())
                .limit(limit)
                .all()
            )

            # 反转顺序（从早到晚）
            messages.reverse()

            return [
                {
                    "direction": m.direction,
                    "content": m.content,
                    "created_at": m.created_at,
                    "sender_type": m.sender_type,
                }
                for m in messages
            ]

    async def update_after_message(
        self,
        customer_id: str,
    ) -> None:
        """
        收到消息后更新客户画像

        Args:
            customer_id: 客户 ID
        """
        with Session(self.db_engine) as db:
            customer = db.query(Customer).filter_by(id=customer_id).first()
            if not customer:
                return

            # 更新消息计数
            customer.message_count += 1
            customer.last_message_at = datetime.now(timezone.utc)

            db.commit()

    async def record_message(
        self,
        account_id: str,
        conversation_id: str,
        peer_user_id: str,
        content: str,
        direction: str,
        sender_type: str,
        intent: str | None = None,
        processing_track: str | None = None,
        ai_confidence: float | None = None,
        processing_time_ms: int | None = None,
    ) -> str:
        """
        记录消息到数据库

        Args:
            account_id: 账号 ID
            conversation_id: 会话 ID
            peer_user_id: 对方用户 ID
            content: 消息内容
            direction: 消息方向（inbound/outbound）
            sender_type: 发送者类型（customer/ai/manual）
            intent: 意图
            processing_track: 处理轨道
            ai_confidence: AI 置信度
            processing_time_ms: 处理时间（毫秒）

        Returns:
            str: 消息 ID
        """
        with Session(self.db_engine) as db:
            message = Message(
                account_id=account_id,
                conversation_id=conversation_id,
                peer_user_id=peer_user_id,
                direction=direction,
                content=content,
                sender_type=sender_type,
                intent=intent,
                processing_track=processing_track,
                ai_confidence=ai_confidence,
                processing_time_ms=processing_time_ms,
            )
            db.add(message)
            db.commit()

            logger.debug(
                f"Recorded message: {conversation_id} - {direction} - {sender_type}"
            )

            return message.id

    async def get_or_create_negotiation(
        self,
        account_id: str,
        conversation_id: str,
        product_id: str | None,
    ) -> Negotiation:
        """
        获取或创建议价记录

        Args:
            account_id: 账号 ID
            conversation_id: 会话 ID
            product_id: 商品 ID

        Returns:
            Negotiation: 议价记录
        """
        with Session(self.db_engine) as db:
            negotiation = db.query(Negotiation).filter_by(
                account_id=account_id,
                conversation_id=conversation_id,
                result="ongoing",
            ).first()

            if not negotiation:
                negotiation = Negotiation(
                    account_id=account_id,
                    conversation_id=conversation_id,
                    product_id=product_id,
                    round_number=1,
                    result="ongoing",
                )
                db.add(negotiation)
                db.commit()

            return negotiation

    async def update_negotiation(
        self,
        negotiation_id: str,
        offered_price: float | None,
        counter_price: float | None,
        result: str = "ongoing",
    ) -> None:
        """
        更新议价记录

        Args:
            negotiation_id: 议价记录 ID
            offered_price: 客户出价
            counter_price: 我方反报价
            result: 结果
        """
        with Session(self.db_engine) as db:
            negotiation = db.query(Negotiation).filter_by(id=negotiation_id).first()
            if not negotiation:
                return

            negotiation.offered_price = offered_price
            negotiation.counter_price = counter_price
            negotiation.result = result

            if result == "ongoing":
                negotiation.round_number += 1

            db.commit()

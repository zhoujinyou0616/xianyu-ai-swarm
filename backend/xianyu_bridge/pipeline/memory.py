"""
Memory - 客户画像和商品知识

从数据库查询客户画像、商品知识、最近消息。
"""

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from loguru import logger
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from ..db import (
    Customer,
    CustomerTransaction,
    Message,
    Negotiation,
    NegotiationRound,
    Product,
    Setting,
)
from ..negotiation import (
    DEFAULT_NEGOTIATION_RULES,
    NEGOTIATION_RULES_SETTING_KEY,
    NegotiationRulesConfig,
)

CONVERSATION_AI_PAUSE_PREFIX = "conversation_ai_pause"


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

    @staticmethod
    def _conversation_ai_pause_key(account_id: str, conversation_id: str) -> str:
        return f"{CONVERSATION_AI_PAUSE_PREFIX}:{account_id}:{conversation_id}"

    @staticmethod
    def _load_tags(raw_tags: str | list[str] | None) -> list[str]:
        if raw_tags is None:
            return []
        if isinstance(raw_tags, list):
            values = raw_tags
        elif isinstance(raw_tags, str):
            text = raw_tags.strip()
            if not text:
                return []
            if text.startswith("["):
                try:
                    values = json.loads(text)
                except json.JSONDecodeError:
                    values = text.split(",")
            else:
                values = text.split(",")
        else:
            values = []

        normalized: list[str] = []
        seen: set[str] = set()
        for item in values:
            clean = str(item or "").strip()
            if not clean:
                continue
            key = clean.lower()
            if key in seen:
                continue
            seen.add(key)
            normalized.append(clean)
        return normalized

    @classmethod
    def _dump_tags(cls, raw_tags: str | list[str] | None) -> str:
        return json.dumps(cls._load_tags(raw_tags), ensure_ascii=False)

    @staticmethod
    def _canonicalize_negotiation_rules(payload: dict | None) -> dict:
        return NegotiationRulesConfig.from_dict(payload or DEFAULT_NEGOTIATION_RULES).to_dict()

    async def pause_conversation_ai(
        self,
        *,
        account_id: str,
        conversation_id: str,
        duration_minutes: float = 5,
        source: str = "manual_reply",
    ) -> dict[str, str]:
        """Pause AI auto replies for a specific conversation."""
        pause_until = datetime.now(timezone.utc) + timedelta(minutes=duration_minutes)
        payload = {
            "account_id": account_id,
            "conversation_id": conversation_id,
            "source": source,
            "pause_until": pause_until.isoformat(),
        }
        key = self._conversation_ai_pause_key(account_id, conversation_id)

        with Session(self.db_engine) as db:
            setting = db.query(Setting).filter_by(key=key).first()
            raw_value = json.dumps(payload, ensure_ascii=False)
            if not setting:
                setting = Setting(key=key, value=raw_value)
                db.add(setting)
            else:
                setting.value = raw_value
                setting.updated_at = datetime.now(timezone.utc)
            db.commit()

        return payload

    async def get_conversation_ai_pause(
        self,
        *,
        account_id: str,
        conversation_id: str,
    ) -> dict | None:
        """Get active AI pause info for a conversation, auto-clearing expired entries."""
        key = self._conversation_ai_pause_key(account_id, conversation_id)

        with Session(self.db_engine) as db:
            setting = db.query(Setting).filter_by(key=key).first()
            if not setting or not setting.value:
                return None

            try:
                payload = json.loads(setting.value)
            except json.JSONDecodeError:
                db.delete(setting)
                db.commit()
                return None

            pause_until_raw = str(payload.get("pause_until") or "").strip()
            if not pause_until_raw:
                db.delete(setting)
                db.commit()
                return None

            try:
                pause_until = datetime.fromisoformat(pause_until_raw)
            except ValueError:
                db.delete(setting)
                db.commit()
                return None

            if pause_until.tzinfo is None:
                pause_until = pause_until.replace(tzinfo=timezone.utc)

            if pause_until <= datetime.now(timezone.utc):
                db.delete(setting)
                db.commit()
                return None

            payload["pause_until"] = pause_until.isoformat()
            return payload

    async def clear_conversation_ai_pause(
        self,
        *,
        account_id: str,
        conversation_id: str,
    ) -> None:
        key = self._conversation_ai_pause_key(account_id, conversation_id)
        with Session(self.db_engine) as db:
            setting = db.query(Setting).filter_by(key=key).first()
            if setting:
                db.delete(setting)
                db.commit()

    async def get_or_create_customer(
        self,
        account_id: str,
        xianyu_user_id: str,
        nickname: str | None = None,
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
                    nickname=(nickname or "").strip() or None,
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
            elif nickname and nickname.strip() and customer.nickname != nickname.strip():
                customer.nickname = nickname.strip()
                db.commit()

            # 解析 tags
            tags = self._load_tags(customer.tags)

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

    async def get_customer_profile_by_id(self, customer_id: str) -> CustomerProfile | None:
        with Session(self.db_engine) as db:
            customer = db.query(Customer).filter_by(id=customer_id).first()
            if not customer:
                return None
            return CustomerProfile(
                id=customer.id,
                xianyu_user_id=customer.xianyu_user_id,
                nickname=customer.nickname,
                tags=self._load_tags(customer.tags),
                message_count=customer.message_count,
                purchase_count=customer.purchase_count,
                total_spent=customer.total_spent,
                risk_level=customer.risk_level,
                notes=customer.notes,
            )

    async def get_product_by_item_id(
        self,
        account_id: str,
        item_id: str,
    ) -> list[ProductKnowledge]:
        """
        通过闲鱼商品 ID (item_id) 精确匹配商品

        Args:
            account_id: 账号 ID
            item_id: 闲鱼商品 ID

        Returns:
            list[ProductKnowledge]: 匹配的商品列表
        """
        with Session(self.db_engine) as db:
            product = (
                db.query(Product)
                .filter_by(account_id=account_id, status="active", item_id=item_id)
                .first()
            )
            if product:
                return [
                    ProductKnowledge(
                        id=product.id,
                        title=product.title,
                        price=product.price,
                        cost_price=product.cost_price,
                        description=product.description,
                        knowledge=product.knowledge,
                    )
                ]
            return []

    async def get_product_by_id(
        self,
        account_id: str,
        product_id: str,
    ) -> list[ProductKnowledge]:
        """通过内部 product_id 获取商品。"""
        with Session(self.db_engine) as db:
            product = (
                db.query(Product)
                .filter_by(account_id=account_id, id=product_id, status="active")
                .first()
            )
            if not product:
                return []
            return [
                ProductKnowledge(
                    id=product.id,
                    title=product.title,
                    price=product.price,
                    cost_price=product.cost_price,
                    description=product.description,
                    knowledge=product.knowledge,
                )
            ]

    async def get_latest_conversation_item_id(
        self,
        account_id: str,
        conversation_id: str,
        window_hours: int = 24,
    ) -> str | None:
        """Reuse the latest persisted item_id from the same conversation."""
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=window_hours)

        with Session(self.db_engine) as db:
            latest_message = (
                db.query(Message)
                .filter_by(
                    account_id=account_id,
                    conversation_id=conversation_id,
                )
                .filter(Message.created_at >= cutoff)
                .filter(Message.item_id.isnot(None))
                .filter(Message.item_id != "")
                .order_by(Message.created_at.desc())
                .first()
            )
            if not latest_message or not latest_message.item_id:
                return None
            return str(latest_message.item_id).strip()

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

            # 匹配不到 → 尝试从对话历史中提取价格来匹配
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

                # Step 1: 从对话历史中提取价格数字，匹配对应价格的商品
                import re
                mentioned_prices = set()
                for msg in history:
                    content = msg.get("content", "")
                    for pattern in [r"(\d+)\s*元", r"(\d+)\s*块"]:
                        for m in re.finditer(pattern, content):
                            try:
                                mentioned_prices.add(float(m.group(1)))
                            except ValueError:
                                pass

                if mentioned_prices:
                    for p in all_products:
                        if p.price and any(abs(p.price - mp) < 10 for mp in mentioned_prices):
                            products.append(p)
                        if len(products) >= limit:
                            break

                # Step 2: 如果价格匹配不到，用商品标题关键词匹配历史消息
                if not products:
                    for p in all_products:
                        title_words = self._extract_title_keywords(p.title)
                        for msg in history:
                            content = msg.get("content", "")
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

    @staticmethod
    def _extract_title_keywords(title: str | None) -> list[str]:
        """Extract coarse keywords from mixed Chinese and ASCII titles."""
        if not title:
            return []

        keywords: list[str] = []
        seen: set[str] = set()
        for token in re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]+", title):
            if re.fullmatch(r"[A-Za-z0-9]+", token):
                candidate = token.strip()
                key = candidate.lower()
                if len(candidate) >= 2 and key not in seen:
                    seen.add(key)
                    keywords.append(candidate)
                continue

            candidate = token.strip()
            if len(candidate) >= 2 and candidate not in seen:
                seen.add(candidate)
                keywords.append(candidate)

            # Chinese titles rarely contain spaces; add a few bigrams as hints.
            for idx in range(min(len(candidate) - 1, 4)):
                chunk = candidate[idx : idx + 2]
                if len(chunk) == 2 and chunk not in seen:
                    seen.add(chunk)
                    keywords.append(chunk)

        return keywords[:8]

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
        item_id: str | None = None,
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
                item_id=item_id,
            )
            db.add(message)
            db.commit()

            logger.debug(
                f"Recorded message: {conversation_id} - {direction} - {sender_type}"
            )

            return message.id

    async def record_customer_transaction(
        self,
        *,
        customer_id: str,
        amount: float,
        conversation_id: str | None = None,
        item_id: str | None = None,
        note: str | None = None,
        occurred_at: datetime | None = None,
        source: str = "manual_panel",
    ) -> dict:
        if amount <= 0:
            raise ValueError("amount must be greater than 0")

        with Session(self.db_engine) as db:
            customer = db.query(Customer).filter_by(id=customer_id).first()
            if not customer:
                raise ValueError("customer not found")

            transaction = CustomerTransaction(
                account_id=customer.account_id,
                customer_id=customer.id,
                conversation_id=(conversation_id or "").strip() or None,
                item_id=(item_id or "").strip() or None,
                amount=round(float(amount), 2),
                note=(note or "").strip() or None,
                occurred_at=occurred_at or datetime.now(timezone.utc),
                source=(source or "manual_panel").strip() or "manual_panel",
            )
            db.add(transaction)

            customer.purchase_count += 1
            customer.total_spent = round(float(customer.total_spent or 0.0) + transaction.amount, 2)

            db.commit()
            db.refresh(transaction)

            return {
                "transaction_id": transaction.id,
                "customer_id": customer.id,
                "account_id": customer.account_id,
                "purchase_count": customer.purchase_count,
                "total_spent": customer.total_spent,
                "amount": transaction.amount,
                "occurred_at": transaction.occurred_at.isoformat() if transaction.occurred_at else None,
                "conversation_id": transaction.conversation_id,
                "item_id": transaction.item_id,
                "source": transaction.source,
                "note": transaction.note,
            }

    async def list_customer_transactions(
        self,
        *,
        customer_id: str,
        limit: int = 20,
    ) -> list[dict]:
        with Session(self.db_engine) as db:
            records = (
                db.query(CustomerTransaction)
                .filter_by(customer_id=customer_id)
                .order_by(CustomerTransaction.occurred_at.desc(), CustomerTransaction.created_at.desc())
                .limit(limit)
                .all()
            )
            return [
                {
                    "id": record.id,
                    "account_id": record.account_id,
                    "customer_id": record.customer_id,
                    "conversation_id": record.conversation_id,
                    "item_id": record.item_id,
                    "amount": record.amount,
                    "currency": record.currency,
                    "source": record.source,
                    "note": record.note,
                    "occurred_at": record.occurred_at.isoformat() if record.occurred_at else None,
                    "created_at": record.created_at.isoformat() if record.created_at else None,
                }
                for record in records
            ]

    async def get_negotiation_rules(self) -> dict:
        """读取议价规则配置。"""
        with Session(self.db_engine) as db:
            setting = db.query(Setting).filter_by(key=NEGOTIATION_RULES_SETTING_KEY).first()
            if not setting or not setting.value:
                return self._canonicalize_negotiation_rules(None)
            try:
                raw_payload = json.loads(setting.value)
            except json.JSONDecodeError:
                logger.warning("Invalid negotiation rules JSON, falling back to defaults")
                normalized = self._canonicalize_negotiation_rules(None)
                if setting:
                    setting.value = json.dumps(normalized, ensure_ascii=False)
                    setting.updated_at = datetime.now(timezone.utc)
                    db.commit()
                return normalized

            normalized = self._canonicalize_negotiation_rules(raw_payload)
            if raw_payload != normalized:
                setting.value = json.dumps(normalized, ensure_ascii=False)
                setting.updated_at = datetime.now(timezone.utc)
                db.commit()
            return normalized

    async def save_negotiation_rules(self, payload: dict) -> dict:
        """保存议价规则配置。"""
        normalized = self._canonicalize_negotiation_rules(payload)
        with Session(self.db_engine) as db:
            setting = db.query(Setting).filter_by(key=NEGOTIATION_RULES_SETTING_KEY).first()
            raw_value = json.dumps(normalized, ensure_ascii=False)
            if not setting:
                setting = Setting(key=NEGOTIATION_RULES_SETTING_KEY, value=raw_value)
                db.add(setting)
            else:
                setting.value = raw_value
                setting.updated_at = datetime.now(timezone.utc)
            db.commit()
        return normalized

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
                db.refresh(negotiation)

            return {
                "id": negotiation.id,
                "account_id": negotiation.account_id,
                "conversation_id": negotiation.conversation_id,
                "product_id": negotiation.product_id,
                "round_number": negotiation.round_number,
                "result": negotiation.result,
            }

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

    async def get_current_negotiation_round(
        self,
        account_id: str,
        conversation_id: str,
        product_id: str | None,
        window_hours: int = 24,
    ) -> int:
        """获取当前会话商品的已推进议价轮次。"""
        if not product_id:
            return 0

        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=window_hours)

        with Session(self.db_engine) as db:
            latest_round = (
                db.query(NegotiationRound)
                .filter_by(
                    account_id=account_id,
                    conversation_id=conversation_id,
                    product_id=product_id,
                )
                .filter(NegotiationRound.created_at >= cutoff)
                .order_by(NegotiationRound.round_number.desc())
                .first()
            )
            return latest_round.round_number if latest_round else 0

    async def get_latest_negotiation_round(
        self,
        account_id: str,
        conversation_id: str,
        window_hours: int = 24,
    ) -> dict | None:
        """Return the latest persisted negotiation round for a conversation."""
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=window_hours)

        with Session(self.db_engine) as db:
            latest_round = (
                db.query(NegotiationRound)
                .filter_by(
                    account_id=account_id,
                    conversation_id=conversation_id,
                )
                .filter(NegotiationRound.created_at >= cutoff)
                .order_by(
                    NegotiationRound.created_at.desc(),
                    NegotiationRound.round_number.desc(),
                )
                .first()
            )
            if not latest_round:
                return None

            return {
                "id": latest_round.id,
                "account_id": latest_round.account_id,
                "conversation_id": latest_round.conversation_id,
                "product_id": latest_round.product_id,
                "round_number": latest_round.round_number,
                "buyer_message": latest_round.buyer_message,
                "bargain_type": latest_round.bargain_type,
                "buyer_offer_price": latest_round.buyer_offer_price,
                "is_bargain": bool(latest_round.is_bargain),
                "listing_price": latest_round.listing_price,
                "rule_action": latest_round.rule_action,
                "allowed_discount_pct": latest_round.allowed_discount_pct,
                "allowed_discount_amount": latest_round.allowed_discount_amount,
                "reply_content": latest_round.reply_content,
                "reply_source": latest_round.reply_source,
                "created_at": latest_round.created_at,
            }

    async def list_negotiation_rounds(
        self,
        account_id: str,
        conversation_id: str,
        product_id: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        """列出议价轮次明细。"""
        with Session(self.db_engine) as db:
            query = db.query(NegotiationRound).filter_by(
                account_id=account_id,
                conversation_id=conversation_id,
            )
            if product_id:
                query = query.filter_by(product_id=product_id)
            rounds = query.order_by(NegotiationRound.round_number.asc()).limit(limit).all()
            return [
                {
                    "id": item.id,
                    "account_id": item.account_id,
                    "conversation_id": item.conversation_id,
                    "product_id": item.product_id,
                    "round_number": item.round_number,
                    "buyer_message": item.buyer_message,
                    "bargain_type": item.bargain_type,
                    "buyer_offer_price": item.buyer_offer_price,
                    "is_bargain": bool(item.is_bargain),
                    "listing_price": item.listing_price,
                    "rule_action": item.rule_action,
                    "allowed_discount_pct": item.allowed_discount_pct,
                    "allowed_discount_amount": item.allowed_discount_amount,
                    "reply_content": item.reply_content,
                    "reply_source": item.reply_source,
                    "created_at": item.created_at,
                }
                for item in rounds
            ]

    async def record_negotiation_round(
        self,
        *,
        account_id: str,
        conversation_id: str,
        product_id: str,
        round_number: int,
        buyer_message: str,
        bargain_type: str,
        buyer_offer_price: float | None,
        is_bargain: bool,
        listing_price: float | None,
        rule_action: str | None,
        allowed_discount_pct: float | None,
        allowed_discount_amount: float | None,
        reply_content: str | None,
        reply_source: str | None,
    ) -> str:
        """记录单轮议价明细并同步更新 summary 表。"""
        with Session(self.db_engine) as db:
            item = (
                db.query(NegotiationRound)
                .filter_by(
                    account_id=account_id,
                    conversation_id=conversation_id,
                    product_id=product_id,
                    round_number=round_number,
                )
                .first()
            )
            if not item:
                item = NegotiationRound(
                    account_id=account_id,
                    conversation_id=conversation_id,
                    product_id=product_id,
                    round_number=round_number,
                    buyer_message=buyer_message,
                    bargain_type=bargain_type,
                    buyer_offer_price=buyer_offer_price,
                    is_bargain=1 if is_bargain else 0,
                    listing_price=listing_price,
                    rule_action=rule_action,
                    allowed_discount_pct=allowed_discount_pct,
                    allowed_discount_amount=allowed_discount_amount,
                    reply_content=reply_content,
                    reply_source=reply_source,
                )
                db.add(item)
            else:
                item.buyer_message = buyer_message
                item.bargain_type = bargain_type
                item.buyer_offer_price = buyer_offer_price
                item.is_bargain = 1 if is_bargain else 0
                item.listing_price = listing_price
                item.rule_action = rule_action
                item.allowed_discount_pct = allowed_discount_pct
                item.allowed_discount_amount = allowed_discount_amount
                item.reply_content = reply_content
                item.reply_source = reply_source

            negotiation = (
                db.query(Negotiation)
                .filter_by(
                    account_id=account_id,
                    conversation_id=conversation_id,
                    product_id=product_id,
                    result="ongoing",
                )
                .first()
            )
            if not negotiation:
                negotiation = Negotiation(
                    account_id=account_id,
                    conversation_id=conversation_id,
                    product_id=product_id,
                    round_number=round_number,
                    base_price=listing_price,
                    offered_price=buyer_offer_price,
                    counter_price=None,
                    strategy=rule_action,
                    result="ongoing",
                )
                db.add(negotiation)
            else:
                negotiation.round_number = round_number
                negotiation.base_price = listing_price
                negotiation.offered_price = buyer_offer_price
                negotiation.strategy = rule_action

            db.commit()
            db.refresh(item)
            return item.id

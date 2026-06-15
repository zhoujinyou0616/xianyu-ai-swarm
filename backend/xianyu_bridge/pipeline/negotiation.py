"""
Negotiation handler backed by explicit rules instead of free-form LLM control.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from ..config import get_settings
from ..llm.provider import LLMProvider
from ..negotiation import BargainIntentResult, NegotiationDecision
from .memory import CustomerProfile, ProductKnowledge
from .sanitizer import sanitize_reply


@dataclass
class MessageContext:
    """Negotiation message context."""

    message_text: str
    conversation_id: str
    customer: CustomerProfile
    products: list[ProductKnowledge]
    conversation_history: list[dict]
    bargain_result: BargainIntentResult
    decision: NegotiationDecision
    product_locked: bool = False


@dataclass
class ReplyResult:
    """Reply produced by the negotiation handler."""

    text: str
    track: str
    confidence: float
    negotiation_round: int | None = None
    counter_price: float | None = None
    processing_time_ms: int | None = None
    reply_source: str = "fallback"


class NegotiationHandler:
    """Rule-aware negotiation reply generator."""

    PRICE_PATTERN = re.compile(r"(?<!\d)(\d{2,6}(?:\.\d{1,2})?)(?=\s*(?:元|块|w|万)?(?:\b|$))")
    ACCEPTANCE_CUES = (
        "可以的",
        "可以哈",
        "就这个价",
        "就按这个",
        "成交",
        "直接拍",
        "没问题",
        "行，就",
    )

    def __init__(self, llm: LLMProvider, prompts_dir: Path | None = None):
        self.llm = llm
        self.prompts_dir = prompts_dir or Path(__file__).parent.parent / "llm" / "prompts"
        self.max_rounds = get_settings().max_negotiation_rounds

    def _load_prompt_template(self, template_name: str) -> str:
        template_path = self.prompts_dir / f"{template_name}.txt"
        if template_path.exists():
            return template_path.read_text(encoding="utf-8")
        return ""

    async def handle(self, context: MessageContext) -> ReplyResult:
        """Generate a negotiation reply under explicit decision constraints."""
        start = time.time()
        decision = context.decision

        if not context.product_locked:
            return ReplyResult(
                text="您说的是哪件商品呀？我确认到具体商品后给您一个准价。",
                track="fast",
                confidence=0.72,
                processing_time_ms=int((time.time() - start) * 1000),
                reply_source="rule",
            )

        if not context.products:
            return ReplyResult(
                text="你说的是哪件商品呀？我确认下再给你一个准价。",
                track="fast",
                confidence=0.65,
                processing_time_ms=int((time.time() - start) * 1000),
                reply_source="fallback",
            )

        product = self._select_product(context.products)
        if product.price in (None, 0):
            return ReplyResult(
                text="这件商品我先帮你确认下价格，稍等我一下。",
                track="fast",
                confidence=0.60,
                processing_time_ms=int((time.time() - start) * 1000),
                reply_source="fallback",
            )

        if decision.action == "accept_offer":
            offer = int(decision.suggested_price or decision.buyer_offer_price or 0)
            return ReplyResult(
                text=f"可以的，{offer} 元我这边能给，您直接拍就行。",
                track="negotiation",
                confidence=0.96,
                negotiation_round=decision.current_round,
                counter_price=decision.suggested_price,
                processing_time_ms=int((time.time() - start) * 1000),
                reply_source="rule",
            )

        if decision.action == "reject":
            floor_price = int(decision.floor_price or product.price or 0)
            return ReplyResult(
                text=f"这个就真到位了，最低 {floor_price} 元，不能再少啦。",
                track="negotiation",
                confidence=0.93,
                negotiation_round=decision.current_round,
                counter_price=decision.floor_price,
                processing_time_ms=int((time.time() - start) * 1000),
                reply_source="rule",
            )

        try:
            prompt = self._build_prompt(context=context, product=product)
            reply = await self.llm.generate_deep(
                [{"role": "user", "content": prompt}],
                max_tokens=300,
                timeout=15,
            )
            if self._reply_violates_pricing_guard(
                reply_text=reply,
                context=context,
                product=product,
            ):
                logger.warning(
                    "Negotiation reply hit pricing guard, fallback applied: {} / {}",
                    context.conversation_id,
                    reply,
                )
                raise ValueError("reply_pricing_guard_triggered")

            sanitized = sanitize_reply(reply)
            if not sanitized.clean:
                logger.warning(
                    "Negotiation reply blocked by sanitizer (reason={}): {}",
                    sanitized.reason,
                    context.conversation_id,
                )
                raise ValueError("reply_leak_detected")
            return ReplyResult(
                text=reply.strip(),
                track="negotiation",
                confidence=0.86,
                negotiation_round=decision.current_round,
                counter_price=decision.suggested_price,
                processing_time_ms=int((time.time() - start) * 1000),
                reply_source="llm",
            )
        except Exception as exc:
            logger.error(f"Negotiation LLM error: {exc}")
            fallback = self._build_fallback_reply(context=context, product=product)
            return ReplyResult(
                text=fallback,
                track="negotiation",
                confidence=0.68,
                negotiation_round=decision.current_round,
                counter_price=decision.suggested_price,
                processing_time_ms=int((time.time() - start) * 1000),
                reply_source="fallback",
            )

    @staticmethod
    def _select_product(products: list[ProductKnowledge]) -> ProductKnowledge:
        return products[0]

    def _build_prompt(self, *, context: MessageContext, product: ProductKnowledge) -> str:
        template = self._load_prompt_template("negotiate")
        if not template:
            template = (
                "你是闲鱼卖家，负责处理买家的砍价。\n"
                "商品：{product_title}\n"
                "挂牌价：{listing_price} 元\n"
                "当前议价：第 {round} 轮 / 最多 {max_rounds} 轮\n"
                "本轮动作：{action}\n"
                "本轮最多优惠：{allowed_discount_pct}%（{allowed_discount_amount} 元）\n"
                "本轮建议价：{counter_price} 元\n"
                "策略说明：{reply_guidance}\n"
                "客户标签：{customer_tags}\n"
                "历史对话：\n{conversation_history}\n"
                "买家这次消息：{buyer_message}\n"
                "要求：自然像真人卖家，40-120 字，不要暴露 AI，不要超出本轮让价边界。"
            )

        history_text = self._format_history(context.conversation_history)
        tags = "、".join(context.customer.tags) if context.customer.tags else "无"
        decision = context.decision

        return template.format(
            product_title=product.title,
            listing_price=int(product.price or 0),
            floor_price=int(decision.floor_price or product.price or 0),
            round=decision.current_round,
            max_rounds=decision.max_rounds,
            offered_price=int(decision.buyer_offer_price or 0),
            counter_price=int(decision.suggested_price or product.price or 0),
            action=decision.action,
            allowed_discount_pct=decision.allowed_discount_pct,
            allowed_discount_amount=int(decision.allowed_discount_amount or 0),
            reply_guidance=decision.reply_guidance or "稳妥成交",
            customer_nickname=context.customer.nickname or "朋友",
            customer_tags=tags,
            conversation_history=history_text or "（无历史消息）",
            buyer_message=context.message_text,
        )

    @staticmethod
    def _format_history(conversation_history: list[dict]) -> str:
        lines: list[str] = []
        for msg in conversation_history[-6:]:
            direction = "买家" if msg.get("direction") == "inbound" else "卖家"
            lines.append(f"{direction}: {msg.get('content', '')}")
        return "\n".join(lines)

    @staticmethod
    def _build_fallback_reply(*, context: MessageContext, product: ProductKnowledge) -> str:
        decision = context.decision
        suggested = int(decision.suggested_price or product.price or 0)
        floor_price = int(decision.floor_price or suggested)

        if decision.action == "hold":
            return f"这件价格已经压得很实在了，{suggested} 元这边先给您保留。"
        if decision.action == "small_concession":
            return f"看您诚心要，这边可以给到 {suggested} 元，再低就比较难做了。"
        if decision.action == "floor_price":
            return f"我这边最多就到 {floor_price} 元了，已经是底线价，您觉得合适就直接拍。"
        return f"这件最低 {floor_price} 元，价格就先这样给您。"

    @classmethod
    def _extract_reply_prices(cls, reply_text: str) -> list[float]:
        prices: list[float] = []
        for match in cls.PRICE_PATTERN.finditer(reply_text or ""):
            try:
                prices.append(float(match.group(1)))
            except ValueError:
                continue
        return prices

    @classmethod
    def _contains_acceptance_cue(cls, reply_text: str) -> bool:
        text = str(reply_text or "").lower()
        return any(cue in text for cue in cls.ACCEPTANCE_CUES)

    def _reply_violates_pricing_guard(
        self,
        *,
        reply_text: str,
        context: MessageContext,
        product: ProductKnowledge,
    ) -> bool:
        decision = context.decision
        if decision.action == "accept_offer":
            return False

        min_allowed_price = float(
            decision.suggested_price
            or decision.floor_price
            or product.price
            or 0
        )
        if min_allowed_price <= 0:
            return False

        quoted_prices = self._extract_reply_prices(reply_text)
        if quoted_prices and min(quoted_prices) < round(min_allowed_price - 0.01, 2):
            return True

        buyer_offer = float(decision.buyer_offer_price or 0)
        if (
            buyer_offer > 0
            and buyer_offer < round(min_allowed_price - 0.01, 2)
            and self._contains_acceptance_cue(reply_text)
        ):
            return True

        return False

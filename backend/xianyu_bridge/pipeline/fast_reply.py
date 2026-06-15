"""
Fast Reply - Fast Track 处理器

用于普通高频消息的快速回复，同时增加必要的业务护栏，避免回复显得像泛化聊天机器人。
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from ..llm.provider import LLMProvider
from .memory import CustomerProfile, ProductKnowledge
from .sanitizer import sanitize_reply


@dataclass
class MessageContext:
    """消息上下文。"""

    message_text: str
    intent: str
    customer: CustomerProfile
    products: list[ProductKnowledge]
    conversation_history: list[dict]


@dataclass
class ReplyResult:
    """回复结果。"""

    text: str
    track: str
    confidence: float
    processing_time_ms: int | None = None


class FastReplyHandler:
    """Fast Track 处理器。"""

    TEMPLATES = {
        "greeting": [
            "在的，你直接说。",
            "在，什么情况你说。",
            "在的，有问题直接问就行。",
        ],
        "availability": [
            "还在的，可以直接拍。",
            "有的，这边还在。",
            "在售的，你看好直接拍就行。",
        ],
        "shipping": [
            "这是线上交付，不用等快递，拍下后我给你安排。",
            "这个走线上，不是实物快递，确认后我这边直接安排。",
        ],
        "quality": [
            "可以放心，有什么细节你直接问我。",
            "质量这块没问题，你关心哪一项我给你说清楚。",
        ],
        "purchase": [
            "可以，拍下后我这边马上跟进。",
            "没问题，你直接拍就行。",
        ],
    }

    LOW_VALUE_REPLIES = {
        "在的",
        "在的~",
        "嗯嗯在的，你说",
        "你说",
        "您说",
        "在的，你说",
    }

    EMOJI_RANGES = [
        (0x1F300, 0x1F5FF),
        (0x1F600, 0x1F64F),
        (0x1F680, 0x1F6FF),
        (0x1F900, 0x1F9FF),
        (0x2600, 0x27BF),
    ]

    def __init__(self, llm: LLMProvider, prompts_dir: Path | None = None):
        self.llm = llm
        self.prompts_dir = prompts_dir or Path(__file__).parent.parent / "llm" / "prompts"

    def _load_prompt_template(self, template_name: str) -> str:
        template_path = self.prompts_dir / f"{template_name}.txt"
        if template_path.exists():
            return template_path.read_text(encoding="utf-8")
        return ""

    async def handle(self, context: MessageContext) -> ReplyResult | None:
        """处理消息（Fast Track）。"""
        import time

        start = time.time()

        guarded_reply = self._build_guardrail_reply(context)
        if guarded_reply:
            return ReplyResult(
                text=guarded_reply,
                track="fast",
                confidence=0.96,
                processing_time_ms=int((time.time() - start) * 1000),
            )

        template = self._check_template(context.intent)
        if template:
            return ReplyResult(
                text=template,
                track="fast",
                confidence=1.0,
                processing_time_ms=int((time.time() - start) * 1000),
            )

        try:
            prompt = self._build_prompt(context)
            messages = [{"role": "user", "content": prompt}]
            raw_reply = await self.llm.generate_fast(messages, max_tokens=200, timeout=5)
            reply = self._sanitize_reply(context, raw_reply.strip())

            if not reply:
                reply = self._fallback_reply(context)

            if not reply:
                return None

            return ReplyResult(
                text=reply,
                track="fast",
                confidence=0.80,
                processing_time_ms=int((time.time() - start) * 1000),
            )
        except Exception as exc:
            logger.error(f"Fast reply LLM error: {exc}")
            fallback = self._fallback_reply(context)
            if not fallback:
                return None
            return ReplyResult(
                text=fallback,
                track="fast",
                confidence=0.68,
                processing_time_ms=int((time.time() - start) * 1000),
            )

    def _check_template(self, intent: str) -> str | None:
        templates = self.TEMPLATES.get(intent)
        if templates:
            return random.choice(templates)
        return None

    @classmethod
    def _contains_emoji(cls, text: str) -> bool:
        return any(cls._is_emoji(ch) for ch in text)

    @classmethod
    def _strip_emoji(cls, text: str) -> str:
        return "".join(ch for ch in text if not cls._is_emoji(ch))

    @classmethod
    def _is_emoji(cls, ch: str) -> bool:
        codepoint = ord(ch)
        return any(start <= codepoint <= end for start, end in cls.EMOJI_RANGES)

    @staticmethod
    def _normalize_reply(text: str) -> str:
        cleaned = re.sub(r"\s+", " ", text or "").strip()
        cleaned = re.sub(r"[!！]{2,}", "！", cleaned)
        cleaned = re.sub(r"[~～]{2,}", "～", cleaned)
        cleaned = cleaned.replace("。。", "。")
        return cleaned.strip(" ，")

    @staticmethod
    def _looks_paid(context: MessageContext) -> bool:
        paid_markers = ("已支付", "已经支付", "拍下", "付款", "已拍", "下单了")
        history = " ".join(str(m.get("content") or "") for m in context.conversation_history[-10:])
        corpus = f"{history} {context.message_text}"
        return any(marker in corpus for marker in paid_markers)

    @staticmethod
    def _is_service_product(product: ProductKnowledge | None) -> bool:
        if not product:
            return False
        corpus = " ".join(
            str(part or "")
            for part in (product.title, product.description, product.knowledge)
        )
        service_keywords = ("教程", "辅导", "部署", "服务", "咨询", "面试", "资料", "源码", "文档")
        return any(keyword in corpus for keyword in service_keywords)

    def _select_target_product(self, context: MessageContext) -> ProductKnowledge | None:
        likely_product = self._infer_product_from_history(
            context.products,
            context.conversation_history,
            context.message_text,
        )
        return likely_product or (context.products[0] if context.products else None)

    def _build_guardrail_reply(self, context: MessageContext) -> str | None:
        if context.intent == "price_objection":
            return self._build_price_objection_reply(context)
        if context.intent == "gift_request":
            return self._build_gift_request_reply(context)
        if context.intent == "delivery_request":
            return self._build_delivery_request_reply(context)
        if context.intent == "emotion_probe":
            return self._build_emotion_probe_reply(context)
        return None

    def _build_price_objection_reply(self, context: MessageContext) -> str:
        product = self._select_target_product(context)
        price_text = (
            f"这款现在是{int(product.price)}元，"
            if product and product.price is not None
            else "这边目前是实价，"
        )
        if self._is_service_product(product):
            return (
                f"{price_text}主要卖的是内容和交付，不是随便发个资料。"
                "你要是诚心要，我可以按规则再帮你看看。"
            )
        return (
            f"{price_text}已经是比较实在的价了。"
            "你要是诚心要，我可以再帮你看看有没有空间。"
        )

    @staticmethod
    def _build_gift_request_reply(context: MessageContext) -> str:
        return (
            "赠品这边要看当前活动和库存，我不能先口头答应你。"
            "你要是确定要，我帮你看看这单能不能争取点福利。"
        )

    def _build_delivery_request_reply(self, context: MessageContext) -> str:
        if self._looks_paid(context):
            return "可以，我先核一下交付内容，确认好就给你安排，你稍等我一下。"
        return "可以，拍下后我这边给你安排交付。你要是还有细节想确认，也可以直接问我。"

    def _build_emotion_probe_reply(self, context: MessageContext) -> str:
        text = context.message_text
        if "便宜" in text:
            return (
                "这个价是按现在的内容和交付定的，不是随便报个低价。"
                "你要是想看具体包含什么，我可以跟你说清楚。"
            )
        if "贵" in text:
            return self._build_price_objection_reply(context)
        return (
            "这个主要还是看内容和交付，不是单看一个数字。"
            "你更关心价格还是具体包含什么，我都可以跟你说清楚。"
        )

    def _fallback_reply(self, context: MessageContext) -> str | None:
        product = self._select_target_product(context)

        if context.intent == "price_inquiry":
            if product and product.price is not None:
                return f"这款现在是{int(product.price)}元，你要是想看具体包含什么，我也可以跟你说清楚。"
            return "这边价格我可以跟你说清楚，你要是看中的就是当前这款，我直接给你报。"

        if context.intent == "availability":
            return "还在的，可以直接拍。"

        if context.intent == "shipping":
            if self._is_service_product(product):
                return "这是线上交付，不用等快递，拍下后我给你安排。"
            return "可以发的，具体发货我这边会及时安排。"

        if context.intent == "quality":
            return "质量这块你可以放心，你要是关心细节我给你说具体一点。"

        if context.intent == "purchase":
            return "没问题，你直接拍，我这边看到后马上跟进。"

        if context.intent == "tech_inquiry":
            return "可以，我跟你说具体一点。你最关心的是配置、使用方法还是区别？"

        if context.intent == "greeting":
            return "在的，你直接说。"

        if context.intent == "unknown":
            product = self._select_target_product(context)
            if product:
                return f"你说的是{product.title}吗？具体想了解哪方面，我跟你说清楚。"
            return "在的，你说具体一点我帮你看看。"

        return None

    def _sanitize_reply(self, context: MessageContext, reply: str) -> str:
        cleaned = self._normalize_reply(self._strip_emoji(reply))
        if not cleaned:
            return ""

        leak_check = sanitize_reply(cleaned)
        if not leak_check.clean:
            logger.warning(
                "Fast reply blocked by sanitizer (reason={}): {:.80}",
                leak_check.reason,
                cleaned,
            )
            return self._fallback_reply(context) or ""

        if "AI" in cleaned or "客服" in cleaned:
            return self._fallback_reply(context) or ""

        if context.intent != "greeting" and cleaned in self.LOW_VALUE_REPLIES:
            return self._fallback_reply(context) or ""

        if context.intent in {"price_objection", "emotion_probe"}:
            if re.search(r"(确实|对|是).{0,4}(贵|高|不便宜)", cleaned):
                return self._build_emotion_probe_reply(context)

        if context.intent == "gift_request":
            if re.search(r"送你|送个|送点|给你送", cleaned):
                return self._build_gift_request_reply(context)

        if context.intent == "delivery_request":
            if re.search(r"马上发|这就发|现在发|立刻发|马上给你发", cleaned):
                return self._build_delivery_request_reply(context)

        return cleaned

    def _infer_product_from_history(
        self,
        products: list[ProductKnowledge],
        history: list[dict],
        buyer_msg: str,
    ) -> ProductKnowledge | None:
        if not products:
            return None

        mentioned_prices = set()

        for msg in history:
            content = msg.get("content", "")
            for match in re.finditer(r"(\d+)\s*[元块]", content):
                try:
                    mentioned_prices.add(float(match.group(1)))
                except ValueError:
                    pass

        for match in re.finditer(r"(\d+)\s*[元块]?", buyer_msg):
            try:
                mentioned_prices.add(float(match.group(1)))
            except ValueError:
                pass

        if mentioned_prices:
            best_match = None
            best_diff = float("inf")
            for product in products:
                if product.price:
                    for mentioned_price in mentioned_prices:
                        diff = abs(product.price - mentioned_price)
                        if diff < best_diff and diff < 50:
                            best_diff = diff
                            best_match = product
            if best_match:
                return best_match

        return None

    def _build_prompt(self, context: MessageContext) -> str:
        template_name = "tech_reply" if context.intent == "tech_inquiry" else "fast_reply"
        template = self._load_prompt_template(template_name)
        if not template:
            template = (
                "你是闲鱼卖家本人，不是 AI 客服。\n"
                "规则：像真人卖家一样回复，口语化，简短（1-2句），不要提自己是 AI。\n\n"
                "当前商品：{product_title}，售价 {product_price} 元\n"
                "买家消息：{buyer_message}\n\n"
                "请直接给出回复内容："
            )

        history_text = ""
        if context.conversation_history:
            recent = context.conversation_history[-8:]
            for msg in recent:
                direction_str = "买家" if msg["direction"] == "inbound" else "卖家"
                history_text += f"{direction_str}: {msg['content']}\n"

        tags_str = ", ".join(context.customer.tags) if context.customer.tags else "无"

        target = self._select_target_product(context)

        if context.products:
            sorted_products = sorted(
                [product for product in context.products if product.price],
                key=lambda product: product.price,
            )
            product_list = "\n".join(
                f"  - {product.title}（售价{int(product.price)}元）"
                for product in sorted_products
            )
        else:
            product_list = "  - 暂无商品信息"

        return template.format(
            product_title=target.title if target else "未知商品",
            product_price=int(target.price) if target and target.price else "待议",
            product_description=target.description if target else "暂无",
            product_knowledge=target.knowledge if target else "暂无",
            product_list=product_list,
            customer_nickname=context.customer.nickname or "朋友",
            customer_tags=tags_str,
            customer_message_count=context.customer.message_count,
            conversation_history=history_text if history_text else "（无历史消息）",
            buyer_message=context.message_text,
        )

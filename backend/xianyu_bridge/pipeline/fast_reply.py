"""
Fast Reply - Fast Track 处理器

使用 qwen-flash 快速生成回复，<1s 响应。
"""

import re
import random
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from ..llm.provider import LLMProvider
from .memory import CustomerProfile, ProductKnowledge


@dataclass
class MessageContext:
    """消息上下文"""

    message_text: str
    intent: str
    customer: CustomerProfile
    products: list[ProductKnowledge]
    conversation_history: list[dict]


@dataclass
class ReplyResult:
    """回复结果"""

    text: str
    track: str
    confidence: float
    processing_time_ms: int | None = None


class FastReplyHandler:
    """
    Fast Track 处理器

    使用 qwen-flash 快速生成回复。
    """

    # 模板匹配（FAQ 直回）— 口语化，像真人卖家
    TEMPLATES = {
        "greeting": [
            "在的，有啥问题直接问~",
            "嗯嗯在的，你说",
            "在的~",
        ],
        "availability": [
            "还在的，可以拍",
            "有的，直接下单就行",
            "在售中~",
        ],
        "shipping": [
            "这个是线上服务，不需要快递哈，拍下直接安排",
            "线上辅导不用等快递，拍下就能开始",
        ],
        "quality": [
            "放心，保证质量，有啥问题随时找我",
            "可以的，具体想了解啥直接问我",
        ],
        "purchase": [
            "好的，拍下后我联系你安排时间",
            "可以的，拍下就行~",
        ],
    }

    def __init__(self, llm: LLMProvider, prompts_dir: Path | None = None):
        self.llm = llm
        self.prompts_dir = prompts_dir or Path(__file__).parent.parent / "llm" / "prompts"

    def _load_prompt_template(self, template_name: str) -> str:
        """加载提示词模板"""
        template_path = self.prompts_dir / f"{template_name}.txt"
        if template_path.exists():
            return template_path.read_text(encoding="utf-8")
        return ""

    async def handle(self, context: MessageContext) -> ReplyResult:
        """处理消息（Fast Track）"""
        import time
        start = time.time()

        # 1. 检查模板匹配
        template = self._check_template(context.intent)
        if template:
            return ReplyResult(
                text=template,
                track="fast",
                confidence=1.0,
                processing_time_ms=int((time.time() - start) * 1000),
            )

        # 2. LLM 生成
        try:
            prompt = self._build_prompt(context)
            messages = [{"role": "user", "content": prompt}]
            reply = await self.llm.generate_fast(messages, max_tokens=200, timeout=5)

            return ReplyResult(
                text=reply.strip(),
                track="fast",
                confidence=0.80,
                processing_time_ms=int((time.time() - start) * 1000),
            )

        except Exception as e:
            logger.error(f"Fast reply LLM error: {e}")
            return None

    def _check_template(self, intent: str) -> str | None:
        """检查模板匹配"""
        templates = self.TEMPLATES.get(intent)
        if templates:
            return random.choice(templates)
        return None

    def _infer_product_from_history(
        self, products: list[ProductKnowledge], history: list[dict], buyer_msg: str
    ) -> ProductKnowledge | None:
        """从对话历史和买家消息推断最可能的商品"""
        if not products:
            return None

        mentioned_prices = set()

        # 从对话历史提取价格
        for msg in history:
            content = msg.get("content", "")
            for m in re.finditer(r"(\d+)\s*[元块]", content):
                try:
                    mentioned_prices.add(float(m.group(1)))
                except ValueError:
                    pass

        # 从买家消息提取价格
        for m in re.finditer(r"(\d+)\s*[元块]?", buyer_msg):
            try:
                mentioned_prices.add(float(m.group(1)))
            except ValueError:
                pass

        # 按价格匹配最接近的商品
        if mentioned_prices:
            best_match = None
            best_diff = float("inf")
            for p in products:
                if p.price:
                    for mp in mentioned_prices:
                        diff = abs(p.price - mp)
                        if diff < best_diff and diff < 50:  # 50 元容差
                            best_diff = diff
                            best_match = p
            if best_match:
                return best_match

        return None

    def _build_prompt(self, context: MessageContext) -> str:
        """构建 LLM 提示词"""
        template_name = "tech_reply" if context.intent == "tech_inquiry" else "fast_reply"
        template = self._load_prompt_template(template_name)
        if not template:
            template = (
                "你是闲鱼卖家的 AI 助手，帮卖家回复买家消息。\n"
                "规则：像真人卖家一样回复，口语化，简短（1-3句），不要提自己是 AI。\n\n"
                "当前商品：{product_title}，售价 {product_price} 元\n"
                "买家消息：{buyer_message}\n\n"
                "请直接给出回复内容："
            )

        # 对话历史
        history_text = ""
        if context.conversation_history:
            recent = context.conversation_history[-8:]
            for msg in recent:
                direction_str = "买家" if msg["direction"] == "inbound" else "卖家"
                history_text += f"{direction_str}: {msg['content']}\n"

        # 客户标签
        tags_str = ", ".join(context.customer.tags) if context.customer.tags else "无"

        # 推断最可能的商品
        likely_product = self._infer_product_from_history(
            context.products, context.conversation_history, context.message_text
        )
        fallback_product = context.products[0] if context.products else None
        target = likely_product or fallback_product

        # 完整商品列表（按价格排序）
        if context.products:
            sorted_prods = sorted(
                [p for p in context.products if p.price], key=lambda p: p.price
            )
            product_list = "\n".join(
                f"  - {p.title}（售价{int(p.price)}元）" for p in sorted_prods
            )
        else:
            product_list = "  - 暂无商品信息"

        # 填充模板
        prompt = template.format(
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

        return prompt

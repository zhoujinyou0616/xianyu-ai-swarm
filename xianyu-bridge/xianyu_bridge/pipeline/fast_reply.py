"""
Fast Reply - Fast Track 处理器

使用 qwen-flash 快速生成回复，<1s 响应。
"""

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
        # price_inquiry 不用模板——走 LLM 让它报出具体价格
    }

    def __init__(self, llm: LLMProvider, prompts_dir: Path | None = None):
        """
        初始化 Fast Reply 处理器

        Args:
            llm: LLM Provider
            prompts_dir: 提示词目录
        """
        self.llm = llm
        self.prompts_dir = prompts_dir or Path(__file__).parent.parent / "llm" / "prompts"

    def _load_prompt_template(self, template_name: str) -> str:
        """加载提示词模板"""
        template_path = self.prompts_dir / f"{template_name}.txt"
        if template_path.exists():
            return template_path.read_text(encoding="utf-8")
        return ""

    async def handle(self, context: MessageContext) -> ReplyResult:
        """
        处理消息（Fast Track）

        Args:
            context: 消息上下文

        Returns:
            ReplyResult: 回复结果
        """
        import time
        start = time.time()

        # 1. 检查模板匹配
        template = self._check_template(context.intent, context.products)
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
            # LLM 失败 → 不回复，由 Pipeline 创建待处理事件通知卖家
            return None

    def _check_template(
        self,
        intent: str,
        products: list[ProductKnowledge],
    ) -> str | None:
        """
        检查模板匹配

        Args:
            intent: 意图
            products: 商品列表

        Returns:
            str | None: 匹配的模板
        """
        templates = self.TEMPLATES.get(intent)
        if templates:
            import random
            return random.choice(templates)

        return None

    def _build_prompt(self, context: MessageContext) -> str:
        """构建 LLM 提示词"""
        # 技术咨询用 tech_reply 模板，其他用 fast_reply
        template_name = "tech_reply" if context.intent == "tech_inquiry" else "fast_reply"
        template = self._load_prompt_template(template_name)
        if not template:
            # 模板不存在时用内置 prompt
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
            recent = context.conversation_history[-5:]
            for msg in recent:
                direction_str = "买家" if msg["direction"] == "inbound" else "卖家"
                history_text += f"{direction_str}: {msg['content']}\n"

        # 客户标签
        tags_str = ", ".join(context.customer.tags) if context.customer.tags else "无"

        # 安全获取商品信息
        product = context.products[0] if context.products else None

        # 商品列表（让 AI 知道所有商品）
        if context.products:
            product_list = "\n".join(
                f"  - {p.title}（{p.price}元）" for p in context.products[:5]
            )
        else:
            product_list = "  - 暂无商品信息"

        # 填充模板
        prompt = template.format(
            product_title=product.title if product else "未知商品",
            product_price=product.price if product else "待议",
            product_description=product.description if product else "暂无",
            product_knowledge=product.knowledge if product else "暂无",
            product_list=product_list,
            customer_nickname=context.customer.nickname or "朋友",
            customer_tags=tags_str,
            customer_message_count=context.customer.message_count,
            conversation_history=history_text if history_text else "（无历史消息）",
            buyer_message=context.message_text,
        )

        return prompt

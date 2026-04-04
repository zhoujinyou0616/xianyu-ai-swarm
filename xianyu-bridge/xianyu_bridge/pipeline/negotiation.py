"""
Negotiation - Negotiation Track 处理器

智能议价：阶梯降价策略 + qwen-plus 生成话术。
"""

import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from loguru import logger

from ..config import get_settings
from ..db import Negotiation
from ..llm.provider import LLMProvider
from .memory import CustomerProfile, ProductKnowledge


@dataclass
class MessageContext:
    """消息上下文"""

    message_text: str
    conversation_id: str
    customer: CustomerProfile
    products: list[ProductKnowledge]
    conversation_history: list[dict]
    account_strategy: str  # gentle/aggressive/expert


@dataclass
class ReplyResult:
    """回复结果"""

    text: str
    track: str
    confidence: float
    negotiation_round: int | None = None
    counter_price: float | None = None
    processing_time_ms: int | None = None


class NegotiationHandler:
    """
    Negotiation Track 处理器

    智能议价：阶梯降价策略 + LLM 话术。
    """

    # 议价策略配置（支持降价百分比 + 赠品）
    STRATEGIES = {
        "gentle": [
            {"discount": 0.05, "gift": ""},
            {"discount": 0.08, "gift": "送小配件"},
            {"discount": 0.12, "gift": "送小配件+包邮"},
            {"discount": 0.15, "gift": "送小配件+包邮+优先发货"},
        ],
        "aggressive": [
            {"discount": 0.10, "gift": "送数据线"},
            {"discount": 0.15, "gift": "送数据线+贴膜"},
            {"discount": 0.20, "gift": "送数据线+贴膜+保护壳"},
            {"discount": 0.25, "gift": "全套配件+包邮+优先发货"},
        ],
        "expert": [
            {"discount": 0.03, "gift": ""},
            {"discount": 0.05, "gift": "包邮"},
            {"discount": 0.08, "gift": "包邮+优先发货"},
            {"discount": 0.10, "gift": "包邮+优先发货+延保"},
        ],
        "strict": [
            {"discount": 0.02, "gift": ""},
            {"discount": 0.03, "gift": ""},
            {"discount": 0.05, "gift": ""},
            {"discount": 0.05, "gift": "优先安排时间"},
        ],
    }

    # 兼容旧格式：纯数字列表自动转成 {discount, gift} 格式
    def _normalize_strategy(self, strategy_list):
        """兼容纯数字和 {discount, gift} 两种格式"""
        result = []
        for item in strategy_list:
            if isinstance(item, (int, float)):
                result.append({"discount": float(item), "gift": ""})
            elif isinstance(item, dict):
                result.append({
                    "discount": float(item.get("discount", 0.05)),
                    "gift": str(item.get("gift", "")),
                })
            else:
                result.append({"discount": 0.05, "gift": ""})
        return result

    def __init__(
        self,
        llm: LLMProvider,
        prompts_dir: Path | None = None,
    ):
        """
        初始化议价处理器

        Args:
            llm: LLM Provider
            prompts_dir: 提示词目录
        """
        self.llm = llm
        self.prompts_dir = prompts_dir or Path(__file__).parent.parent / "llm" / "prompts"
        settings = get_settings()
        self.max_rounds = settings.max_negotiation_rounds

    def _load_prompt_template(self, template_name: str) -> str:
        """加载提示词模板"""
        template_path = self.prompts_dir / f"{template_name}.txt"
        if template_path.exists():
            return template_path.read_text(encoding="utf-8")
        return ""

    async def handle(
        self,
        context: MessageContext,
        negotiation: Negotiation,
    ) -> ReplyResult:
        """
        处理议价消息

        Args:
            context: 消息上下文
            negotiation: 议价记录

        Returns:
            ReplyResult: 回复结果
        """
        start = time.time()

        # 1. 超过最大轮次 → 转 Deep Track
        if negotiation.round_number >= self.max_rounds:
            logger.info(
                f"Negotiation max rounds reached: {context.conversation_id}"
            )
            return ReplyResult(
                text="",  # 转人工
                track="deep",
                confidence=0.0,
                negotiation_round=negotiation.round_number,
            )

        # 2. 从消息提取客户出价
        offered_price = self._extract_price(context.message_text)
        if offered_price is None:
            # 无法提取价格，降级到 Fast Track
            return ReplyResult(
                text="不好意思，您是说多少钱呢？",
                track="fast",
                confidence=0.60,
            )

        # 3. 获取商品信息
        if not context.products:
            return ReplyResult(
                text="不好意思，请问您说的是哪个商品呢？",
                track="fast",
                confidence=0.60,
            )

        product = context.products[0]
        base_price = product.price or 0
        cost_price = product.cost_price or (base_price * 0.6)  # 默认成本 60%

        # 4. 按策略计算反报价
        strategy = self.STRATEGIES.get(
            context.account_strategy,
            self.STRATEGIES["gentle"],
        )
        # 兼容纯数字和 {discount, gift} 格式
        normalized = self._normalize_strategy(strategy)
        discount_index = min(negotiation.round_number, len(normalized) - 1)
        strategy_step = normalized[discount_index]
        discount_rate = strategy_step["discount"]
        gift = strategy_step.get("gift", "")

        # 计算反报价
        counter_price = base_price * (1 - discount_rate)
        # 底线价：成本价 * 1.1
        floor_price = cost_price * 1.1
        counter_price = max(counter_price, floor_price)

        # 四舍五入
        counter_price = round(counter_price)

        # 如果买家出价低于底线价，坚决不降价，报价 = 底线价
        if offered_price < floor_price:
            counter_price = round(floor_price)

        # 5. LLM 生成话术
        try:
            prompt = self._build_prompt(
                context,
                product,
                base_price,
                cost_price,
                floor_price,
                offered_price,
                counter_price,
                negotiation.round_number,
                gift=gift,
            )
            messages = [{"role": "user", "content": prompt}]
            reply = await self.llm.generate_deep(messages, max_tokens=300, timeout=15)

            return ReplyResult(
                text=reply.strip(),
                track="negotiation",
                confidence=0.85,
                negotiation_round=negotiation.round_number,
                counter_price=counter_price,
                processing_time_ms=int((time.time() - start) * 1000),
            )

        except Exception as e:
            logger.error(f"Negotiation LLM error: {e}")
            # 降级到模板回复
            fallback = self._build_fallback_reply(counter_price, floor_price, offered_price, negotiation.round_number)
            return ReplyResult(
                text=fallback,
                track="negotiation",
                confidence=0.60,
                negotiation_round=negotiation.round_number,
                counter_price=counter_price,
                processing_time_ms=int((time.time() - start) * 1000),
            )

    def _extract_price(self, text: str) -> float | None:
        """
        从消息提取价格

        Args:
            text: 消息文本

        Returns:
            float | None: 提取的价格
        """
        # 匹配数字 + 元/块/钱
        patterns = [
            r"(\d+(?:\.\d+)?)\s*元",
            r"(\d+(?:\.\d+)?)\s*块",
            r"(\d+(?:\.\d+)?)\s*钱",
            r"(\d+)",  # 纯数字
        ]

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    continue

        return None

    def _build_prompt(
        self,
        context: MessageContext,
        product: ProductKnowledge,
        listing_price: float,
        cost_price: float,
        floor_price: float,
        offered_price: float,
        counter_price: float,
        round_num: int,
        gift: str = "",
    ) -> str:
        """构建议价提示词"""
        template = self._load_prompt_template("negotiate")

        # 对话历史
        history_text = ""
        if context.conversation_history:
            recent = context.conversation_history[-5:]
            for msg in recent:
                direction_str = "买家" if msg["direction"] == "inbound" else "卖家"
                history_text += f"{direction_str}: {msg['content']}\n"

        # 客户标签
        tags_str = ", ".join(context.customer.tags) if context.customer.tags else "无"

        # 赠品信息
        if gift:
            gift_text = gift
        else:
            gift_text = "无"

        # 填充模板
        prompt = template.format(
            product_title=product.title,
            listing_price=listing_price,
            cost_price=cost_price,
            floor_price=floor_price,
            round=round_num,
            max_rounds=self.max_rounds,
            offered_price=offered_price,
            counter_price=counter_price,
            customer_nickname=context.customer.nickname or "老板",
            customer_tags=tags_str,
            conversation_history=history_text if history_text else "（无历史消息）",
            gift=gift_text,
            buyer_message=context.message_text,
        )

        return prompt

    def _build_fallback_reply(self, counter_price: float, floor_price: float, offered_price: float, round_num: int) -> str:
        """构建降级回复（LLM 失败时）— 坚守底线价"""
        # 如果买家出价低于底线，坚决拒绝
        if offered_price and offered_price < floor_price:
            return f"这个价格真的做不了，最低 {floor_price:.0f} 元，不能再少啦。"
        if round_num == 1:
            return f"这个价格有点低了，最低 {counter_price:.0f} 元哈。"
        elif round_num == 2:
            return f"真的不行了，最低 {counter_price:.0f} 元，再低就亏本了。"
        else:
            return f"{counter_price:.0f} 元真的是最低了，不能再少。"

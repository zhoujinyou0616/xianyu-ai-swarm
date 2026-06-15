"""
Reply sanitizer — prevents LLM analysis / prompt content from leaking to customers.

All reply text passes through ``sanitize_reply()`` before being sent.
If leaked prompt content is detected the reply is discarded and a safe
fallback is returned instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from loguru import logger


# ── Patterns that indicate leaked prompt / analysis content ──────────

_LEAKED_MARKDOWN_HEADERS = re.compile(
    r"(?:^|\n)\s*#{1,3}\s+"
    r"(?:核心|议价|策略|原则|情况|客户|角色|当前|定价|规则|底线|回复|分析|要求)"
)

_LEAKED_BOLD_LABELS = re.compile(
    r"\*\*"
    r"(?:角色|策略|原则|底线|定价策略|议价策略|议价原则|核心原则|当前情况"
    r"|客户信息|分析请求|分析|议价助手|不暴露|不泄露|不透露|回复要求|回复规则)"
    r"\s*[:：]?\s*\*\*"
)

_LEAKED_NUMBERED_ANALYSIS = re.compile(
    r"(?:^|\n)\s*\d+\.\s+\*\*"
    r"(?:分析|策略|回复|步骤|判断|推理|理解|考虑|思考|评估|议价|定价)"
)

_LEAKED_INTERNAL_INSTRUCTIONS = re.compile(
    r"(?:不暴露|不泄露|不透露|不要说.*AI|你不是AI|你.*不是.*AI|"
    r"不要暴露|口语化.*\d+.*句|坚守底线|坚决不卖|低于.*坚决|"
    r"议价助手|砍价助手|议价轮次|第\s*\d+\s*轮.*最多|"
    r"回复内容.*口语化|请直接给出回复)"
)

_PRICE_STRATEGY_LEAKS = re.compile(
    r"(?:底线价|最低可接受|最低价|floor_price|listing_price|"
    r"最多优惠|让价边界|allowed_discount|坚决不卖)"
)

_LEAKED_TEMPLATE_PLACEHOLDERS = re.compile(
    r"\{(?:product_title|listing_price|floor_price|counter_price|"
    r"round|max_rounds|offered_price|customer_nickname|customer_tags|"
    r"conversation_history|buyer_message|allowed_discount_pct|"
    r"allowed_discount_amount|reply_guidance|action)\}"
)


@dataclass
class SanitizeResult:
    clean: bool
    text: str
    reason: str | None = None


def sanitize_reply(text: str) -> SanitizeResult:
    """Check *text* for leaked prompt content.

    Returns a ``SanitizeResult``:
    - ``clean=True``  → safe to send
    - ``clean=False`` → leaked content detected, ``reason`` explains why
    """
    if not text:
        return SanitizeResult(clean=True, text=text)

    checks = [
        (_LEAKED_MARKDOWN_HEADERS, "markdown_headers"),
        (_LEAKED_BOLD_LABELS, "bold_labels"),
        (_LEAKED_NUMBERED_ANALYSIS, "numbered_analysis"),
        (_LEAKED_INTERNAL_INSTRUCTIONS, "internal_instructions"),
        (_PRICE_STRATEGY_LEAKS, "price_strategy"),
        (_LEAKED_TEMPLATE_PLACEHOLDERS, "template_placeholders"),
    ]

    for pattern, reason in checks:
        if pattern.search(text):
            logger.warning(
                "Reply sanitizer blocked leak (reason={}): {:.120}",
                reason,
                text,
            )
            return SanitizeResult(clean=False, text=text, reason=reason)

    return SanitizeResult(clean=True, text=text)


def safe_fallback_reply(track: str, original_text: str) -> str:
    """Return a generic safe reply when the LLM output was blocked."""
    if track == "negotiation":
        return "这个价我这边看看，你稍等我确认一下。"
    if track == "deep":
        return "我看到了，这边先帮你确认一下，稍等。"
    return "在的，你说具体一点我帮你看看。"

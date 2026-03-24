"""Shared message intelligence helpers used by routes and orchestrator."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from database import Customer
from backend.api.routes.config import get_current_negotiation_config
from backend.api.routes.template import (
    load_all_templates,
    render_template_content,
    select_template_for_content,
)

MANUAL_REVIEW_KEYWORDS = {
    "manual_review_refund": ["退款", "退货", "退钱", "售后"],
    "manual_review_quality": ["质量", "真假", "瑕疵", "坏了", "问题件", "验货"],
    "manual_review_abuse": ["投诉", "差评", "骗子", "举报", "骂"],
}

MANUAL_REVIEW_LABELS = {
    "manual_review_refund": "售后/退款问题",
    "manual_review_quality": "质量/真伪问题",
    "manual_review_abuse": "投诉/风险消息",
}


def pick_customer_level(customer: Optional[Customer]) -> str:
    if not customer:
        return "新客户"
    score = customer.clv_score or 0
    if score > 100:
        return "VIP"
    if score > 50:
        return "老客户"
    return "新客户"


def build_customer_payload(customer: Optional[Customer]) -> Dict[str, Any]:
    if not customer:
        return {
            "name": "匿名用户",
            "level": "new",
            "tags": [],
            "clv_score": 0,
        }

    behavior = customer.behavior or {}
    tags = list(behavior.keys()) if isinstance(behavior, dict) else []
    level = "vip" if (customer.clv_score or 0) > 100 else "regular" if (customer.clv_score or 0) > 50 else "new"
    return {
        "name": customer.name or "匿名用户",
        "level": level,
        "tags": tags,
        "clv_score": customer.clv_score or 0,
        "region": customer.region,
        "spending_power": customer.spending_power,
    }


def build_negotiation_space(customer: Optional[Customer]) -> str:
    negotiation = get_current_negotiation_config()
    if not negotiation.get("enabled", True):
        return "议价已关闭"

    if not customer:
        return f"最高 {int(negotiation.get('regular_discount', 10))}%"

    score = customer.clv_score or 0
    if score > 100:
        return f"最高 {int(negotiation.get('vip_discount', 15))}%"
    if score > 50:
        return f"最高 {int(negotiation.get('regular_discount', 10))}%"
    return f"最高 {int(negotiation.get('new_discount', 5))}%"


def legacy_message_match(content: str) -> Dict[str, Any]:
    templates = load_all_templates()
    template = select_template_for_content(content)
    customer_type = "VIP" if any(keyword in content for keyword in ["VIP", "会员"]) else "新客户"

    if not template:
        template = templates[0] if templates else {}

    variables = {
        "discount": 10,
        "final_price": 5699,
        "price": 5999,
        "payment_method": "微信/支付宝",
    }
    reply = render_template_content(template, variables) if template else "您好！有什么可以帮您的吗？"
    return {
        "customer_type": customer_type,
        "negotiation_space": "最高 15%" if customer_type == "VIP" else "最高 10%",
        "suggested_reply": reply,
        "confidence": 0.72,
        "source": "template",
        "template_id": template.get("id") if template else None,
    }


def needs_manual_review(content: str, ai_config: Dict[str, Any]) -> Optional[str]:
    text = content or ""
    for field, keywords in MANUAL_REVIEW_KEYWORDS.items():
        if ai_config.get(field) and any(keyword in text for keyword in keywords):
            return field
    return None


def apply_ai_preferences(
    suggested_reply: str,
    source_message: str,
    ai_config: Dict[str, Any],
    manual_review_reason: Optional[str] = None,
) -> str:
    if manual_review_reason:
        return "这类问题我先帮您记录，稍后由商家人工尽快给您处理。"

    reply = suggested_reply.strip()
    source_text = source_message or ""

    style_prefix_map = {
        "formal": "您好，",
        "friendly": "亲，",
        "casual": "哈喽，",
    }
    prefix = style_prefix_map.get(ai_config.get("response_style", "friendly"), "")
    if prefix and not reply.startswith(prefix):
        reply = f"{prefix}{reply}"

    extras: List[str] = []
    if any(keyword in source_text for keyword in ["发货", "物流", "包邮", "多久发"]):
        shipping_commitment = str(ai_config.get("shipping_commitment", "")).strip()
        if shipping_commitment:
            extras.append(shipping_commitment)

    if any(keyword in source_text for keyword in ["质量", "正品", "验货", "售后"]):
        service_commitment = str(ai_config.get("service_commitment", "")).strip()
        if service_commitment:
            extras.append(service_commitment)

    if extras:
        reply = f"{reply} {'；'.join(extras)}。"

    seller_signature = str(ai_config.get("seller_signature", "")).strip()
    if seller_signature:
        reply = f"{reply} [{seller_signature}]"

    return reply

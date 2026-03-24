"""Merchant copilot routes."""
from __future__ import annotations

from collections import Counter
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import Customer, Message, Product, SessionLocal, Transaction
from backend.api.routes.config import get_current_ai_config
from backend.llm_provider import run_copilot_command
from backend.message_runtime import MANUAL_REVIEW_LABELS

router = APIRouter()


class CopilotCommandRequest(BaseModel):
    command: str


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _format_customer_priority(customer: Customer, inbound_count: int) -> str:
    level = "VIP" if (customer.clv_score or 0) > 100 else "老客户" if (customer.clv_score or 0) > 50 else "新客户"
    return f"{customer.name or '匿名客户'}（{level}，未处理消息 {inbound_count} 条）"


def _collect_facts(db: Session) -> List[str]:
    total_customers = db.query(Customer).count()
    total_products = db.query(Product).count()
    total_messages = db.query(Message).count()
    unread_messages = db.query(Message).filter(
        Message.direction == "inbound",
        Message.sentiment.is_(None),
    ).count()
    low_stock_products = db.query(Product).filter(Product.stock <= 3).count()
    vip_customers = db.query(Customer).filter(Customer.clv_score > 100).count()
    active_products = db.query(Product).filter(Product.status == "active").count()
    completed_orders = db.query(Transaction).filter(Transaction.status == "completed").count()

    facts = [
        f"当前共有 {total_customers} 位客户，VIP 客户 {vip_customers} 位。",
        f"当前共有 {total_products} 个商品，在售商品 {active_products} 个。",
        f"消息总量 {total_messages} 条，待处理客户消息 {unread_messages} 条。",
        f"低库存商品 {low_stock_products} 个。",
        f"已完成订单 {completed_orders} 笔。",
    ]

    urgent_customers: List[str] = []
    customers = db.query(Customer).all()
    for customer in customers:
        inbound_count = db.query(Message).filter(
            Message.customer_id == customer.id,
            Message.direction == "inbound",
            Message.sentiment.is_(None),
        ).count()
        if inbound_count > 0:
            urgent_customers.append(_format_customer_priority(customer, inbound_count))
    if urgent_customers:
        facts.append(f"优先跟进客户：{'；'.join(urgent_customers[:3])}。")

    category_counter = Counter(
        category or "未分类" for (category,) in db.query(Product.category).all()
    )
    if category_counter:
        top_category, top_count = category_counter.most_common(1)[0]
        facts.append(f"当前商品最多的类目是 {top_category}，共有 {top_count} 个商品。")

    return facts


def _product_match(db: Session, command: str) -> Optional[Product]:
    products = db.query(Product).all()
    command_text = command.lower()
    for product in products:
        title = (product.title or "").lower()
        if title and title in command_text:
            return product
    return products[0] if products else None


def _heuristic_answer(db: Session, command: str) -> str:
    text = command.strip()
    lower_text = text.lower()

    if any(keyword in text for keyword in ["跟进", "客户", "总结今天", "优先处理"]):
        customers = db.query(Customer).order_by(Customer.clv_score.desc()).limit(3).all()
        lines = ["建议先跟进这几位客户："]
        for customer in customers:
            inbound_count = db.query(Message).filter(
                Message.customer_id == customer.id,
                Message.direction == "inbound",
                Message.sentiment.is_(None),
            ).count()
            lines.append(f"1. {customer.name or '匿名客户'}：价值高，当前待处理消息 {inbound_count} 条。")
        lines.append("先处理 VIP 和高意向询价，再清理普通咨询。")
        return "\n".join(lines[:5])

    if any(keyword in text for keyword in ["转人工", "为什么", "风险", "退款", "质量"]):
        reason_lines = ["当前转人工规则重点拦截 3 类消息："]
        for _, label in MANUAL_REVIEW_LABELS.items():
            reason_lines.append(f"1. {label}")
        reason_lines.append("这类问题更容易涉及售后承诺、真假争议和投诉风险，建议商家亲自确认后再回复。")
        return "\n".join(reason_lines[:5])

    if any(keyword in text for keyword in ["补货", "库存", "采购"]):
        low_stock = db.query(Product).filter(Product.stock <= 3).order_by(Product.stock.asc()).limit(3).all()
        if not low_stock:
            return "当前没有低库存商品，采购上先保持现有节奏，优先关注热卖款的消息增长。"
        lines = ["建议优先补货这些商品："]
        for product in low_stock:
            lines.append(f"1. {product.title}：当前库存 {product.stock}，建议优先补货。")
        return "\n".join(lines[:4])

    if any(keyword in lower_text for keyword in ["文案", "话术", "回复", "生成"]):
        product = _product_match(db, text)
        if product:
            return (
                f"给你 3 条可直接用的话术：\n"
                f"1. 亲，{product.title} 还在，成色和功能都正常，喜欢的话我给你介绍细节。\n"
                f"2. 这款 {product.title} 现在有货，支持验货，诚心要我帮你看下空间。\n"
                f"3. {product.title} 这边发货快，细节我都可以拍给你，合适再拍。"
            )
        return "可以先告诉我想针对哪件商品出文案，我再帮你生成更贴近成交场景的话术。"

    facts = _collect_facts(db)
    return "\n".join(
        [
            "当前店铺经营概况：",
            *[f"1. {item}" for item in facts[:4]],
            "建议先处理高价值客户消息，再看低库存商品和商品优化。",
        ]
    )


def _goal_for_command(command: str) -> str:
    text = command.strip()
    if any(keyword in text for keyword in ["跟进", "客户", "优先处理"]):
        return "识别今天最值得优先处理的客户和动作"
    if any(keyword in text for keyword in ["库存", "采购", "补货"]):
        return "给出可执行的补货与库存建议"
    if any(keyword in text for keyword in ["文案", "话术", "回复"]):
        return "生成可以直接复制使用的成交话术"
    if any(keyword in text for keyword in ["转人工", "风险", "退款", "质量"]):
        return "解释为什么该转人工以及商家下一步怎么做"
    return "总结当前经营重点并给出下一步建议"


@router.post("/command")
async def execute_command(payload: CopilotCommandRequest, db: Session = Depends(get_db)):
    command = payload.command.strip()
    if not command:
        raise HTTPException(status_code=400, detail="指令不能为空")

    facts = _collect_facts(db)
    ai_config = get_current_ai_config()
    llm_result = None
    try:
        llm_result = await run_copilot_command(
            command=command,
            ai_config=ai_config,
            facts=facts,
            goal=_goal_for_command(command),
        )
    except Exception:
        llm_result = None

    answer = llm_result["reply"] if llm_result and llm_result.get("reply") else _heuristic_answer(db, command)

    return {
        "command": command,
        "mode": "llm" if llm_result else "heuristic",
        "answer": answer,
        "facts": facts[:6],
        "suggested_actions": [
            "查看消息中心并优先处理高价值客户",
            "检查低库存商品并安排补货",
            "更新 AI 配置和消息模板，让回复更接近卖家风格",
        ],
        "provider": llm_result.get("provider") if llm_result else None,
        "model_id": llm_result.get("model_id") if llm_result else None,
    }

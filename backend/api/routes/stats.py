"""Statistics routes backed by merchant self-hosted data."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import Customer, Message, Product, SessionLocal, Transaction

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _start_of_today() -> datetime:
    now = datetime.utcnow()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


@router.get("/overview")
async def get_overview(db: Session = Depends(get_db)):
    """获取总览数据"""
    today_start = _start_of_today()
    yesterday_start = today_start - timedelta(days=1)

    today_messages = db.query(Message).filter(Message.created_at >= today_start).count()
    yesterday_messages = db.query(Message).filter(
        Message.created_at >= yesterday_start,
        Message.created_at < today_start,
    ).count()

    today_orders = db.query(Transaction).filter(
        Transaction.created_at >= today_start,
        Transaction.status == "completed",
    ).count()
    yesterday_orders = db.query(Transaction).filter(
        Transaction.created_at >= yesterday_start,
        Transaction.created_at < today_start,
        Transaction.status == "completed",
    ).count()

    today_revenue = sum(
        item.amount or 0
        for item in db.query(Transaction).filter(
            Transaction.created_at >= today_start,
            Transaction.status == "completed",
        )
    )
    yesterday_revenue = sum(
        item.amount or 0
        for item in db.query(Transaction).filter(
            Transaction.created_at >= yesterday_start,
            Transaction.created_at < today_start,
            Transaction.status == "completed",
        )
    )

    today_new_customers = db.query(Customer).filter(Customer.created_at >= today_start).count()

    def trend(current: float, previous: float) -> str:
        if previous <= 0:
            return "新增" if current > 0 else "0%"
        delta = ((current - previous) / previous) * 100
        return f"{delta:+.0f}%"

    return {
        "today": {
            "messages": today_messages,
            "orders": today_orders,
            "revenue": round(today_revenue, 2),
            "new_customers": today_new_customers,
        },
        "trends": {
            "messages": trend(today_messages, yesterday_messages),
            "orders": trend(today_orders, yesterday_orders),
            "revenue": trend(today_revenue, yesterday_revenue),
        },
    }


@router.get("/sales")
async def get_sales(days: int = Query(7, ge=1, le=30), db: Session = Depends(get_db)):
    """获取销售趋势"""
    start = _start_of_today() - timedelta(days=days - 1)
    items = db.query(Transaction).filter(Transaction.created_at >= start).all()

    grouped: Dict[str, Dict[str, float]] = defaultdict(lambda: {"orders": 0, "revenue": 0.0})
    for item in items:
        day_key = item.created_at.strftime("%Y-%m-%d")
        if item.status == "completed":
            grouped[day_key]["orders"] += 1
            grouped[day_key]["revenue"] += float(item.amount or 0)

    data: List[Dict[str, float | int | str]] = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        day_key = day.strftime("%Y-%m-%d")
        values = grouped.get(day_key, {"orders": 0, "revenue": 0.0})
        data.append(
            {
                "date": day_key,
                "orders": int(values["orders"]),
                "revenue": round(float(values["revenue"]), 2),
            }
        )
    return {"data": data, "days": days}


@router.get("/messages")
async def get_message_stats(db: Session = Depends(get_db)):
    """获取消息统计"""
    total = db.query(Message).count()
    ai_replied = db.query(Message).filter(Message.direction == "outbound").count()
    customer_messages = db.query(Message).filter(Message.direction == "inbound").count()
    manual_replied = max(customer_messages - ai_replied, 0)
    ai_rate = f"{round((ai_replied / customer_messages) * 100):.0f}%" if customer_messages else "0%"

    return {
        "total": total,
        "ai_replied": ai_replied,
        "manual_replied": manual_replied,
        "ai_rate": ai_rate,
        "avg_response_time": "待接入真实闲鱼消息时间戳",
    }


@router.get("/customers")
async def get_customer_stats(db: Session = Depends(get_db)):
    """获取客户分析"""
    total = db.query(Customer).count()
    vip = db.query(Customer).filter(Customer.clv_score > 100).count()
    old_customers = db.query(Customer).filter(Customer.clv_score > 50, Customer.clv_score <= 100).count()
    new_customers = max(total - vip - old_customers, 0)
    active = db.query(Customer).filter(Customer.updated_at >= _start_of_today() - timedelta(days=7)).count()
    active_rate = f"{round((active / total) * 100):.0f}%" if total else "0%"

    return {
        "total": total,
        "vip": vip,
        "old_customers": old_customers,
        "new_customers": new_customers,
        "active_rate": active_rate,
    }


@router.get("/operations")
async def get_operation_stats(db: Session = Depends(get_db)):
    """经营工具总览：为统计页和商家 Copilot 提供驾驶舱数据。"""
    low_stock_products = db.query(Product).filter(Product.stock <= 3).count()
    active_products = db.query(Product).filter(Product.status == "active").count()
    pending_shipments = db.query(Transaction).filter(Transaction.status.in_(["pending", "paid"])).count()
    high_value_customers = db.query(Customer).filter(Customer.clv_score > 100).count()

    return {
        "products": {
            "total": db.query(Product).count(),
            "active": active_products,
            "low_stock": low_stock_products,
        },
        "shipping": {
            "pending_shipments": pending_shipments,
        },
        "customers": {
            "high_value": high_value_customers,
        },
    }

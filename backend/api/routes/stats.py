"""统计路由"""
from fastapi import APIRouter
from datetime import datetime
import random

router = APIRouter()


@router.get("/overview")
async def get_overview():
    """获取总览数据"""
    return {
        "today": {
            "messages": 52,
            "orders": 5,
            "revenue": 12580.0,
            "new_customers": 3
        },
        "trends": {
            "messages": "+12%",
            "orders": "+8%",
            "revenue": "+15%"
        }
    }


@router.get("/sales")
async def get_sales(days: int = 7):
    """获取销售趋势"""
    data = []
    for i in range(days):
        data.append({
            "date": f"2026-03-{23-i:02d}",
            "orders": random.randint(3, 10),
            "revenue": random.randint(2000, 15000)
        })
    return {"data": data, "days": days}


@router.get("/messages")
async def get_message_stats():
    """获取消息统计"""
    return {
        "total": 52,
        "ai_replied": 45,
        "manual_replied": 7,
        "ai_rate": "87%",
        "avg_response_time": "2.3秒"
    }


@router.get("/customers")
async def get_customer_stats():
    """获取客户分析"""
    return {
        "total": 128,
        "vip": 12,
        "old_customers": 45,
        "new_customers": 71,
        "active_rate": "68%"
    }

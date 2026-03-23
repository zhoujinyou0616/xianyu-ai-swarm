"""客户路由 - 连接真实数据库"""
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database import SessionLocal, Customer, Transaction, Message
from backend.api.database import get_db_session

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("")
async def get_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """获取客户列表"""
    query = db.query(Customer)
    
    if keyword:
        query = query.filter(Customer.name.contains(keyword))
    
    total = query.count()
    customers = query.offset((page - 1) * page_size).limit(page_size).all()
    
    results = []
    for c in customers:
        # 统计消息数
        msg_count = db.query(Message).filter(Message.customer_id == c.id).count()
        
        # 统计消费金额
        transactions = db.query(Transaction).filter(
            Transaction.customer_id == c.id,
            Transaction.status == 'completed'
        ).all()
        total_spent = sum(t.amount or 0 for t in transactions)
        
        # 获取标签（确保是列表）
        tags = list(c.behavior.keys()) if c.behavior else []
        
        results.append({
            "id": c.id,
            "name": c.name or "匿名用户",
            "level": "VIP" if (c.clv_score or 0) > 100 else ("老客户" if (c.clv_score or 0) > 50 else "新客户"),
            "message_count": msg_count,
            "total_spent": total_spent,
            "tags": tags,
            "last_contact": c.updated_at.isoformat() if c.updated_at else None
        })
    
    return {
        "customers": results,
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.get("/{customer_id}")
async def get_customer(customer_id: str, db: Session = Depends(get_db)):
    """获取客户详情"""
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="客户不存在")
    
    return {
        "id": c.id,
        "name": c.name or "匿名用户",
        "xianyu_id": c.xianyu_id,
        "level": "VIP" if (c.clv_score or 0) > 100 else ("老客户" if (c.clv_score or 0) > 50 else "新客户"),
        "clv_score": c.clv_score,
        "risk_level": c.risk_level,
        "create_time": c.created_at.isoformat() if c.created_at else None
    }


@router.get("/{customer_id}/profile")
async def get_customer_profile(customer_id: str, db: Session = Depends(get_db)):
    """获取客户画像"""
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="客户不存在")
    
    return {
        "customer_id": customer_id,
        "profile": {
            "behavior": c.behavior or {},
            "preferences": c.preferences or {},
            "purchase_history": c.purchase_history or [],
            "spending_power": c.spending_power,
            "region": c.region
        }
    }

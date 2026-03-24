"""Shipping routes derived from merchant goods and transactions."""
from __future__ import annotations

from time import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import Product, SessionLocal, Transaction

router = APIRouter(tags=["shipping"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/summary")
async def get_shipping_summary(db: Session = Depends(get_db)):
    pending = db.query(Transaction).filter(Transaction.status.in_(["pending", "paid"])).count()
    high_value_products = db.query(Product).filter(Product.price >= 3000).count()
    return {
        "pending_shipments": pending,
        "recommended_courier": "顺丰" if high_value_products else "中通",
        "high_value_products": high_value_products,
    }


@router.post("/select-courier")
async def select_courier(product_id: str, destination: str, urgency: str = "normal", db: Session = Depends(get_db)):
    """智能选择快递"""
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=404, detail="商品不存在")

    if (product.price or 0) >= 3000 or urgency == "urgent":
        return {
            "recommended_courier": "顺丰",
            "estimated_price": 18,
            "estimated_days": 1,
            "reason": f"{product.title} 单价较高，发往 {destination} 建议用顺丰保价更稳妥",
        }

    return {
        "recommended_courier": "中通",
        "estimated_price": 8,
        "estimated_days": 2,
        "reason": f"{product.title} 适合走性价比快递，发往 {destination} 可以控制成本",
    }


@router.post("/generate-label")
async def generate_label(transaction_id: str, db: Session = Depends(get_db)):
    """生成发货标签"""
    transaction = db.query(Transaction).filter(Transaction.id == transaction_id).first()
    if transaction is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    return {
        "success": True,
        "tracking_number": f"SF{int(time())}",
        "courier": "顺丰",
        "transaction_id": transaction.id,
    }


@router.get("/track/{tracking_number}")
async def track_shipment(tracking_number: str):
    """跟踪物流"""
    return {
        "tracking_number": tracking_number,
        "status": "运输中",
        "current_location": "上海分拣中心",
    }

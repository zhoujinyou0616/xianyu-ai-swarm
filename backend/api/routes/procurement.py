"""Procurement routes derived from merchant inventory."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import Product, SessionLocal

router = APIRouter(tags=["procurement"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/inventory-status")
async def get_inventory_status(db: Session = Depends(get_db)):
    """获取库存状态"""
    total_products = db.query(Product).count()
    low_stock = db.query(Product).filter(Product.stock.between(1, 3)).count()
    out_of_stock = db.query(Product).filter(Product.stock <= 0).count()
    overstocked = db.query(Product).filter(Product.stock >= 10).count()
    return {
        "total_products": total_products,
        "low_stock": low_stock,
        "out_of_stock": out_of_stock,
        "overstocked": overstocked,
    }


@router.post("/predict-demand")
async def predict_demand(days: int = 7, db: Session = Depends(get_db)):
    """预测未来需求"""
    active_products = db.query(Product).filter(Product.status == "active").count()
    low_stock = db.query(Product).filter(Product.stock.between(1, 3)).count()
    daily_avg = round(max(active_products, 1) * 0.8, 1)
    predicted = int(round(daily_avg * days))
    recommendation = "建议优先补货低库存商品" if low_stock else "库存相对平稳，可继续观察"
    return {
        "days": days,
        "daily_avg": daily_avg,
        "predicted_7_days": predicted,
        "recommendation": recommendation,
    }


@router.get("/purchase-list")
async def get_purchase_list(db: Session = Depends(get_db)):
    """获取采购清单"""
    products = (
        db.query(Product)
        .filter(Product.stock <= 3)
        .order_by(Product.stock.asc(), Product.updated_at.asc())
        .all()
    )
    items = []
    for product in products:
        recommended_quantity = max(5 - int(product.stock or 0), 2)
        urgency = "critical" if (product.stock or 0) <= 0 else "high" if (product.stock or 0) == 1 else "medium"
        items.append(
            {
                "product_id": product.id,
                "product_name": product.title,
                "recommended_quantity": recommended_quantity,
                "urgency": urgency,
            }
        )
    return {
        "total_items": len(items),
        "items": items,
    }


@router.post("/optimize-structure")
async def optimize_inventory_structure(db: Session = Depends(get_db)):
    """优化库存结构"""
    high_performers = db.query(Product).filter(Product.stock.between(1, 5)).count()
    low_performers = db.query(Product).filter(Product.stock >= 10).count()
    recommendations = []
    if high_performers:
        recommendations.append("优先给低库存热卖款补货")
    if low_performers:
        recommendations.append("针对高库存商品做折扣或组合销售")
    if not recommendations:
        recommendations.append("当前库存结构相对均衡，保持观察即可")
    return {
        "success": True,
        "high_performers": high_performers,
        "low_performers": low_performers,
        "recommendations": recommendations,
    }

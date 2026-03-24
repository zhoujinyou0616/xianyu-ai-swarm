"""Marketing routes backed by merchant product data."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import Product, ProductKnowledge, SessionLocal

router = APIRouter(tags=["marketing"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_product(db: Session, product_id: str) -> Product:
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    return product


@router.get("/summary")
async def get_marketing_summary(db: Session = Depends(get_db)):
    top_product = db.query(Product).order_by(Product.stock.desc(), Product.price.desc()).first()
    knowledge_count = db.query(ProductKnowledge).count()
    return {
        "total_products": db.query(Product).count(),
        "active_products": db.query(Product).filter(Product.status == "active").count(),
        "knowledge_count": knowledge_count,
        "best_time": "20:00",
        "top_product": {
            "id": top_product.id,
            "title": top_product.title,
            "price": top_product.price,
        } if top_product else None,
    }


@router.post("/create-moment")
async def create_moment(product_id: str, style: str = "promotional", db: Session = Depends(get_db)):
    """生成朋友圈文案"""
    product = _get_product(db, product_id)
    hooks = {
        "promotional": f"捡漏机会来了，{product.title} 现在成色在线，现价 ¥{int(product.price or 0)}，喜欢的直接来聊。",
        "trust": f"{product.title} 已经整理检测过，功能正常，支持验货，诚心出的朋友可以直接私信。",
        "urgent": f"{product.title} 这批货不多了，库存 {product.stock} 件，先到先得，今晚确认我优先安排。",
    }
    return {
        "success": True,
        "content": hooks.get(style, hooks["promotional"]),
        "style": style,
    }


@router.post("/optimize-product")
async def optimize_product(product_id: str, db: Session = Depends(get_db)):
    """优化商品展示"""
    product = _get_product(db, product_id)
    optimized_title = f"【实拍现货】{product.title} | 成色好 | 支持验货"
    description = product.description or "功能正常，细节可拍，诚心出。"
    optimized_description = f"{description}\n\n卖点：现货在手、回复快、发货稳。"
    return {
        "success": True,
        "optimized_title": optimized_title,
        "optimized_description": optimized_description,
    }


@router.post("/execute-promotion")
async def execute_promotion(product_id: str, promotion_type: str, discount: float, db: Session = Depends(get_db)):
    """执行促销活动"""
    product = _get_product(db, product_id)
    final_price = round(float(product.price or 0) * (1 - discount), 2)
    return {
        "success": True,
        "message": f"{product.title} 已创建 {promotion_type} 活动，活动价 ¥{final_price}",
        "final_price": final_price,
    }


@router.get("/best-posting-time")
async def get_best_posting_time():
    """获取最佳发朋友圈时间"""
    return {
        "recommended_times": ["09:00", "12:00", "20:00", "22:00"],
        "best_time": "20:00",
    }

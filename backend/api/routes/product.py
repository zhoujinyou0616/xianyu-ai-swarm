"""商品路由 - 连接真实数据库"""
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

from database import SessionLocal, Product, ProductKnowledge
from backend.api.database import get_db_session

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("")
async def get_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    category: Optional[str] = None,
    keyword: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """获取商品列表"""
    query = db.query(Product).filter(~Product.xianyu_id.like("product_%"))
    
    if status:
        query = query.filter(Product.status == status)
    if category:
        query = query.filter(Product.category == category)
    if keyword:
        query = query.filter(Product.title.contains(keyword))
    
    total = query.count()
    products = query.offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "products": [
            {
                "id": p.id,
                "name": p.title,
                "price": p.price or 0,
                "stock": p.stock or 0,
                "status": "在售" if p.status == "active" else "已售",
                "image": None,
                "category": p.category,
                "create_time": p.created_at
            }
            for p in products
        ],
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.get("/{product_id}")
async def get_product(product_id: str, db: Session = Depends(get_db)):
    """获取商品详情"""
    p = db.query(Product).filter(Product.id == product_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="商品不存在")
    
    return {
        "id": p.id,
        "name": p.title,
        "price": p.price or 0,
        "stock": p.stock or 0,
        "status": "在售" if p.status == "active" else "已售",
        "description": p.description,
        "category": p.category,
        "create_time": p.created_at
    }


@router.get("/{product_id}/knowledge")
async def get_product_knowledge(product_id: str, db: Session = Depends(get_db)):
    """获取商品知识库"""
    knowledge = db.query(ProductKnowledge).filter(
        ProductKnowledge.product_id == product_id
    ).all()
    
    return {
        "product_id": product_id,
        "knowledge": [
            {
                "id": k.id,
                "question": k.knowledge_type,
                "answer": k.content
            }
            for k in knowledge
        ]
    }

"""采购相关API路由"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.api.database import get_db_session

router = APIRouter(tags=["procurement"])

@router.get("/inventory-status")
async def get_inventory_status(db: Session = Depends(get_db_session)):
    """获取库存状态"""
    return {
        "total_products": 10,
        "low_stock": 3,
        "out_of_stock": 1,
        "overstocked": 2
    }

@router.post("/predict-demand")
async def predict_demand(days: int = 7, db: Session = Depends(get_db_session)):
    """预测未来需求"""
    return {
        "days": days,
        "daily_avg": 5.2,
        "predicted_7_days": 40,
        "recommendation": "建议增加库存"
    }

@router.get("/purchase-list")
async def get_purchase_list(db: Session = Depends(get_db_session)):
    """获取采购清单"""
    return {
        "total_items": 4,
        "items": [
            {"product_id": "p1", "recommended_quantity": 20, "urgency": "critical"},
            {"product_id": "p2", "recommended_quantity": 15, "urgency": "high"}
        ]
    }

@router.post("/optimize-structure")
async def optimize_inventory_structure(db: Session = Depends(get_db_session)):
    """优化库存结构"""
    return {
        "success": True,
        "high_performers": 5,
        "low_performers": 2,
        "recommendations": ["增加热门商品库存", "清仓滞销商品"]
    }

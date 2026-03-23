"""营销决策 Agent - 降价时机、促销策略、内容营销"""
from typing import Dict
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from database import Product

class MarketingDecisionAgent:
    """营销决策 Agent - 降价时机、促销策略、内容营销"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def decide_price_reduction(self, product_id: str, days_listed: int, inventory_level: int) -> Dict:
        """决定降价策略"""
        try:
            product = self.db.query(Product).filter(Product.id == product_id).first()
            if not product:
                return {"error": "商品不存在"}
            
            should_reduce = False
            reduction_percentage = 0
            
            if days_listed > 30 and inventory_level > 5:
                should_reduce = True
                reduction_percentage = 0.15
            elif days_listed > 14 and inventory_level > 3:
                should_reduce = True
                reduction_percentage = 0.1
            
            recommendation = f"建议降价 {int(reduction_percentage * 100)}%" if should_reduce else "保持现价"
            
            return {
                "product_id": product_id,
                "current_price": product.price,
                "should_reduce": should_reduce,
                "reduction_percentage": reduction_percentage,
                "recommendation": recommendation
            }
        except Exception as e:
            return {"error": str(e)}
    
    def design_promotion_strategy(self, product_id: str, promotion_type: str = "limited") -> Dict:
        """设计促销策略"""
        try:
            product = self.db.query(Product).filter(Product.id == product_id).first()
            if not product:
                return {"error": "商品不存在"}
            
            return {
                "product_id": product_id,
                "promotion_type": promotion_type,
                "discount": 0.2,
                "expected_impact": "销量提升20%"
            }
        except Exception as e:
            return {"error": str(e)}

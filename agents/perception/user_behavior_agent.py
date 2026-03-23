"""用户行为感知 Agent - 浏览轨迹、收藏行为、咨询记录"""
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from database import Customer, Message
from backend.api.database import get_db_session

class UserBehaviorAgent:
    """用户行为感知 Agent - 浏览轨迹、收藏行为、咨询记录"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def track_browsing_history(self, customer_id: str, product_id: str, duration: int) -> Dict:
        """跟踪浏览历史"""
        try:
            customer = self.db.query(Customer).filter(Customer.id == customer_id).first()
            if not customer:
                return {"error": "客户不存在"}
            
            if not customer.behavior:
                customer.behavior = {}
            if "browsing_history" not in customer.behavior:
                customer.behavior["browsing_history"] = []
            
            customer.behavior["browsing_history"].append({
                "product_id": product_id,
                "duration": duration,
                "timestamp": datetime.now().isoformat()
            })
            self.db.commit()
            
            return {"success": True, "tracked": True}
        except Exception as e:
            self.db.rollback()
            return {"error": str(e)}
    
    def analyze_interest_preference(self, customer_id: str) -> Dict:
        """分析兴趣偏好"""
        try:
            customer = self.db.query(Customer).filter(Customer.id == customer_id).first()
            if not customer or not customer.behavior:
                return {"error": "数据不足"}
            
            browsing = customer.behavior.get("browsing_history", [])
            categories = {}
            for item in browsing:
                # 统计品类偏好
                cat = item.get("category", "unknown")
                categories[cat] = categories.get(cat, 0) + 1
            
            return {
                "customer_id": customer_id,
                "top_categories": sorted(categories.items(), key=lambda x: x[1], reverse=True)[:3],
                "browsing_count": len(browsing)
            }
        except Exception as e:
            return {"error": str(e)}

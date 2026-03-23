"""发货 Agent - 智能快递选择和特殊商品处理"""
import sys
import os
from typing import Dict, List, Optional
from datetime import datetime
import sys
sys.path.insert(0, '/Users/eugene/ownerspace/xianyu-ai-swarm')
from database import SessionLocal, Product, Transaction
from backend.api.database import get_db_session
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

class ShippingAgent:
    """发货 Agent - 智能快递选择和特殊商品处理"""
    
    def __init__(self, db: Session = Depends(get_db)):
        self.db = db
        
        # 快递配置
        self.couriers = {
            "顺丰": {"base_price": 18, "speed": "fast", "service": "excellent"},
            "圆通": {"base_price": 8, "speed": "medium", "service": "good"},
            "中通": {"base_price": 8, "speed": "medium", "service": "good"},
            "韵达": {"base_price": 7, "speed": "medium", "service": "normal"},
            "申通": {"base_price": 8, "speed": "medium", "service": "good"}
        }
    
    def select_courier(self, product_id: str, destination: str, urgency: str = "normal") -> Dict:
        """智能选择快递"""
        try:
            product = self.db.query(Product).filter(Product.id == product_id).first()
            if not product:
                return {"error": "商品不存在"}
            
            # 计算运费
            weight = product.weight or 1.0
            base_price = 8
            
            # 根据商品类型选择快递
            if product.category in ["电子产品", "贵重物品"]:
                recommended_courier = "顺丰"
                reason = "贵重物品,推荐顺丰保价"
            elif product.category in ["玻璃制品", "易碎品"]:
                recommended_courier = "顺丰"
                reason = "易碎品,推荐顺丰专业包装"
            elif urgency == "urgent":
                recommended_courier = "顺丰"
                reason = "急件,选择最快快递"
            else:
                # 选择性价比最高的
                recommended_courier = "圆通"
                reason = "普通商品,性价比最优"
            
            courier_info = self.couriers.get(recommended_courier, {})
            
            return {
                "product_id": product_id,
                "destination": destination,
                "recommended_courier": recommended_courier,
                "courier_info": courier_info,
                "estimated_price": courier_info.get("base_price", 8) * weight,
                "estimated_days": 1 if courier_info.get("speed") == "fast" else 3,
                "reason": reason,
                "special_handling": self._check_special_handling(product)
            }
        except Exception as e:
            return {"error": str(e)}
    
    def _check_special_handling(self, product: Product) -> List[str]:
        """检查是否需要特殊处理"""
        handling = []
        
        if product.category == "电子产品":
            handling.extend(["防震包装", "静电袋", "保价服务"])
        elif product.category == "玻璃制品":
            handling.extend(["泡沫加固", "易碎标签", "保价服务"])
        elif product.category == "食品":
            handling.extend(["真空包装", "冷链运输"])
        elif product.weight and product.weight > 5:
            handling.append("重物包装")
        
        return handling
    
    def generate_shipping_label(self, transaction_id: str) -> Dict:
        """生成发货标签"""
        try:
            transaction = self.db.query(Transaction).filter(Transaction.id == transaction_id).first()
            if not transaction:
                return {"error": "交易不存在"}
            
            # 生成发货信息
            shipping_label = {
                "transaction_id": transaction_id,
                "customer_name": transaction.customer.name,
                "customer_address": transaction.shipping_address or "待填写",
                "product_name": transaction.product.title,
                "courier": "顺丰",
                "tracking_number": f"SF{datetime.now().timestamp()}",
                "created_at": datetime.now().isoformat()
            }
            
            return {
                "success": True,
                "shipping_label": shipping_label,
                "recommendation": "请打印标签并联系快递"
            }
        except Exception as e:
            return {"error": str(e)}
    
    def track_shipment(self, tracking_number: str) -> Dict:
        """跟踪物流信息"""
        # TODO: 调用实际快递API
        return {
            "tracking_number": tracking_number,
            "status": "运输中",
            "current_location": "上海分拣中心",
            "estimated_arrival": (datetime.now()).isoformat(),
            "history": [
                {"time": "2026-03-23 10:00", "status": "已揽收"},
                {"time": "2026-03-23 12:00", "status": "运输中"}
            ]
        }

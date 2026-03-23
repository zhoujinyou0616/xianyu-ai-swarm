"""采购 Agent - 智能采购建议和需求预测"""
import sys
import os
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import sys
sys.path.insert(0, '/Users/eugene/ownerspace/xianyu-ai-swarm')
from database import SessionLocal, Product, Transaction
from backend.api.database import get_db_session
from sqlalchemy.orm import Session
from sqlalchemy import func

class ProcurementAgent:
    """采购 Agent - 智能采购建议和需求预测"""
    
    def __init__(self, db: Session = Depends(get_db)):
        self.db = db
    
    def analyze_inventory_status(self) -> Dict:
        """分析库存状态"""
        try:
                products = self.db.query(Product).all()
                
                inventory_status = {
                    "total_products": len(products),
                    "low_stock": [],
                    "out_of_stock": [],
                    "overstocked": []
                }
                
                for product in products:
                    if product.stock == 0:
                        inventory_status["out_of_stock"].append({
                            "product_id": product.id,
                            "product_name": product.title,
                            "stock": 0,
                            "urgency": "critical"
                        })
                    elif product.stock <= 2:
                        inventory_status["low_stock"].append({
                            "product_id": product.id,
                            "product_name": product.title,
                            "stock": product.stock,
                            "urgency": "high"
                        })
                    elif product.stock > 20:
                        inventory_status["overstocked"].append({
                            "product_id": product.id,
                            "product_name": product.title,
                            "stock": product.stock,
                            "urgency": "low"
                        })
                
                return {
                    "success": True,
                    "inventory_status": inventory_status,
                    "summary": {
                        "out_of_stock_count": len(inventory_status["out_of_stock"]),
                        "low_stock_count": len(inventory_status["low_stock"]),
                        "overstocked_count": len(inventory_status["overstocked"])
                    },
                    "recommendation": "需要立即补货" if inventory_status["out_of_stock"] else "库存正常"
                }
        except Exception as e:
            return {"error": str(e)}
    
    def predict_demand(self, days: int = 7) -> Dict:
        """预测未来需求"""
        try:
            # 获取历史销售数据
            sales = self.db.query(Transaction).filter(
                Transaction.status == "completed",
                Transaction.create_time >= datetime.now() - timedelta(days=30)
            ).all()
            
            if not sales:
                return {"error": "无历史数据"}
            
            # 按商品统计销售
            product_sales = {}
            for sale in sales:
                pid = sale.product_id
                if pid not in product_sales:
                    product_sales[pid] = 0
                product_sales[pid] += 1
            
            # 计算日均销售
            daily_avg = len(sales) / 30
            
            # 预测未来需求
            predicted_demand = {}
            for pid, count in product_sales.items():
                daily_rate = count / 30
                predicted_demand[pid] = {
                    "daily_rate": daily_rate,
                    "predicted_7_days": int(daily_rate * days * 1.1),  # 增加10%安全边际
                    "predicted_30_days": int(daily_rate * 30 * 1.2)
                }
            
            return {
                "success": True,
                "days": days,
                "daily_avg": daily_avg,
                "predicted_demand": predicted_demand,
                "recommendation": "根据预测结果调整库存"
            }
        except Exception as e:
            return {"error": str(e)}
    
    def generate_purchase_list(self) -> Dict:
        """生成采购清单"""
        try:
            # 分析库存状态
            inventory = self.analyze_inventory_status()
            if "error" in inventory:
                return inventory
            
            # 预测需求
            demand = self.predict_demand(7)
            if "error" in demand:
                return demand
            
            # 生成采购清单
            purchase_list = []
            
            # 缺货商品
            for item in inventory["inventory_status"]["out_of_stock"]:
                predicted = demand["predicted_demand"].get(item["product_id"], {})
                purchase_list.append({
                    "product_id": item["product_id"],
                    "product_name": item["product_name"],
                    "current_stock": 0,
                    "recommended_quantity": predicted.get("predicted_7_days", 10),
                    "urgency": "critical",
                    "estimated_cost": None  # 需要查询成本
                })
            
            # 低库存商品
            for item in inventory["inventory_status"]["low_stock"]:
                predicted = demand["predicted_demand"].get(item["product_id"], {})
                recommended = predicted.get("predicted_7_days", 10) - item["stock"]
                purchase_list.append({
                    "product_id": item["product_id"],
                    "product_name": item["product_name"],
                    "current_stock": item["stock"],
                    "recommended_quantity": recommended,
                    "urgency": "high",
                    "estimated_cost": None
                })
            
            return {
                "success": True,
                "purchase_list": purchase_list,
                "total_items": len(purchase_list),
                "generated_at": datetime.now().isoformat(),
                "recommendation": "请根据采购清单补货"
            }
        except Exception as e:
            return {"error": str(e)}
    
    def optimize_inventory_structure(self) -> Dict:
        """优化库存结构"""
        try:
            products = self.db.query(Product).all()
            
            # 分析商品表现
            high_performers = []
            low_performers = []
            
            for product in products:
                sales = self.db.query(Transaction).filter(
                    Transaction.product_id == product.id,
                    Transaction.status == "completed"
                ).count()
                
                if sales > 10:
                    high_performers.append({
                        "product_id": product.id,
                        "product_name": product.title,
                        "sales": sales,
                        "recommendation": "增加库存"
                    })
                elif sales < 3 and product.stock > 5:
                    low_performers.append({
                        "product_id": product.id,
                        "product_name": product.title,
                        "sales": sales,
                        "stock": product.stock,
                        "recommendation": "考虑清仓"
                    })
            
            return {
                "success": True,
                "high_performers": high_performers,
                "low_performers": low_performers,
                "recommendations": {
                    "increase_stock": [p["product_id"] for p in high_performers],
                    "reduce_stock": [p["product_id"] for p in low_performers],
                    "discontinue": [p["product_id"] for p in low_performers if p["sales"] == 0]
                }
            }
        except Exception as e:
            return {"error": str(e)}

"""风险控制 Agent - 异常检测、欺诈识别、应急响应"""
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from database import Customer, Transaction, Message
from backend.api.database import get_db_session

class RiskControlAgent:
    """风险控制 Agent - 异常检测、欺诈识别、应急响应"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def detect_anomaly(self, transaction_id: str) -> Dict:
        """检测异常交易"""
        try:
            transaction = self.db.query(Transaction).filter(Transaction.id == transaction_id).first()
            if not transaction:
                return {"error": "交易不存在"}
            
            risk_score = 0
            alerts = []
            
            # 检查金额异常
            if transaction.amount > 10000:
                risk_score += 30
                alerts.append("高额交易")
            
            # 检查频率异常
            recent_count = self.db.query(Transaction).filter(
                Transaction.customer_id == transaction.customer_id,
                Transaction.create_time >= datetime.now() - timedelta(hours=24)
            ).count()
            
            if recent_count > 10:
                risk_score += 40
                alerts.append("高频交易")
            
            return {
                "transaction_id": transaction_id,
                "risk_score": risk_score,
                "alerts": alerts,
                "status": "high_risk" if risk_score > 50 else "medium_risk" if risk_score > 20 else "safe"
            }
        except Exception as e:
            return {"error": str(e)}
    
    def handle_emergency(self, emergency_type: str, data: Dict) -> Dict:
        """处理紧急情况"""
        return {
            "emergency_type": emergency_type,
            "handled": True,
            "timestamp": datetime.now().isoformat(),
            "recommendation": "立即人工介入"
        }

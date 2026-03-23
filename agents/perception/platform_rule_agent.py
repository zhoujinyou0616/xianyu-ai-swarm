"""平台规则感知 Agent - 政策变化、违规风险、风控信号"""
import sys
import os
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import sys
sys.path.insert(0, '/Users/eugene/ownerspace/xianyu-ai-swarm')
from database import SessionLocal, Customer, Message, Transaction
from backend.api.database import get_db_session
from sqlalchemy.orm import Session

class PlatformRuleAgent:
    """平台规则感知 Agent - 政策变化、违规风险、风控信号"""
    
    def __init__(self, db: Session = Depends(get_db)):
        self.db = db
    
    def detect_violation_risk(self, content: str, action_type: str) -> Dict:
        """检测违规风险"""
        # 违规关键词库
        violation_keywords = {
            "ad": ["微信", "QQ", "加我", "私聊", "转账", "支付宝"],
            "spam": ["重复", "刷单", "好评返现"],
            "fraud": ["假货", "高仿", "A货"],
            "price_manipulation": ["原价", "划线价", "虚假折扣"]
        }
        
        detected_risks = []
        
        # 检测违规
        for category, keywords in violation_keywords.items():
            for keyword in keywords:
                if keyword in content:
                    detected_risks.append({
                        "category": category,
                        "keyword": keyword,
                        "severity": "high" if category in ["ad", "fraud"] else "medium"
                    })
        
        return {
            "has_risk": len(detected_risks) > 0,
            "risks": detected_risks,
            "recommendation": "需要修改内容" if detected_risks else "内容安全"
        }
    
    def monitor_policy_changes(self) -> Dict:
        """监控平台政策变化"""
        # TODO: 实现实际的爬虫监控
        # 这里应该爬取闲鱼官方公告页面
        return {
            "last_check": datetime.now().isoformat(),
            "policy_changes": [],
            "recommendation": "政策稳定,无重大变化"
        }
    
    def check_account_health(self, account_id: str) -> Dict:
        """检查账号健康状况"""
        try:
            # 获取账号活动
            messages = self.db.query(Message).filter(
                Message.create_time >= datetime.now() - timedelta(days=7)
            ).count()
            
            transactions = self.db.query(Transaction).filter(
                Transaction.create_time >= datetime.now() - timedelta(days=7)
            ).count()
            
            # 计算健康分数
            health_score = 100
            
            # 过高活动可能触发风控
            if messages > 500:
                health_score -= 30
            
            if transactions > 100:
                health_score -= 20
            
            return {
                "account_id": account_id,
                "health_score": health_score,
                "messages_last_7_days": messages,
                "transactions_last_7_days": transactions,
                "status": "healthy" if health_score > 70 else "warning" if health_score > 40 else "risk",
                "recommendation": {
                    "healthy": "账号状态良好",
                    "warning": "活动频繁,建议降低频率",
                    "risk": "账号风险高,立即检查"
                }.get("healthy" if health_score > 70 else "warning" if health_score > 40 else "risk")
            }
        except Exception as e:
            return {"error": str(e)}
    
    def detect_wind_control_signals(self) -> Dict:
        """检测风控信号"""
        try:
            # 检查异常模式
            anomalies = []
            
            # 1. 消息频率异常
            messages_last_hour = self.db.query(Message).filter(
                Message.create_time >= datetime.now() - timedelta(hours=1)
            ).count()
            
            if messages_last_hour > 100:
                anomalies.append({
                    "type": "high_message_frequency",
                    "count": messages_last_hour,
                    "threshold": 100,
                    "severity": "high"
                })
            
            # 2. 退款率异常
            refunds = self.db.query(Transaction).filter(
                Transaction.status == "refunded",
                Transaction.create_time >= datetime.now() - timedelta(days=7)
            ).count()
            
            completed = self.db.query(Transaction).filter(
                Transaction.status == "completed",
                Transaction.create_time >= datetime.now() - timedelta(days=7)
            ).count()
            
            if completed > 0:
                refund_rate = refunds / completed
                if refund_rate > 0.2:
                    anomalies.append({
                        "type": "high_refund_rate",
                        "rate": refund_rate,
                        "threshold": 0.2,
                        "severity": "medium"
                    })
            
            # 3. 转化率异常
            total_conversations = self.db.query(Message).count()
            if total_conversations > 0:
                conversion_rate = completed / total_conversations
                if conversion_rate < 0.05:
                    anomalies.append({
                        "type": "low_conversion_rate",
                        "rate": conversion_rate,
                        "threshold": 0.05,
                        "severity": "medium"
                    })
            
            return {
                "has_anomalies": len(anomalies) > 0,
                "anomalies": anomalies,
                "recommendation": "需要调整策略" if anomalies else "系统正常"
            }
        except Exception as e:
            return {"error": str(e)}

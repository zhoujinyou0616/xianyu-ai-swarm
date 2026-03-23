"""
记忆层 - 客户画像 Agent
负责构建和维护客户画像
"""

from base_agent import BaseAgent
from typing import Dict, Any, Optional
from loguru import logger
from database import SessionLocal, Customer
from vector_db import VectorDatabase
import json


class CustomerProfileAgent(BaseAgent):
    """客户画像 Agent - 记忆层核心"""
    
    def __init__(self, message_bus):
        """初始化客户画像 Agent"""
        super().__init__("customer_profile", message_bus)
        self.db = SessionLocal()
        self.vdb = VectorDatabase("./data/chroma_customer")
        self.profile_count = 0
        logger.info(f"👤 {self.name} 初始化完成")
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息
        
        Args:
            message: 消息内容
            
        Returns:
            处理结果
        """
        action = message.get("action")
        
        if action == "message_received":
            return await self.handle_message(message["payload"])
        elif action == "get_profile":
            return await self.get_profile(message["payload"])
        elif action == "update_profile":
            return await self.update_profile(message["payload"])
        else:
            return {"error": f"未知动作: {action}"}
    
    async def handle_message(self, message_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息并更新画像
        
        Args:
            message_data: 消息数据
            
        Returns:
            更新后的画像
        """
        customer_id = message_data.get("customer_id")
        
        # 获取或创建画像
        profile = await self.get_or_create_profile(customer_id)
        
        # 更新画像
        await self._update_from_message(profile, message_data)
        
        # 发布到大脑层
        await self.publish("brain", "customer_profile_ready", {
            "customer_id": customer_id,
            "profile": profile,
            "message": message_data
        })
        
        return profile
    
    async def get_or_create_profile(self, customer_id: str) -> Dict[str, Any]:
        """
        获取或创建客户画像
        
        Args:
            customer_id: 客户ID
            
        Returns:
            客户画像
        """
        # 从数据库查询
        customer = self.db.query(Customer).filter_by(id=customer_id).first()
        
        if not customer:
            # 创建新客户
            customer = Customer(
                id=customer_id,
                xianyu_id=f"xianyu_{customer_id}",
                behavior={},
                preferences={},
                purchase_history=[]
            )
            self.db.add(customer)
            self.db.commit()
            logger.info(f"✨ 创建新客户: {customer_id}")
        
        # 构建画像
        profile = {
            "id": customer.id,
            "xianyu_id": customer.xianyu_id,
            "name": customer.name,
            "region": customer.region,
            "age_range": customer.age_range,
            "spending_power": customer.spending_power,
            "clv_score": customer.clv_score,
            "risk_level": customer.risk_level,
            "behavior": customer.behavior or {},
            "preferences": customer.preferences or {},
            "purchase_history": customer.purchase_history or []
        }
        
        return profile
    
    async def get_profile(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """获取客户画像"""
        customer_id = params.get("customer_id")
        return await self.get_or_create_profile(customer_id)
    
    async def update_profile(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """更新客户画像"""
        customer_id = params.get("customer_id")
        updates = params.get("updates", {})
        
        customer = self.db.query(Customer).filter_by(id=customer_id).first()
        
        if customer:
            for key, value in updates.items():
                if hasattr(customer, key):
                    setattr(customer, key, value)
            
            self.db.commit()
            logger.info(f"📝 客户画像已更新: {customer_id}")
            
            # 更新向量库
            await self._update_vector_profile(customer)
        
        return await self.get_or_create_profile(customer_id)
    
    async def _update_from_message(self, profile: Dict[str, Any], message_data: Dict[str, Any]):
        """从消息更新画像"""
        customer_id = profile["id"]
        customer = self.db.query(Customer).filter_by(id=customer_id).first()
        
        if customer:
            # 初始化行为数据
            if not customer.behavior:
                customer.behavior = {}
            
            # 更新消息统计
            customer.behavior["message_count"] = customer.behavior.get("message_count", 0) + 1
            
            # 更新意图统计
            intent = message_data.get("intent", "unknown")
            intent_key = f"intent_{intent}"
            customer.behavior[intent_key] = customer.behavior.get(intent_key, 0) + 1
            
            # 更新最后活跃时间
            customer.behavior["last_active"] = message_data.get("timestamp")
            
            # 根据意图判断购买倾向
            if intent == "purchase_intent":
                customer.behavior["purchase_intent_score"] = customer.behavior.get("purchase_intent_score", 0) + 1
            
            # 计算客户价值评分 (CLV)
            customer.clv_score = self._calculate_clv(customer.behavior)
            
            # 评估风险等级
            customer.risk_level = self._assess_risk(customer.behavior)
            
            self.db.commit()
            self.profile_count += 1
            
            logger.info(f"📊 画像已更新: {customer_id} | CLV: {customer.clv_score:.2f} | 风险: {customer.risk_level}")
    
    def _calculate_clv(self, behavior: Dict[str, Any]) -> float:
        """计算客户生命周期价值"""
        score = 0.0
        
        # 消息频率
        message_count = behavior.get("message_count", 0)
        score += min(message_count * 0.5, 10)
        
        # 购买意图
        purchase_intent = behavior.get("purchase_intent_score", 0)
        score += purchase_intent * 2
        
        # 议价次数
        negotiation_count = behavior.get("intent_negotiation", 0)
        score -= negotiation_count * 0.5
        
        return max(0, score)
    
    def _assess_risk(self, behavior: Dict[str, Any]) -> str:
        """评估客户风险等级"""
        complaint_count = behavior.get("intent_complaint", 0)
        
        if complaint_count > 2:
            return "HIGH"
        elif complaint_count > 0:
            return "MEDIUM"
        else:
            return "LOW"
    
    async def _update_vector_profile(self, customer: Customer):
        """更新向量画像"""
        # 构建画像摘要
        summary = f"{customer.name or '客户'}, {customer.region or '未知地区'}, "
        summary += f"消费能力: {customer.spending_power or '中等'}, "
        summary += f"CLV评分: {customer.clv_score:.1f}, "
        summary += f"风险等级: {customer.risk_level}"
        
        # 添加到向量库
        self.vdb.add_customer_profile(
            customer.id,
            summary,
            metadata={
                "region": customer.region,
                "clv_score": customer.clv_score,
                "risk_level": customer.risk_level
            }
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "profile_count": self.profile_count,
            "status": self.status
        }
    
    def cleanup(self):
        """清理资源"""
        self.db.close()

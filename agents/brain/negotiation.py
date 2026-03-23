"""
大脑层 - 议价策略 Agent
负责智能议价和动态定价
"""

from base_agent import BaseAgent
from typing import Dict, Any, List
from loguru import logger
from database import SessionLocal, Product


class NegotiationAgent(BaseAgent):
    """议价策略 Agent - 大脑层"""
    
    # 客户类型策略
    STRATEGIES = {
        "温和型": {
            "initial_discount": 0.05,
            "max_discount": 0.15,
            "counter_steps": [0.05, 0.08, 0.12, 0.15]
        },
        "激进型": {
            "initial_discount": 0.10,
            "max_discount": 0.25,
            "counter_steps": [0.10, 0.15, 0.20, 0.25]
        },
        "专家型": {
            "initial_discount": 0.03,
            "max_discount": 0.10,
            "counter_steps": [0.03, 0.05, 0.08, 0.10]
        }
    }
    
    def __init__(self, message_bus):
        """初始化议价策略 Agent"""
        super().__init__("negotiation", message_bus)
        self.db = SessionLocal()
        self.negotiation_count = 0
        self.negotiation_history = {}
        logger.info(f"💰 {self.name} 初始化完成")
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息
        
        Args:
            message: 消息内容
            
        Returns:
            处理结果
        """
        action = message.get("action")
        
        if action == "negotiate":
            return await self.negotiate(message["payload"])
        elif action == "get_strategy":
            return await self.get_strategy(message["payload"])
        elif action == "update_price":
            return await self.update_price(message["payload"])
        else:
            return {"error": f"未知动作: {action}"}
    
    async def negotiate(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        智能议价
        
        Args:
            params: 议价参数
            
        Returns:
            议价结果
        """
        customer_id = params.get("customer_id")
        product_id = params.get("product_id")
        offer_price = params.get("offer_price")
        
        # 1. 获取商品信息
        product = self.db.query(Product).filter_by(id=product_id).first()
        
        if not product:
            return {"error": "商品不存在"}
        
        base_price = product.price
        cost = product.cost or base_price * 0.6  # 默认成本
        
        # 2. 识别客户类型
        customer_type = await self.classify_customer(customer_id, params)
        
        # 3. 选择策略
        strategy = self.STRATEGIES[customer_type]
        
        # 4. 获取议价历史
        history_key = f"{customer_id}_{product_id}"
        if history_key not in self.negotiation_history:
            self.negotiation_history[history_key] = {
                "round": 0,
                "offers": [],
                "counters": []
            }
        
        history = self.negotiation_history[history_key]
        history["round"] += 1
        history["offers"].append(offer_price)
        
        # 5. 计算反报价
        counter_offer = await self.calculate_counter_offer(
            base_price,
            cost,
            offer_price,
            strategy,
            history["round"]
        )
        
        # 6. 生成回复
        reply = await self.generate_negotiation_reply(
            counter_offer,
            customer_type,
            history["round"]
        )
        
        history["counters"].append(counter_offer)
        self.negotiation_count += 1
        
        # 发布到行动层
        await self.publish("action", "execute_action", {
            "action": "reply_message",
            "message": reply,
            "customer_id": customer_id,
            "product_id": product_id
        })
        
        logger.info(f"💰 议价: 客户出价 {offer_price} → 反报价 {counter_offer} (策略: {customer_type})")
        
        return {
            "customer_id": customer_id,
            "product_id": product_id,
            "base_price": base_price,
            "offer_price": offer_price,
            "counter_offer": counter_offer,
            "strategy": customer_type,
            "round": history["round"],
            "message": reply
        }
    
    async def classify_customer(self, customer_id: str, params: Dict[str, Any]) -> str:
        """
        识别客户类型
        
        Args:
            customer_id: 客户ID
            params: 参数
            
        Returns:
            客户类型
        """
        # 基于行为数据分类
        behavior = params.get("behavior", {})
        
        # 议价次数多 → 激进型
        if behavior.get("intent_negotiation", 0) > 3:
            return "激进型"
        
        # 购买意向强 → 温和型
        if behavior.get("purchase_intent_score", 0) > 2:
            return "温和型"
        
        # 默认温和型
        return "温和型"
    
    async def calculate_counter_offer(
        self,
        base_price: float,
        cost: float,
        offer_price: float,
        strategy: Dict[str, Any],
        round_num: int
    ) -> float:
        """
        计算反报价
        
        Args:
            base_price: 基础价格
            cost: 成本价格
            offer_price: 客户出价
            strategy: 议价策略
            round_num: 议价轮次
            
        Returns:
            反报价
        """
        # 最低价（不低于成本）
        min_price = cost * 1.1  # 至少 10% 利润
        
        # 计算折扣步进
        counter_steps = strategy["counter_steps"]
        discount_index = min(round_num - 1, len(counter_steps) - 1)
        discount = counter_steps[discount_index]
        
        # 计算反报价
        counter_offer = base_price * (1 - discount)
        
        # 确保不低于最低价
        counter_offer = max(counter_offer, min_price)
        
        # 如果客户出价高于反报价，接受客户出价
        if offer_price >= counter_offer:
            return offer_price
        
        # 四舍五入到整数
        return round(counter_offer)
    
    async def generate_negotiation_reply(
        self,
        counter_offer: float,
        customer_type: str,
        round_num: int
    ) -> str:
        """
        生成议价回复
        
        Args:
            counter_offer: 反报价
            customer_type: 客户类型
            round_num: 议价轮次
            
        Returns:
            回复内容
        """
        if round_num == 1:
            return f"老板好！这个价格确实有点低了，最低可以给您 {counter_offer:.0f} 元，已经是底价了~"
        elif round_num == 2:
            return f"老板，这个价格真的不行了，最低 {counter_offer:.0f} 元，再低就亏本了~"
        elif round_num == 3:
            return f"好吧老板，看您诚心要，就 {counter_offer:.0f} 元给您吧，真的最低了！"
        else:
            return f"老板，{counter_offer:.0f} 元真的是最低价了，不能再少了~"
    
    async def get_strategy(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """获取议价策略"""
        customer_type = params.get("customer_type", "温和型")
        return {
            "customer_type": customer_type,
            "strategy": self.STRATEGIES[customer_type]
        }
    
    async def update_price(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """更新商品价格"""
        product_id = params.get("product_id")
        new_price = params.get("new_price")
        
        product = self.db.query(Product).filter_by(id=product_id).first()
        
        if product:
            product.price = new_price
            self.db.commit()
            logger.info(f"📝 商品价格已更新: {product_id} → {new_price}")
        
        return {"product_id": product_id, "new_price": new_price}
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "negotiation_count": self.negotiation_count,
            "active_negotiations": len(self.negotiation_history),
            "status": self.status
        }
    
    def cleanup(self):
        """清理资源"""
        self.db.close()

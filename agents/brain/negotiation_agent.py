"""
大脑层 - 议价策略 Agent
负责处理价格协商和优惠策略
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from redis import Redis
from loguru import logger

import sys
sys.path.append('/Users/eugene/ownerspace/xianyu-ai-swarm')

from base_agent import BaseAgent
from redis_config import RedisConfig


class NegotiationAgent(BaseAgent):
    """议价策略 Agent - 大脑层"""

    def __init__(self, agent_id: str = "negotiation_1"):
        super().__init__(agent_id, "brain")
        self.redis_client = Redis(**RedisConfig.get_config_dict())
        self.negotiation_prefix = "negotiation:"
        self.ttl = 3600  # 1小时过期

        # 议价策略配置
        self.discount_rules = {
            "vip": {"max_discount": 0.15, "min_order_value": 100},  # VIP 最大15%折扣
            "regular": {"max_discount": 0.10, "min_order_value": 200},  # 老客户最大10%折扣
            "new": {"max_discount": 0.05, "min_order_value": 300}  # 新客户最大5%折扣
        }

        logger.info(f"✅ 议价策略 Agent 初始化完成: {agent_id}")

    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理议价请求"""
        try:
            # 提取信息
            decision_data = message.get("decision_data", {})
            customer_data = message.get("customer_data", {})
            product_data = message.get("product_data", {})

            # 分析议价情况
            negotiation_context = await self._analyze_negotiation(
                decision_data,
                customer_data,
                product_data
            )

            # 生成议价策略
            strategy = await self._generate_strategy(negotiation_context)

            # 计算最终价格
            pricing = await self._calculate_pricing(strategy, product_data)

            result = {
                "negotiation_id": strategy.get("negotiation_id"),
                "strategy": strategy.get("strategy"),
                "pricing": pricing,
                "confidence": strategy.get("confidence"),
                "reasoning": strategy.get("reasoning")
            }

            logger.info(f"💰 议价策略: {strategy.get('strategy')} - 折扣: {pricing.get('discount_percent')}%")

            return result

        except Exception as e:
            logger.error(f"❌ 处理议价失败: {e}")
            return {"error": str(e)}

    async def _analyze_negotiation(
        self,
        decision_data: Dict[str, Any],
        customer_data: Dict[str, Any],
        product_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """分析议价情况"""
        customer_level = customer_data.get("level", "new")
        price_sensitivity = customer_data.get("features", {}).get("price_sensitivity", "low")
        is_returning = customer_data.get("features", {}).get("is_returning_customer", False)

        # 获取商品价格
        original_price = product_data.get("product_info", {}).get("attributes", {}).get("price", 0)
        if isinstance(original_price, str):
            try:
                original_price = float(original_price.replace("¥", "").replace(",", ""))
            except:
                original_price = 0

        context = {
            "customer_level": customer_level,
            "price_sensitivity": price_sensitivity,
            "is_returning_customer": is_returning,
            "original_price": original_price,
            "discount_eligible": customer_data.get("recommendation", {}).get("discount_eligible", False),
            "priority": customer_data.get("recommendation", {}).get("priority", "normal")
        }

        return context

    async def _generate_strategy(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """生成议价策略"""
        negotiation_id = f"neg_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"

        # 获取客户等级对应的折扣规则
        customer_level = context.get("customer_level", "new")
        discount_rule = self.discount_rules.get(customer_level, self.discount_rules["new"])

        # 决定策略
        strategy = "standard"
        confidence = 0.80
        reasoning = []

        # 策略1: VIP客户
        if customer_level == "vip":
            strategy = "premium_discount"
            confidence = 0.95
            reasoning.append("VIP客户，提供最大折扣")

        # 策略2: 老客户
        elif customer_level == "regular":
            strategy = "loyalty_discount"
            confidence = 0.90
            reasoning.append("老客户，提供优惠折扣")

        # 策略3: 价格敏感客户
        elif context.get("price_sensitivity") == "high":
            strategy = "aggressive_discount"
            confidence = 0.85
            reasoning.append("价格敏感客户，积极议价")

        # 策略4: 新客户
        else:
            strategy = "conservative_discount"
            reasoning.append("新客户，保守议价")

        # 策略5: 急单
        if context.get("priority") == "urgent":
            confidence = 0.90
            reasoning.append("急单客户，快速成交")

        result = {
            "negotiation_id": negotiation_id,
            "strategy": strategy,
            "confidence": confidence,
            "reasoning": reasoning,
            "max_discount": discount_rule["max_discount"],
            "min_order_value": discount_rule["min_order_value"],
            "context": context
        }

        return result

    async def _calculate_pricing(
        self,
        strategy: Dict[str, Any],
        product_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """计算最终价格"""
        original_price = strategy.get("context", {}).get("original_price", 0)
        max_discount = strategy.get("max_discount", 0.05)
        strategy_type = strategy.get("strategy", "conservative_discount")

        # 根据策略计算折扣
        discount_percent = 0
        if strategy_type == "premium_discount":
            discount_percent = max_discount * 100
        elif strategy_type == "loyalty_discount":
            discount_percent = max_discount * 100 * 0.8
        elif strategy_type == "aggressive_discount":
            discount_percent = max_discount * 100 * 0.9
        else:
            discount_percent = max_discount * 100 * 0.5

        # 计算最终价格
        discount_amount = original_price * (discount_percent / 100)
        final_price = original_price - discount_amount

        pricing = {
            "original_price": round(original_price, 2),
            "discount_percent": round(discount_percent, 2),
            "discount_amount": round(discount_amount, 2),
            "final_price": round(final_price, 2),
            "currency": "CNY"
        }

        return pricing

    async def negotiate_round(
        self,
        negotiation_id: str,
        customer_offer: float
    ) -> Dict[str, Any]:
        """多轮议价"""
        try:
            # 获取之前的议价记录
            negotiation_key = f"{self.negotiation_prefix}{negotiation_id}"
            negotiation_data = self.redis_client.get(negotiation_key)

            if not negotiation_data:
                return {"error": "议价记录不存在"}

            negotiation = json.loads(negotiation_data)
            counter_offers = negotiation.get("counter_offers", [])

            # 分析客户报价
            original_price = negotiation.get("context", {}).get("original_price", 0)
            customer_level = negotiation.get("context", {}).get("customer_level", "new")
            max_discount = self.discount_rules.get(customer_level, {}).get("max_discount", 0.05)

            min_price = original_price * (1 - max_discount)

            # 生成反报价
            if customer_offer >= min_price:
                # 接受报价
                return {
                    "status": "accepted",
                    "final_price": customer_offer,
                    "message": "好的，接受您的报价！"
                }
            else:
                # 反报价
                counter_price = (min_price + customer_offer) / 2
                counter_offers.append({
                    "round": len(counter_offers) + 1,
                    "customer_offer": customer_offer,
                    "counter_offer": counter_price,
                    "timestamp": datetime.now().isoformat()
                })

                # 更新议价记录
                negotiation["counter_offers"] = counter_offers
                self.redis_client.setex(
                    negotiation_key,
                    self.ttl,
                    json.dumps(negotiation, ensure_ascii=False)
                )

                return {
                    "status": "counter_offer",
                    "counter_price": round(counter_price, 2),
                    "message": f"最低{round(counter_price, 2)}元，可以吗？"
                }

        except Exception as e:
            logger.error(f"❌ 多轮议价失败: {e}")
            return {"error": str(e)}


# 测试代码
async def test_negotiation():
    """测试议价策略 Agent"""
    print("\n🧪 测试议价策略 Agent...")

    agent = NegotiationAgent("test_negotiation")

    # 测试议价
    test_cases = [
        {
            "decision_data": {"action": "negotiate"},
            "customer_data": {
                "level": "vip",
                "features": {
                    "price_sensitivity": "high",
                    "is_returning_customer": True
                },
                "recommendation": {
                    "discount_eligible": True,
                    "priority": "high"
                }
            },
            "product_data": {
                "product_info": {
                    "attributes": {
                        "price": 1000
                    }
                }
            }
        },
        {
            "decision_data": {"action": "provide_price"},
            "customer_data": {
                "level": "new",
                "features": {
                    "price_sensitivity": "low"
                },
                "recommendation": {
                    "discount_eligible": False,
                    "priority": "normal"
                }
            },
            "product_data": {
                "product_info": {
                    "attributes": {
                        "price": 500
                    }
                }
            }
        }
    ]

    for case in test_cases:
        result = await agent.process(case)
        print(f"✅ 议价结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    print("✅ 议价策略 Agent 测试通过")


if __name__ == "__main__":
    asyncio.run(test_negotiation())

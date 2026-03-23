"""
大脑层 - 决策引擎 Agent
负责分析消息并做出决策
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path
from redis import Redis
from loguru import logger

import sys
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from base_agent import BaseAgent
from redis_config import RedisConfig


class DecisionEngineAgent(BaseAgent):
    """决策引擎 Agent - 大脑层"""

    def __init__(self, agent_id: str = "decision_engine_1"):
        super().__init__(agent_id, "brain")
        self.redis_client = Redis(**RedisConfig.get_config_dict())
        self.decision_prefix = "decision:"
        self.ttl = 3600  # 1小时过期

        logger.info(f"✅ 决策引擎 Agent 初始化完成: {agent_id}")

    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理决策请求"""
        try:
            # 获取输入数据
            perception_data = message.get("perception_data", {})
            memory_data = message.get("memory_data", {})

            # 分析上下文
            context = await self._analyze_context(perception_data, memory_data)

            # 做出决策
            decision = await self._make_decision(context)

            # 记录决策日志
            await self._log_decision(decision)

            result = {
                "decision_id": decision.get("decision_id"),
                "action": decision.get("action"),
                "confidence": decision.get("confidence"),
                "reasoning": decision.get("reasoning"),
                "context": context
            }

            logger.info(f"🧠 决策: {decision.get('action')} - 置信度: {decision.get('confidence')}")

            return result

        except Exception as e:
            logger.error(f"❌ 处理决策失败: {e}")
            return {"error": str(e)}

    async def _analyze_context(
        self,
        perception_data: Dict[str, Any],
        memory_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """分析上下文"""
        # 提取感知数据
        message_type = perception_data.get("message_type", "general_inquiry")
        intent = perception_data.get("intent", "unknown")
        content = perception_data.get("content", "")

        # 提取记忆数据
        customer_features = memory_data.get("features", {})
        recommendation = memory_data.get("recommendation", {})

        # 分析上下文
        context = {
            "message_type": message_type,
            "intent": intent,
            "customer_level": customer_features.get("engagement_level", "low"),
            "price_sensitivity": customer_features.get("price_sensitivity", "low"),
            "quality_focus": customer_features.get("quality_focus", "low"),
            "is_returning_customer": customer_features.get("is_returning_customer", False),
            "response_style": recommendation.get("response_style", "friendly"),
            "priority": recommendation.get("priority", "normal"),
            "discount_eligible": recommendation.get("discount_eligible", False)
        }

        return context

    async def _make_decision(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """做出决策"""
        decision_id = f"dec_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"

        # 决策规则
        action = "auto_reply"
        confidence = 0.85
        reasoning = []

        # 规则1: 价格咨询
        if context.get("message_type") == "price_inquiry":
            if context.get("price_sensitivity") == "high":
                action = "negotiate"
                reasoning.append("客户价格敏感度高，需要议价策略")
            else:
                action = "provide_price"
                reasoning.append("提供标准价格信息")

        # 规则2: 库存查询
        elif context.get("message_type") == "availability_check":
            action = "confirm_availability"
            reasoning.append("确认商品库存状态")

        # 规则3: 质量问题
        elif context.get("message_type") == "quality_check":
            if context.get("quality_focus") == "high":
                action = "detailed_quality_info"
                reasoning.append("客户关注质量，提供详细信息")
            else:
                action = "standard_quality_info"
                reasoning.append("提供标准质量保证信息")

        # 规则4: VIP客户
        if context.get("customer_level") == "high" or context.get("discount_eligible"):
            confidence = 0.95
            reasoning.append("VIP客户，优先处理")

        # 规则5: 急单
        if context.get("priority") == "urgent":
            confidence = 0.90
            reasoning.append("急单客户，快速响应")

        # 规则6: 老客户
        if context.get("is_returning_customer"):
            reasoning.append("老客户，使用个性化回复")

        decision = {
            "decision_id": decision_id,
            "action": action,
            "confidence": confidence,
            "reasoning": reasoning,
            "context": context,
            "created_at": datetime.now().isoformat()
        }

        return decision

    async def _log_decision(self, decision: Dict[str, Any]):
        """记录决策日志"""
        try:
            decision_key = f"{self.decision_prefix}{decision.get('decision_id')}"
            self.redis_client.setex(
                decision_key,
                self.ttl,
                json.dumps(decision, ensure_ascii=False)
            )
        except Exception as e:
            logger.error(f"❌ 记录决策日志失败: {e}")

    async def get_decision_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """获取决策历史"""
        try:
            keys = self.redis_client.keys(f"{self.decision_prefix}*")
            keys = sorted(keys, reverse=True)[:limit]

            decisions = []
            for key in keys:
                data = self.redis_client.get(key)
                if data:
                    decisions.append(json.loads(data))

            return decisions
        except Exception as e:
            logger.error(f"❌ 获取决策历史失败: {e}")
            return []

    async def evaluate_decision(self, decision_id: str, feedback: str) -> bool:
        """评估决策效果"""
        try:
            decision_key = f"{self.decision_prefix}{decision_id}"
            decision_data = self.redis_client.get(decision_key)

            if decision_data:
                decision = json.loads(decision_data)
                decision["feedback"] = feedback
                decision["evaluated_at"] = datetime.now().isoformat()

                self.redis_client.setex(
                    decision_key,
                    self.ttl,
                    json.dumps(decision, ensure_ascii=False)
                )
                return True

            return False
        except Exception as e:
            logger.error(f"❌ 评估决策失败: {e}")
            return False


# 测试代码
async def test_decision_engine():
    """测试决策引擎 Agent"""
    print("\n🧪 测试决策引擎 Agent...")

    agent = DecisionEngineAgent("test_engine")

    # 测试决策
    test_cases = [
        {
            "perception_data": {
                "message_type": "price_inquiry",
                "intent": "purchase_intent",
                "content": "这个多少钱？能便宜点吗？"
            },
            "memory_data": {
                "features": {
                    "engagement_level": "high",
                    "price_sensitivity": "high",
                    "is_returning_customer": True
                },
                "recommendation": {
                    "response_style": "value_focused",
                    "priority": "high",
                    "discount_eligible": True
                }
            }
        },
        {
            "perception_data": {
                "message_type": "availability_check",
                "intent": "inquiry",
                "content": "还在吗？"
            },
            "memory_data": {
                "features": {
                    "engagement_level": "low",
                    "is_returning_customer": False
                },
                "recommendation": {
                    "response_style": "friendly",
                    "priority": "normal"
                }
            }
        }
    ]

    for case in test_cases:
        result = await agent.process(case)
        print(f"✅ 决策结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    print("✅ 决策引擎 Agent 测试通过")


if __name__ == "__main__":
    asyncio.run(test_decision_engine())

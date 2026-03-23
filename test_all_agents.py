"""
闲鱼 AI 客服系统 - 完整测试脚本
测试所有 Agent 和系统功能
"""

import asyncio
import json
import sys
from datetime import datetime
from loguru import logger

sys.path.append('/Users/eugene/ownerspace/xianyu-ai-swarm')

from agents.perception.message_monitor_agent import MessageMonitorAgent
from agents.memory.customer_profile_agent import CustomerProfileAgent
from agents.memory.product_knowledge_agent import ProductKnowledgeAgent
from agents.brain.decision_engine_agent import DecisionEngineAgent
from agents.brain.negotiation_agent import NegotiationAgent
from agents.action.auto_reply_agent import AutoReplyAgent
from xianyu_ai_swarm_main import XianyuAISwarm
from redis_config import RedisConfig
from redis import Redis


class SystemTest:
    """系统测试类"""

    def __init__(self):
        self.redis_client = Redis(**RedisConfig.get_config_dict())
        self.test_results = {}

    async def run_all_tests(self):
        """运行所有测试"""
        print("\n" + "=" * 60)
        print("🧪 闲鱼 AI 客服系统 - 完整测试")
        print("=" * 60)

        # 测试 Redis 连接
        await self.test_redis()

        # 测试各个 Agent
        await self.test_perception_agent()
        await self.test_memory_agents()
        await self.test_brain_agents()
        await self.test_action_agent()

        # 测试系统集成
        await self.test_system_integration()

        # 生成测试报告
        self.generate_report()

    async def test_redis(self):
        """测试 Redis 连接"""
        print("\n📡 测试 Redis 连接...")
        try:
            result = self.redis_client.ping()
            if result:
                print("✅ Redis 连接成功")
                self.test_results["redis"] = {"status": "pass", "message": "连接成功"}
            else:
                print("❌ Redis 连接失败")
                self.test_results["redis"] = {"status": "fail", "message": "连接失败"}
        except Exception as e:
            print(f"❌ Redis 连接异常: {e}")
            self.test_results["redis"] = {"status": "error", "message": str(e)}

    async def test_perception_agent(self):
        """测试感知层 Agent"""
        print("\n👀 测试感知层 Agent...")

        agent = MessageMonitorAgent("test_perception")

        test_messages = [
            {
                "id": "test_001",
                "data": {
                    b"chat_id": b"chat_123",
                    b"user_id": b"user_456",
                    b"content": "你好，这个还在吗？多少钱？",
                    b"timestamp": b"2026-03-23 04:00:00"
                }
            },
            {
                "id": "test_002",
                "data": {
                    b"chat_id": b"chat_124",
                    b"user_id": b"user_789",
                    b"content": "包邮吗？什么时候发货？",
                    b"timestamp": b"2026-03-23 04:01:00"
                }
            }
        ]

        try:
            for msg in test_messages:
                result = await agent.test_mode(msg)
                print(f"  ✅ 处理消息: {result.get('message_id')} - 类型: {result.get('message_type')}")

            self.test_results["perception"] = {"status": "pass", "count": len(test_messages)}
        except Exception as e:
            print(f"  ❌ 感知层测试失败: {e}")
            self.test_results["perception"] = {"status": "fail", "error": str(e)}

    async def test_memory_agents(self):
        """测试记忆层 Agents"""
        print("\n🧠 测试记忆层 Agents...")

        # 测试客户画像 Agent
        customer_agent = CustomerProfileAgent("test_customer")
        try:
            result = await customer_agent.process({
                "user_id": "test_user",
                "chat_id": "test_chat",
                "content": "这个多少钱？能便宜点吗？",
                "message_type": "price_inquiry",
                "intent": "purchase_intent"
            })
            print(f"  ✅ 客户画像: {result.get('user_id')} - 等级: {result.get('profile', {}).get('level')}")
            self.test_results["memory_customer"] = {"status": "pass"}
        except Exception as e:
            print(f"  ❌ 客户画像测试失败: {e}")
            self.test_results["memory_customer"] = {"status": "fail", "error": str(e)}

        # 测试商品知识 Agent
        product_agent = ProductKnowledgeAgent("test_product")
        try:
            result = await product_agent.process({
                "content": "这个手机怎么样？",
                "message_type": "quality_check"
            })
            print(f"  ✅ 商品知识: 查询关键词 {result.get('product_keywords')}")
            self.test_results["memory_product"] = {"status": "pass"}
        except Exception as e:
            print(f"  ❌ 商品知识测试失败: {e}")
            self.test_results["memory_product"] = {"status": "fail", "error": str(e)}

    async def test_brain_agents(self):
        """测试大脑层 Agents"""
        print("\n💭 测试大脑层 Agents...")

        # 测试决策引擎
        decision_agent = DecisionEngineAgent("test_decision")
        try:
            result = await decision_agent.process({
                "perception_data": {
                    "message_type": "price_inquiry",
                    "intent": "purchase_intent",
                    "content": "这个多少钱？"
                },
                "memory_data": {
                    "features": {
                        "engagement_level": "high",
                        "price_sensitivity": "high"
                    },
                    "recommendation": {
                        "response_style": "value_focused",
                        "priority": "high"
                    }
                }
            })
            print(f"  ✅ 决策引擎: {result.get('action')} - 置信度: {result.get('confidence')}")
            self.test_results["brain_decision"] = {"status": "pass"}
        except Exception as e:
            print(f"  ❌ 决策引擎测试失败: {e}")
            self.test_results["brain_decision"] = {"status": "fail", "error": str(e)}

        # 测试议价策略
        negotiation_agent = NegotiationAgent("test_negotiation")
        try:
            result = await negotiation_agent.process({
                "decision_data": {"action": "negotiate"},
                "customer_data": {
                    "level": "vip",
                    "features": {"price_sensitivity": "high"}
                },
                "product_data": {
                    "product_info": {"attributes": {"price": 1000}}
                }
            })
            print(f"  ✅ 议价策略: {result.get('strategy')} - 最终价格: {result.get('pricing', {}).get('final_price')}")
            self.test_results["brain_negotiation"] = {"status": "pass"}
        except Exception as e:
            print(f"  ❌ 议价策略测试失败: {e}")
            self.test_results["brain_negotiation"] = {"status": "fail", "error": str(e)}

    async def test_action_agent(self):
        """测试行动层 Agent"""
        print("\n🎬 测试行动层 Agent...")

        agent = AutoReplyAgent("test_action")
        try:
            result = await agent.process({
                "decision_data": {
                    "action": "auto_reply",
                    "confidence": 0.85
                },
                "negotiation_data": {
                    "pricing": {
                        "original_price": 1000,
                        "final_price": 850,
                        "discount_percent": 15
                    }
                },
                "customer_data": {
                    "level": "vip",
                    "tags": ["VIP客户"]
                },
                "perception_data": {
                    "message_type": "price_inquiry",
                    "chat_id": "test_chat"
                }
            })
            print(f"  ✅ 自动回复: {result.get('message')[:50]}...")
            self.test_results["action"] = {"status": "pass"}
        except Exception as e:
            print(f"  ❌ 自动回复测试失败: {e}")
            self.test_results["action"] = {"status": "fail", "error": str(e)}

    async def test_system_integration(self):
        """测试系统集成"""
        print("\n🔗 测试系统集成...")

        system = XianyuAISwarm()
        try:
            result = await system.test_mode({
                "id": "integration_test",
                "chat_id": "test_chat",
                "user_id": "test_user",
                "content": "这个还在吗？多少钱？能便宜点吗？",
                "timestamp": datetime.now().isoformat(),
                "message_type": "price_inquiry",
                "intent": "purchase_intent"
            })

            print(f"  ✅ 系统集成测试:")
            print(f"     - 感知层: {result['perception']['message_type']}")
            print(f"     - 记忆层: {result['memory']['customer']['profile']['level']}")
            print(f"     - 大脑层: {result['brain']['decision']['action']}")
            print(f"     - 行动层: {result['action']['message'][:50]}...")

            self.test_results["integration"] = {"status": "pass"}
        except Exception as e:
            print(f"  ❌ 系统集成测试失败: {e}")
            self.test_results["integration"] = {"status": "fail", "error": str(e)}

    def generate_report(self):
        """生成测试报告"""
        print("\n" + "=" * 60)
        print("📊 测试报告")
        print("=" * 60)

        total_tests = len(self.test_results)
        passed_tests = sum(1 for r in self.test_results.values() if r.get("status") == "pass")
        failed_tests = total_tests - passed_tests

        print(f"\n总计: {total_tests} 个测试")
        print(f"✅ 通过: {passed_tests}")
        print(f"❌ 失败: {failed_tests}")
        print(f"成功率: {(passed_tests/total_tests*100):.1f}%")

        print("\n详细结果:")
        for test_name, result in self.test_results.items():
            status_icon = "✅" if result.get("status") == "pass" else "❌"
            print(f"  {status_icon} {test_name}: {result.get('status', 'unknown')}")

        print("\n" + "=" * 60)

        if passed_tests == total_tests:
            print("🎉 所有测试通过！系统已准备就绪。")
        else:
            print("⚠️  部分测试失败，请检查错误信息。")

        print("=" * 60 + "\n")


async def main():
    """主函数"""
    test = SystemTest()
    await test.run_all_tests()


if __name__ == "__main__":
    asyncio.run(main())

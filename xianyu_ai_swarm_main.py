"""
闲鱼 AI 客服系统 - 主程序
整合五层架构的所有 Agent
"""

import asyncio
import json
import signal
from datetime import datetime
from typing import Dict, Any, List
from loguru import logger

import sys
sys.path.append('/Users/eugene/ownerspace/xianyu-ai-swarm')

from agents.perception.message_monitor_agent import MessageMonitorAgent
from agents.memory.customer_profile_agent import CustomerProfileAgent
from agents.memory.product_knowledge_agent import ProductKnowledgeAgent
from agents.brain.decision_engine_agent import DecisionEngineAgent
from agents.brain.negotiation_agent import NegotiationAgent
from agents.action.auto_reply_agent import AutoReplyAgent

from redis_config import RedisConfig
from redis import Redis


class XianyuAISwarm:
    """闲鱼 AI 客服系统主控"""

    def __init__(self):
        self.running = False
        self.redis_client = Redis(**RedisConfig.get_config_dict())

        # 初始化所有 Agent
        self.perception_agent = MessageMonitorAgent("perception_1")
        self.memory_agents = {
            "customer": CustomerProfileAgent("customer_memory_1"),
            "product": ProductKnowledgeAgent("product_memory_1")
        }
        self.brain_agents = {
            "decision": DecisionEngineAgent("decision_brain_1"),
            "negotiation": NegotiationAgent("negotiation_brain_1")
        }
        self.action_agent = AutoReplyAgent("reply_action_1")

        logger.info("🦞 闲鱼 AI 客服系统初始化完成")

    async def start(self):
        """启动系统"""
        logger.info("🚀 启动闲鱼 AI 客服系统...")
        self.running = True

        # 注册信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        # 启动监控循环
        await self._monitoring_loop()

    def _signal_handler(self, signum, frame):
        """信号处理"""
        logger.info(f"收到信号 {signum}，准备停止...")
        self.running = False

    async def _monitoring_loop(self):
        """监控循环"""
        logger.info("🔄 进入监控循环...")

        await self.perception_agent.initialize()

        while self.running:
            try:
                # 1. 感知层 - 接收消息
                messages = await self._receive_messages()

                if messages:
                    for message in messages:
                        # 2. 记忆层 - 更新记忆
                        customer_memory = await self.memory_agents["customer"].process(message)
                        product_memory = await self.memory_agents["product"].process(message)

                        # 3. 大脑层 - 做决策
                        decision_data = await self.brain_agents["decision"].process({
                            "perception_data": message,
                            "memory_data": customer_memory
                        })

                        # 4. 大脑层 - 议价（如果需要）
                        negotiation_data = {}
                        if decision_data.get("action") == "negotiate":
                            negotiation_data = await self.brain_agents["negotiation"].process({
                                "decision_data": decision_data,
                                "customer_data": customer_memory,
                                "product_data": product_memory
                            })

                        # 5. 行动层 - 生成回复
                        reply = await self.action_agent.process({
                            "decision_data": decision_data,
                            "negotiation_data": negotiation_data,
                            "customer_data": customer_memory,
                            "perception_data": message
                        })

                        # 6. 发送回复
                        if reply.get("chat_id"):
                            await self.action_agent.send_reply(
                                reply["chat_id"],
                                reply["message"]
                            )

                        logger.info(f"✅ 处理完成: {message.get('message_id')}")

                await asyncio.sleep(1)

            except Exception as e:
                logger.error(f"❌ 监控循环错误: {e}")
                await asyncio.sleep(2)

    async def _receive_messages(self) -> List[Dict[str, Any]]:
        """接收消息"""
        try:
            # 从 Redis Stream 读取消息
            messages = self.redis_client.xreadgroup(
                groupname="perception_group",
                consumername="perception_1_consumer",
                streams={"xianyu_messages": ">"},
                count=10,
                block=1000
            )

            if messages:
                processed_messages = []
                for stream_name, message_list in messages:
                    for message in message_list:
                        message_id = message[0]
                        message_data = message[1]

                        processed_message = {
                            "id": message_id.decode(),
                            "chat_id": message_data.get(b"chat_id", b"").decode(),
                            "user_id": message_data.get(b"user_id", b"").decode(),
                            "content": message_data.get(b"content", b"").decode(),
                            "timestamp": message_data.get(b"timestamp", b"").decode(),
                            "message_type": self._classify_message(message_data.get(b"content", b"").decode()),
                            "intent": self._detect_intent(message_data.get(b"content", b"").decode())
                        }

                        processed_messages.append(processed_message)

                        # 确认消息
                        self.redis_client.xack("xianyu_messages", "perception_group", message_id)

                return processed_messages

            return []

        except Exception as e:
            logger.error(f"❌ 接收消息失败: {e}")
            return []

    def _classify_message(self, content: str) -> str:
        """分类消息类型"""
        content_lower = content.lower()

        if any(word in content_lower for word in ["多少钱", "价格", "便宜", "议价"]):
            return "price_inquiry"
        elif any(word in content_lower for word in ["还在吗", "有货吗", "在吗"]):
            return "availability_check"
        elif any(word in content_lower for word in ["包邮", "快递", "发货"]):
            return "shipping_inquiry"
        elif any(word in content_lower for word in ["质量", "真假", "正品"]):
            return "quality_check"
        else:
            return "general_inquiry"

    def _detect_intent(self, content: str) -> str:
        """检测用户意图"""
        content_lower = content.lower()

        if "买" in content_lower or "要" in content_lower:
            return "purchase_intent"
        elif "问" in content_lower or "?" in content_lower or "？" in content_lower:
            return "inquiry"
        elif "卖" in content_lower or "出" in content_lower:
            return "selling_intent"
        else:
            return "unknown"

    async def stop(self):
        """停止系统"""
        logger.info("⏹️ 停止闲鱼 AI 客服系统...")
        self.running = False

    async def test_mode(self, test_message: Dict[str, Any]) -> Dict[str, Any]:
        """测试模式 - 处理单条测试消息"""
        logger.info(f"🧪 测试模式: {test_message}")

        # 1. 感知层处理
        perception_result = test_message

        # 2. 记忆层处理
        customer_memory = await self.memory_agents["customer"].process(perception_result)
        product_memory = await self.memory_agents["product"].process(perception_result)

        # 3. 大脑层处理
        decision_data = await self.brain_agents["decision"].process({
            "perception_data": perception_result,
            "memory_data": customer_memory
        })

        # 4. 议价处理（如果需要）
        negotiation_data = {}
        if decision_data.get("action") == "negotiate":
            negotiation_data = await self.brain_agents["negotiation"].process({
                "decision_data": decision_data,
                "customer_data": customer_memory,
                "product_data": product_memory
            })

        # 5. 行动层处理
        reply = await self.action_agent.process({
            "decision_data": decision_data,
            "negotiation_data": negotiation_data,
            "customer_data": customer_memory,
            "perception_data": perception_result
        })

        return {
            "perception": perception_result,
            "memory": {
                "customer": customer_memory,
                "product": product_memory
            },
            "brain": {
                "decision": decision_data,
                "negotiation": negotiation_data
            },
            "action": reply
        }


async def main():
    """主函数"""
    print("\n🦞 闲鱼 AI 客服系统")
    print("=" * 50)

    # 创建系统实例
    system = XianyuAISwarm()

    # 测试模式
    print("\n🧪 运行测试模式...\n")

    test_messages = [
        {
            "id": "test_001",
            "chat_id": "chat_123",
            "user_id": "user_456",
            "content": "你好，这个还在吗？多少钱？能便宜点吗？",
            "timestamp": datetime.now().isoformat(),
            "message_type": "price_inquiry",
            "intent": "purchase_intent"
        },
        {
            "id": "test_002",
            "chat_id": "chat_124",
            "user_id": "user_789",
            "content": "质量怎么样？是正品吗？",
            "timestamp": datetime.now().isoformat(),
            "message_type": "quality_check",
            "intent": "inquiry"
        }
    ]

    for msg in test_messages:
        print(f"\n📨 测试消息: {msg['content']}")
        result = await system.test_mode(msg)
        print(f"🤖 系统回复: {result['action']['message']}")
        print(f"📊 决策: {result['brain']['decision']['action']} (置信度: {result['brain']['decision']['confidence']})")

    print("\n" + "=" * 50)
    print("✅ 测试完成！系统已准备就绪。")

    # 询问是否启动监控模式
    print("\n💡 提示:")
    print("   - 运行 'python xianyu_ai_swarm.py --mode=monitor' 启动监控模式")
    print("   - 运行 'python xianyu_ai_swarm.py --mode=test' 运行测试模式")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="闲鱼 AI 客服系统")
    parser.add_argument("--mode", choices=["monitor", "test"], default="test", help="运行模式")
    args = parser.parse_args()

    if args.mode == "monitor":
        # 监控模式
        system = XianyuAISwarm()
        try:
            asyncio.run(system.start())
        except KeyboardInterrupt:
            print("\n⏹️ 系统已停止")
    else:
        # 测试模式
        asyncio.run(main())

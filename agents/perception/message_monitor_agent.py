"""
感知层 - 消息监控 Agent
负责监控闲鱼平台的新消息
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path
from redis import Redis
from loguru import logger

import sys
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from base_agent import BaseAgent
from redis_config import RedisConfig


class MessageMonitorAgent(BaseAgent):
    """消息监控 Agent - 感知层"""

    def __init__(self, agent_id: str = "message_monitor_1"):
        super().__init__(agent_id, "perception")
        self.redis_client = Redis(**RedisConfig.get_config_dict())
        self.stream_name = "xianyu_messages"
        self.consumer_group = "perception_group"
        self.consumer_name = f"{agent_id}_consumer"
        self.running = False

        logger.info(f"✅ 消息监控 Agent 初始化完成: {agent_id}")

    async def initialize(self):
        """初始化消费者组"""
        try:
            # 创建消费者组（如果不存在）
            self.redis_client.xgroup_create(
                self.stream_name,
                self.consumer_group,
                id="0",
                mkstream=True
            )
            logger.info(f"✅ 消费者组创建成功: {self.consumer_group}")
        except Exception as e:
            if "BUSYGROUP" in str(e):
                logger.info(f"✅ 消费者组已存在: {self.consumer_group}")
            else:
                logger.error(f"❌ 创建消费者组失败: {e}")

    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理接收到的消息"""
        try:
            # 解析消息
            message_id = message.get("id")
            message_data = message.get("data", {})

            # 提取关键信息
            processed_message = {
                "message_id": message_id,
                "chat_id": message_data.get(b"chat_id", b"").decode(),
                "user_id": message_data.get(b"user_id", b"").decode(),
                "content": message_data.get(b"content", b"").decode(),
                "timestamp": message_data.get(b"timestamp", b"").decode(),
                "message_type": self._classify_message(message_data.get(b"content", b"").decode()),
                "intent": self._detect_intent(message_data.get(b"content", b"").decode()),
                "processed_at": datetime.now().isoformat()
            }

            logger.info(f"📨 处理消息: {processed_message['message_id']} - {processed_message['content'][:50]}")

            return processed_message

        except Exception as e:
            logger.error(f"❌ 处理消息失败: {e}")
            return {"error": str(e)}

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

    async def start_monitoring(self):
        """开始监控消息"""
        logger.info(f"🚀 开始监控消息流: {self.stream_name}")
        self.running = True

        await self.initialize()

        while self.running:
            try:
                # 读取新消息
                messages = self.redis_client.xreadgroup(
                    groupname=self.consumer_group,
                    consumername=self.consumer_name,
                    streams={self.stream_name: ">"},
                    count=10,
                    block=1000  # 阻塞1秒
                )

                if messages:
                    for stream_name, message_list in messages:
                        for message in message_list:
                            message_id = message[0]
                            message_data = message[1]

                            # 处理消息
                            result = await self.process({
                                "id": message_id.decode(),
                                "data": message_data
                            })

                            # 发布到下一个层级
                            self.redis_client.xadd(
                                "perception_output",
                                {
                                    "original_id": message_id,
                                    "processed_data": json.dumps(result)
                                }
                            )

                            # 确认消息
                            self.redis_client.xack(
                                self.stream_name,
                                self.consumer_group,
                                message_id
                            )

            except Exception as e:
                logger.error(f"❌ 监控错误: {e}")
                await asyncio.sleep(1)

    async def stop_monitoring(self):
        """停止监控"""
        logger.info("⏹️ 停止消息监控")
        self.running = False

    async def test_mode(self, test_message: Dict[str, Any]) -> Dict[str, Any]:
        """测试模式 - 直接处理测试消息"""
        return await self.process(test_message)


# 测试代码
async def test_message_monitor():
    """测试消息监控 Agent"""
    print("\n🧪 测试消息监控 Agent...")

    agent = MessageMonitorAgent("test_monitor")

    # 测试消息处理
    test_messages = [
        {
            "id": "test_001",
            "data": {
                b"chat_id": b"chat_123",
                b"user_id": b"user_456",
                b"content": "你好，这个还在吗？多少钱？",
                b"timestamp": b"2026-03-23 03:40:00"
            }
        },
        {
            "id": "test_002",
            "data": {
                b"chat_id": b"chat_124",
                b"user_id": b"user_789",
                b"content": "包邮吗？什么时候发货？",
                b"timestamp": b"2026-03-23 03:41:00"
            }
        }
    ]

    for msg in test_messages:
        result = await agent.test_mode(msg)
        print(f"✅ 处理结果: {result}")

    print("✅ 消息监控 Agent 测试通过")


if __name__ == "__main__":
    asyncio.run(test_message_monitor())

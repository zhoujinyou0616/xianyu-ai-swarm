"""
Agent 消息总线
基于 Redis Stream 实现异步消息传递
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any, Callable, Optional
import uuid
import redis.asyncio as redis
from loguru import logger


class AgentMessageBus:
    """Agent 消息总线 - 基于 Redis Stream"""

    def __init__(self, redis_url: str = 'redis://localhost:6379'):
        """
        初始化消息总线

        Args:
            redis_url: Redis 连接地址
        """
        self.redis_url = redis_url
        self.redis: Optional[redis.Redis] = None
        self.subscribers: Dict[str, Callable] = {}
        self.running = False
        logger.info("🚌 消息总线初始化中...")

    async def connect(self):
        """连接 Redis"""
        try:
            self.redis = await redis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True
            )
            # 测试连接
            await self.redis.ping()
            logger.success("✅ Redis 连接成功")
        except Exception as e:
            logger.error(f"❌ Redis 连接失败: {e}")
            raise

    async def disconnect(self):
        """断开 Redis 连接"""
        if self.redis:
            await self.redis.close()
            logger.info("🔌 Redis 连接已关闭")

    async def publish(self, topic: str, message: Dict[str, Any]) -> str:
        """
        发布消息

        Args:
            topic: 主题名称
            message: 消息内容

        Returns:
            消息ID
        """
        if not self.redis:
            await self.connect()

        # 构建标准消息格式
        msg = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "source": message.get("source", "unknown"),
            "target": message.get("target", "*"),
            "action": message.get("action", "unknown"),
            "payload": message.get("payload", {}),
            "priority": message.get("priority", 0),
            "ttl": message.get("ttl", 3600)
        }

        # 发布到 Redis Stream
        stream_key = f"agent_stream:{topic}"
        msg_id = await self.redis.xadd(stream_key, {"data": json.dumps(msg)})

        logger.info(f"📤 消息已发布 [{topic}] {msg['action']} (ID: {msg_id})")
        return msg_id

    async def subscribe(self, topic: str, handler: Callable):
        """
        订阅主题

        Args:
            topic: 主题名称
            handler: 消息处理函数
        """
        self.subscribers[topic] = handler
        logger.info(f"📥 已订阅主题: {topic}")

    async def start_consumer(self, topic: str):
        """
        启动消费者

        Args:
            topic: 主题名称
        """
        if not self.redis:
            await self.connect()

        stream_key = f"agent_stream:{topic}"
        logger.info(f"🎧 开始消费主题: {topic}")

        # 创建消费者组（如果不存在）
        try:
            await self.redis.xgroup_create(
                stream_key,
                "agent_group",
                id="0",
                mkstream=True
            )
            logger.info(f"✅ 消费者组创建成功: {topic}")
        except redis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

        # 开始消费
        while self.running:
            try:
                # 读取消息
                messages = await self.redis.xreadgroup(
                    "agent_group",
                    f"consumer_{topic}",
                    {stream_key: ">"},
                    count=10,
                    block=1000
                )

                if messages:
                    for stream, msgs in messages:
                        for msg_id, msg_data in msgs:
                            try:
                                # 解析消息
                                message = json.loads(msg_data["data"])

                                # 调用处理器
                                if topic in self.subscribers:
                                    await self.subscribers[topic](message)

                                # 确认消息
                                await self.redis.xack(stream_key, "agent_group", msg_id)

                            except Exception as e:
                                logger.error(f"❌ 消息处理失败 [{topic}]: {e}")

            except Exception as e:
                logger.error(f"❌ 消费错误 [{topic}]: {e}")
                await asyncio.sleep(1)

    async def start_all_consumers(self):
        """启动所有消费者"""
        self.running = True
        logger.info("🚀 启动所有消费者...")

        tasks = [
            self.start_consumer(topic)
            for topic in self.subscribers.keys()
        ]

        await asyncio.gather(*tasks)

    async def stop_all_consumers(self):
        """停止所有消费者"""
        self.running = False
        logger.info("🛑 停止所有消费者...")

    async def get_queue_length(self, topic: str) -> int:
        """获取队列长度"""
        if not self.redis:
            await self.connect()

        stream_key = f"agent_stream:{topic}"
        info = await self.redis.xinfo_stream(stream_key)
        return info.get("length", 0)


# 全局消息总线实例
_message_bus: Optional[AgentMessageBus] = None


async def get_message_bus() -> AgentMessageBus:
    """获取全局消息总线实例"""
    global _message_bus
    if _message_bus is None:
        _message_bus = AgentMessageBus()
        await _message_bus.connect()
    return _message_bus

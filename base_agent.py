"""
Agent 基类
定义所有 Agent 的通用接口和行为
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from loguru import logger


class BaseAgent(ABC):
    """Agent 基类"""
    
    def __init__(self, name: str, message_bus):
        """
        初始化 Agent
        
        Args:
            name: Agent 名称
            message_bus: 消息总线实例
        """
        self.name = name
        self.message_bus = message_bus
        self.status = "initialized"
        logger.info(f"🤖 {self.name} Agent 初始化完成")
    
    @abstractmethod
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息（子类必须实现）
        
        Args:
            message: 消息内容
            
        Returns:
            处理结果
        """
        pass
    
    async def publish(
        self,
        topic: str,
        action: str,
        payload: Dict[str, Any],
        target: str = "*",
        priority: int = 0
    ):
        """
        发布消息到其他 Agent
        
        Args:
            topic: 目标主题
            action: 动作类型
            payload: 数据载荷
            target: 目标 Agent（默认广播）
            priority: 优先级
        """
        await self.message_bus.publish(topic, {
            "source": self.name,
            "target": target,
            "action": action,
            "payload": payload,
            "priority": priority
        })
    
    async def subscribe(self, topic: str):
        """
        订阅主题
        
        Args:
            topic: 主题名称
        """
        await self.message_bus.subscribe(topic, self._wrap_process)
        logger.info(f"📥 {self.name} 已订阅: {topic}")
    
    async def _wrap_process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        包装处理函数（添加日志和错误处理）
        
        Args:
            message: 消息内容
            
        Returns:
            处理结果
        """
        try:
            logger.info(f"🔄 {self.name} 处理消息: {message.get('action')}")
            result = await self.process(message)
            logger.success(f"✅ {self.name} 处理完成")
            return result
        except Exception as e:
            logger.error(f"❌ {self.name} 处理失败: {e}")
            raise
    
    async def start(self):
        """启动 Agent"""
        self.status = "running"
        logger.info(f"▶️ {self.name} Agent 启动")
    
    async def stop(self):
        """停止 Agent"""
        self.status = "stopped"
        logger.info(f"⏹️ {self.name} Agent 停止")
    
    def get_status(self) -> Dict[str, Any]:
        """获取 Agent 状态"""
        return {
            "name": self.name,
            "status": self.status,
            "subscribed_topics": list(self.message_bus.subscribers.keys()) if hasattr(self.message_bus, 'subscribers') else []
        }

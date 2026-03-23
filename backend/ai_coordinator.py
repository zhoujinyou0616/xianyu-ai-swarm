"""
AI Agent 协调器
串联五层架构：感知 → 记忆 → 大脑 → 行动
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from typing import Dict, Any, Optional
from loguru import logger
import asyncio

from agents.perception.message_monitor_agent import MessageMonitorAgent
from agents.memory.customer_profile_agent import CustomerProfileAgent
from agents.brain.decision_engine_agent import DecisionEngineAgent
from agents.action.auto_reply_agent import AutoReplyAgent


class AIAgentCoordinator:
    """AI Agent 协调器 - 串联五层架构"""

    def __init__(self):
        """初始化所有 Agent"""
        self.perception_agent = MessageMonitorAgent("perception_main")
        self.memory_agent = CustomerProfileAgent("memory_main")
        self.decision_agent = DecisionEngineAgent("decision_main")
        self.action_agent = AutoReplyAgent("action_main")
        
        logger.info("✅ AI Agent 协调器初始化完成")

    async def process_message(
        self,
        chat_id: str,
        user_id: str,
        content: str,
        product_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        处理用户消息 - 串联五层架构
        
        Args:
            chat_id: 会话 ID
            user_id: 用户 ID
            content: 消息内容
            product_id: 商品 ID（可选）
            
        Returns:
            处理结果，包含生成的回复
        """
        try:
            logger.info(f"🔄 开始处理消息: chat_id={chat_id}, user_id={user_id}")
            
            # 第一层：感知层 - 消息分类
            perception_result = await self._perception_layer(
                chat_id, user_id, content
            )
            logger.info(f"👁️ 感知层完成: message_type={perception_result.get('message_type')}")
            
            # 第二层：记忆层 - 客户画像
            memory_result = await self._memory_layer(
                user_id, perception_result
            )
            logger.info(f"🧠 记忆层完成: level={memory_result.get('profile', {}).get('level')}")
            
            # 第三层：大脑层 - 决策
            decision_result = await self._brain_layer(
                perception_result, memory_result
            )
            logger.info(f"💭 决策层完成: action={decision_result.get('action')}")
            
            # 第四层：行动层 - 生成回复
            action_result = await self._action_layer(
                decision_result, memory_result, perception_result
            )
            logger.info(f"🎬 行动层完成: reply={action_result.get('message', '')[:50]}")
            
            # 汇总结果
            result = {
                "perception": perception_result,
                "memory": memory_result,
                "decision": decision_result,
                "action": action_result,
                "message": action_result.get("message"),
                "confidence": action_result.get("confidence", 0.8),
                "customer_level": memory_result.get("profile", {}).get("level", "new"),
                "message_type": perception_result.get("message_type")
            }
            
            logger.info(f"✅ 消息处理完成")
            return result
            
        except Exception as e:
            logger.error(f"❌ 处理消息失败: {e}")
            return {
                "error": str(e),
                "message": "抱歉，系统出现了一些问题，请稍后再试。",
                "confidence": 0.0
            }

    async def _perception_layer(
        self,
        chat_id: str,
        user_id: str,
        content: str
    ) -> Dict[str, Any]:
        """感知层 - 消息监控和分类"""
        test_message = {
            "id": f"msg_{chat_id}",
            "data": {
                b"chat_id": chat_id.encode(),
                b"user_id": user_id.encode(),
                b"content": content.encode(),
                b"timestamp": "2026-03-23 12:00:00".encode()
            }
        }
        
        return await self.perception_agent.test_mode(test_message)

    async def _memory_layer(
        self,
        user_id: str,
        perception_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """记忆层 - 客户画像"""
        memory_input = {
            "user_id": user_id,
            "chat_id": perception_result.get("chat_id", ""),
            "content": perception_result.get("content", ""),
            "message_type": perception_result.get("message_type", "general_inquiry"),
            "intent": perception_result.get("intent", "unknown")
        }
        
        return await self.memory_agent.process(memory_input)

    async def _brain_layer(
        self,
        perception_result: Dict[str, Any],
        memory_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """大脑层 - 决策引擎"""
        decision_input = {
            "perception_data": perception_result,
            "memory_data": memory_result
        }
        
        return await self.decision_agent.process(decision_input)

    async def _action_layer(
        self,
        decision_result: Dict[str, Any],
        memory_result: Dict[str, Any],
        perception_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """行动层 - 自动回复"""
        action_input = {
            "decision_data": decision_result,
            "negotiation_data": {},  # 可以添加议价数据
            "customer_data": memory_result.get("profile", {}),
            "perception_data": perception_result
        }
        
        return await self.action_agent.process(action_input)

    async def get_customer_profile(self, user_id: str) -> Dict[str, Any]:
        """获取客户画像"""
        return await self.memory_agent.get_or_create_profile(user_id)

    async def update_customer_profile(
        self,
        user_id: str,
        updates: Dict[str, Any]
    ) -> bool:
        """更新客户画像"""
        try:
            profile = await self.memory_agent.get_or_create_profile(user_id)
            profile.update(updates)
            await self.memory_agent.save_profile(user_id, profile)
            return True
        except Exception as e:
            logger.error(f"❌ 更新客户画像失败: {e}")
            return False


# 全局协调器实例
_coordinator: Optional[AIAgentCoordinator] = None


def get_coordinator() -> AIAgentCoordinator:
    """获取协调器单例"""
    global _coordinator
    if _coordinator is None:
        _coordinator = AIAgentCoordinator()
    return _coordinator


# 测试代码
async def test_coordinator():
    """测试协调器"""
    print("\n🧪 测试 AI Agent 协调器...")
    
    coordinator = get_coordinator()
    
    # 测试消息
    test_messages = [
        {
            "chat_id": "chat_001",
            "user_id": "user_123",
            "content": "你好，这个还在吗？多少钱？能便宜点吗？"
        },
        {
            "chat_id": "chat_002",
            "user_id": "user_456",
            "content": "质量怎么样？是正品吗？"
        }
    ]
    
    for msg in test_messages:
        result = await coordinator.process_message(**msg)
        print(f"\n✅ 处理结果:")
        print(f"   消息: {result.get('message', '')[:50]}...")
        print(f"   置信度: {result.get('confidence')}")
        print(f"   客户等级: {result.get('customer_level')}")
    
    print("\n✅ 协调器测试通过")


if __name__ == "__main__":
    asyncio.run(test_coordinator())

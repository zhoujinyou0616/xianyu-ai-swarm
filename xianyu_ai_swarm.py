"""
五层体系完整集成系统
感知层 → 记忆层 → 大脑层 → 行动层
"""

import asyncio
from typing import Dict, Any, List
from loguru import logger

# 导入所有 Agent
from agents.perception.message_monitor import MessageMonitorAgent
from agents.perception.market_monitor import MarketMonitorAgent
from agents.memory.customer_profile import CustomerProfileAgent
from agents.memory.product_knowledge import ProductKnowledgeAgent
from agents.brain.decision_engine import DecisionEngineAgent
from agents.brain.negotiation import NegotiationAgent
from agents.action.reply import ReplyAgent

# 导入基础设施
from message_bus import AgentMessageBus
from database import SessionLocal, Customer, Product


class XianyuAISwarm:
    """闲鱼 AI Swarm 系统"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化系统
        
        Args:
            config: 配置信息
        """
        self.config = config or {}
        
        # 消息总线
        self.message_bus = None
        
        # Agent 实例
        self.perception_agents = {}
        self.memory_agents = {}
        self.brain_agents = {}
        self.action_agents = {}
        
        # 系统状态
        self.status = "initialized"
        
        logger.info("🦞 闲鱼 AI Swarm 系统初始化中...")
    
    async def initialize(self):
        """初始化所有组件"""
        try:
            # 1. 初始化消息总线
            logger.info("🚌 初始化消息总线...")
            self.message_bus = AgentMessageBus(
                self.config.get("redis_url", "redis://localhost:6379")
            )
            await self.message_bus.connect()
            
            # 2. 初始化感知层 Agent
            logger.info("👁️ 初始化感知层...")
            self.perception_agents["message_monitor"] = MessageMonitorAgent(self.message_bus)
            self.perception_agents["market_monitor"] = MarketMonitorAgent(self.message_bus)
            
            # 3. 初始化记忆层 Agent
            logger.info("🧠 初始化记忆层...")
            self.memory_agents["customer_profile"] = CustomerProfileAgent(self.message_bus)
            self.memory_agents["product_knowledge"] = ProductKnowledgeAgent(self.message_bus)
            
            # 4. 初始化大脑层 Agent
            logger.info("💭 初始化大脑层...")
            self.brain_agents["decision_engine"] = DecisionEngineAgent(
                self.message_bus,
                api_key=self.config.get("api_key", "74378c22-4bf8-4280-9f1a-40c31aee8a30"),
                api_url=self.config.get("api_url", "https://ark.cn-beijing.volces.com/api/v3"),
                model=self.config.get("model", "doubao-pro-32k")
            )
            self.brain_agents["negotiation"] = NegotiationAgent(self.message_bus)
            
            # 5. 初始化行动层 Agent
            logger.info("⚡ 初始化行动层...")
            self.action_agents["reply"] = ReplyAgent(self.message_bus)
            
            # 6. 订阅主题
            await self._setup_subscriptions()
            
            self.status = "ready"
            logger.success("✅ 闲鱼 AI Swarm 系统初始化完成")
            
        except Exception as e:
            self.status = "error"
            logger.error(f"❌ 系统初始化失败: {e}")
            raise
    
    async def _setup_subscriptions(self):
        """设置消息订阅"""
        # 感知层订阅
        await self.perception_agents["message_monitor"].subscribe("perception")
        await self.perception_agents["market_monitor"].subscribe("perception")
        
        # 记忆层订阅
        await self.memory_agents["customer_profile"].subscribe("memory")
        await self.memory_agents["product_knowledge"].subscribe("memory")
        
        # 大脑层订阅
        await self.brain_agents["decision_engine"].subscribe("brain")
        await self.brain_agents["negotiation"].subscribe("brain")
        
        # 行动层订阅
        await self.action_agents["reply"].subscribe("action")
        
        logger.info("✅ 消息订阅设置完成")
    
    async def start(self):
        """启动系统"""
        logger.info("🚀 启动闲鱼 AI Swarm 系统...")
        
        # 启动所有 Agent
        for agent in self.perception_agents.values():
            await agent.start()
        
        for agent in self.memory_agents.values():
            await agent.start()
        
        for agent in self.brain_agents.values():
            await agent.start()
        
        for agent in self.action_agents.values():
            await agent.start()
        
        # 启动消息总线消费者
        asyncio.create_task(self.message_bus.start_all_consumers())
        
        self.status = "running"
        logger.success("✅ 系统已启动并运行中")
    
    async def stop(self):
        """停止系统"""
        logger.info("🛑 停止闲鱼 AI Swarm 系统...")
        
        # 停止所有 Agent
        for agent in self.perception_agents.values():
            await agent.stop()
        
        for agent in self.memory_agents.values():
            await agent.stop()
        
        for agent in self.brain_agents.values():
            await agent.stop()
        
        for agent in self.action_agents.values():
            await agent.stop()
        
        # 停止消息总线
        await self.message_bus.stop_all_consumers()
        await self.message_bus.disconnect()
        
        self.status = "stopped"
        logger.info("✅ 系统已停止")
    
    async def process_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息（同步方式，用于测试）
        
        Args:
            message: 消息内容
            
        Returns:
            处理结果
        """
        # 直接调用感知层处理
        result = await self.perception_agents["message_monitor"].process({
            "action": "new_message",
            "payload": message
        })
        
        return result
    
    async def test_flow(self):
        """测试完整流程"""
        logger.info("\n🧪 开始测试完整流程...\n")
        
        # 测试消息
        test_message = {
            "chat_id": "test_chat_001",
            "customer_id": "test_customer_001",
            "content": "你好，这个商品还在吗？便宜点吧",
            "timestamp": "2026-03-23T03:30:00Z"
        }
        
        # 1. 感知层：解析消息
        logger.info("1️⃣ 感知层：解析消息...")
        parsed = await self.perception_agents["message_monitor"].process({
            "action": "new_message",
            "payload": test_message
        })
        logger.success(f"   ✅ 意图: {parsed['intent']} | 紧急: {parsed['urgency']}")
        
        # 2. 记忆层：更新画像
        logger.info("2️⃣ 记忆层：更新画像...")
        profile = await self.memory_agents["customer_profile"].process({
            "action": "message_received",
            "payload": parsed
        })
        logger.success(f"   ✅ CLV: {profile['clv_score']:.2f} | 风险: {profile['risk_level']}")
        
        # 3. 大脑层：决策
        logger.info("3️⃣ 大脑层：AI 决策...")
        decision = await self.brain_agents["decision_engine"].process({
            "action": "customer_profile_ready",
            "payload": {
                "profile": profile,
                "message": parsed
            }
        })
        logger.success(f"   ✅ 动作: {decision['action']} | 策略: {decision['strategy']}")
        logger.info(f"   💬 回复: {decision['message']}")
        
        # 4. 行动层：执行
        logger.info("4️⃣ 行动层：发送回复...")
        result = await self.action_agents["reply"].process({
            "action": "execute_action",
            "payload": decision
        })
        logger.success(f"   ✅ 状态: {result['status']}")
        
        logger.info("\n🎉 完整流程测试成功！\n")
        
        return {
            "parsed": parsed,
            "profile": profile,
            "decision": decision,
            "result": result
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """获取系统统计"""
        return {
            "status": self.status,
            "perception": {name: agent.get_stats() for name, agent in self.perception_agents.items()},
            "memory": {name: agent.get_stats() for name, agent in self.memory_agents.items()},
            "brain": {name: agent.get_stats() for name, agent in self.brain_agents.items()},
            "action": {name: agent.get_stats() for name, agent in self.action_agents.items()}
        }


# ==================== 主函数 ====================

async def main():
    """主函数"""
    # 配置
    config = {
        "api_key": "74378c22-4bf8-4280-9f1a-40c31aee8a30",
        "api_url": "https://ark.cn-beijing.volces.com/api/v3",
        "model": "doubao-pro-32k",
        "redis_url": "redis://localhost:6379"
    }
    
    # 创建系统
    system = XianyuAISwarm(config)
    
    try:
        # 初始化
        await system.initialize()
        
        # 启动
        await system.start()
        
        # 测试流程
        result = await system.test_flow()
        
        # 打印统计
        stats = system.get_stats()
        logger.info("\n📊 系统统计:")
        logger.info(f"  消息已处理: {stats['perception']['message_monitor']['processed_count']}")
        logger.info(f"  画像已更新: {stats['memory']['customer_profile']['profile_count']}")
        logger.info(f"  决策已做出: {stats['brain']['decision_engine']['decision_count']}")
        logger.info(f"  消息已发送: {stats['action']['reply']['reply_count']}")
        
    finally:
        # 停止系统
        await system.stop()


if __name__ == "__main__":
    asyncio.run(main())

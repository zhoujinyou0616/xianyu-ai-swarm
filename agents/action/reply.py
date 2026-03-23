"""
行动层 - 自动回复 Agent
负责执行消息回复和行动
"""

from base_agent import BaseAgent
from typing import Dict, Any, List
from loguru import logger
from database import SessionLocal, Message
from datetime import datetime
import asyncio


class ReplyAgent(BaseAgent):
    """自动回复 Agent - 行动层核心"""
    
    def __init__(self, message_bus):
        """初始化自动回复 Agent"""
        super().__init__("auto_reply", message_bus)
        self.db = SessionLocal()
        self.reply_count = 0
        self.failed_count = 0
        self.reply_templates = self._load_templates()
        logger.info(f"📤 {self.name} 初始化完成")
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息
        
        Args:
            message: 消息内容
            
        Returns:
            处理结果
        """
        action = message.get("action")
        
        if action == "execute_action":
            return await self.execute_action(message["payload"])
        elif action == "batch_reply":
            return await self.batch_reply(message["payload"])
        elif action == "add_template":
            return await self.add_template(message["payload"])
        else:
            return {"error": f"未知动作: {action}"}
    
    async def execute_action(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行决策动作
        
        Args:
            decision: 决策内容
            
        Returns:
            执行结果
        """
        action_type = decision.get("action")
        
        if action_type == "reply_message":
            return await self.send_reply(decision)
        elif action_type == "negotiate":
            return await self.send_negotiation(decision)
        elif action_type == "escalate":
            return await self.escalate_to_human(decision)
        elif action_type == "ignore":
            return {"status": "ignored", "reason": "低优先级消息"}
        else:
            return {"error": f"未知动作类型: {action_type}"}
    
    async def send_reply(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        """
        发送回复消息
        
        Args:
            decision: 决策内容
            
        Returns:
            发送结果
        """
        chat_id = decision.get("message_id") or decision.get("chat_id")
        message = decision.get("message")
        customer_id = decision.get("customer_id")
        
        try:
            # TODO: 实际发送到闲鱼平台（需要 WebSocket）
            # 这里模拟发送
            success = await self._mock_send(chat_id, message)
            
            # 记录到数据库
            msg_record = Message(
                id=f"msg_{datetime.now().timestamp()}",
                chat_id=chat_id,
                customer_id=customer_id,
                direction="outbound",
                content=message,
                intent=decision.get("strategy", "auto_reply")
            )
            self.db.add(msg_record)
            self.db.commit()
            
            # 发布到记忆层（记录历史）
            await self.publish("memory", "action_completed", {
                "chat_id": chat_id,
                "message": message,
                "status": "success",
                "timestamp": datetime.now().isoformat()
            })
            
            self.reply_count += 1
            logger.info(f"📤 消息已发送: {chat_id} | {message[:30]}...")
            
            return {
                "status": "success",
                "chat_id": chat_id,
                "message": message,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            self.failed_count += 1
            logger.error(f"❌ 消息发送失败: {e}")
            
            return {
                "status": "failed",
                "error": str(e),
                "chat_id": chat_id
            }
    
    async def send_negotiation(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        """发送议价消息"""
        return await self.send_reply(decision)
    
    async def escalate_to_human(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        """
        升级到人工处理
        
        Args:
            decision: 决策内容
            
        Returns:
            升级结果
        """
        chat_id = decision.get("message_id")
        reason = decision.get("reasoning", "需要人工处理")
        
        logger.warning(f"⚠️ 升级到人工: {chat_id} | 原因: {reason}")
        
        # TODO: 发送通知给人工客服
        
        return {
            "status": "escalated",
            "chat_id": chat_id,
            "reason": reason,
            "timestamp": datetime.now().isoformat()
        }
    
    async def batch_reply(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """批量回复"""
        results = []
        for msg in messages:
            result = await self.send_reply(msg)
            results.append(result)
            await asyncio.sleep(0.1)  # 避免发送过快
        return results
    
    async def add_template(self, template_data: Dict[str, Any]) -> Dict[str, Any]:
        """添加回复模板"""
        template_name = template_data.get("name")
        template_content = template_data.get("content")
        
        self.reply_templates[template_name] = template_content
        
        logger.info(f"📝 模板已添加: {template_name}")
        
        return {
            "status": "success",
            "template_name": template_name
        }
    
    async def _mock_send(self, chat_id: str, message: str) -> bool:
        """
        模拟发送消息（待实现真实发送）
        
        Args:
            chat_id: 聊天ID
            message: 消息内容
            
        Returns:
            是否成功
        """
        # 模拟网络延迟
        await asyncio.sleep(0.1)
        
        # 模拟成功
        return True
    
    def _load_templates(self) -> Dict[str, str]:
        """加载回复模板"""
        return {
            "greeting": "您好！有什么可以帮您的吗？",
            "availability": "商品还在，可以拍下秒发货~",
            "quality": "商品成色很好，99新，没有任何瑕疵！",
            "shipping": "江浙沪包邮，其他地区快递费10元。",
            "thanks": "感谢您的购买！会尽快发货~",
            "follow_up": "亲，还在考虑吗？有问题随时问我哦~"
        }
    
    def get_template(self, template_name: str) -> str:
        """获取回复模板"""
        return self.reply_templates.get(template_name, "您好，有什么可以帮您的吗？")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "reply_count": self.reply_count,
            "failed_count": self.failed_count,
            "success_rate": self.reply_count / (self.reply_count + self.failed_count) if (self.reply_count + self.failed_count) > 0 else 0,
            "template_count": len(self.reply_templates),
            "status": self.status
        }
    
    def cleanup(self):
        """清理资源"""
        self.db.close()

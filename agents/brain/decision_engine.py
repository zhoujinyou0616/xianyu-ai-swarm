"""
大脑层 - 决策引擎 Agent
负责智能决策和策略选择
"""

from base_agent import BaseAgent
from typing import Dict, Any, List, Optional
from loguru import logger
from openai import AsyncOpenAI
import json


class DecisionEngineAgent(BaseAgent):
    """决策引擎 Agent - 大脑层核心"""
    
    def __init__(self, message_bus, api_key: str, api_url: str, model: str = "doubao-pro-32k"):
        """
        初始化决策引擎
        
        Args:
            message_bus: 消息总线
            api_key: API密钥
            api_url: API地址
            model: 模型名称
        """
        super().__init__("decision_engine", message_bus)
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=api_url
        )
        self.model = model
        self.decision_count = 0
        logger.info(f"🧠 {self.name} 初始化完成 (模型: {model})")
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息
        
        Args:
            message: 消息内容
            
        Returns:
            处理结果
        """
        action = message.get("action")
        
        if action == "customer_profile_ready":
            return await self.make_decision(message["payload"])
        elif action == "quick_reply":
            return await self.quick_reply(message["payload"])
        elif action == "batch_decision":
            return await self.batch_decision(message["payload"])
        else:
            return {"error": f"未知动作: {action}"}
    
    async def make_decision(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        智能决策
        
        Args:
            context: 决策上下文
            
        Returns:
            决策结果
        """
        profile = context.get("profile", {})
        message = context.get("message", {})
        
        # 构建提示词
        prompt = self._build_decision_prompt(profile, message)
        
        try:
            # 调用 AI
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个闲鱼卖家AI助手，擅长与客户沟通、议价和促成交易。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )
            
            ai_response = response.choices[0].message.content
            
            # 解析决策
            decision = self._parse_ai_response(ai_response)
            
            # 添加元数据
            decision["customer_id"] = profile.get("id")
            decision["message_id"] = message.get("chat_id")
            decision["confidence"] = self._calculate_confidence(decision)
            
            # 发布到行动层
            await self.publish("action", "execute_action", decision)
            
            self.decision_count += 1
            logger.info(f"🧠 决策完成: {decision['action']} | 置信度: {decision['confidence']:.2f}")
            
            return decision
            
        except Exception as e:
            logger.error(f"❌ AI 决策失败: {e}")
            # 返回默认决策
            return self._default_decision(profile, message)
    
    async def quick_reply(self, message_data: Dict[str, Any]) -> Dict[str, Any]:
        """快速回复（不涉及复杂决策）"""
        content = message_data.get("content", "")
        intent = message_data.get("intent", "general_inquiry")
        
        # 简单的规则回复
        reply_map = {
            "availability_check": "您好！商品还在，可以拍下秒发货哦~",
            "quality_inquiry": "商品成色很好，99新，没有任何瑕疵，可以放心购买！",
            "shipping_inquiry": "江浙沪包邮，其他地区快递费10元，发货后2-3天到货。"
        }
        
        reply = reply_map.get(intent, "您好，有什么可以帮您的吗？")
        
        return {
            "action": "reply_message",
            "message": reply,
            "strategy": "quick_reply",
            "confidence": 0.9
        }
    
    async def batch_decision(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """批量决策"""
        results = []
        for msg in messages:
            decision = await self.make_decision(msg)
            results.append(decision)
        return results
    
    def _build_decision_prompt(self, profile: Dict[str, Any], message: Dict[str, Any]) -> str:
        """构建决策提示词"""
        prompt = f"""
你是一个闲鱼卖家AI助手，需要根据以下信息做出决策：

【客户画像】
- 客户ID: {profile.get('id')}
- 消息次数: {profile.get('behavior', {}).get('message_count', 0)}
- 购买意向评分: {profile.get('behavior', {}).get('purchase_intent_score', 0)}
- 议价次数: {profile.get('behavior', {}).get('intent_negotiation', 0)}
- CLV评分: {profile.get('clv_score', 0):.1f}
- 风险等级: {profile.get('risk_level', 'LOW')}

【当前消息】
- 内容: {message.get('content')}
- 意图: {message.get('intent')}
- 紧急程度: {message.get('urgency')}
- 情感倾向: {message.get('sentiment')}

【决策要求】
请以JSON格式返回决策：
{{
    "action": "reply_message/negotiate/escalate/ignore",
    "message": "建议的回复内容（友好、专业、有说服力）",
    "strategy": "温和型/激进型/专家型",
    "reasoning": "决策理由（简短说明）",
    "priority": 1-5
}}

请直接返回JSON，不要有其他内容。
"""
        return prompt
    
    def _parse_ai_response(self, response: str) -> Dict[str, Any]:
        """解析AI响应"""
        try:
            # 尝试提取JSON
            json_match = response[response.find("{"):response.rfind("}")+1]
            decision = json.loads(json_match)
            
            # 确保必要字段
            if "action" not in decision:
                decision["action"] = "reply_message"
            if "message" not in decision:
                decision["message"] = "好的，稍等~"
            if "strategy" not in decision:
                decision["strategy"] = "温和型"
            
            return decision
            
        except Exception as e:
            logger.error(f"❌ 解析AI响应失败: {e}")
            return {
                "action": "reply_message",
                "message": response,
                "strategy": "温和型",
                "reasoning": "AI直接回复"
            }
    
    def _calculate_confidence(self, decision: Dict[str, Any]) -> float:
        """计算决策置信度"""
        confidence = 0.5
        
        # 有推理说明 +0.2
        if decision.get("reasoning"):
            confidence += 0.2
        
        # 策略明确 +0.1
        if decision.get("strategy") in ["温和型", "激进型", "专家型"]:
            confidence += 0.1
        
        # 消息质量 +0.2
        message = decision.get("message", "")
        if len(message) > 10 and len(message) < 200:
            confidence += 0.2
        
        return min(confidence, 1.0)
    
    def _default_decision(self, profile: Dict[str, Any], message: Dict[str, Any]) -> Dict[str, Any]:
        """默认决策（AI失败时）"""
        intent = message.get("intent", "general_inquiry")
        
        default_replies = {
            "availability_check": "您好！商品还在，可以拍下秒发货~",
            "negotiation": "老板好！这个价格确实有点低了，可以再商量一下~",
            "quality_inquiry": "商品成色很好，99新，可以放心购买！",
            "complaint": "抱歉给您带来不便，请问具体是什么问题？我会尽快处理。"
        }
        
        return {
            "action": "reply_message",
            "message": default_replies.get(intent, "您好，有什么可以帮您的吗？"),
            "strategy": "温和型",
            "confidence": 0.5,
            "reasoning": "默认回复"
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "decision_count": self.decision_count,
            "model": self.model,
            "status": self.status
        }

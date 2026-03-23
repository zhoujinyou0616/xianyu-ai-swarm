"""
感知层 - 消息监控 Agent
负责监控闲鱼消息、识别意图、评估紧急程度
"""

from base_agent import BaseAgent
from typing import Dict, Any, List
from loguru import logger
import re


class MessageMonitorAgent(BaseAgent):
    """消息监控 Agent - 感知层核心"""
    
    # 意图关键词映射
    INTENT_KEYWORDS = {
        "availability_check": ["在吗", "还在吗", "有货吗", "还能买吗", "还在不在"],
        "negotiation": ["便宜", "优惠", "折扣", "少点", "降点", "能不能再低"],
        "quality_inquiry": ["质量", "怎么样", "好吗", "新旧", "成色", "瑕疵"],
        "shipping_inquiry": ["包邮", "快递", "发货", "物流", "到货"],
        "complaint": ["退款", "退货", "投诉", "差评", "不满意"],
        "purchase_intent": ["拍下", "下单", "购买", "要了", "买了"]
    }
    
    # 紧急关键词
    URGENCY_KEYWORDS = {
        "HIGH": ["急", "快点", "马上", "立即", "着急", "着急用"],
        "MEDIUM": ["尽快", "今天", "明天", "等不及"]
    }
    
    # 情感关键词
    SENTIMENT_KEYWORDS = {
        "positive": ["好", "不错", "喜欢", "满意", "赞", "👍"],
        "negative": ["不好", "差", "失望", "不满", "垃圾", "👎"],
        "neutral": []
    }
    
    def __init__(self, message_bus):
        """初始化消息监控 Agent"""
        super().__init__("message_monitor", message_bus)
        self.processed_count = 0
        logger.info(f"📬 {self.name} 初始化完成")
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息
        
        Args:
            message: 原始消息
            
        Returns:
            解析后的消息
        """
        action = message.get("action")
        
        if action == "new_message":
            return await self.handle_new_message(message["payload"])
        elif action == "batch_messages":
            return await self.handle_batch_messages(message["payload"])
        else:
            return {"error": f"未知动作: {action}"}
    
    async def handle_new_message(self, raw_message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理单条新消息
        
        Args:
            raw_message: 原始消息数据
            
        Returns:
            解析结果
        """
        # 提取基本信息
        chat_id = raw_message.get("chat_id")
        customer_id = raw_message.get("customer_id")
        content = raw_message.get("content", "")
        
        # 解析消息内容
        parsed = {
            "chat_id": chat_id,
            "customer_id": customer_id,
            "content": content,
            "intent": await self.detect_intent(content),
            "urgency": await self.assess_urgency(content),
            "sentiment": await self.analyze_sentiment(content),
            "keywords": self.extract_keywords(content),
            "timestamp": raw_message.get("timestamp")
        }
        
        # 发布到记忆层
        await self.publish("memory", "message_received", parsed)
        
        self.processed_count += 1
        logger.info(f"📨 消息解析完成: {parsed['intent']} | {parsed['urgency']}")
        
        return parsed
    
    async def handle_batch_messages(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """批量处理消息"""
        results = []
        for msg in messages:
            result = await self.handle_new_message(msg)
            results.append(result)
        return results
    
    async def detect_intent(self, content: str) -> str:
        """
        检测消息意图
        
        Args:
            content: 消息内容
            
        Returns:
            意图类型
        """
        content_lower = content.lower()
        
        # 遍历意图关键词
        for intent, keywords in self.INTENT_KEYWORDS.items():
            if any(keyword in content_lower for keyword in keywords):
                return intent
        
        # 默认意图
        return "general_inquiry"
    
    async def assess_urgency(self, content: str) -> str:
        """
        评估紧急程度
        
        Args:
            content: 消息内容
            
        Returns:
            紧急程度 (HIGH/MEDIUM/LOW)
        """
        for urgency, keywords in self.URGENCY_KEYWORDS.items():
            if any(keyword in content for keyword in keywords):
                return urgency
        
        return "LOW"
    
    async def analyze_sentiment(self, content: str) -> str:
        """
        分析情感倾向
        
        Args:
            content: 消息内容
            
        Returns:
            情感类型 (positive/negative/neutral)
        """
        positive_count = sum(1 for keyword in self.SENTIMENT_KEYWORDS["positive"] if keyword in content)
        negative_count = sum(1 for keyword in self.SENTIMENT_KEYWORDS["negative"] if keyword in content)
        
        if positive_count > negative_count:
            return "positive"
        elif negative_count > positive_count:
            return "negative"
        else:
            return "neutral"
    
    def extract_keywords(self, content: str) -> List[str]:
        """提取关键词"""
        # 简单的关键词提取（可后续优化为 NLP）
        keywords = []
        
        # 提取价格
        price_pattern = r'\d+元|\d+块|¥\d+'
        prices = re.findall(price_pattern, content)
        keywords.extend(prices)
        
        # 提取商品相关词
        product_words = ["手机", "电脑", "衣服", "鞋子", "包包"]
        for word in product_words:
            if word in content:
                keywords.append(word)
        
        return keywords
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "processed_count": self.processed_count,
            "status": self.status
        }

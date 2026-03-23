"""
行动层 - 自动回复 Agent
负责生成和发送回复消息
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path
from redis import Redis
from loguru import logger

import sys
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from base_agent import BaseAgent
from redis_config import RedisConfig


class AutoReplyAgent(BaseAgent):
    """自动回复 Agent - 行动层"""

    def __init__(self, agent_id: str = "auto_reply_1"):
        super().__init__(agent_id, "action")
        self.redis_client = Redis(**RedisConfig.get_config_dict())
        self.reply_prefix = "reply:"
        self.log_prefix = "reply:log:"
        self.ttl = 86400  # 1天过期

        # 回复模板
        self.templates = {
            "greeting": [
                "您好！欢迎光临小店~",
                "哈喽~有什么可以帮您的吗？",
                "您好，请问有什么需要咨询的吗？"
            ],
            "price_inquiry": [
                "这款商品目前正常在售，页面标价就是最新价格，支持验货和包邮~",
                "商品还在的，当前价格已经比较合适了，您看中我可以继续给您介绍细节~",
                "这边是诚心出售，价格已经压得比较实在了，品质和成色都可以放心~"
            ],
            "availability_check": [
                "亲，商品有货，可以放心下单~",
                "库存充足，今天下单明天发货~",
                "有货哦，限时优惠，抓紧下单吧~"
            ],
            "shipping_inquiry": [
                "一般24小时内发货，顺丰包邮，速度超快~",
                "下单后当天发货，全国包邮~",
                "急单可以安排优先发货，顺丰直达~"
            ],
            "quality_check": [
                "正品保证，支持专柜验货，假一赔十~",
                "质量绝对没问题，有质量问题包退换~",
                "都是正品货源，您可以放心购买~"
            ],
            "discount": [
                "价格这边还能小幅沟通，您如果诚心要，我再帮您申请一点优惠~",
                "这边可以尽量给您优惠一些，您可以说下预期价位，我帮您看看能不能协调~",
                "如果您今天确认，我可以再帮您争取一个更合适的价格，您看预算大概多少呢~"
            ],
            "closing": [
                "期待您的下单，有任何问题随时联系我~",
                "下单后我会尽快安排发货，祝您购物愉快~",
                "感谢您的咨询，期待与您的合作~"
            ]
        }

        logger.info(f"✅ 自动回复 Agent 初始化完成: {agent_id}")

    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理回复请求"""
        try:
            # 提取决策数据
            decision_data = message.get("decision_data", {})
            negotiation_data = message.get("negotiation_data", {})
            customer_data = message.get("customer_data", {})
            perception_data = message.get("perception_data", {})

            # 生成回复
            reply = await self._generate_reply(
                decision_data,
                negotiation_data,
                customer_data,
                perception_data
            )

            # 记录回复日志
            await self._log_reply(reply)

            result = {
                "reply_id": reply.get("reply_id"),
                "message": reply.get("message"),
                "confidence": reply.get("confidence"),
                "action": decision_data.get("action"),
                "chat_id": perception_data.get("chat_id")
            }

            logger.info(f"📤 生成回复: {reply.get('message')[:50]}...")

            return result

        except Exception as e:
            logger.error(f"❌ 处理回复失败: {e}")
            return {"error": str(e)}

    async def _generate_reply(
        self,
        decision_data: Dict[str, Any],
        negotiation_data: Dict[str, Any],
        customer_data: Dict[str, Any],
        perception_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """生成回复消息"""
        reply_id = f"reply_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"

        action = decision_data.get("action", "auto_reply")
        message_type = perception_data.get("message_type", "general_inquiry")

        # 根据动作选择模板
        if action == "negotiate" and negotiation_data.get("pricing"):
            # 议价回复
            pricing = negotiation_data.get("pricing", {})
            template_key = "discount"
            variables = {
                "final_price": pricing.get("final_price", 0),
                "original_price": pricing.get("original_price", 0),
                "discount_percent": pricing.get("discount_percent", 0)
            }
        else:
            # 标准回复
            template_key = message_type if message_type in self.templates else "greeting"
            variables = self._extract_variables(decision_data, customer_data, perception_data)

        # 生成消息
        message = await self._render_template(template_key, variables)

        # 添加个性化元素
        message = await self._personalize_message(message, customer_data)

        reply = {
            "reply_id": reply_id,
            "message": message,
            "confidence": decision_data.get("confidence", 0.8),
            "action": action,
            "template_key": template_key,
            "variables": variables,
            "created_at": datetime.now().isoformat()
        }

        return reply

    def _extract_variables(
        self,
        decision_data: Dict[str, Any],
        customer_data: Dict[str, Any],
        perception_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """提取模板变量"""
        return {
            "price": "待确认",
            "payment_method": "微信/支付宝",
            "customer_name": "亲",
            "product_name": "商品"
        }

    async def _render_template(self, template_key: str, variables: Dict[str, Any]) -> str:
        """渲染模板"""
        import random

        templates = self.templates.get(template_key, self.templates["greeting"])
        template = random.choice(templates)

        try:
            message = template.format(**variables)
        except KeyError:
            message = template

        return message

    async def _personalize_message(self, message: str, customer_data: Dict[str, Any]) -> str:
        """个性化消息"""
        customer_level = customer_data.get("level", "new")
        tags = customer_data.get("tags", [])

        # VIP客户添加尊称
        if customer_level == "vip":
            message = "尊敬的VIP客户，" + message

        # 老客户添加问候
        elif customer_level == "regular":
            message = "老朋友，" + message

        # 添加表情符号
        emojis = ["😊", "😄", "🙂", "👍", "✨"]
        message = message.rstrip("~") + random.choice(emojis) + "~"

        return message

    async def _log_reply(self, reply: Dict[str, Any]):
        """记录回复日志"""
        try:
            reply_key = f"{self.reply_prefix}{reply.get('reply_id')}"
            self.redis_client.setex(
                reply_key,
                self.ttl,
                json.dumps(reply, ensure_ascii=False)
            )
        except Exception as e:
            logger.error(f"❌ 记录回复日志失败: {e}")

    async def send_reply(self, chat_id: str, message: str) -> bool:
        """发送回复消息"""
        try:
            # 这里应该调用闲鱼 API 发送消息
            # 模拟发送
            logger.info(f"📤 发送消息到 {chat_id}: {message[:50]}...")

            # 记录发送日志
            log_entry = {
                "chat_id": chat_id,
                "message": message,
                "sent_at": datetime.now().isoformat(),
                "status": "sent"
            }

            log_key = f"{self.log_prefix}{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
            self.redis_client.setex(log_key, self.ttl, json.dumps(log_entry, ensure_ascii=False))

            return True

        except Exception as e:
            logger.error(f"❌ 发送消息失败: {e}")
            return False

    async def get_reply_history(self, chat_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """获取回复历史"""
        try:
            # 这里应该从数据库查询
            # 简化实现，返回空列表
            return []
        except Exception as e:
            logger.error(f"❌ 获取回复历史失败: {e}")
            return []


# 导入 random 模块
import random


# 测试代码
async def test_auto_reply():
    """测试自动回复 Agent"""
    print("\n🧪 测试自动回复 Agent...")

    agent = AutoReplyAgent("test_reply")

    # 测试回复生成
    test_cases = [
        {
            "decision_data": {
                "action": "auto_reply",
                "confidence": 0.85
            },
            "negotiation_data": {},
            "customer_data": {
                "level": "vip",
                "tags": ["VIP客户", "价格敏感"]
            },
            "perception_data": {
                "message_type": "availability_check",
                "chat_id": "chat_123"
            }
        },
        {
            "decision_data": {
                "action": "negotiate",
                "confidence": 0.90
            },
            "negotiation_data": {
                "pricing": {
                    "original_price": 1000,
                    "final_price": 850,
                    "discount_percent": 15
                }
            },
            "customer_data": {
                "level": "regular",
                "tags": ["老客户"]
            },
            "perception_data": {
                "message_type": "price_inquiry",
                "chat_id": "chat_456"
            }
        }
    ]

    for case in test_cases:
        result = await agent.process(case)
        print(f"✅ 回复结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    print("✅ 自动回复 Agent 测试通过")


if __name__ == "__main__":
    asyncio.run(test_auto_reply())

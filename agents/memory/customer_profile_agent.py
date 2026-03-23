"""
记忆层 - 客户画像 Agent
负责维护客户画像和历史记录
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


class CustomerProfileAgent(BaseAgent):
    """客户画像 Agent - 记忆层"""

    def __init__(self, agent_id: str = "customer_profile_1"):
        super().__init__(agent_id, "memory")
        self.redis_client = Redis(**RedisConfig.get_config_dict())
        self.profile_prefix = "customer:profile:"
        self.history_prefix = "customer:history:"
        self.ttl = 86400 * 7  # 7天过期

        logger.info(f"✅ 客户画像 Agent 初始化完成: {agent_id}")

    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理客户消息并更新画像"""
        try:
            user_id = message.get("user_id", "unknown")
            chat_id = message.get("chat_id", "")
            content = message.get("content", "")
            message_type = message.get("message_type", "general_inquiry")
            intent = message.get("intent", "unknown")

            # 获取或创建客户画像
            profile = await self.get_or_create_profile(user_id)

            # 更新画像
            profile = await self.update_profile(
                profile,
                message_type,
                intent,
                content
            )

            # 保存画像
            await self.save_profile(user_id, profile)

            # 记录历史消息
            await self.add_to_history(user_id, message)

            # 分析客户特征
            customer_features = await self.analyze_customer(profile)

            result = {
                "user_id": user_id,
                "profile": profile,
                "features": customer_features,
                "recommendation": await self.get_recommendation(profile)
            }

            logger.info(f"👤 客户画像更新: {user_id} - 等级: {profile.get('level', 'new')}")

            return result

        except Exception as e:
            logger.error(f"❌ 处理客户画像失败: {e}")
            return {"error": str(e)}

    async def get_or_create_profile(self, user_id: str) -> Dict[str, Any]:
        """获取或创建客户画像"""
        try:
            profile_key = f"{self.profile_prefix}{user_id}"
            profile_data = self.redis_client.get(profile_key)

            if profile_data:
                return json.loads(profile_data)
            else:
                # 创建新画像
                return {
                    "user_id": user_id,
                    "created_at": datetime.now().isoformat(),
                    "last_active": datetime.now().isoformat(),
                    "level": "new",
                    "total_messages": 0,
                    "message_types": {},
                    "intents": {},
                    "preferences": {},
                    "purchase_history": [],
                    "tags": []
                }
        except Exception as e:
            logger.error(f"❌ 获取客户画像失败: {e}")
            return {}

    async def update_profile(
        self,
        profile: Dict[str, Any],
        message_type: str,
        intent: str,
        content: str
    ) -> Dict[str, Any]:
        """更新客户画像"""
        profile["last_active"] = datetime.now().isoformat()
        profile["total_messages"] = profile.get("total_messages", 0) + 1

        # 更新消息类型统计
        message_types = profile.get("message_types", {})
        message_types[message_type] = message_types.get(message_type, 0) + 1
        profile["message_types"] = message_types

        # 更新意图统计
        intents = profile.get("intents", {})
        intents[intent] = intents.get(intent, 0) + 1
        profile["intents"] = intents

        # 分析偏好
        preferences = await self._analyze_preferences(content, profile.get("preferences", {}))
        profile["preferences"] = preferences

        # 计算客户等级
        profile["level"] = self._calculate_customer_level(profile)

        # 添加标签
        tags = await self._generate_tags(profile)
        profile["tags"] = tags

        return profile

    async def _analyze_preferences(self, content: str, current_prefs: Dict[str, Any]) -> Dict[str, Any]:
        """分析客户偏好"""
        # 价格敏感度
        if any(word in content for word in ["便宜", "优惠", "折扣", "议价"]):
            current_prefs["price_sensitive"] = True

        # 质量关注
        if any(word in content for word in ["质量", "正品", "真假"]):
            current_prefs["quality_focused"] = True

        # 发货速度关注
        if any(word in content for word in ["发货", "快递", "到货"]):
            current_prefs["delivery_focused"] = True

        return current_prefs

    def _calculate_customer_level(self, profile: Dict[str, Any]) -> str:
        """计算客户等级"""
        total_messages = profile.get("total_messages", 0)

        if total_messages >= 50:
            return "vip"
        elif total_messages >= 20:
            return "regular"
        elif total_messages >= 5:
            return "potential"
        else:
            return "new"

    async def _generate_tags(self, profile: Dict[str, Any]) -> List[str]:
        """生成客户标签"""
        tags = []

        # 基于消息类型
        message_types = profile.get("message_types", {})
        if message_types.get("price_inquiry", 0) >= 3:
            tags.append("价格敏感")
        if message_types.get("shipping_inquiry", 0) >= 2:
            tags.append("关注物流")

        # 基于偏好
        preferences = profile.get("preferences", {})
        if preferences.get("quality_focused"):
            tags.append("质量优先")
        if preferences.get("delivery_focused"):
            tags.append("急单客户")

        # 基于等级
        level = profile.get("level", "new")
        if level == "vip":
            tags.append("VIP客户")
        elif level == "regular":
            tags.append("老客户")

        return tags

    async def save_profile(self, user_id: str, profile: Dict[str, Any]):
        """保存客户画像"""
        try:
            profile_key = f"{self.profile_prefix}{user_id}"
            self.redis_client.setex(
                profile_key,
                self.ttl,
                json.dumps(profile, ensure_ascii=False)
            )
        except Exception as e:
            logger.error(f"❌ 保存客户画像失败: {e}")

    async def add_to_history(self, user_id: str, message: Dict[str, Any]):
        """添加到历史记录"""
        try:
            history_key = f"{self.history_prefix}{user_id}"

            # 保存最近50条消息
            history_entry = {
                "timestamp": datetime.now().isoformat(),
                "content": message.get("content", ""),
                "message_type": message.get("message_type", ""),
                "intent": message.get("intent", "")
            }

            self.redis_client.lpush(history_key, json.dumps(history_entry, ensure_ascii=False))
            self.redis_client.ltrim(history_key, 0, 49)  # 保留最近50条
            self.redis_client.expire(history_key, self.ttl)

        except Exception as e:
            logger.error(f"❌ 添加历史记录失败: {e}")

    async def analyze_customer(self, profile: Dict[str, Any]) -> Dict[str, Any]:
        """分析客户特征"""
        return {
            "engagement_level": "high" if profile.get("total_messages", 0) > 10 else "low",
            "price_sensitivity": "high" if profile.get("preferences", {}).get("price_sensitive") else "low",
            "quality_focus": "high" if profile.get("preferences", {}).get("quality_focused") else "low",
            "is_returning_customer": profile.get("total_messages", 0) > 1
        }

    async def get_recommendation(self, profile: Dict[str, Any]) -> Dict[str, Any]:
        """获取推荐策略"""
        level = profile.get("level", "new")
        tags = profile.get("tags", [])

        recommendations = {
            "response_style": "friendly",
            "discount_eligible": False,
            "priority": "normal"
        }

        if level == "vip":
            recommendations["response_style"] = "premium"
            recommendations["discount_eligible"] = True
            recommendations["priority"] = "high"
        elif level == "regular":
            recommendations["response_style"] = "professional"
            recommendations["discount_eligible"] = True

        if "价格敏感" in tags:
            recommendations["response_style"] = "value_focused"

        if "急单客户" in tags:
            recommendations["priority"] = "urgent"

        return recommendations


# 测试代码
async def test_customer_profile():
    """测试客户画像 Agent"""
    print("\n🧪 测试客户画像 Agent...")

    agent = CustomerProfileAgent("test_profile")

    # 测试消息
    test_messages = [
        {
            "user_id": "user_123",
            "chat_id": "chat_001",
            "content": "你好，这个还在吗？多少钱？便宜点可以吗？",
            "message_type": "price_inquiry",
            "intent": "purchase_intent"
        },
        {
            "user_id": "user_123",
            "chat_id": "chat_001",
            "content": "质量怎么样？是正品吗？",
            "message_type": "quality_check",
            "intent": "inquiry"
        }
    ]

    for msg in test_messages:
        result = await agent.process(msg)
        print(f"✅ 处理结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    print("✅ 客户画像 Agent 测试通过")


if __name__ == "__main__":
    asyncio.run(test_customer_profile())

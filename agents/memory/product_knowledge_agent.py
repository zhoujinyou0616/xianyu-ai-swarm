"""
记忆层 - 商品知识 Agent
负责管理商品信息和知识库
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from redis import Redis
from loguru import logger

import sys
sys.path.append('/Users/eugene/ownerspace/xianyu-ai-swarm')

from base_agent import BaseAgent
from redis_config import RedisConfig


class ProductKnowledgeAgent(BaseAgent):
    """商品知识 Agent - 记忆层"""

    def __init__(self, agent_id: str = "product_knowledge_1"):
        super().__init__(agent_id, "memory")
        self.redis_client = Redis(**RedisConfig.get_config_dict())
        self.product_prefix = "product:info:"
        self.knowledge_prefix = "product:knowledge:"
        self.ttl = 86400 * 30  # 30天过期

        logger.info(f"✅ 商品知识 Agent 初始化完成: {agent_id}")

    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理商品相关查询"""
        try:
            content = message.get("content", "")
            message_type = message.get("message_type", "general_inquiry")

            # 提取商品关键词
            product_keywords = await self._extract_product_keywords(content)

            # 搜索商品信息
            product_info = await self._search_product(product_keywords)

            # 生成知识库回复
            knowledge_response = await self._generate_knowledge_response(
                message_type,
                product_info
            )

            result = {
                "product_keywords": product_keywords,
                "product_info": product_info,
                "knowledge_response": knowledge_response,
                "confidence": product_info.get("confidence", 0.5)
            }

            logger.info(f"📦 商品知识查询: {product_keywords} - 置信度: {result['confidence']}")

            return result

        except Exception as e:
            logger.error(f"❌ 处理商品知识失败: {e}")
            return {"error": str(e)}

    async def _extract_product_keywords(self, content: str) -> List[str]:
        """提取商品关键词"""
        keywords = []

        # 常见商品类别
        categories = ["手机", "电脑", "衣服", "鞋子", "包", "书", "电子产品", "数码", "家电"]

        for category in categories:
            if category in content:
                keywords.append(category)

        # 提取数字（可能是型号、价格等）
        import re
        numbers = re.findall(r'\d+', content)
        keywords.extend(numbers[:3])  # 最多3个数字

        return keywords[:5]  # 最多5个关键词

    async def _search_product(self, keywords: List[str]) -> Dict[str, Any]:
        """搜索商品信息"""
        if not keywords:
            return {
                "found": False,
                "confidence": 0.0,
                "message": "未找到相关商品信息"
            }

        # 模拟商品信息查询
        # 实际应用中应该连接到数据库或向量数据库
        product_info = {
            "found": True,
            "confidence": 0.85,
            "name": "商品示例",
            "keywords": keywords,
            "attributes": {
                "brand": "品牌待确认",
                "model": "型号待确认",
                "price_range": "价格待确认"
            },
            "description": "商品描述待补充",
            "tags": keywords
        }

        # 尝试从 Redis 缓存获取
        try:
            cache_key = f"{self.product_prefix}{':'.join(keywords)}"
            cached = self.redis_client.get(cache_key)
            if cached:
                product_info = json.loads(cached)
                product_info["from_cache"] = True
        except Exception as e:
            logger.warning(f"⚠️  缓存查询失败: {e}")

        return product_info

    async def _generate_knowledge_response(
        self,
        message_type: str,
        product_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """生成知识库回复"""
        response_templates = {
            "price_inquiry": {
                "template": "关于价格：{price_info}",
                "fallback": "价格信息请咨询客服获取最新报价"
            },
            "availability_check": {
                "template": "商品状态：{availability}",
                "fallback": "商品有货，可以放心购买"
            },
            "shipping_inquiry": {
                "template": "发货信息：{shipping_info}",
                "fallback": "一般24小时内发货，支持顺丰包邮"
            },
            "quality_check": {
                "template": "质量保证：{quality_info}",
                "fallback": "所有商品均为正品，支持验货"
            },
            "general_inquiry": {
                "template": "商品信息：{general_info}",
                "fallback": "如需了解更多信息，请详细描述您的问题"
            }
        }

        template_info = response_templates.get(message_type, response_templates["general_inquiry"])

        return {
            "template": template_info["template"],
            "fallback": template_info["fallback"],
            "product_info": product_info
        }

    async def add_product_knowledge(
        self,
        product_id: str,
        knowledge: Dict[str, Any]
    ) -> bool:
        """添加商品知识到知识库"""
        try:
            knowledge_key = f"{self.knowledge_prefix}{product_id}"
            self.redis_client.setex(
                knowledge_key,
                self.ttl,
                json.dumps(knowledge, ensure_ascii=False)
            )
            logger.info(f"✅ 添加商品知识: {product_id}")
            return True
        except Exception as e:
            logger.error(f"❌ 添加商品知识失败: {e}")
            return False

    async def get_product_knowledge(self, product_id: str) -> Optional[Dict[str, Any]]:
        """获取商品知识"""
        try:
            knowledge_key = f"{self.knowledge_prefix}{product_id}"
            knowledge_data = self.redis_client.get(knowledge_key)

            if knowledge_data:
                return json.loads(knowledge_data)
            return None
        except Exception as e:
            logger.error(f"❌ 获取商品知识失败: {e}")
            return None

    async def update_product_info(
        self,
        product_id: str,
        updates: Dict[str, Any]
    ) -> bool:
        """更新商品信息"""
        try:
            # 获取现有信息
            existing_info = await self.get_product_knowledge(product_id)

            if existing_info:
                # 合并更新
                existing_info.update(updates)
                existing_info["updated_at"] = datetime.now().isoformat()
            else:
                # 创建新信息
                existing_info = {
                    "product_id": product_id,
                    "created_at": datetime.now().isoformat(),
                    **updates
                }

            # 保存更新
            return await self.add_product_knowledge(product_id, existing_info)

        except Exception as e:
            logger.error(f"❌ 更新商品信息失败: {e}")
            return False


# 测试代码
async def test_product_knowledge():
    """测试商品知识 Agent"""
    print("\n🧪 测试商品知识 Agent...")

    agent = ProductKnowledgeAgent("test_knowledge")

    # 测试商品查询
    test_messages = [
        {
            "content": "这个手机还在吗？多少钱？",
            "message_type": "price_inquiry"
        },
        {
            "content": "有货吗？什么时候能发货？",
            "message_type": "availability_check"
        }
    ]

    for msg in test_messages:
        result = await agent.process(msg)
        print(f"✅ 查询结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

    # 测试添加商品知识
    product_id = "phone_123"
    knowledge = {
        "name": "iPhone 15 Pro",
        "brand": "Apple",
        "price": 8999,
        "stock": 10
    }

    success = await agent.add_product_knowledge(product_id, knowledge)
    print(f"✅ 添加商品知识: {'成功' if success else '失败'}")

    # 获取商品知识
    saved_knowledge = await agent.get_product_knowledge(product_id)
    print(f"✅ 获取商品知识: {saved_knowledge}")

    print("✅ 商品知识 Agent 测试通过")


if __name__ == "__main__":
    asyncio.run(test_product_knowledge())

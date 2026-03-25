"""
API 测试脚本
测试所有接口和 AI Agent 集成
"""

import sys
import os
# 自动添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import asyncio
import httpx
from loguru import logger

# 从环境变量读取 BASE_URL，默认为本地开发服务器
BASE_URL = os.getenv("API_BASE_URL", "http://localhost:13000/api/v1")
# 健康检查端点（不含 /api/v1 前缀）
HEALTH_URL = os.getenv("API_HEALTH_URL", "http://localhost:13000/health")


async def test_health():
    """测试健康检查"""
    print("\n🧪 测试健康检查...")
    async with httpx.AsyncClient() as client:
        response = await client.get(HEALTH_URL)
        print(f"   状态码: {response.status_code}")
        print(f"   响应: {response.json()}")


async def test_create_customer():
    """测试创建客户"""
    print("\n🧪 测试创建客户...")
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/customers",
            json={
                "name": "测试客户",
                "xianyu_id": "test_xianyu_001",
                "region": "北京",
                "age_range": "25-35"
            }
        )
        print(f"   状态码: {response.status_code}")
        print(f"   响应: {response.json()}")
        return response.json().get("id")


async def test_get_customers():
    """测试获取客户列表"""
    print("\n🧪 测试获取客户列表...")
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{BASE_URL}/customers")
        print(f"   状态码: {response.status_code}")
        print(f"   客户数量: {response.json().get('total')}")


async def test_create_product():
    """测试创建商品"""
    print("\n🧪 测试创建商品...")
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/products",
            json={
                "title": "iPhone 15",
                "description": "全新 iPhone 15，128GB",
                "category": "手机",
                "price": 5999.0,
                "cost": 4500.0,
                "stock": 5
            }
        )
        print(f"   状态码: {response.status_code}")
        print(f"   响应: {response.json()}")
        return response.json().get("id")


async def test_get_products():
    """测试获取商品列表"""
    print("\n🧪 测试获取商品列表...")
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{BASE_URL}/products")
        print(f"   状态码: {response.status_code}")
        print(f"   商品数量: {response.json().get('total')}")


async def test_send_message():
    """测试发送消息（集成 AI Agent）"""
    print("\n🧪 测试发送消息...")
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/messages/send",
            json={
                "conversation_id": "test_chat_001",
                "content": "你好，这个还在吗？多少钱？能便宜点吗？"
            },
            timeout=30.0  # AI Agent 可能需要较长时间
        )
        print(f"   状态码: {response.status_code}")
        result = response.json()
        print(f"   AI 回复: {result.get('content')}")
        print(f"   置信度: {result.get('ai_confidence')}")
        print(f"   客户等级: {result.get('customer_level')}")


async def test_get_conversations():
    """测试获取会话列表"""
    print("\n🧪 测试获取会话列表...")
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{BASE_URL}/messages/conversations")
        print(f"   状态码: {response.status_code}")
        print(f"   会话数量: {response.json().get('total')}")


async def test_ai_coordinator():
    """测试 AI Agent 协调器"""
    print("\n🧪 测试 AI Agent 协调器...")
    
    from backend.ai_coordinator import get_coordinator
    
    coordinator = get_coordinator()
    
    result = await coordinator.process_message(
        chat_id="test_chat_002",
        user_id="test_user_001",
        content="质量怎么样？是正品吗？"
    )
    
    print(f"   感知层: message_type={result.get('message_type')}")
    print(f"   记忆层: customer_level={result.get('customer_level')}")
    print(f"   决策层: confidence={result.get('confidence')}")
    print(f"   行动层: message={result.get('message')}")


async def main():
    """运行所有测试"""
    print("\n" + "="*60)
    print("🚀 开始测试闲鱼 AI 客服系统 API")
    print("="*60)
    
    try:
        # 测试 AI Agent 协调器（不需要服务器运行）
        await test_ai_coordinator()
        
        # 测试 API 接口（需要服务器运行）
        print("\n⚠️  以下测试需要服务器运行: uvicorn backend.api.main:app --reload")
        print("   跳过 HTTP API 测试...")
        
        # 如果服务器在运行，可以取消注释以下测试
        # await test_health()
        # await test_create_customer()
        # await test_get_customers()
        # await test_create_product()
        # await test_get_products()
        # await test_send_message()
        # await test_get_conversations()
        
    except Exception as e:
        logger.error(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "="*60)
    print("✅ 测试完成")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(main())

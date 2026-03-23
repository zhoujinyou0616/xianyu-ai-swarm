"""
基础设施测试
测试数据库、消息队列、向量库等基础组件
"""

import asyncio
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from sqlalchemy import text
from database import SessionLocal, Customer, Product, engine
from message_bus import AgentMessageBus
from vector_db import VectorDatabase


# ==================== SQLite 数据库测试 ====================

def test_sqlite_connection():
    """测试 SQLite 连接"""
    print("\n📊 测试 SQLite 连接...")
    
    # 测试连接
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1"))
        assert result.fetchone()[0] == 1
    
    print("✅ SQLite 连接测试通过")


def test_sqlite_create_customer():
    """测试创建客户"""
    print("\n👤 测试创建客户...")
    
    db = SessionLocal()
    
    try:
        # 创建测试客户
        customer = Customer(
            id="test_customer_001",
            xianyu_id="xianyu_test_001",
            name="测试客户",
            region="上海",
            behavior={"test": "data"},
            preferences={}
        )
        
        db.add(customer)
        db.commit()
        
        # 查询验证
        result = db.query(Customer).filter_by(id="test_customer_001").first()
        assert result is not None
        assert result.name == "测试客户"
        
        print(f"✅ 客户创建成功: {result.name}")
        
    finally:
        # 清理
        db.query(Customer).filter_by(id="test_customer_001").delete()
        db.commit()
        db.close()


def test_sqlite_create_product():
    """测试创建商品"""
    print("\n📦 测试创建商品...")
    
    db = SessionLocal()
    
    try:
        # 创建测试商品
        product = Product(
            id="test_product_001",
            xianyu_id="xianyu_test_product_001",
            title="iPhone 13 Pro 测试",
            category="手机",
            price=5000.0,
            cost=4000.0
        )
        
        db.add(product)
        db.commit()
        
        # 查询验证
        result = db.query(Product).filter_by(id="test_product_001").first()
        assert result is not None
        assert result.title == "iPhone 13 Pro 测试"
        
        print(f"✅ 商品创建成功: {result.title}")
        
    finally:
        # 清理
        db.query(Product).filter_by(id="test_product_001").delete()
        db.commit()
        db.close()


# ==================== Redis 消息队列测试 ====================

@pytest.mark.asyncio
async def test_redis_connection():
    """测试 Redis 连接"""
    print("\n🔌 测试 Redis 连接...")
    
    bus = AgentMessageBus()
    await bus.connect()
    
    # 测试 ping
    result = await bus.redis.ping()
    assert result is True
    
    await bus.disconnect()
    print("✅ Redis 连接测试通过")


@pytest.mark.asyncio
async def test_message_bus_publish():
    """测试消息发布"""
    print("\n📤 测试消息发布...")
    
    bus = AgentMessageBus()
    await bus.connect()
    
    # 发布测试消息
    msg_id = await bus.publish("test_topic", {
        "source": "test_sender",
        "action": "test_action",
        "payload": {"test": "data"}
    })
    
    assert msg_id is not None
    
    await bus.disconnect()
    print(f"✅ 消息发布成功: {msg_id}")


@pytest.mark.asyncio
async def test_message_bus_subscribe():
    """测试消息订阅"""
    print("\n📥 测试消息订阅...")
    
    bus = AgentMessageBus()
    await bus.connect()
    
    received = []
    
    async def handler(message):
        received.append(message)
    
    # 订阅
    await bus.subscribe("test_topic", handler)
    
    # 发布消息
    await bus.publish("test_topic", {
        "source": "test_sender",
        "action": "test_action",
        "payload": {"test": "data"}
    })
    
    # 启动消费者（短时间）
    bus.running = True
    task = asyncio.create_task(bus.start_consumer("test_topic"))
    await asyncio.sleep(2)
    bus.running = False
    task.cancel()
    
    # 验证
    assert len(received) > 0
    print(f"✅ 消息订阅成功，收到 {len(received)} 条消息")
    
    await bus.disconnect()


# ==================== Chroma 向量库测试 ====================

def test_chroma_connection():
    """测试 Chroma 连接"""
    print("\n🔍 测试 Chroma 连接...")
    
    vdb = VectorDatabase("./data/chroma_test")
    
    # 测试统计
    stats = vdb.get_stats()
    assert isinstance(stats, dict)
    
    print("✅ Chroma 连接测试通过")


def test_chroma_product_knowledge():
    """测试商品知识向量存储"""
    print("\n📚 测试商品知识向量存储...")
    
    vdb = VectorDatabase("./data/chroma_test")
    
    # 添加知识
    vector_id = vdb.add_product_knowledge(
        "iPhone_13",
        "iPhone 13 Pro, 256GB, 远峰蓝色, 99新, A15仿生芯片, Pro级摄像头系统",
        metadata={"category": "手机", "brand": "Apple"}
    )
    
    assert vector_id is not None
    print(f"✅ 商品知识已添加: {vector_id}")
    
    # 查询知识
    results = vdb.query_product_knowledge("这个手机有什么特点？", n_results=1)
    
    assert len(results["documents"]) > 0
    print(f"✅ 商品知识查询成功: {results['documents'][0][:50]}...")


def test_chroma_customer_profile():
    """测试客户画像向量存储"""
    print("\n👤 测试客户画像向量存储...")
    
    vdb = VectorDatabase("./data/chroma_test")
    
    # 添加画像
    vector_id = vdb.add_customer_profile(
        "customer_001",
        "张三, 上海, 25-35岁, 中高消费能力, 喜欢电子产品, 议价倾向中等",
        metadata={"region": "上海", "spending_power": "中高"}
    )
    
    assert vector_id is not None
    print(f"✅ 客户画像已添加: {vector_id}")
    
    # 查询相似客户
    results = vdb.query_similar_customers("喜欢电子产品的年轻人", n_results=3)
    
    print(f"✅ 相似客户查询成功，找到 {len(results['documents'])} 个")


# ==================== 综合测试 ====================

@pytest.mark.asyncio
async def test_all_components():
    """测试所有组件"""
    print("\n🚀 开始综合测试...\n")
    
    # 1. 测试数据库
    test_sqlite_connection()
    test_sqlite_create_customer()
    test_sqlite_create_product()
    
    # 2. 测试消息队列
    await test_redis_connection()
    await test_message_bus_publish()
    await test_message_bus_subscribe()
    
    # 3. 测试向量库
    test_chroma_connection()
    test_chroma_product_knowledge()
    test_chroma_customer_profile()
    
    print("\n🎉 所有基础设施测试通过！")


# ==================== 运行测试 ====================

if __name__ == "__main__":
    # 运行综合测试
    asyncio.run(test_all_components())

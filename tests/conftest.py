"""
Pytest 配置和共享 fixtures
"""
from __future__ import annotations

import sys
import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
import asyncio

# 添加项目根目录到 Python 路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# 导入数据库相关模块（必须在路径设置后）
from database import Base, engine, SessionLocal


def pytest_configure(config):
    """Pytest 配置钩子"""
    # 设置测试环境变量
    os.environ.setdefault("TESTING", "1")
    os.environ.setdefault("REQUIRE_AUTH", "1")


@pytest.fixture
def event_loop():
    """创建事件循环用于异步测试"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_redis():
    """Mock Redis 连接"""
    mock = MagicMock()

    # Mock Redis 客户端
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=None)
    mock_client.set = AsyncMock(return_value=True)
    mock_client.delete = AsyncMock(return_value=1)
    mock_client.exists = AsyncMock(return_value=0)
    mock_client.lpush = AsyncMock(return_value=1)
    mock_client.rpop = AsyncMock(return_value=None)
    mock_client.llen = AsyncMock(return_value=0)
    mock_client.lrange = AsyncMock(return_value=[])
    mock_client.publish = AsyncMock(return_value=0)
    mock_client.subscribe = AsyncMock()
    mock_client.unsubscribe = AsyncMock()
    mock_client.close = AsyncMock()

    mock.return_value = mock_client
    return mock


@pytest.fixture
def mock_redis_pool(mock_redis):
    """Mock Redis 连接池"""
    # Mock RedisConfig.get_config_dict() 返回 mock 客户端
    with patch("redis_config.RedisConfig.get_config_dict", return_value={}):
        yield mock_redis


@pytest.fixture
async def mock_websocket():
    """Mock WebSocket 连接"""
    class MockWebSocket:
        def __init__(self):
            self.sent_messages = []
            self.accepted = False

        async def accept(self):
            self.accepted = True

        async def send_json(self, message):
            self.sent_messages.append(message)

        async def send_text(self, text):
            self.sent_messages.append(text)

        async def receive_text(self):
            return '{"type": "ping"}'

        async def close(self, code=1000, reason=""):
            pass

    return MockWebSocket()


@pytest.fixture
def sample_customer_data():
    """示例客户数据"""
    return {
        "id": "test_customer_001",
        "name": "测试客户",
        "xianyu_id": "xianyu_001",
        "region": "北京",
        "age_range": "25-35",
        "level": "new",
        "spending_power": "medium"
    }


@pytest.fixture
def sample_product_data():
    """示例商品数据"""
    return {
        "id": "test_product_001",
        "title": "iPhone 15 Pro",
        "description": "全新未拆封，国行正品",
        "category": "手机",
        "price": 6999.0,
        "cost": 6500.0,
        "stock": 3
    }


@pytest.fixture
def sample_ai_config():
    """示例 AI 配置"""
    return {
        "api_key": "test_api_key",
        "model": "qwen-flash",
        "temperature": 0.7,
        "max_tokens": 500,
        "response_style": "friendly",
        "seller_signature": "小王闲鱼"
    }


@pytest.fixture(scope="function", autouse=True)
def test_db():
    """
    测试数据库fixture - 自动应用到所有测试

    确保所有表存在，并在每个测试后清理数据
    """
    # 确保所有表已创建
    Base.metadata.create_all(bind=engine)

    # 提供数据库会话
    db = SessionLocal()
    try:
        yield db
    finally:
        # 清理所有表数据
        db.rollback()
        db.close()

        # 可选：删除所有测试数据（如果需要完全隔离）
        # for table in reversed(Base.metadata.sorted_tables):
        #     db.execute(table.delete())


@pytest.fixture
def db_session():
    """
    手动数据库会话fixture（用于需要db参数的测试）
    自动创建所有表
    """
    # 确保所有表已创建
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()

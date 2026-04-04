"""
五层体系集成测试 - Pytest格式
测试完整的消息处理流程
"""

import pytest
import asyncio
from datetime import datetime
from database import SessionLocal, Customer, Product, Message as DBMessage


class TestFiveLayerIntegration:
    """五层体系集成测试"""

    @pytest.fixture
    def db(self):
        """数据库会话"""
        db = SessionLocal()
        try:
            yield db
        finally:
            # 清理所有测试数据
            db.query(DBMessage).delete()
            db.query(Product).delete()
            db.query(Customer).delete()
            db.commit()
            db.close()

    @pytest.fixture
    def test_customer(self, db):
        """创建测试客户"""
        customer = Customer(
            id="test_integration_customer",
            xianyu_id="xianyu_test_integration",
            name="测试用户",
            region="上海",
            behavior={},
            preferences={}
        )
        db.add(customer)
        db.commit()
        return customer

    @pytest.fixture
    def test_product(self, db):
        """创建测试商品"""
        product = Product(
            id="test_integration_product",
            xianyu_id="xianyu_test_product",
            title="iPhone 13 Pro 测试商品",
            description="256GB 远峰蓝色 99新 A15芯片",
            category="手机",
            price=5999.0,
            cost=4800.0
        )
        db.add(product)
        db.commit()
        return product

    def test_database_setup(self, db, test_customer, test_product):
        """测试数据库设置"""
        # 验证客户创建成功
        customer = db.query(Customer).filter_by(id="test_integration_customer").first()
        assert customer is not None
        assert customer.name == "测试用户"

        # 验证商品创建成功
        product = db.query(Product).filter_by(id="test_integration_product").first()
        assert product is not None
        assert product.title == "iPhone 13 Pro 测试商品"

    def test_customer_product_relationship(self, db, test_customer, test_product):
        """测试客户和商品关系"""
        # 验证数据完整性
        assert test_customer.id == "test_integration_customer"
        assert test_product.id == "test_integration_product"

        # 验证数据库中的记录
        customers = db.query(Customer).all()
        products = db.query(Product).all()

        assert len(customers) == 1
        assert len(products) == 1

    def test_message_creation(self, db, test_customer):
        """测试消息创建"""
        message = DBMessage(
            id="test_message_001",
            chat_id="test_chat_001",
            customer_id=test_customer.id,
            direction="inbound",
            content="测试消息内容",
            sentiment=None,
            created_at=datetime.utcnow()
        )
        db.add(message)
        db.commit()

        # 验证消息创建
        saved_message = db.query(DBMessage).filter_by(id="test_message_001").first()
        assert saved_message is not None
        assert saved_message.content == "测试消息内容"
        assert saved_message.customer_id == test_customer.id

    def test_cleanup_between_tests(self, db):
        """测试之间的数据清理"""
        # 第一个测试创建数据
        customer1 = Customer(
            id="cleanup_test_1",
            xianyu_id="cleanup_1",
            name="清理测试1",
            region="北京",
            behavior={},
            preferences={}
        )
        db.add(customer1)
        db.commit()

        # 验证数据存在
        count_before = db.query(Customer).count()
        assert count_before >= 1

        # 这个测试结束后，fixture会自动清理


class TestMessageFlow:
    """消息流程测试"""

    @pytest.fixture
    def db(self):
        """数据库会话"""
        db = SessionLocal()
        try:
            yield db
        finally:
            # 清理所有测试数据
            db.query(DBMessage).delete()
            db.query(Customer).delete()
            db.commit()
            db.close()

    def test_message_lifecycle(self, db):
        """测试消息生命周期"""
        # 创建客户
        customer = Customer(
            id="lifecycle_customer",
            xianyu_id="lifecycle_xianyu",
            name="生命周期测试",
            region="上海",
            behavior={},
            preferences={}
        )
        db.add(customer)
        db.commit()

        # 创建消息序列
        messages = [
            DBMessage(
                id=f"msg_{i}",
                chat_id="lifecycle_chat",
                customer_id=customer.id,
                direction="inbound" if i % 2 == 0 else "outbound",
                content=f"消息{i}",
                sentiment="read" if i > 0 else None,
                created_at=datetime.utcnow()
            )
            for i in range(3)
        ]
        db.add_all(messages)
        db.commit()

        # 验证消息序列
        saved_messages = db.query(DBMessage).filter_by(
            chat_id="lifecycle_chat"
        ).order_by(DBMessage.created_at).all()

        assert len(saved_messages) == 3
        assert saved_messages[0].direction == "inbound"
        assert saved_messages[1].direction == "outbound"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

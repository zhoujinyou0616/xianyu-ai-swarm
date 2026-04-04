#!/usr/bin/env python3
"""创建测试用户脚本"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal, User
from passlib.context import CryptContext
import uuid

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

def create_test_user():
    """创建测试用户"""
    db = SessionLocal()

    try:
        # 检查用户是否已存在
        existing = db.query(User).filter(User.username == "test").first()
        if existing:
            print("测试用户已存在")
            print(f"用户名: test")
            print(f"角色: {existing.role}")
            return

        # 创建新用户
        test_user = User(
            id=str(uuid.uuid4()),
            username="test",
            password_hash=pwd_context.hash("test123"),
            role="operator",
            permissions={"self_host": True}
        )

        db.add(test_user)
        db.commit()

        print("测试用户创建成功!")
        print("=" * 40)
        print("登录信息:")
        print("  用户名: test")
        print("  密码: test123")
        print("=" * 40)

    except Exception as e:
        print(f"创建失败: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    create_test_user()

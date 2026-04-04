#!/usr/bin/env python3
"""重置管理员密码脚本"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal, User
from passlib.context import CryptContext
import uuid

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

def reset_admin_password():
    """重置admin用户密码为admin123"""
    db = SessionLocal()

    try:
        # 查找admin用户
        admin = db.query(User).filter(User.username == "admin").first()
        if admin:
            admin.password_hash = pwd_context.hash("admin123")
            db.commit()
            print("Admin密码已重置!")
        else:
            # 如果不存在则创建
            admin = User(
                id=str(uuid.uuid4()),
                username="admin",
                password_hash=pwd_context.hash("admin123"),
                role="admin",
                permissions={"self_host": True}
            )
            db.add(admin)
            db.commit()
            print("Admin用户已创建!")

        print("=" * 40)
        print("登录信息:")
        print("  用户名: admin")
        print("  密码: admin123")
        print("=" * 40)

    except Exception as e:
        print(f"操作失败: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    reset_admin_password()

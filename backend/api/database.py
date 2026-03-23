"""数据库连接模块"""
import sys
sys.path.insert(0, '/Users/eugene/ownerspace/xianyu-ai-swarm')

from database import SessionLocal, Customer, Product, Message, Transaction
from sqlalchemy.orm import Session
from contextlib import contextmanager

@contextmanager
def get_db_session():
    """获取数据库会话的上下文管理器"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

"""
数据库核心模块
SQLite + SQLAlchemy 实现
"""

from sqlalchemy import create_engine, Column, String, JSON, REAL, TIMESTAMP, Integer
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime

from backend.settings import DB_PATH, ensure_data_dirs

Base = declarative_base()

# ==================== 数据模型定义 ====================

class Customer(Base):
    """客户表"""
    __tablename__ = 'customers'

    id = Column(String, primary_key=True)
    xianyu_id = Column(String, unique=True, nullable=False, index=True)
    name = Column(String)
    region = Column(String)
    age_range = Column(String)
    spending_power = Column(String)
    purchase_history = Column(JSON, default=list)
    behavior = Column(JSON, default=dict)
    preferences = Column(JSON, default=dict)
    clv_score = Column(REAL, default=0.0)
    risk_level = Column(String, default='LOW')
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)


class Product(Base):
    """商品表"""
    __tablename__ = 'products'

    id = Column(String, primary_key=True)
    xianyu_id = Column(String, unique=True, nullable=False, index=True)
    title = Column(String, nullable=False)
    description = Column(String)
    category = Column(String, index=True)
    price = Column(REAL)
    cost = Column(REAL)
    stock = Column(Integer, default=1)
    status = Column(String, default='active', index=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)


class ProductKnowledge(Base):
    """商品知识表"""
    __tablename__ = 'product_knowledge'

    id = Column(String, primary_key=True)
    product_id = Column(String, nullable=False, index=True)
    knowledge_type = Column(String, nullable=False)  # spec/guide/faq/selling_point
    content = Column(String, nullable=False)
    embedding_id = Column(String)  # Chroma 向量ID
    created_at = Column(TIMESTAMP, default=datetime.utcnow)


class Transaction(Base):
    """交易表"""
    __tablename__ = 'transactions'

    id = Column(String, primary_key=True)
    customer_id = Column(String, nullable=False, index=True)
    product_id = Column(String, nullable=False, index=True)
    transaction_type = Column(String, nullable=False)  # inquiry/negotiate/purchase/refund
    amount = Column(REAL)
    status = Column(String, default='pending')
    ai_decision = Column(JSON)
    outcome = Column(JSON)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, index=True)


class Message(Base):
    """消息表"""
    __tablename__ = 'messages'

    id = Column(String, primary_key=True)
    chat_id = Column(String, nullable=False, index=True)
    customer_id = Column(String, index=True)
    direction = Column(String, nullable=False)  # inbound/outbound
    content = Column(String, nullable=False)
    intent = Column(String)
    sentiment = Column(String)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, index=True)


class ConversationAutomationState(Base):
    """会话级自动化状态表"""
    __tablename__ = 'conversation_automation_states'

    conversation_id = Column(String, primary_key=True)
    latest_customer_message_id = Column(String, index=True)
    latest_customer_message_at = Column(TIMESTAMP, index=True)
    ai_paused_until = Column(TIMESTAMP, index=True)
    human_takeover_message_id = Column(String, index=True)
    human_takeover_at = Column(TIMESTAMP)
    ai_reply_message_id = Column(String, index=True)
    ai_reply_at = Column(TIMESTAMP)
    last_notified_message_id = Column(String, index=True)
    status = Column(String, default='idle', index=True)  # idle/waiting_human/manual_control/ai_reenabled/ai_replied
    state_meta = Column("metadata", JSON, default=dict)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)


class DecisionLog(Base):
    """决策日志表"""
    __tablename__ = 'decision_logs'

    id = Column(String, primary_key=True)
    agent_name = Column(String, nullable=False, index=True)
    context = Column(JSON)
    decision = Column(JSON)
    reasoning = Column(String)
    outcome = Column(String)
    confidence = Column(REAL)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, index=True)


class Account(Base):
    """账号表"""
    __tablename__ = 'accounts'

    id = Column(String, primary_key=True)
    xianyu_id = Column(String, unique=True, nullable=False, index=True)
    nickname = Column(String)
    cookie = Column(String, nullable=False)
    health_score = Column(REAL, default=1.0)
    status = Column(String, default='active', index=True)  # active/degraded/banned
    last_active = Column(TIMESTAMP)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)


class User(Base):
    """用户表"""
    __tablename__ = 'users'

    id = Column(String, primary_key=True)
    username = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    role = Column(String, default='operator')  # super_admin/admin/operator/service
    permissions = Column(JSON, default=dict)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    last_login = Column(TIMESTAMP)


class BrowserAgentDevice(Base):
    """浏览器执行器设备表"""
    __tablename__ = 'browser_agent_devices'

    id = Column(String, primary_key=True)
    label = Column(String)
    pair_code = Column(String, index=True)
    pair_code_expires_at = Column(TIMESTAMP, index=True)
    agent_token_hash = Column(String, unique=True, index=True)
    status = Column(String, default='pairing', index=True)  # pairing/online/offline/error
    platform = Column(String)
    app_version = Column(String)
    capabilities = Column(JSON, default=dict)
    account_id = Column(String, index=True)
    current_url = Column(String)
    page_title = Column(String)
    login_state = Column(String, default='unknown')
    last_error = Column(String)
    screenshot_path = Column(String)
    paired_at = Column(TIMESTAMP)
    last_seen_at = Column(TIMESTAMP, index=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)


class BrowserAgentTask(Base):
    """浏览器执行器任务表"""
    __tablename__ = 'browser_agent_tasks'

    id = Column(String, primary_key=True)
    device_id = Column(String, nullable=False, index=True)
    task_type = Column(String, nullable=False, index=True)
    payload = Column(JSON, default=dict)
    status = Column(String, default='pending', index=True)  # pending/in_progress/completed/failed
    result = Column(JSON, default=dict)
    error = Column(String)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, index=True)
    claimed_at = Column(TIMESTAMP)
    completed_at = Column(TIMESTAMP)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)


class MarketingCampaign(Base):
    """营销活动表"""
    __tablename__ = 'marketing_campaigns'

    id = Column(String, primary_key=True)
    type = Column(String, nullable=False)  # moments/promotion/discount
    title = Column(String, nullable=False)
    content = Column(String)
    target_audience = Column(JSON)
    schedule_time = Column(TIMESTAMP)
    status = Column(String, default='draft', index=True)  # draft/scheduled/running/completed
    effectiveness = Column(REAL)
    reach_count = Column(Integer, default=0)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)


# ==================== 数据库初始化 ====================

ensure_data_dirs()

# 创建引擎
engine = create_engine(
    f"sqlite:///{DB_PATH}",
    echo=False,
    connect_args={'check_same_thread': False}
)

# 创建所有表
Base.metadata.create_all(engine)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==================== 数据库优化配置 ====================

# 启用 WAL 模式（Write-Ahead Logging）
from sqlalchemy import text
with engine.connect() as conn:
    conn.execute(text("PRAGMA journal_mode = WAL"))
    conn.execute(text("PRAGMA synchronous = NORMAL"))
    conn.execute(text("PRAGMA cache_size = -64000"))  # 64MB cache
    conn.execute(text("PRAGMA temp_store = MEMORY"))
    conn.commit()


print("[OK] 数据库初始化完成")

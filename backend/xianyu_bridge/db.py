"""
xianyu-bridge 数据库模块

使用 SQLAlchemy ORM 管理 SQLite 数据库。
包含 6 张表：accounts, products, customers, messages, negotiations, pending_events

安全：Cookie 在数据库中使用 Fernet 加密存储
"""

from datetime import datetime
from typing import Literal
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from loguru import logger
from sqlalchemy import DateTime, Index, Integer, String, Text, Float, UniqueConstraint
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session
from sqlalchemy.pool import StaticPool

from .config import get_settings


class Base(DeclarativeBase):
    """所有模型的基类"""

    pass


class Account(Base):
    """账号表"""

    __tablename__ = "accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    xianyu_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    nickname: Mapped[str | None] = mapped_column(String(128), nullable=True)
    raw_cookie: Mapped[str] = mapped_column(Text, nullable=False)  # 存储加密后的 Cookie
    seller_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16),
        default="active",
        nullable=False,
        index=True
    )  # active/inactive/expired/error
    auto_mode: Mapped[str] = mapped_column(
        String(16),
        default="auto",
        nullable=False
    )  # auto/manual
    negotiation_strategy: Mapped[str] = mapped_column(
        String(16),
        default="gentle",
        nullable=False
    )  # gentle/aggressive/expert
    cookie_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        onupdate=lambda: datetime.now(),
        nullable=False
    )

    def get_raw_cookie(self) -> str:
        """
        解密并获取原始 Cookie

        Returns:
            str: 解密后的 Cookie

        Raises:
            RuntimeError: 解密失败
        """
        settings = get_settings()
        key = settings.encryption_key.encode() if isinstance(settings.encryption_key, str) else settings.encryption_key
        fernet = Fernet(key)

        try:
            decrypted = fernet.decrypt(self.raw_cookie.encode())
            return decrypted.decode()
        except InvalidToken as e:
            raise RuntimeError(f"Failed to decrypt cookie for account {self.id}: {e}") from e

    def set_raw_cookie(self, raw_cookie: str) -> None:
        """
        加密并设置 Cookie

        Args:
            raw_cookie: 原始 Cookie 字符串
        """
        settings = get_settings()
        key = settings.encryption_key.encode() if isinstance(settings.encryption_key, str) else settings.encryption_key
        fernet = Fernet(key)

        encrypted = fernet.encrypt(raw_cookie.encode())
        self.raw_cookie = encrypted.decode()


class Product(Base):
    """商品表"""

    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    account_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    item_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    original_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_price: Mapped[float | None] = mapped_column(Float, nullable=True)  # 底线价
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16),
        default="active",
        nullable=False,
        index=True
    )  # active/sold/removed
    knowledge: Mapped[str | None] = mapped_column(Text, nullable=True)  # 商品知识 FAQ
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False
    )


class ProductScheduleTask(Base):
    """商品远程操作定时任务。"""

    __tablename__ = "product_schedule_tasks"
    __table_args__ = (
        Index("idx_product_schedule_due", "status", "execute_at"),
        Index("idx_product_schedule_product", "product_id", "execute_at"),
        Index("idx_product_schedule_account", "account_id", "execute_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    account_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    product_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    item_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        default="pending",
        nullable=False,
        index=True,
    )  # pending/running/success/failed/cancelled
    execute_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        onupdate=lambda: datetime.now(),
        nullable=False,
    )


class Customer(Base):
    """客户表"""

    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("account_id", "xianyu_user_id", name="uq_account_customer"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    account_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    xianyu_user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    nickname: Mapped[str | None] = mapped_column(String(128), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[str] = mapped_column(String(512), default="[]", nullable=False)  # JSON array
    message_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    purchase_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_spent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_level: Mapped[str] = mapped_column(
        String(16),
        default="LOW",
        nullable=False
    )  # LOW/MEDIUM/HIGH
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False
    )


class CustomerTransaction(Base):
    """客户成交回流记录。"""

    __tablename__ = "customer_transactions"
    __table_args__ = (
        Index("idx_customer_transactions_customer", "customer_id", "occurred_at"),
        Index("idx_customer_transactions_account", "account_id", "occurred_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    account_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    customer_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    conversation_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    item_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="CNY", nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="manual_panel", nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False,
    )


class Message(Base):
    """消息表"""

    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    account_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    peer_user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # inbound/outbound
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_type: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # 1=text
    sender_type: Mapped[str] = mapped_column(String(16), nullable=False)  # customer/ai/manual
    intent: Mapped[str | None] = mapped_column(String(32), nullable=True)  # greeting/negotiation/...
    processing_track: Mapped[str | None] = mapped_column(String(16), nullable=True)  # fast/negotiation/deep
    ai_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    processing_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    item_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)  # 关联商品 ID
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False,
        index=True
    )

    __table_args__ = (
        Index("idx_messages_conv", "conversation_id", "created_at"),
    )


class Negotiation(Base):
    """议价记录表"""

    __tablename__ = "negotiations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    account_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    product_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    base_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    offered_price: Mapped[float | None] = mapped_column(Float, nullable=True)  # 客户出价
    counter_price: Mapped[float | None] = mapped_column(Float, nullable=True)  # 我方反报价
    round_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    strategy: Mapped[str | None] = mapped_column(String(16), nullable=True)
    result: Mapped[str] = mapped_column(
        String(16),
        default="ongoing",
        nullable=False
    )  # accepted/rejected/ongoing
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False
    )


class NegotiationRound(Base):
    """议价轮次明细表"""

    __tablename__ = "negotiation_rounds"
    __table_args__ = (
        UniqueConstraint(
            "account_id",
            "conversation_id",
            "product_id",
            "round_number",
            name="uq_negotiation_round",
        ),
        Index("idx_neg_round_conv_product", "account_id", "conversation_id", "product_id"),
        Index("idx_neg_round_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    account_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    product_id: Mapped[str] = mapped_column(String(36), nullable=False)
    round_number: Mapped[int] = mapped_column(Integer, nullable=False)
    buyer_message: Mapped[str] = mapped_column(Text, nullable=False)
    bargain_type: Mapped[str] = mapped_column(String(32), nullable=False)
    buyer_offer_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_bargain: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    listing_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    rule_action: Mapped[str | None] = mapped_column(String(32), nullable=True)
    allowed_discount_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    allowed_discount_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    reply_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    reply_source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False,
    )


class PendingEvent(Base):
    """待处理事件表（用于 OpenClaw Agent 拉取）"""

    __tablename__ = "pending_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    account_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # deep_message/cookie_warning/...
    payload: Mapped[str] = mapped_column(Text, nullable=False)  # JSON
    status: Mapped[str] = mapped_column(
        String(16),
        default="pending",
        nullable=False,
        index=True
    )  # pending/processing/done/ignored
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_events_status", "status"),
    )


class Setting(Base):
    """系统设置表（键值对）"""
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        onupdate=lambda: datetime.now(),
        nullable=False,
    )


# ========== 数据库初始化 ==========

def _ensure_sqlite_schema_compatibility(engine) -> None:
    """Apply lightweight forward-only migrations for existing SQLite files."""
    with engine.begin() as conn:
        message_columns = {
            row[1]
            for row in conn.exec_driver_sql("PRAGMA table_info(messages)")
        }
        if message_columns and "item_id" not in message_columns:
            conn.exec_driver_sql("ALTER TABLE messages ADD COLUMN item_id VARCHAR(64)")
            conn.exec_driver_sql(
                "CREATE INDEX IF NOT EXISTS idx_messages_item_id ON messages (item_id)"
            )
            logger.info("SQLite migration applied: messages.item_id added")

def init_db(db_path: str | None = None) -> Session:
    """
    初始化同步数据库连接

    Args:
        db_path: 数据库文件路径，如果为 None 则从配置读取

    Returns:
        Session: SQLAlchemy 同步会话
    """
    settings = get_settings()
    if db_path is None:
        db_path = settings.db_path

    # SQLite 连接字符串
    db_url = f"sqlite:///{db_path}"

    # 创建引擎（同步）
    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # 单连接模式，SQLite 最佳实践
        echo=settings.log_level == "DEBUG",
    )

    # 启用 WAL 模式（Write-Ahead Logging）
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # 创建所有表
    from . import mobile_models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_schema_compatibility(engine)

    return engine


def init_async_db(db_path: str | None = None):
    """
    初始化异步数据库连接

    Args:
        db_path: 数据库文件路径，如果为 None 则从配置读取

    Returns:
        async_sessionmaker: 异步会话工厂
    """
    settings = get_settings()
    if db_path is None:
        db_path = settings.db_path

    # SQLite 异步连接字符串
    db_url = f"sqlite+aiosqlite:///{db_path}"

    # 创建异步引擎
    engine = create_async_engine(
        db_url,
        connect_args={"check_same_thread": False},
        echo=settings.log_level == "DEBUG",
    )

    # 创建异步会话工厂
    async_session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    return async_session_maker, engine


async def create_tables(async_engine):
    """创建所有表（异步版本）"""
    from . import mobile_models  # noqa: F401
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

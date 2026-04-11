from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class MobilePairingSession(Base):
    """One-time mobile pairing sessions created from the admin panel."""

    __tablename__ = "mobile_pairing_sessions"
    __table_args__ = (
        Index("idx_mobile_pairing_status", "status"),
        Index("idx_mobile_pairing_expires", "expires_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    pairing_token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    bridge_url: Mapped[str] = mapped_column(String(256), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False, index=True)
    label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    device_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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


class MobileDevice(Base):
    """Registered mobile admin clients that can call the bridge API."""

    __tablename__ = "mobile_devices"
    __table_args__ = (
        Index("idx_mobile_device_status", "status"),
        Index("idx_mobile_device_last_seen", "last_seen_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    pairing_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    access_token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    device_name: Mapped[str] = mapped_column(String(128), nullable=False)
    device_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    device_brand: Mapped[str | None] = mapped_column(String(128), nullable=True)
    app_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    platform: Mapped[str] = mapped_column(String(32), default="android", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    bridge_url: Mapped[str | None] = mapped_column(String(256), nullable=True)
    paired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(),
        nullable=False,
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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

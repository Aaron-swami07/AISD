"""Persistent private inbox and transactional delivery outbox."""
import uuid
from datetime import datetime
from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base
from app.db.types import UTCDateTime


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("source_key", "user_id", name="uq_notification_source_user"),
        Index("ix_notification_user_time", "user_id", "created_at", "id"),
        {"mysql_engine":"InnoDB", "mysql_charset":"utf8mb4", "mysql_collate":"utf8mb4_unicode_ci"},
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda:str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    game_id: Mapped[str | None] = mapped_column(ForeignKey("games.id", ondelete="RESTRICT"), nullable=True)
    source_key: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6))
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime(fsp=6), nullable=True)


class NotificationDelivery(Base):
    __tablename__ = "notification_deliveries"
    __table_args__ = (
        UniqueConstraint("notification_id", "channel", name="uq_delivery_notification_channel"),
        CheckConstraint("channel = 'EMAIL'", name="ck_delivery_channel"),
        CheckConstraint("status IN ('PENDING','IN_FLIGHT','SENT','DEAD')", name="ck_delivery_status"),
        CheckConstraint("attempt_count >= 0 AND attempt_count <= 8", name="ck_delivery_attempts"),
        CheckConstraint("(status = 'IN_FLIGHT' AND lease_token IS NOT NULL AND lease_until IS NOT NULL) OR (status <> 'IN_FLIGHT' AND lease_token IS NULL AND lease_until IS NULL)", name="ck_delivery_lease"),
        Index("ix_delivery_due", "status", "next_attempt_at", "id"),
        {"mysql_engine":"InnoDB", "mysql_charset":"utf8mb4", "mysql_collate":"utf8mb4_unicode_ci"},
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda:str(uuid.uuid4()))
    notification_id: Mapped[str] = mapped_column(ForeignKey("notifications.id", ondelete="RESTRICT"))
    channel: Mapped[str] = mapped_column(String(16), default="EMAIL")
    status: Mapped[str] = mapped_column(String(16), default="PENDING")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6))
    lease_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(UTCDateTime(fsp=6), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime(fsp=6), nullable=True)
    failure_category: Mapped[str | None] = mapped_column(String(64), nullable=True)

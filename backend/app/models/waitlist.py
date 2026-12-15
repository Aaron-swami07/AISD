"""Durable waitlist membership and shared offer history."""
import uuid
from datetime import datetime
from sqlalchemy import ForeignKey, String, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base
from app.db.types import UTCDateTime


class WaitlistOffer(Base):
    __tablename__ = "waitlist_offers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda:str(uuid.uuid4()))
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id", ondelete="RESTRICT"), index=True)
    opened_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6))
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6))
    status: Mapped[str] = mapped_column(String(16), default="OPEN")


class WaitlistEntry(Base):
    __tablename__ = "waitlist_entries"
    __table_args__ = (UniqueConstraint("game_id","user_id",name="uq_waitlist_game_user"),
                     Index("ix_waitlist_user_status","user_id","status"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda:str(uuid.uuid4()))
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id", ondelete="RESTRICT"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(16), default="WAITING")
    joined_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6))
    offer_id: Mapped[str | None] = mapped_column(ForeignKey("waitlist_offers.id", ondelete="RESTRICT"), nullable=True)


class WaitlistNotice(Base):
    """Transactional delivery intent; Milestone 6 supplies retrying delivery."""
    __tablename__ = "waitlist_notices"
    __table_args__ = (UniqueConstraint("offer_id","user_id","kind",name="uq_waitlist_notice"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda:str(uuid.uuid4()))
    offer_id: Mapped[str] = mapped_column(ForeignKey("waitlist_offers.id", ondelete="RESTRICT"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6))

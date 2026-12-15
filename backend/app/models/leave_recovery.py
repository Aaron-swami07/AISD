"""Append-only recovery outcomes. No backfill or inferred legacy facts."""
import uuid
from datetime import datetime

from sqlalchemy import ForeignKeyConstraint, Index, String, UniqueConstraint, event
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import UTCDateTime


class LeaveRecoveryAttempt(Base):
    __tablename__ = "leave_recovery_attempts"
    __table_args__ = (
        UniqueConstraint("actor_user_id", "request_id", name="uq_recovery_actor_request"),
        ForeignKeyConstraint(
            ["game_id", "participant_id", "leave_event_id"],
            ["game_participation_events.game_id", "game_participation_events.participant_id", "game_participation_events.id"],
            name="fk_recovery_leave_scope", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_recovery_actor", ondelete="RESTRICT"),
        Index("ix_recovery_game_time", "game_id", "occurred_at"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"},
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    game_id: Mapped[str] = mapped_column(String(36), nullable=False)
    participant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    leave_event_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6), nullable=False)


@event.listens_for(LeaveRecoveryAttempt, "before_update")
@event.listens_for(LeaveRecoveryAttempt, "before_delete")
def reject_mutation(*_args):
    raise ValueError("Leave recovery attempts are immutable.")

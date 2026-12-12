import uuid
from datetime import datetime

from sqlalchemy import (
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy import event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import UTCDateTime
from app.utils.datetime import utc_now


class GamePenaltyLedgerEntry(Base):
    """Append-only points decision associated with one game lifecycle event.

    Application code must insert entries through the ordinary guarded ORM unit
    of work. Never mutate this table with bulk UPDATE/DELETE or raw SQL; record
    corrections as new compensating entries instead.
    """

    __tablename__ = "game_penalty_ledger"
    __table_args__ = (
        UniqueConstraint("source_event_id", name="uq_game_penalty_source_event"),
        Index("ix_game_penalty_user_created_at", "user_id", "created_at"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", name="fk_game_penalty_user_users", ondelete="RESTRICT"),
        nullable=False,
    )
    game_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("games.id", name="fk_game_penalty_game_games", ondelete="RESTRICT"),
        nullable=False,
    )
    source_event_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "game_lifecycle_events.id",
            name="fk_game_penalty_source_event",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    points_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(fsp=6), nullable=False, default=utc_now
    )

    user = relationship("User")
    game = relationship("Game")
    source_event = relationship("GameLifecycleEvent")


@event.listens_for(GamePenaltyLedgerEntry, "before_update")
def _reject_penalty_ledger_update(_mapper, _connection, _entry) -> None:
    raise ValueError("Penalty ledger entries are immutable; add a compensating entry.")


@event.listens_for(GamePenaltyLedgerEntry, "before_delete")
def _reject_penalty_ledger_delete(_mapper, _connection, _entry) -> None:
    raise ValueError("Penalty ledger entries are immutable and cannot be deleted.")

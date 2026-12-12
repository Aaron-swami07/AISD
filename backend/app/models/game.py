import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Enum as SAEnum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import UTCDateTime
from app.models.enums import GameStatus, ParticipantStatus
from app.utils.datetime import utc_now

if TYPE_CHECKING:
    from app.models.sport import GameFormat
    from app.models.user import User


class Game(Base):
    """Persisted game/lobby record with descriptive college venue information."""

    __tablename__ = "games"
    __table_args__ = (
        CheckConstraint(
            "target_player_count > 0", name="ck_games_target_player_positive"
        ),
        CheckConstraint(
            "minimum_player_count > 0", name="ck_games_minimum_player_positive"
        ),
        CheckConstraint(
            "minimum_player_count <= target_player_count",
            name="ck_games_minimum_player_lte_target",
        ),
        Index("ix_games_status_scheduled_start", "status", "scheduled_start_at"),
        Index("ix_games_creator_status", "creator_id", "status"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    creator_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", name="fk_games_creator_id_users", ondelete="RESTRICT"),
        nullable=False,
    )
    # A selected format is scoped to its Sport, so this FK also identifies the sport.
    game_format_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "game_formats.id", name="fk_games_game_format_id_game_formats", ondelete="RESTRICT"
        ),
        nullable=False,
    )
    scheduled_start_at: Mapped[datetime] = mapped_column(
        UTCDateTime(fsp=6), nullable=False
    )
    venue_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    target_player_count: Mapped[int] = mapped_column(Integer, nullable=False)
    minimum_player_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[GameStatus] = mapped_column(
        SAEnum(
            GameStatus,
            name="game_status_enum",
            native_enum=False,
            length=16,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
        default=GameStatus.CONFIRMED,
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(fsp=6), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(fsp=6), nullable=False, default=utc_now, onupdate=utc_now
    )

    creator: Mapped["User"] = relationship(foreign_keys=[creator_id])
    game_format: Mapped["GameFormat"] = relationship()
    participants: Mapped[list["GameParticipant"]] = relationship(
        back_populates="game",
        order_by="(GameParticipant.created_at, GameParticipant.id)",
        passive_deletes="all",
    )
    lifecycle_events: Mapped[list["GameLifecycleEvent"]] = relationship(
        back_populates="game",
        order_by="(GameLifecycleEvent.occurred_at, GameLifecycleEvent.id)",
        passive_deletes="all",
    )


class GameParticipant(Base):
    """One durable participation record per user and game."""

    __tablename__ = "game_participants"
    __table_args__ = (
        UniqueConstraint("game_id", "user_id", name="uq_game_participants_game_user"),
        UniqueConstraint("game_id", "id", name="uq_game_participants_game_id_id"),
        Index("ix_game_participants_game_status", "game_id", "status"),
        Index("ix_game_participants_user_status", "user_id", "status"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    game_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("games.id", name="fk_game_participants_game_id_games", ondelete="RESTRICT"),
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", name="fk_game_participants_user_id_users", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[ParticipantStatus] = mapped_column(
        SAEnum(
            ParticipantStatus,
            name="participant_status_enum",
            native_enum=False,
            length=16,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
        default=ParticipantStatus.CONFIRMED,
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(fsp=6), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(fsp=6), nullable=False, default=utc_now, onupdate=utc_now
    )

    game: Mapped[Game] = relationship(back_populates="participants")
    user: Mapped["User"] = relationship()
    lifecycle_events: Mapped[list["GameLifecycleEvent"]] = relationship(
        back_populates="participant",
        order_by="(GameLifecycleEvent.occurred_at, GameLifecycleEvent.id)",
        viewonly=True,
    )


class GameLifecycleEvent(Base):
    """Append-only game lifecycle and participation audit event."""

    __tablename__ = "game_lifecycle_events"
    __table_args__ = (
        Index("ix_game_lifecycle_events_game_time", "game_id", "occurred_at"),
        Index(
            "ix_game_lifecycle_events_game_participant",
            "game_id",
            "participant_id",
        ),
        Index(
            "ix_game_lifecycle_events_participant_time",
            "participant_id",
            "occurred_at",
        ),
        ForeignKeyConstraint(
            ["game_id", "participant_id"],
            ["game_participants.game_id", "game_participants.id"],
            name="fk_game_lifecycle_events_game_participant",
            ondelete="RESTRICT",
        ),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    game_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("games.id", name="fk_game_lifecycle_events_game_id_games", ondelete="RESTRICT"),
        nullable=False,
    )
    participant_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
    )
    actor_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey(
            "users.id", name="fk_game_lifecycle_events_actor_users", ondelete="SET NULL"
        ),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    from_status: Mapped[GameStatus | None] = mapped_column(
        SAEnum(
            GameStatus,
            name="game_event_from_status_enum",
            native_enum=False,
            length=16,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=True,
    )
    to_status: Mapped[GameStatus | None] = mapped_column(
        SAEnum(
            GameStatus,
            name="game_event_to_status_enum",
            native_enum=False,
            length=16,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        UTCDateTime(fsp=6), nullable=False, default=utc_now
    )

    game: Mapped[Game] = relationship(back_populates="lifecycle_events")
    participant: Mapped["GameParticipant | None"] = relationship(
        back_populates="lifecycle_events", viewonly=True
    )
    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_user_id])

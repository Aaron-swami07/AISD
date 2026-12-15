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
    event as sa_event,
    inspect as sa_inspect,
)
from sqlalchemy.orm import Mapped, foreign, mapped_column, relationship

from app.db.base import Base
from app.db.types import UTCDateTime
from app.models.enums import GameParticipationEventType, GameStatus, ParticipantStatus
from app.utils.datetime import utc_now

if TYPE_CHECKING:
    from app.models.sport import GameFormat
    from app.models.game_slot import CollegeTimeSlot, GameSlotReservation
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
        Index("ix_games_lifecycle_due", "status", "readiness_checked_at", "scheduled_start_at"),
        CheckConstraint(
            "(readiness_checked_at IS NULL AND readiness_player_count IS NULL) OR "
            "(readiness_checked_at IS NOT NULL AND readiness_player_count IS NOT NULL AND readiness_player_count >= 0)",
            name="ck_games_readiness_pair",
        ),
        CheckConstraint("extension_minutes IS NULL OR extension_minutes IN (0, 15, 30, 45)", name="ck_games_extension_minutes"),
        CheckConstraint(
            "(extension_minutes IS NULL AND booked_slot_count IS NULL) OR "
            "(extension_minutes = 0 AND booked_slot_count = 1) OR "
            "(extension_minutes IN (15, 30, 45) AND booked_slot_count = 2)",
            name="ck_games_booked_slot_count",
        ),
        CheckConstraint(
            "(starting_slot_id IS NULL AND actual_end_at IS NULL AND "
            "extension_minutes IS NULL AND booked_slot_count IS NULL) OR "
            "(starting_slot_id IS NOT NULL AND actual_end_at > scheduled_start_at AND "
            "extension_minutes IS NOT NULL AND booked_slot_count IS NOT NULL)",
            name="ck_games_slot_schedule_consistent",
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
    # Nullable only for preserved pre-slot legacy rows. New service-created games set all four.
    starting_slot_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("college_time_slots.id", name="fk_games_starting_slot", ondelete="RESTRICT"), nullable=True
    )
    booked_slot_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extension_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_end_at: Mapped[datetime | None] = mapped_column(UTCDateTime(fsp=6), nullable=True)
    readiness_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(fsp=6), nullable=True)
    readiness_player_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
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
    # NULL preserves legacy identity; effective owner is the original creator.
    current_owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", name="fk_games_current_owner", ondelete="RESTRICT"), nullable=True, index=True
    )
    current_owner: Mapped["User | None"] = relationship(foreign_keys=[current_owner_id])
    game_format: Mapped["GameFormat"] = relationship()
    starting_slot: Mapped["CollegeTimeSlot | None"] = relationship(foreign_keys=[starting_slot_id])
    slot_reservations: Mapped[list["GameSlotReservation"]] = relationship(
        back_populates="game", order_by="(GameSlotReservation.reserved_at, GameSlotReservation.id)",
        passive_deletes="all",
    )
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
    participation_events: Mapped[list["GameParticipationEvent"]] = relationship(
        primaryjoin="Game.id == foreign(GameParticipationEvent.game_id)",
        order_by="(GameParticipationEvent.sequence_number, GameParticipationEvent.id)", viewonly=True,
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
    participation_events: Mapped[list["GameParticipationEvent"]] = relationship(
        primaryjoin="GameParticipant.id == foreign(GameParticipationEvent.participant_id)",
        order_by="GameParticipationEvent.sequence_number", viewonly=True,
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


class GameParticipationEvent(Base):
    """Typed append-only participant status transition."""

    __tablename__ = "game_participation_events"
    __table_args__ = (
        UniqueConstraint("game_id", "participant_id", "id", name="uq_participation_event_scope"),
        UniqueConstraint("participant_id", "sequence_number", name="uq_game_participation_event_sequence"),
        CheckConstraint("sequence_number > 0", name="ck_game_participation_sequence_positive"),
        Index("ix_game_participation_events_game_time", "game_id", "occurred_at"),
        ForeignKeyConstraint(
            ["game_id", "participant_id"], ["game_participants.game_id", "game_participants.id"],
            name="fk_game_participation_events_game_participant", ondelete="RESTRICT",
        ),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"},
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    game_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("games.id", name="fk_game_participation_events_game", ondelete="RESTRICT"), nullable=False
    )
    participant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", name="fk_game_participation_events_actor", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[GameParticipationEventType] = mapped_column(
        SAEnum(GameParticipationEventType, name="game_participation_event_type_enum", native_enum=False,
               length=16, create_constraint=True, validate_strings=True), nullable=False
    )
    previous_status: Mapped[ParticipantStatus | None] = mapped_column(
        SAEnum(ParticipantStatus, name="game_participation_previous_status_enum", native_enum=False,
               length=16, create_constraint=True, validate_strings=True), nullable=True
    )
    new_status: Mapped[ParticipantStatus] = mapped_column(
        SAEnum(ParticipantStatus, name="game_participation_new_status_enum", native_enum=False,
               length=16, create_constraint=True, validate_strings=True), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6), nullable=False, default=utc_now)
    game: Mapped[Game] = relationship(
        primaryjoin="Game.id == foreign(GameParticipationEvent.game_id)", viewonly=True
    )
    participant: Mapped[GameParticipant] = relationship(
        primaryjoin="GameParticipant.id == foreign(GameParticipationEvent.participant_id)", viewonly=True
    )
    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_user_id])


@sa_event.listens_for(GameLifecycleEvent, "before_update")
def _reject_lifecycle_event_update(_mapper, _connection, _event_record) -> None:
    raise ValueError("Game lifecycle events are immutable.")


@sa_event.listens_for(Game, "before_update")
def _preserve_original_creator(_mapper, _connection, game):
    if sa_inspect(game).attrs.creator_id.history.has_changes():
        raise ValueError("Original creator identity is immutable.")


@sa_event.listens_for(GameLifecycleEvent, "before_delete")
def _reject_lifecycle_event_delete(_mapper, _connection, _event_record) -> None:
    raise ValueError("Game lifecycle events are immutable and cannot be deleted.")


@sa_event.listens_for(GameParticipationEvent, "before_update")
def _reject_participation_event_update(_mapper, _connection, _event_record) -> None:
    raise ValueError("Participation events are immutable.")


@sa_event.listens_for(GameParticipationEvent, "before_delete")
def _reject_participation_event_delete(_mapper, _connection, _event_record) -> None:
    raise ValueError("Participation events are immutable and cannot be deleted.")

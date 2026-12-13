import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    CheckConstraint,
    Date,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    UniqueConstraint,
    event,
    inspect as sa_inspect,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import UTCDateTime
from app.models.enums import CollegeTimeSlotStatus
from app.utils.datetime import utc_now


class CollegeTimeSlot(Base):
    """One generated college timetable slot in campus-local calendar time."""

    __tablename__ = "college_time_slots"
    __table_args__ = (
        UniqueConstraint("slot_code", name="uq_college_time_slots_code"),
        UniqueConstraint("campus_date", "start_time", name="uq_college_time_slots_date_start"),
        CheckConstraint("end_time > start_time", name="ck_college_time_slots_positive_interval"),
        Index("ix_college_time_slots_date_status", "campus_date", "status"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    slot_code: Mapped[str] = mapped_column(String(13), nullable=False)
    campus_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    status: Mapped[CollegeTimeSlotStatus] = mapped_column(
        SAEnum(
            CollegeTimeSlotStatus,
            name="college_time_slot_status_enum",
            native_enum=False,
            length=16,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
        default=CollegeTimeSlotStatus.AVAILABLE,
    )
    cancellation_reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    cancelled_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", name="fk_college_time_slots_cancelled_by_users", ondelete="RESTRICT"), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime(fsp=6), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6), nullable=False, default=utc_now, onupdate=utc_now)

    reservations: Mapped[list["GameSlotReservation"]] = relationship(
        back_populates="slot", foreign_keys="GameSlotReservation.slot_id"
    )


class GameSlotReservation(Base):
    """Historical reservation row; released rows remain for auditability."""

    __tablename__ = "game_slot_reservations"
    __table_args__ = (
        UniqueConstraint("active_slot_id", name="uq_game_slot_reservations_active_slot"),
        UniqueConstraint("game_id", "slot_id", "reserved_at", name="uq_game_slot_reservations_history"),
        CheckConstraint(
            "(released_at IS NULL AND active_slot_id = slot_id) OR "
            "(released_at IS NOT NULL AND active_slot_id IS NULL)",
            name="ck_game_slot_reservations_active_state",
        ),
        Index("ix_game_slot_reservations_game", "game_id", "released_at"),
        {
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_unicode_ci",
        },
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    game_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("games.id", name="fk_game_slot_reservations_game", ondelete="RESTRICT"), nullable=False
    )
    slot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("college_time_slots.id", name="fk_game_slot_reservations_slot", ondelete="RESTRICT"), nullable=False
    )
    active_slot_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("college_time_slots.id", name="fk_game_slot_reservations_active_slot", ondelete="RESTRICT"), nullable=True
    )
    reserved_at: Mapped[datetime] = mapped_column(UTCDateTime(fsp=6), nullable=False, default=utc_now)
    released_at: Mapped[datetime | None] = mapped_column(UTCDateTime(fsp=6), nullable=True)
    release_reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    game = relationship("Game", back_populates="slot_reservations")
    slot: Mapped[CollegeTimeSlot] = relationship(
        back_populates="reservations", foreign_keys=[slot_id]
    )


@event.listens_for(GameSlotReservation, "before_update")
def _reservation_update_is_release_only(_mapper, _connection, reservation) -> None:
    state = sa_inspect(reservation)
    changed = {attr.key for attr in state.attrs if attr.history.has_changes()}
    if changed - {"released_at", "release_reason", "active_slot_id"}:
        raise ValueError("Reservation identity and creation data cannot be changed.")
    released_history = state.attrs.released_at.history
    if released_history.has_changes():
        old_value = released_history.deleted[0] if released_history.deleted else None
        new_value = released_history.added[0] if released_history.added else None
        if old_value is not None or new_value is None:
            raise ValueError("Reservation release is a one-way transition.")
    reason_history = state.attrs.release_reason.history
    if reason_history.has_changes() and not released_history.has_changes():
        raise ValueError("A reservation release reason cannot be changed after release.")
    if released_history.has_changes() and reservation.release_reason is not None:
        if not reservation.release_reason.strip():
            raise ValueError("A reservation release requires a nonblank reason.")
    if changed & {"released_at", "active_slot_id"} and not released_history.has_changes():
        raise ValueError("Active reservation ownership can only be cleared during release.")


@event.listens_for(GameSlotReservation, "before_delete")
def _reject_reservation_delete(_mapper, _connection, _reservation) -> None:
    raise ValueError("Reservation history cannot be deleted.")


@event.listens_for(CollegeTimeSlot, "before_update")
def _protect_slot_identity_and_terminal_state(_mapper, _connection, slot) -> None:
    state = sa_inspect(slot)
    immutable = {"id", "slot_code", "campus_date", "start_time", "end_time"}
    if any(state.attrs[name].history.has_changes() for name in immutable):
        raise ValueError("College timetable slot identity and times are immutable.")
    status_history = state.attrs.status.history
    if status_history.has_changes():
        old_status = status_history.deleted[0] if status_history.deleted else None
        if old_status is CollegeTimeSlotStatus.CANCELLED:
            raise ValueError("A cancelled timetable slot cannot become bookable again.")


@event.listens_for(CollegeTimeSlot, "before_delete")
def _reject_slot_delete(_mapper, _connection, _slot) -> None:
    raise ValueError("Generated college timetable slots cannot be deleted.")

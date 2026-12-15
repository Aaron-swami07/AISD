from datetime import date, datetime, time, timedelta
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

from sqlalchemy import select, func
from sqlalchemy.exc import OperationalError
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.models.enums import CollegeTimeSlotStatus, GameStatus, UserRole
from app.models.game import Game, GameLifecycleEvent
from app.models.game_slot import CollegeTimeSlot, GameSlotReservation
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.game_scheduling import actual_playing_interval, slots_to_reserve
from app.utils.datetime import to_utc, utc_now

DAILY_SLOTS = ((time(14), time(15)), (time(15), time(16)), (time(16), time(17)), (time(17), time(18)))
EXTENSIONS = frozenset({0, 15, 30, 45})
SLOT_LOCK_ORDER = (CollegeTimeSlot.campus_date, CollegeTimeSlot.start_time, CollegeTimeSlot.id)


def campus_today(now: datetime | None = None) -> date:
    current = now or utc_now()
    return current.astimezone(ZoneInfo(settings.CAMPUS_TIMEZONE)).date()


def slot_code(day: date, start: time) -> str:
    return f"{day:%Y%m%d}-{start:%H%M}"


class SlotConfigurationError(Exception):
    pass


class LegacyGameScheduleError(Exception):
    pass


class SlotUnavailableError(Exception):
    pass


class SlotCancellationError(Exception):
    pass


class SlotReservationRaceError(Exception):
    """Reservation ownership changed after preliminary lock-key discovery."""


class SlotService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _lock_slots_chronologically(
        self,
        slot_ids: set[str] | list[str],
        *,
        discovered_metadata: dict[str, tuple[date, time, str]] | None = None,
    ) -> list[CollegeTimeSlot]:
        """Acquire individual slot row locks in campus-date/time/UUID order.

        The metadata read is intentionally unlocked. Each subsequent primary-key
        locking read acquires exactly one row, so optimizer ordering or filesort
        cannot change the physical InnoDB lock acquisition sequence.
        """
        requested_ids = set(slot_ids)
        if not requested_ids:
            return []
        metadata = dict(discovered_metadata or {})
        unknown_ids = requested_ids - set(metadata)
        if unknown_ids:
            metadata_rows = self.db.execute(
                select(CollegeTimeSlot.id, CollegeTimeSlot.campus_date, CollegeTimeSlot.start_time)
                .where(CollegeTimeSlot.id.in_(unknown_ids))
            ).all()
            metadata.update({
                row.id: (row.campus_date, row.start_time, row.id)
                for row in metadata_rows
            })
        if set(metadata) != requested_ids:
            raise SlotUnavailableError("A required timetable slot no longer exists.")

        locked: list[CollegeTimeSlot] = []
        for slot_id in sorted(requested_ids, key=lambda item: metadata[item]):
            discovered_key = metadata[slot_id]
            slot = self.db.scalar(
                select(CollegeTimeSlot)
                .where(CollegeTimeSlot.id == slot_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if slot is None:
                raise SlotUnavailableError("A required timetable slot no longer exists.")
            current_key = (slot.campus_date, slot.start_time, slot.id)
            if current_key != discovered_key:
                raise SlotReservationRaceError("Slot ordering metadata changed while locking.")
            locked.append(slot)
        return locked

    def _lock_active_reservations_for_slots(
        self, slots: list[CollegeTimeSlot]
    ) -> list[GameSlotReservation]:
        """Lock at most one active reservation per slot in the same slot order."""
        reservations: list[GameSlotReservation] = []
        for slot in slots:
            reservation = self.db.scalar(
                select(GameSlotReservation)
                .where(
                    GameSlotReservation.active_slot_id == slot.id,
                    GameSlotReservation.released_at.is_(None),
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if reservation is not None:
                reservations.append(reservation)
        return reservations

    def _lock_games_by_id(self, game_ids: set[str] | list[str]) -> list[Game]:
        """Lock each affected game with an individual primary-key read."""
        games: list[Game] = []
        for game_id in sorted(set(game_ids)):
            game = self.db.scalar(
                select(Game)
                .where(Game.id == game_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if game is not None:
                games.append(game)
        return games

    def ensure_window(
        self,
        now: datetime | None = None,
        *,
        reference_date: date | None = None,
    ) -> None:
        """Idempotently ensure campus today through the next four dates exist."""
        reference_now = to_utc(now or utc_now())
        today = reference_date or campus_today(reference_now)
        now_utc = reference_now
        rows = []
        for offset in range(5):
            day = today + timedelta(days=offset)
            for start, end in DAILY_SLOTS:
                code = slot_code(day, start)
                rows.append({
                    "id": str(uuid5(NAMESPACE_URL, f"unisport-slot:{code}")),
                    "slot_code": code,
                    "campus_date": day,
                    "start_time": start,
                    "end_time": end,
                    "status": CollegeTimeSlotStatus.AVAILABLE.value,
                    "created_at": now_utc,
                    "updated_at": now_utc,
                })
        dialect = self.db.get_bind().dialect.name
        if dialect == "mysql":
            statement = mysql_insert(CollegeTimeSlot).values(rows).on_duplicate_key_update(id=CollegeTimeSlot.id)
        elif dialect == "sqlite":
            statement = sqlite_insert(CollegeTimeSlot).values(rows).on_conflict_do_nothing(index_elements=["slot_code"])
        else:
            existing = set(self.db.scalars(select(CollegeTimeSlot.slot_code).where(CollegeTimeSlot.slot_code.in_([r["slot_code"] for r in rows]))))
            missing = [r for r in rows if r["slot_code"] not in existing]
            if missing:
                self.db.execute(CollegeTimeSlot.__table__.insert(), missing)
            return
        self.db.execute(statement)

    def list_window(self, *, now: datetime | None = None) -> list[CollegeTimeSlot]:
        # Use one clock sample and one campus date for both generation and filtering.
        reference_now = to_utc(now or utc_now())
        today = campus_today(reference_now)
        self.ensure_window(reference_now, reference_date=today)
        return list(self.db.scalars(
            select(CollegeTimeSlot)
            .where(CollegeTimeSlot.campus_date.between(today, today + timedelta(days=4)))
            .order_by(CollegeTimeSlot.campus_date, CollegeTimeSlot.start_time)
        ).all())

    def _ensure_date_window_in_separate_transaction(
        self, campus_date: date
    ) -> dict[str, tuple[date, time, str]]:
        """Generate slots and release every generation lock before cancellation locks.

        The bound engine is taken from this service's injected session so tests
        and alternate application engines cannot accidentally use another DB.
        The cancellation request transaction is never committed or rolled back
        here; it remains owned by the API operation.
        """
        generation_factory = sessionmaker(
            bind=self.db.get_bind(), autoflush=False, autocommit=False
        )
        generation_db = generation_factory()
        try:
            SlotService(generation_db).ensure_window()
            target_rows = generation_db.execute(
                select(CollegeTimeSlot.id, CollegeTimeSlot.campus_date, CollegeTimeSlot.start_time)
                .where(CollegeTimeSlot.campus_date == campus_date)
                .order_by(*SLOT_LOCK_ORDER)
            ).all()
            target_metadata = {
                row.id: (row.campus_date, row.start_time, row.id)
                for row in target_rows
            }
            generation_db.commit()
            return target_metadata
        except Exception:
            generation_db.rollback()
            raise
        finally:
            generation_db.close()

    def cancel(self, *, actor: User, reason: str, slot_id: str | None = None, campus_date: date | None = None) -> list[CollegeTimeSlot]:
        reason = reason.strip()
        if not reason or len(reason) > 1000 or (slot_id is None) == (campus_date is None):
            raise SlotCancellationError
        if campus_date is not None:
            # Generation has its own short transaction. Commit and close it before
            # this request transaction starts acquiring user/game/slot locks.
            target_metadata = self._ensure_date_window_in_separate_transaction(campus_date)
            target_ids = list(target_metadata)
        else:
            # The caller supplied this key; defer all slot reads until after
            # affected users and games are locked.
            target_metadata = None
            target_ids = [slot_id] if slot_id is not None else []
        target_ids = sorted(set(target_ids))
        if not target_ids:
            raise SlotUnavailableError

        # This method only stages cancellation changes. The application-level
        # route owns commit/rollback for the complete cancellation transaction.
        affected_game_ids = sorted(set(self.db.scalars(
            select(GameSlotReservation.game_id).where(
                GameSlotReservation.slot_id.in_(target_ids), GameSlotReservation.released_at.is_(None)
            )
        ).all()))
        creator_ids = set(self.db.scalars(
            select(func.coalesce(Game.current_owner_id, Game.creator_id)).where(Game.id.in_(affected_game_ids))
        ).all()) if affected_game_ids else set()
        locked_users = UserRepository(self.db).lock_many_by_id((*creator_ids, actor.id))
        current_actor = locked_users.get(actor.id)
        if (
            current_actor is None
            or current_actor.role is not UserRole.SPORTS_COORDINATOR
            or not current_actor.is_active
            or not current_actor.is_email_verified
        ):
            raise SlotCancellationError

        # Discover IDs above without locks; now lock and refresh one game at a
        # time in deterministic PK order, after all users and before any slots.
        games = self._lock_games_by_id(affected_game_ids)
        if len(games) != len(affected_game_ids):
            raise SlotReservationRaceError("An affected game disappeared while cancellation locks were acquired.")
        if any(game.status is not GameStatus.CONFIRMED for game in games):
            raise SlotCancellationError
        if any((game.current_owner_id or game.creator_id) not in locked_users for game in games):
            raise SlotReservationRaceError("An affected game's owner changed while cancellation locks were acquired.")

        all_reservations = list(self.db.scalars(
            select(GameSlotReservation).where(
                GameSlotReservation.game_id.in_(affected_game_ids), GameSlotReservation.released_at.is_(None)
            )
        ).all()) if affected_game_ids else []
        all_slot_ids = sorted(set(target_ids) | {r.slot_id for r in all_reservations})
        locked_slots = self._lock_slots_chronologically(
            all_slot_ids, discovered_metadata=target_metadata
        )
        locked_by_id = {slot.id: slot for slot in locked_slots}
        if len(locked_by_id) != len(all_slot_ids):
            raise SlotUnavailableError
        if any(locked_by_id[item].status is CollegeTimeSlotStatus.CANCELLED for item in target_ids):
            raise SlotUnavailableError

        now = utc_now()
        # Game rows are locked before slots; active reservations are refreshed
        # and locked last. Revalidate the target game/reservation relationship.
        active_reservations = self._lock_active_reservations_for_slots(locked_slots)
        current_target_reservations = [
            reservation for reservation in active_reservations
            if reservation.slot_id in target_ids
        ]
        if {r.game_id for r in current_target_reservations} != set(affected_game_ids):
            raise SlotReservationRaceError
        reservations = [
            reservation for reservation in active_reservations
            if reservation.game_id in affected_game_ids
        ]
        if {reservation.game_id for reservation in reservations} != set(affected_game_ids):
            raise SlotReservationRaceError("An affected game's active reservations changed during cancellation.")

        for game in games:
            game.status = GameStatus.CANCELLED
            game.updated_at = now
            self.db.add(GameLifecycleEvent(
                game_id=game.id, actor_user_id=current_actor.id,
                event_type="GAME_CANCELLED_BY_COORDINATOR", from_status=GameStatus.CONFIRMED,
                to_status=GameStatus.CANCELLED, occurred_at=now, reason=reason,
            ))
        for reservation in reservations:
            reservation.released_at = now
            reservation.release_reason = reason
            reservation.active_slot_id = None
            slot = locked_by_id[reservation.slot_id]
            if slot.id not in target_ids:
                slot.status = CollegeTimeSlotStatus.AVAILABLE
                slot.updated_at = now
        for slot in locked_slots:
            if slot.id in target_ids:
                slot.status = CollegeTimeSlotStatus.CANCELLED
                slot.cancelled_by = current_actor.id
                slot.cancelled_at = now
                slot.cancellation_reason = reason
            slot.updated_at = now
        from app.services.notifications import stage_game_events
        for game in games:
            stage_game_events(self.db,game,now,now)
        return [locked_by_id[item] for item in target_ids]

    def reserve_for_game(self, game: Game, *, starting_slot_id: str, extension_minutes: int, now: datetime) -> None:
        if extension_minutes not in EXTENSIONS:
            raise SlotUnavailableError("The extension option is invalid.")
        if self.db.scalar(select(Game.id).where(
            (Game.starting_slot_id.is_(None) | Game.actual_end_at.is_(None)),
            Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS))
        ).limit(1)) is not None:
            raise LegacyGameScheduleError
        preliminary = self.db.get(CollegeTimeSlot, starting_slot_id)
        if preliminary is None:
            raise SlotUnavailableError
        today = campus_today(now)
        if not today <= preliminary.campus_date <= today + timedelta(days=4):
            raise SlotUnavailableError
        # Lock all involved slots in stable chronological order before checking availability.
        possible_ids = list(self.db.scalars(
            select(CollegeTimeSlot.id).where(
                CollegeTimeSlot.campus_date == preliminary.campus_date,
                CollegeTimeSlot.start_time >= preliminary.start_time,
            ).order_by(*SLOT_LOCK_ORDER).limit(2 if extension_minutes else 1)
        ).all())
        possible = self._lock_slots_chronologically(possible_ids)
        if not possible or possible[0].id != starting_slot_id:
            raise SlotUnavailableError
        if not today <= possible[0].campus_date <= today + timedelta(days=4):
            raise SlotUnavailableError
        expected_times = dict(DAILY_SLOTS)
        if (
            possible[0].start_time not in expected_times
            or possible[0].end_time != expected_times[possible[0].start_time]
            or possible[0].slot_code != slot_code(possible[0].campus_date, possible[0].start_time)
        ):
            raise SlotUnavailableError
        try:
            selected = slots_to_reserve(possible, extension_minutes)
        except ValueError as exc:
            raise SlotUnavailableError from exc
        if any(slot.status is not CollegeTimeSlotStatus.AVAILABLE for slot in selected):
            raise SlotUnavailableError
        active_reservations = self._lock_active_reservations_for_slots(selected)
        if active_reservations:
            raise SlotUnavailableError
        starts_at, ends_at = actual_playing_interval(selected[0], extension_minutes)
        if starts_at <= to_utc(now) + timedelta(hours=4):
            raise SlotUnavailableError("The selected slot must be more than four hours away.")
        for slot in selected:
            slot.status = CollegeTimeSlotStatus.RESERVED
            self.db.add(GameSlotReservation(
                game=game, slot=slot, active_slot_id=slot.id, reserved_at=to_utc(now)
            ))
        game.starting_slot_id = selected[0].id
        game.scheduled_start_at = starts_at
        game.actual_end_at = ends_at
        game.extension_minutes = extension_minutes
        game.booked_slot_count = len(selected)

    def release_game(self, game_id: str, *, reason: str, now: datetime) -> None:
        """Release active reservations after caller has locked the game row."""
        slot_ids = set(self.db.scalars(select(GameSlotReservation.slot_id).where(
            GameSlotReservation.game_id == game_id, GameSlotReservation.released_at.is_(None)
        )).all())
        if not slot_ids:
            return
        slots = self._lock_slots_chronologically(slot_ids)
        active_reservations = self._lock_active_reservations_for_slots(slots)
        reservations = [reservation for reservation in active_reservations if reservation.game_id == game_id]
        if {reservation.slot_id for reservation in reservations} != slot_ids:
            raise SlotReservationRaceError("Game reservation set changed while locks were acquired.")
        now_utc = to_utc(now)
        for reservation in reservations:
            reservation.released_at = now_utc
            reservation.release_reason = reason
            reservation.active_slot_id = None
        for slot in slots:
            if slot.status is not CollegeTimeSlotStatus.CANCELLED:
                slot.status = CollegeTimeSlotStatus.AVAILABLE
                slot.updated_at = now_utc

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from threading import Barrier
from types import SimpleNamespace
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.models.enums import CollegeTimeSlotStatus, GameStatus, SportCategory, UserRole
from app.models.game import Game, GameLifecycleEvent, GameParticipant, GameParticipationEvent
from app.models.game_slot import CollegeTimeSlot, GameSlotReservation
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.sport import GameFormat, Sport
from app.models.user import User
from app.schemas.game import GameCreateRequest
from app.services.slot_service import (
    SlotCancellationError,
    SlotReservationRaceError,
    SlotService,
    SlotUnavailableError,
    campus_today,
    slot_code,
)
from app.services.game_service import (
    GameCancellationConflictError,
    GameLockUnavailableError,
    GameService,
    RestrictionServiceUnavailableError,
)
from app.utils.datetime import utc_now


def _mysql_error_code(exc) -> int | None:
    args = getattr(getattr(exc, "orig", None), "args", ())
    try:
        return int(args[0]) if args else None
    except (TypeError, ValueError):
        return None


def _fail_on_mysql_lock_failure(exc, scenario: str) -> None:
    code = _mysql_error_code(exc)
    if code == 1213:
        pytest.fail(f"{scenario} encountered an unexpected MySQL deadlock (1213).")
    if code == 1205:
        pytest.fail(f"{scenario} encountered an unexpected MySQL lock timeout (1205).")


def _capture_slot_state(slot: CollegeTimeSlot) -> dict:
    """Capture every mapped slot column before a test temporarily reuses a row."""
    return {
        "slot_code": slot.slot_code,
        "campus_date": slot.campus_date,
        "start_time": slot.start_time,
        "end_time": slot.end_time,
        "status": slot.status,
        "cancellation_reason": slot.cancellation_reason,
        "cancelled_by": slot.cancelled_by,
        "cancelled_at": slot.cancelled_at,
        "created_at": slot.created_at,
        "updated_at": slot.updated_at,
    }


def _select_race_slots(setup, now, slot_hours):
    """Use owned rows on an empty in-window date, otherwise snapshot available rows."""
    today = campus_today(now)
    required_times = {hour: (time(hour), time(hour + 1)) for hour in slot_hours}
    unavailable_dates = []

    for day_offset in range(5):
        day = today + timedelta(days=day_offset)
        if any(
            datetime.combine(day, start_time, ZoneInfo(settings.CAMPUS_TIMEZONE)).astimezone(now.tzinfo)
            <= now + timedelta(hours=4)
            for start_time, _end_time in required_times.values()
        ):
            unavailable_dates.append(f"{day}: requested slots are within the four-hour lead window")
            continue

        existing_rows = setup.scalars(
            select(CollegeTimeSlot).where(CollegeTimeSlot.campus_date == day)
        ).all()
        if not existing_rows:
            owned_slots = {}
            for hour, (start_time, end_time) in required_times.items():
                slot = CollegeTimeSlot(
                    id=str(uuid4()),
                    slot_code=slot_code(day, start_time),
                    campus_date=day,
                    start_time=start_time,
                    end_time=end_time,
                    status=CollegeTimeSlotStatus.AVAILABLE,
                    created_at=now,
                    updated_at=now,
                )
                setup.add(slot)
                owned_slots[hour] = slot
            return day, owned_slots, {slot.id for slot in owned_slots.values()}, {}

        by_start_time = {slot.start_time: slot for slot in existing_rows}
        selected = {
            hour: by_start_time.get(start_time)
            for hour, (start_time, _end_time) in required_times.items()
        }
        if any(slot is None for slot in selected.values()):
            unavailable_dates.append(f"{day}: one or more required timetable rows are missing")
            continue

        selected_slots = {hour: slot for hour, slot in selected.items() if slot is not None}
        selected_ids = [slot.id for slot in selected_slots.values()]
        if any(slot.status is not CollegeTimeSlotStatus.AVAILABLE for slot in selected_slots.values()):
            unavailable_dates.append(f"{day}: one or more requested slots are unavailable")
            continue
        active_reservation = setup.scalar(
            select(GameSlotReservation.id).where(
                GameSlotReservation.active_slot_id.in_(selected_ids),
                GameSlotReservation.released_at.is_(None),
            ).limit(1)
        )
        if active_reservation is not None:
            unavailable_dates.append(f"{day}: one or more requested slots have an active reservation")
            continue
        active_game = setup.scalar(
            select(Game.id).where(
                Game.starting_slot_id.in_(selected_ids),
                Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
            ).limit(1)
        )
        if active_game is not None:
            unavailable_dates.append(f"{day}: one or more requested slots belong to an active game")
            continue

        snapshots = {slot.id: _capture_slot_state(slot) for slot in selected_slots.values()}
        return day, selected_slots, set(), snapshots

    details = "; ".join(unavailable_dates)
    raise RuntimeError(
        "No eligible fixed-slot date is available inside the real five-day scheduling window. "
        "The test will not skip or mutate unavailable timetable rows. "
        f"Candidates: {details}"
    )


def _prepare_slot_race_context(test_db_engine, *, slot_hours=(14, 15, 16, 17)):
    """Prepare UUID fixtures and isolated/snapshotted slots inside the MySQL test DB."""
    factory = sessionmaker(bind=test_db_engine, autoflush=False, autocommit=False)
    now = utc_now()
    suffix = uuid4().hex
    student_ids = [str(uuid4()), str(uuid4())]
    coordinator_id = str(uuid4())
    sport_id, format_id = str(uuid4()), str(uuid4())
    game_ids = [str(uuid4()), str(uuid4())]
    setup = factory()
    try:
        original_window_ids=set(setup.scalars(select(CollegeTimeSlot.id)))
        legacy_exists = setup.scalar(select(Game.id).where(
            (Game.starting_slot_id.is_(None) | Game.actual_end_at.is_(None)),
            Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
        ).limit(1))
        if legacy_exists:
            pytest.skip("Active unmapped legacy games safely disable booking in this integration database.")

        day, slots, created_slot_ids, slot_snapshots = _select_race_slots(
            setup, now, slot_hours
        )

        students = [User(
            id=user_id, full_name=f"Slot race {index}",
            email=f"slot-race-{index}-{suffix}@integration.invalid",
            password_hash="integration-test-hash", role=UserRole.STUDENT,
            is_active=True, is_email_verified=True,
        ) for index, user_id in enumerate(student_ids)]
        coordinator = User(
            id=coordinator_id, full_name=f"Slot Coordinator {suffix}",
            email=f"slot-coordinator-{suffix}@integration.invalid",
            password_hash="integration-test-hash", role=UserRole.SPORTS_COORDINATOR,
            is_active=True, is_email_verified=True,
        )
        sport = Sport(
            id=sport_id, name=f"Slot race {suffix}", category=SportCategory.OUTDOOR,
            venue_description="Integration test field", is_active=True,
        )
        game_format = GameFormat(
            id=format_id, sport=sport, name=f"Race format {suffix}",
            min_players=2, max_players=8, is_active=True,
        )
        setup.add_all([*students, coordinator, sport, game_format])
        slot_refs = {
            hour: SimpleNamespace(id=slot.id)
            for hour, slot in slots.items()
        }
        context = {
            "factory": factory, "now": now, "day": day, "suffix": suffix,
            "student_ids": student_ids, "coordinator_id": coordinator_id,
            "sport_id": sport_id, "format_id": format_id, "game_ids": game_ids,
            "slots": slot_refs, "created_slot_ids": created_slot_ids,
            "slot_snapshots": slot_snapshots,
            "original_window_ids": original_window_ids,
            "venue": sport.venue_description,
        }
        setup.commit()
        return context
    except Exception:
        setup.rollback()
        raise
    finally:
        setup.close()


def _new_unpersisted_game(context, index: int, slot_hour: int) -> Game:
    now = context["now"]
    start_time = time(slot_hour)
    start = datetime.combine(context["day"], start_time, ZoneInfo(settings.CAMPUS_TIMEZONE)).astimezone(now.tzinfo)
    return Game(
        id=context["game_ids"][index], creator_id=context["student_ids"][index],
        game_format_id=context["format_id"], scheduled_start_at=now,
        venue_description=context["venue"], target_player_count=4, minimum_player_count=2,
        status=GameStatus.CONFIRMED, created_at=now, updated_at=now,
    )


def _cleanup_slot_race_context(context) -> None:
    cleanup = context["factory"]()
    slot_refs = tuple(context["slots"].values())
    slot_ids = tuple(str(slot.id) for slot in slot_refs)
    try:
        from tests.mysql_fixture_cleanup import cleanup_user_children
        cleanup_user_children(cleanup,[*context["student_ids"],context["coordinator_id"]])
        cleanup.execute(delete(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id.in_(context["game_ids"])))
        cleanup.execute(delete(GameParticipationEvent).where(GameParticipationEvent.game_id.in_(context["game_ids"])))
        cleanup.execute(delete(GameLifecycleEvent).where(GameLifecycleEvent.game_id.in_(context["game_ids"])))
        cleanup.execute(delete(GameSlotReservation).where(GameSlotReservation.game_id.in_(context["game_ids"])))
        cleanup.execute(delete(GameParticipant).where(GameParticipant.game_id.in_(context["game_ids"])))
        cleanup.execute(delete(Game).where(Game.id.in_(context["game_ids"])))

        reused_ids = tuple(context.get("slot_snapshots", {}))
        if reused_ids:
            external_active_game = cleanup.scalar(
                select(Game.id).where(
                    Game.starting_slot_id.in_(reused_ids),
                    Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
                    Game.id.not_in(context["game_ids"]),
                ).limit(1)
            )
            if external_active_game is not None:
                raise RuntimeError(
                    "Refusing to restore a reused timetable slot referenced by an unrelated active game."
                )
            external_active_reservation = cleanup.scalar(
                select(GameSlotReservation.id).where(
                    GameSlotReservation.active_slot_id.in_(reused_ids),
                    GameSlotReservation.released_at.is_(None),
                    GameSlotReservation.game_id.not_in(context["game_ids"]),
                ).limit(1)
            )
            if external_active_reservation is not None:
                raise RuntimeError(
                    "Refusing to restore a reused timetable slot with an unrelated active reservation."
                )

            for slot_id, original in context["slot_snapshots"].items():
                cleanup.execute(
                    CollegeTimeSlot.__table__.update()
                    .where(CollegeTimeSlot.id == slot_id)
                    .values(**original)
                )

        created_ids = tuple(context["created_slot_ids"])
        if created_ids:
            cleanup.execute(
                CollegeTimeSlot.__table__.update()
                .where(CollegeTimeSlot.id.in_(created_ids))
                .values(cancelled_by=None)
            )
            cleanup.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id.in_(created_ids)))

        # Whole-date cancellation may generate the other sixteen timetable rows.
        # They are test-owned only when absent at fixture setup; never delete
        # existing rows or rows referenced by another game/reservation.
        generated=set(cleanup.scalars(select(CollegeTimeSlot.id)))-set(context["original_window_ids"])-set(created_ids)
        if generated:
            assert not cleanup.scalar(select(Game.id).where(Game.starting_slot_id.in_(generated)).limit(1))
            assert not cleanup.scalar(select(GameSlotReservation.id).where(GameSlotReservation.slot_id.in_(generated)).limit(1))
            cleanup.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id.in_(generated)))

        cleanup.execute(delete(GameFormat).where(GameFormat.id == context["format_id"]))
        cleanup.execute(delete(Sport).where(Sport.id == context["sport_id"]))
        cleanup.execute(delete(User).where(User.id.in_([*context["student_ids"], context["coordinator_id"]])))
        assert set(slot_ids) == set(reused_ids).union(context["created_slot_ids"])
        cleanup.commit()
    except Exception:
        cleanup.rollback()
        raise
    finally:
        cleanup.close()


@pytest.fixture
def slot_race_context(test_db_engine):
    """Remove slot-race fixtures even when test setup, workers, or assertions fail."""
    context = _prepare_slot_race_context(test_db_engine)
    try:
        yield context
    finally:
        _cleanup_slot_race_context(context)


@pytest.fixture
def single_slot_reservation_context(test_db_engine):
    """Isolate the same-slot race and always clean up its setup rows."""
    context = _prepare_slot_race_context(test_db_engine, slot_hours=(14,))
    try:
        yield context
    finally:
        _cleanup_slot_race_context(context)


@pytest.mark.integration
def test_mysql_concurrent_window_generation_is_idempotent(test_db_engine):
    if test_db_engine.dialect.name != "mysql":
        pytest.fail("Slot generation concurrency test requires MySQL/InnoDB.")
    factory = sessionmaker(bind=test_db_engine, autoflush=False, autocommit=False)
    now = utc_now()
    barrier = Barrier(4)

    def generate(_index: int) -> None:
        session = factory()
        try:
            barrier.wait(timeout=30)
            SlotService(session).ensure_window(now)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    with factory() as baseline:
        original_ids=set(baseline.scalars(select(CollegeTimeSlot.id)))
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(generate, range(4)))
        check = factory()
        try:
            today = campus_today(now)
            slots = check.scalars(select(CollegeTimeSlot).where(
                CollegeTimeSlot.campus_date.between(today, today + timedelta(days=4))
            ).order_by(CollegeTimeSlot.campus_date, CollegeTimeSlot.start_time)).all()
            assert len(slots) == 20
            assert len({slot.id for slot in slots}) == 20
            assert len({slot.slot_code for slot in slots}) == 20
        finally:
            check.close()
    finally:
        with factory() as cleanup:
            today=campus_today(now)
            current=set(cleanup.scalars(select(CollegeTimeSlot.id).where(
                CollegeTimeSlot.campus_date.between(today,today+timedelta(days=4)))))
            created=current-original_ids
            if created:
                assert not cleanup.scalar(select(Game.id).where(Game.starting_slot_id.in_(created)).limit(1))
                assert not cleanup.scalar(select(GameSlotReservation.id).where(GameSlotReservation.slot_id.in_(created)).limit(1))
                cleanup.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id.in_(created)))
            cleanup.commit()


@pytest.mark.integration
def test_mysql_simultaneous_reservations_cannot_claim_same_slot(
    test_db_engine, single_slot_reservation_context
):
    if test_db_engine.dialect.name != "mysql":
        pytest.fail("Reservation concurrency test requires MySQL/InnoDB.")
    context = single_slot_reservation_context
    factory, now = context["factory"], context["now"]
    student_ids, game_ids = context["student_ids"], context["game_ids"]
    selected_slot_id = context["slots"][14].id
    scheduled_start = datetime.combine(
        context["day"], time(14), ZoneInfo(settings.CAMPUS_TIMEZONE)
    ).astimezone(now.tzinfo)
    setup = factory()
    try:
        setup.add_all([
            Game(
                id=game_ids[index],
                creator_id=student_ids[index],
                game_format_id=context["format_id"],
                scheduled_start_at=scheduled_start,
                starting_slot_id=selected_slot_id,
                booked_slot_count=1,
                extension_minutes=0,
                actual_end_at=scheduled_start + timedelta(hours=1),
                venue_description=context["venue"],
                target_player_count=4,
                minimum_player_count=2,
                status=GameStatus.CONFIRMED,
                created_at=now,
                updated_at=now,
            )
            for index in range(2)
        ])
        setup.commit()
    except Exception:
        setup.rollback()
        raise
    finally:
        setup.close()

    barrier = Barrier(2)

    def reserve(index: int) -> str:
        session = factory()
        try:
            session.scalar(select(User).where(User.id == student_ids[index]).with_for_update())
            game = session.scalar(select(Game).where(Game.id == game_ids[index]).with_for_update())
            assert game is not None
            barrier.wait(timeout=30)
            SlotService(session).reserve_for_game(
                game, starting_slot_id=selected_slot_id, extension_minutes=0, now=now
            )
            session.commit()
            return "reserved"
        except SlotUnavailableError:
            session.rollback()
            return "unavailable"
        except IntegrityError as exc:
            session.rollback()
            if _mysql_error_code(exc) != 1062:
                raise
            return "constraint-rejected"
        except OperationalError as exc:
            session.rollback()
            _fail_on_mysql_lock_failure(exc, "same-slot reservation race")
            raise
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(reserve, range(2)))
    assert outcomes.count("reserved") == 1
    assert outcomes.count("unavailable") + outcomes.count("constraint-rejected") == 1
    check = factory()
    try:
        active = check.scalars(select(GameSlotReservation).where(
            GameSlotReservation.slot_id == selected_slot_id,
            GameSlotReservation.released_at.is_(None),
        )).all()
        assert len(active) == 1
    finally:
        check.close()


@pytest.mark.integration
def test_mysql_competing_extended_reservations_leave_one_complete_pair(test_db_engine):
    if test_db_engine.dialect.name != "mysql":
        pytest.fail("Extended reservation concurrency test requires MySQL/InnoDB.")
    context = _prepare_slot_race_context(test_db_engine)
    factory, now = context["factory"], context["now"]
    barrier = Barrier(2)

    def reserve(index: int) -> str:
        session = factory()
        try:
            session.scalar(select(User).where(User.id == context["student_ids"][index]).with_for_update())
            game = _new_unpersisted_game(context, index, 14 + index)
            session.add(game)
            barrier.wait(timeout=30)
            SlotService(session).reserve_for_game(
                game, starting_slot_id=context["slots"][14 + index].id,
                extension_minutes=45, now=now,
            )
            session.commit()
            return "reserved"
        except SlotUnavailableError:
            session.rollback()
            return "unavailable"
        except IntegrityError as exc:
            session.rollback()
            if _mysql_error_code(exc) != 1062:
                raise
            return "unique-conflict"
        except OperationalError as exc:
            session.rollback()
            _fail_on_mysql_lock_failure(exc, "competing extended reservations")
            raise
        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(reserve, range(2)))
        assert outcomes.count("reserved") == 1
        assert sum(outcome != "reserved" for outcome in outcomes) == 1

        check = factory()
        try:
            active = check.scalars(select(GameSlotReservation).where(
                GameSlotReservation.slot_id.in_([slot.id for slot in context["slots"].values()]),
                GameSlotReservation.released_at.is_(None),
            )).all()
            assert len(active) == 2
            assert len({reservation.game_id for reservation in active}) == 1
            winner_id = active[0].game_id
            assert check.scalars(select(Game).where(Game.id.in_(context["game_ids"]))).all() == [check.get(Game, winner_id)]
            assert check.scalars(select(GameParticipant).where(GameParticipant.game_id.in_(context["game_ids"]))).all() == []
            assert check.scalars(select(GameLifecycleEvent).where(GameLifecycleEvent.game_id.in_(context["game_ids"]))).all() == []
            assert check.scalars(select(GameParticipationEvent).where(GameParticipationEvent.game_id.in_(context["game_ids"]))).all() == []
            winner = check.get(Game, winner_id)
            assert winner is not None and winner.status is GameStatus.CONFIRMED
            expected_pair = {
                context["slots"][int(winner.scheduled_start_at.astimezone(ZoneInfo(settings.CAMPUS_TIMEZONE)).hour)].id,
                context["slots"][int(winner.scheduled_start_at.astimezone(ZoneInfo(settings.CAMPUS_TIMEZONE)).hour) + 1].id,
            }
            assert {reservation.slot_id for reservation in active} == expected_pair
            for hour, slot in context["slots"].items():
                expected = CollegeTimeSlotStatus.RESERVED if slot.id in expected_pair else CollegeTimeSlotStatus.AVAILABLE
                assert check.get(CollegeTimeSlot, slot.id).status is expected
            assert check.scalars(select(GameSlotReservation).where(
                GameSlotReservation.game_id.in_(context["game_ids"]),
                GameSlotReservation.released_at.is_(None),
            )).all() == active
        finally:
            check.close()
    finally:
        _cleanup_slot_race_context(context)


@pytest.mark.integration
def test_mysql_booking_racing_coordinator_slot_cancellation_is_consistent(test_db_engine):
    if test_db_engine.dialect.name != "mysql":
        pytest.fail("Booking/cancellation race test requires MySQL/InnoDB.")
    context = _prepare_slot_race_context(test_db_engine)
    factory, now = context["factory"], context["now"]
    slot = context["slots"][14]
    barrier = Barrier(2)

    def book() -> str:
        session = factory()
        try:
            session.scalar(select(User).where(User.id == context["student_ids"][0]).with_for_update())
            game = _new_unpersisted_game(context, 0, 14)
            session.add(game)
            barrier.wait(timeout=30)
            SlotService(session).reserve_for_game(game, starting_slot_id=slot.id, extension_minutes=0, now=now)
            session.commit()
            return "reserved"
        except SlotUnavailableError:
            session.rollback()
            return "unavailable"
        except IntegrityError as exc:
            session.rollback()
            if _mysql_error_code(exc) != 1062:
                raise
            return "unique-conflict"
        except OperationalError as exc:
            session.rollback()
            _fail_on_mysql_lock_failure(exc, "booking versus slot cancellation")
            raise
        finally:
            session.close()

    def cancel() -> str:
        auth_session = factory()
        operation_session = factory()
        try:
            actor = auth_session.get(User, context["coordinator_id"])
            assert actor is not None
            barrier.wait(timeout=30)
            service = SlotService(operation_session)
            try:
                service.cancel(actor=actor, reason="Integration race test", slot_id=slot.id)
                operation_session.commit()
            except SlotReservationRaceError:
                operation_session.rollback()
                service.cancel(actor=actor, reason="Integration race retry", slot_id=slot.id)
                operation_session.commit()
            return "cancelled"
        except Exception:
            operation_session.rollback()
            raise
        finally:
            operation_session.close()
            auth_session.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            booking = pool.submit(book)
            cancellation = pool.submit(cancel)
            outcome = booking.result()
            assert cancellation.result() == "cancelled"
        assert outcome in {"reserved", "unavailable", "unique-conflict"}

        check = factory()
        try:
            final_slot = check.get(CollegeTimeSlot, slot.id)
            assert final_slot is not None and final_slot.status is CollegeTimeSlotStatus.CANCELLED
            active = check.scalars(select(GameSlotReservation).where(
                GameSlotReservation.slot_id == slot.id,
                GameSlotReservation.released_at.is_(None),
            )).all()
            assert active == []
            game = check.get(Game, context["game_ids"][0])
            if game is not None:
                assert game.status is GameStatus.CANCELLED
                assert game.starting_slot_id != slot.id or game.status is not GameStatus.CONFIRMED
                reservations = check.scalars(select(GameSlotReservation).where(
                    GameSlotReservation.game_id == game.id,
                )).all()
                assert all(reservation.released_at is not None for reservation in reservations)
        finally:
            check.close()
    finally:
        _cleanup_slot_race_context(context)


@pytest.mark.integration
def test_mysql_date_slot_cancellation_races_creator_game_cancellation(slot_race_context):
    """Race independent cancellation transactions and verify a consistent final state."""
    context = slot_race_context
    factory, now = context["factory"], context["now"]
    slot = context["slots"][14]
    game_id = context["game_ids"][0]
    scheduled_start = datetime.combine(
        context["day"], time(14), ZoneInfo(settings.CAMPUS_TIMEZONE)
    ).astimezone(now.tzinfo)

    setup = factory()
    try:
        game = Game(
            id=game_id,
            creator_id=context["student_ids"][0],
            game_format_id=context["format_id"],
            scheduled_start_at=scheduled_start,
            starting_slot_id=slot.id,
            booked_slot_count=1,
            extension_minutes=0,
            actual_end_at=scheduled_start + timedelta(hours=1),
            venue_description=context["venue"],
            target_player_count=4,
            minimum_player_count=2,
            status=GameStatus.CONFIRMED,
            created_at=now,
            updated_at=now,
        )
        setup.add(game)
        setup.add(GameSlotReservation(
            game=game, slot_id=slot.id, active_slot_id=slot.id, reserved_at=now,
        ))
        setup.get(CollegeTimeSlot, slot.id).status = CollegeTimeSlotStatus.RESERVED
        setup.commit()
    except Exception:
        setup.rollback()
        raise
    finally:
        setup.close()

    barrier = Barrier(2)

    def cancel_date() -> str:
        auth_session = factory()
        operation_session = factory()
        try:
            actor = auth_session.get(User, context["coordinator_id"])
            assert actor is not None
            barrier.wait(timeout=30)
            try:
                SlotService(operation_session).cancel(
                    actor=actor, reason="Date/game cancellation race", campus_date=context["day"]
                )
                operation_session.commit()
                return "date-cancelled"
            except SlotCancellationError:
                operation_session.rollback()
                return "date-conflict"
            except (SlotReservationRaceError, OperationalError) as exc:
                operation_session.rollback()
                if isinstance(exc, OperationalError):
                    _fail_on_mysql_lock_failure(exc, "date cancellation versus game cancellation")
                raise
        finally:
            operation_session.close()
            auth_session.close()

    def cancel_game() -> str:
        session = factory()
        try:
            actor = session.get(User, context["student_ids"][0])
            assert actor is not None
            barrier.wait(timeout=30)
            try:
                GameService(session).cancel_by_creator(
                    game_id=UUID(game_id), authenticated_actor=actor, reason="Owner race test"
                )
                return "game-cancelled"
            except GameCancellationConflictError:
                session.rollback()
                return "game-conflict"
            except GameLockUnavailableError as exc:
                session.rollback()
                pytest.fail(f"Game cancellation encountered a MySQL deadlock or lock timeout: {exc}")
            except OperationalError as exc:
                session.rollback()
                _fail_on_mysql_lock_failure(exc, "date cancellation versus game cancellation")
                raise
        finally:
            session.close()

    # The barrier synchronizes both independent transactions at their start.
    # It does not prove that one transaction was blocked on the other's row lock.
    with ThreadPoolExecutor(max_workers=2) as pool:
        date_future = pool.submit(cancel_date)
        game_future = pool.submit(cancel_game)
        date_outcome = date_future.result()
        game_outcome = game_future.result()
    assert date_outcome in {"date-cancelled", "date-conflict"}
    assert game_outcome in {"game-cancelled", "game-conflict"}
    assert (date_outcome, game_outcome) in {
        ("date-cancelled", "game-conflict"),
        ("date-conflict", "game-cancelled"),
        ("date-cancelled", "game-cancelled"),
    }

    check = factory()
    try:
        final_game = check.get(Game, game_id)
        final_slot = check.get(CollegeTimeSlot, slot.id)
        assert final_game is not None and final_game.status is GameStatus.CANCELLED
        assert final_slot is not None
        date_slots = check.scalars(select(CollegeTimeSlot).where(
            CollegeTimeSlot.campus_date == context["day"],
        )).all()
        assert len(date_slots) == 4
        reservations = check.scalars(select(GameSlotReservation).where(
            GameSlotReservation.game_id == game_id,
        )).all()
        assert len(reservations) == 1
        assert reservations[0].released_at is not None
        assert reservations[0].active_slot_id is None
        assert check.scalars(select(GameSlotReservation).where(
            GameSlotReservation.active_slot_id.in_([item.id for item in date_slots]),
            GameSlotReservation.released_at.is_(None),
        )).all() == []

        cancellation_events = check.scalars(select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game_id,
            GameLifecycleEvent.event_type.in_(
                ("GAME_CANCELLED_BY_CREATOR", "GAME_CANCELLED_BY_COORDINATOR")
            ),
        )).all()
        assert len(cancellation_events) == 1
        if cancellation_events[0].event_type == "GAME_CANCELLED_BY_COORDINATOR":
            assert (date_outcome, game_outcome) == ("date-cancelled", "game-conflict")
            assert final_slot.status is CollegeTimeSlotStatus.CANCELLED
            assert all(item.status is CollegeTimeSlotStatus.CANCELLED for item in date_slots)
            assert check.scalars(select(GamePenaltyLedgerEntry).where(
                GamePenaltyLedgerEntry.game_id == game_id,
            )).all() == []
        else:
            assert game_outcome == "game-cancelled"
            assert cancellation_events[0].event_type == "GAME_CANCELLED_BY_CREATOR"
            assert final_slot.status is (
                CollegeTimeSlotStatus.CANCELLED
                if date_outcome == "date-cancelled"
                else CollegeTimeSlotStatus.AVAILABLE
            )
            if date_outcome == "date-cancelled":
                assert all(item.status is CollegeTimeSlotStatus.CANCELLED for item in date_slots)
            else:
                assert all(item.status is CollegeTimeSlotStatus.AVAILABLE for item in date_slots)
            penalties = check.scalars(select(GamePenaltyLedgerEntry).where(
                GamePenaltyLedgerEntry.game_id == game_id,
            )).all()
            assert len(penalties) == 1 and penalties[0].points_delta == 1
        if final_slot.status is CollegeTimeSlotStatus.CANCELLED:
            assert final_slot.status is not CollegeTimeSlotStatus.AVAILABLE
    finally:
        check.close()


@pytest.mark.integration
def test_mysql_simultaneous_create_requests_remain_fail_closed(test_db_engine):
    """Exercise independent MySQL request transactions without bypassing the M5 gate."""
    if test_db_engine.dialect.name != "mysql":
        pytest.fail("Concurrent creation gate test requires MySQL/InnoDB.")
    context = _prepare_slot_race_context(test_db_engine)
    factory = context["factory"]
    barrier = Barrier(2)
    request = GameCreateRequest(
        game_format_id=uuid4(), starting_slot_id=uuid4(), extension_minutes=15,
        target_player_count=4,
    )

    def attempt(index: int) -> str:
        session = factory()
        try:
            actor = session.scalar(
                select(User).where(User.id == context["student_ids"][index]).with_for_update()
            )
            assert actor is not None
            barrier.wait(timeout=30)
            with pytest.raises(RestrictionServiceUnavailableError):
                GameService(session).create(actor, request)
            return "disabled"
        finally:
            session.rollback()
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(attempt, range(2)))
        assert outcomes == ["disabled", "disabled"]
        check = factory()
        try:
            assert check.scalars(select(Game).where(Game.id.in_(context["game_ids"]))).all() == []
            assert check.scalars(select(GameParticipant).where(GameParticipant.game_id.in_(context["game_ids"]))).all() == []
            assert check.scalars(select(GameLifecycleEvent).where(GameLifecycleEvent.game_id.in_(context["game_ids"]))).all() == []
            assert check.scalars(select(GameParticipationEvent).where(GameParticipationEvent.game_id.in_(context["game_ids"]))).all() == []
            assert check.scalars(select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id.in_(context["game_ids"]))).all() == []
            assert check.scalars(select(GameSlotReservation).where(GameSlotReservation.game_id.in_(context["game_ids"]))).all() == []
            assert all(
                check.get(CollegeTimeSlot, slot.id).status is CollegeTimeSlotStatus.AVAILABLE
                for slot in context["slots"].values()
            )
        finally:
            check.close()
    finally:
        _cleanup_slot_race_context(context)


@pytest.mark.integration
def test_mysql_second_slot_failure_rolls_back_reservation_transaction(test_db_engine, monkeypatch):
    if test_db_engine.dialect.name != "mysql":
        pytest.fail("Second-slot rollback test requires MySQL/InnoDB.")
    context = _prepare_slot_race_context(test_db_engine, slot_hours=(14, 15))
    factory, now = context["factory"], context["now"]
    game_id = context["game_ids"][0]
    session = factory()

    class InjectedSecondReservationFailure(Exception):
        pass

    try:
        try:
            session.scalar(select(User).where(User.id == context["student_ids"][0]).with_for_update())
            game = _new_unpersisted_game(context, 0, 14)
            game.id = game_id
            session.add(game)
            original_add = session.add
            reservation_add_count = 0

            def fail_on_second_reservation(instance, _warn=True):
                nonlocal reservation_add_count
                if isinstance(instance, GameSlotReservation):
                    reservation_add_count += 1
                    if reservation_add_count == 2:
                        raise InjectedSecondReservationFailure
                    result = original_add(instance, _warn=_warn)
                    if reservation_add_count == 1:
                        # Persist the first staged reservation and slot update in
                        # this transaction before injecting the second-slot fault.
                        session.flush()
                    return result
                return original_add(instance, _warn=_warn)

            monkeypatch.setattr(session, "add", fail_on_second_reservation)
            with pytest.raises(InjectedSecondReservationFailure):
                SlotService(session).reserve_for_game(
                    game, starting_slot_id=context["slots"][14].id,
                    extension_minutes=15, now=now,
                )
            session.rollback()
        finally:
            session.close()

        check = factory()
        try:
            assert check.get(Game, game_id) is None
            assert check.scalars(select(GameSlotReservation).where(
                GameSlotReservation.game_id == game_id,
            )).all() == []
            assert all(
                check.get(CollegeTimeSlot, slot.id).status is CollegeTimeSlotStatus.AVAILABLE
                for slot in context["slots"].values()
            )
        finally:
            check.close()
    finally:
        _cleanup_slot_race_context(context)

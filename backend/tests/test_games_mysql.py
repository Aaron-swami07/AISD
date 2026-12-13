from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Lock
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, event, select
from sqlalchemy.orm import sessionmaker

from app.models.enums import GameStatus, ParticipantStatus, SportCategory, UserRole
from app.models.game import Game, GameLifecycleEvent, GameParticipant
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.sport import GameFormat, Sport
from app.models.user import User
from app.schemas.game import GameCreateRequest
from app.services.game_service import (
    GameCancellationConflictError,
    GameOwnershipLimitError,
    GameService,
)
from app.utils.datetime import utc_now

CREATION_DISABLED_REASON = (
    "Successful game creation is disabled until Milestone 5 restriction integration."
)


@pytest.fixture
def mysql_cancellation_scenario(test_db_engine):
    if test_db_engine.dialect.name != "mysql":
        pytest.fail("Game cancellation integration tests require MySQL/InnoDB.")

    factory = sessionmaker(bind=test_db_engine, autoflush=False, autocommit=False)
    suffix = uuid4().hex
    creator_id, coordinator_id = str(uuid4()), str(uuid4())
    sport_id, format_id, game_id = str(uuid4()), str(uuid4()), str(uuid4())
    participant_id, initial_event_id = str(uuid4()), str(uuid4())
    now = utc_now()
    cleanup_game_ids = [game_id]
    cleanup_lock = Lock()
    seed = factory()
    try:
        creator = User(
            id=creator_id,
            full_name="Cancellation Test Student",
            email=f"cancel-student-{suffix}@integration.invalid",
            password_hash="integration-test-hash",
            role=UserRole.STUDENT,
            is_active=True,
            is_email_verified=True,
        )
        coordinator = User(
            id=coordinator_id,
            full_name="Cancellation Test Coordinator",
            email=f"cancel-coordinator-{suffix}@integration.invalid",
            password_hash="integration-test-hash",
            role=UserRole.SPORTS_COORDINATOR,
            is_active=True,
            is_email_verified=True,
        )
        sport = Sport(
            id=sport_id,
            name=f"Cancel {suffix}",
            category=SportCategory.OUTDOOR,
            venue_description="College test ground",
            is_active=True,
        )
        game_format = GameFormat(
            id=format_id,
            sport=sport,
            name="Cancellation integration format",
            min_players=2,
            max_players=8,
            is_active=True,
        )
        game = Game(
            id=game_id,
            creator=creator,
            game_format=game_format,
            scheduled_start_at=now + timedelta(hours=12),
            venue_description=sport.venue_description,
            target_player_count=4,
            minimum_player_count=2,
            status=GameStatus.CONFIRMED,
            created_at=now,
            updated_at=now,
        )
        participant = GameParticipant(
            id=participant_id,
            game=game,
            user=creator,
            status=ParticipantStatus.CONFIRMED,
            created_at=now,
            updated_at=now,
        )
        initial_event = GameLifecycleEvent(
            id=initial_event_id,
            game=game,
            actor=creator,
            event_type="GAME_CREATED",
            to_status=GameStatus.CONFIRMED,
            occurred_at=now,
        )
        seed.add_all((creator, coordinator, sport, game_format, game, participant, initial_event))
        seed.commit()
    except Exception:
        seed.rollback()
        raise
    finally:
        seed.close()

    scenario = {
        "factory": factory,
        "creator_id": creator_id,
        "coordinator_id": coordinator_id,
        "sport_id": sport_id,
        "format_id": format_id,
        "game_id": game_id,
        "now": now,
        "cleanup_game_ids": cleanup_game_ids,
        "cleanup_lock": cleanup_lock,
    }
    try:
        yield scenario
    finally:
        cleanup = factory()
        try:
            with cleanup_lock:
                owned_game_ids = list(set(cleanup_game_ids))
            cleanup.execute(
                delete(GamePenaltyLedgerEntry).where(
                    GamePenaltyLedgerEntry.game_id.in_(owned_game_ids)
                )
            )
            cleanup.execute(
                delete(GameLifecycleEvent).where(
                    GameLifecycleEvent.game_id.in_(owned_game_ids)
                )
            )
            cleanup.execute(
                delete(GameParticipant).where(GameParticipant.game_id.in_(owned_game_ids))
            )
            cleanup.execute(delete(Game).where(Game.id.in_(owned_game_ids)))
            cleanup.execute(delete(GameFormat).where(GameFormat.id == format_id))
            cleanup.execute(delete(Sport).where(Sport.id == sport_id))
            cleanup.execute(delete(User).where(User.id.in_((creator_id, coordinator_id))))
            cleanup.commit()
        except Exception:
            cleanup.rollback()
            raise
        finally:
            cleanup.close()


def _run_mysql_race(scenario, operations: tuple[tuple[str, int], ...]) -> list[str]:
    barrier = Barrier(len(operations))
    factory = scenario["factory"]

    def run(operation: str, actor_index: int) -> str:
        session = factory()
        actor_id = scenario["creator_id"] if actor_index == 0 else scenario["coordinator_id"]
        try:
            actor = session.scalar(select(User).where(User.id == actor_id))
            assert actor is not None
            # Establish an ordinary RR snapshot of both actor and game before
            # synchronizing. Cancellation must use refreshed locking reads.
            if operation == "create":
                active_ids = session.scalars(
                    select(Game.id).where(
                        Game.creator_id == scenario["creator_id"],
                        Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
                    )
                ).all()
                assert active_ids
            else:
                stale_game = session.scalar(
                    select(Game).where(Game.id == scenario["game_id"])
                )
                assert stale_game is not None and stale_game.status is GameStatus.CONFIRMED
            barrier.wait(timeout=30)
            service = GameService(session)
            if operation == "creator_cancel":
                service.cancel_by_creator(
                    game_id=UUID(scenario["game_id"]),
                    authenticated_actor=actor,
                    reason="concurrent creator cancellation",
                )
            elif operation == "coordinator_cancel":
                service.cancel_by_coordinator(
                    game_id=UUID(scenario["game_id"]),
                    authenticated_actor=actor,
                    reason="concurrent operational cancellation",
                )
            elif operation == "create":
                created = service.create(
                    actor,
                    GameCreateRequest(
                        game_format_id=UUID(scenario["format_id"]),
                        scheduled_start_at=scenario["now"] + timedelta(hours=14),
                        target_player_count=4,
                    ),
                )
                with scenario["cleanup_lock"]:
                    scenario["cleanup_game_ids"].append(created.id)
            else:
                raise AssertionError(f"Unknown integration operation: {operation}")
            return "success"
        except GameCancellationConflictError:
            return "conflict"
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        return list(pool.map(lambda pair: run(*pair), operations))


@pytest.mark.integration
@pytest.mark.skip(reason=CREATION_DISABLED_REASON)
def test_mysql_concurrent_creations_enforce_two_active_owned_games(test_db_engine) -> None:
    """A row lock serializes two requests even when both auth reads are stale."""
    if test_db_engine.dialect.name != "mysql":
        pytest.fail("The game concurrency integration test requires MySQL/InnoDB.")

    factory = sessionmaker(bind=test_db_engine, autoflush=False, autocommit=False)
    suffix = uuid4().hex
    creator_id = str(uuid4())
    sport_id = str(uuid4())
    format_id = str(uuid4())
    first_game_id = str(uuid4())
    first_participant_id = str(uuid4())
    first_event_id = str(uuid4())
    barrier = Barrier(2)
    game_ids: list[str] = [first_game_id]
    now = utc_now()

    seed = factory()
    try:
        creator = User(
            id=creator_id,
            full_name="Concurrency Test Student",
            email=f"games-{suffix}@integration.invalid",
            password_hash="integration-test-hash",
            role=UserRole.STUDENT,
            is_active=True,
            is_email_verified=True,
        )
        sport = Sport(
            id=sport_id,
            name=f"Concurrency {suffix}",
            category=SportCategory.OUTDOOR,
            venue_description="College test ground",
            is_active=True,
        )
        game_format = GameFormat(
            id=format_id,
            sport=sport,
            name="Integration format",
            min_players=2,
            max_players=8,
            is_active=True,
        )
        initial_game = Game(
            id=first_game_id,
            creator=creator,
            game_format=game_format,
            scheduled_start_at=now + timedelta(hours=8),
            venue_description=sport.venue_description,
            target_player_count=4,
            minimum_player_count=2,
            status=GameStatus.CONFIRMED,
            created_at=now,
            updated_at=now,
        )
        initial_participant = GameParticipant(
            id=first_participant_id,
            game=initial_game,
            user=creator,
            status=ParticipantStatus.CONFIRMED,
            created_at=now,
            updated_at=now,
        )
        initial_event = GameLifecycleEvent(
            id=first_event_id,
            game=initial_game,
            actor=creator,
            event_type="GAME_CREATED",
            to_status=GameStatus.CONFIRMED,
            occurred_at=now,
        )
        seed.add_all((creator, sport, game_format, initial_game, initial_participant, initial_event))
        seed.commit()
    except Exception:
        seed.rollback()
        raise
    finally:
        seed.close()

    def attempt_create(offset_minutes: int) -> str:
        session = factory()
        try:
            # Both ordinary authentication reads establish their RR snapshot before
            # either request begins its SELECT ... FOR UPDATE current reads.
            authenticated_user = session.scalar(
                select(User).where(User.id == creator_id)
            )
            assert authenticated_user is not None
            barrier.wait(timeout=20)
            request = GameCreateRequest(
                game_format_id=format_id,
                scheduled_start_at=now + timedelta(hours=9, minutes=offset_minutes),
                target_player_count=4,
            )
            try:
                result = GameService(session).create(authenticated_user, request)
            except GameOwnershipLimitError:
                return "limit"
            game_ids.append(result.id)
            return "created"
        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt_create, (1, 2)))
        assert sorted(results) == ["created", "limit"]

        verify = factory()
        try:
            active_count = len(
                verify.scalars(
                    select(Game.id).where(
                        Game.creator_id == creator_id,
                        Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
                    )
                ).all()
            )
            assert active_count == 2
        finally:
            verify.close()
    finally:
        cleanup = factory()
        try:
            cleanup.execute(delete(GameLifecycleEvent).where(GameLifecycleEvent.game_id.in_(game_ids)))
            cleanup.execute(delete(GameParticipant).where(GameParticipant.game_id.in_(game_ids)))
            cleanup.execute(delete(Game).where(Game.id.in_(game_ids)))
            cleanup.execute(delete(GameFormat).where(GameFormat.id == format_id))
            cleanup.execute(delete(Sport).where(Sport.id == sport_id))
            cleanup.execute(delete(User).where(User.id == creator_id))
            cleanup.commit()
        except Exception:
            cleanup.rollback()
            raise
        finally:
            cleanup.close()


def _assert_cancellation_outcome(scenario, *, expected_count: int = 1) -> None:
    session = scenario["factory"]()
    try:
        game = session.get(Game, scenario["game_id"])
        assert game is not None and game.status is GameStatus.CANCELLED
        cancellation_events = session.scalars(
            select(GameLifecycleEvent).where(
                GameLifecycleEvent.game_id == scenario["game_id"],
                GameLifecycleEvent.event_type.in_(
                    (
                        "GAME_CANCELLED_BY_CREATOR",
                        "GAME_CANCELLED_BY_COORDINATOR",
                    )
                ),
            )
        ).all()
        assert len(cancellation_events) == expected_count
        penalties = session.scalars(
            select(GamePenaltyLedgerEntry).where(
                GamePenaltyLedgerEntry.game_id == scenario["game_id"]
            )
        ).all()
        if cancellation_events[0].event_type == "GAME_CANCELLED_BY_CREATOR":
            assert len(penalties) == 1
            assert penalties[0].source_event_id == cancellation_events[0].id
            assert penalties[0].points_delta == 1
        else:
            assert penalties == []
    finally:
        session.close()


@pytest.mark.integration
def test_mysql_two_creator_cancellations_serialize(mysql_cancellation_scenario) -> None:
    scenario = mysql_cancellation_scenario
    results = _run_mysql_race(
        scenario, (("creator_cancel", 0), ("creator_cancel", 0))
    )
    assert sorted(results) == ["conflict", "success"]
    _assert_cancellation_outcome(scenario)


@pytest.mark.integration
def test_mysql_two_coordinator_cancellations_serialize(mysql_cancellation_scenario) -> None:
    scenario = mysql_cancellation_scenario
    results = _run_mysql_race(
        scenario, (("coordinator_cancel", 1), ("coordinator_cancel", 1))
    )
    assert sorted(results) == ["conflict", "success"]
    _assert_cancellation_outcome(scenario)


@pytest.mark.integration
def test_mysql_creator_and_coordinator_cancellation_race(mysql_cancellation_scenario) -> None:
    scenario = mysql_cancellation_scenario
    results = _run_mysql_race(
        scenario, (("creator_cancel", 0), ("coordinator_cancel", 1))
    )
    assert sorted(results) == ["conflict", "success"]
    _assert_cancellation_outcome(scenario)


@pytest.mark.integration
@pytest.mark.skip(reason=CREATION_DISABLED_REASON)
def test_mysql_creator_cancellation_does_not_deadlock_with_creation(
    mysql_cancellation_scenario,
) -> None:
    scenario = mysql_cancellation_scenario
    results = _run_mysql_race(
        scenario, (("creator_cancel", 0), ("create", 0))
    )
    assert results == ["success", "success"]
    _assert_cancellation_outcome(scenario)
    session = scenario["factory"]()
    try:
        active_games = session.scalars(
            select(Game).where(
                Game.creator_id == scenario["creator_id"],
                Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
            )
        ).all()
        assert len(active_games) == 1
    finally:
        session.close()


@pytest.mark.integration
def test_mysql_cancellation_commit_failure_rolls_back_all_rows(
    mysql_cancellation_scenario,
) -> None:
    scenario = mysql_cancellation_scenario
    session = scenario["factory"]()
    actor = session.scalar(select(User).where(User.id == scenario["creator_id"]))
    assert actor is not None
    # Establish the request's normal-read snapshot before the service locks.
    assert session.scalar(select(Game).where(Game.id == scenario["game_id"])) is not None

    def fail_commit(_session) -> None:
        raise RuntimeError("injected failure after service flushes")

    event.listen(session, "before_commit", fail_commit)
    try:
        with pytest.raises(RuntimeError, match="injected failure"):
            GameService(session).cancel_by_creator(
                game_id=UUID(scenario["game_id"]),
                authenticated_actor=actor,
                reason="rollback test",
            )
    finally:
        event.remove(session, "before_commit", fail_commit)
        session.close()

    verify = scenario["factory"]()
    try:
        game = verify.get(Game, scenario["game_id"])
        assert game is not None and game.status is GameStatus.CONFIRMED
        assert verify.scalars(
            select(GameLifecycleEvent).where(
                GameLifecycleEvent.game_id == scenario["game_id"],
                GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
            )
        ).all() == []
        assert verify.scalars(
            select(GamePenaltyLedgerEntry).where(
                GamePenaltyLedgerEntry.game_id == scenario["game_id"]
            )
        ).all() == []
    finally:
        verify.close()

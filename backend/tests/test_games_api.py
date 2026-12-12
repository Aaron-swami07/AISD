from collections.abc import Generator
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.models.enums import GameStatus, ParticipantStatus, SportCategory, UserRole
from app.models.game import Game, GameLifecycleEvent, GameParticipant
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.sport import GameFormat, Sport
from app.models.user import User
from app.utils.datetime import utc_now

FIXED_NOW = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc)


@pytest.fixture
def games_env(monkeypatch: pytest.MonkeyPatch) -> Generator[dict, None, None]:
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "game-api-tests-jwt-signing-secret-key")
    monkeypatch.setattr(settings, "JWT_ALGORITHM", "HS256")
    monkeypatch.setattr("app.services.game_service.utc_now", lambda: FIXED_NOW)
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = factory()
    student = User(
        full_name="Game API Student",
        email="game-api-student@kletech.ac.in",
        password_hash="test-hash-not-used-by-api",
        role=UserRole.STUDENT,
        is_active=True,
        is_email_verified=True,
    )
    coordinator = User(
        full_name="Game API Coordinator",
        email="game-api-coordinator@kletech.ac.in",
        password_hash="test-hash-not-used-by-api",
        role=UserRole.SPORTS_COORDINATOR,
        is_active=True,
        is_email_verified=True,
    )
    inactive_coordinator = User(
        full_name="Inactive Game API Coordinator",
        email="inactive-game-api-coordinator@kletech.ac.in",
        password_hash="test-hash-not-used-by-api",
        role=UserRole.SPORTS_COORDINATOR,
        is_active=False,
        is_email_verified=True,
    )
    unverified_coordinator = User(
        full_name="Unverified Game API Coordinator",
        email="unverified-game-api-coordinator@kletech.ac.in",
        password_hash="test-hash-not-used-by-api",
        role=UserRole.SPORTS_COORDINATOR,
        is_active=True,
        is_email_verified=False,
    )
    other_student = User(
        full_name="Other Game API Student",
        email="other-game-api-student@kletech.ac.in",
        password_hash="test-hash-not-used-by-api",
        role=UserRole.STUDENT,
        is_active=True,
        is_email_verified=True,
    )
    administrator = User(
        full_name="Game API Administrator",
        email="game-api-administrator@kletech.ac.in",
        password_hash="test-hash-not-used-by-api",
        role=UserRole.ADMINISTRATOR,
        is_active=True,
        is_email_verified=True,
    )
    inactive_student = User(
        full_name="Inactive Game API Student",
        email="inactive-game-api-student@kletech.ac.in",
        password_hash="test-hash-not-used-by-api",
        role=UserRole.STUDENT,
        is_active=False,
        is_email_verified=True,
    )
    unverified_student = User(
        full_name="Unverified Game API Student",
        email="unverified-game-api-student@kletech.ac.in",
        password_hash="test-hash-not-used-by-api",
        role=UserRole.STUDENT,
        is_active=True,
        is_email_verified=False,
    )
    sport = Sport(
        name="API Test Sport",
        category=SportCategory.INDOOR,
        venue_description="College sports hall; descriptive information only",
        is_active=True,
    )
    inactive_sport = Sport(
        name="Inactive API Test Sport",
        category=SportCategory.OUTDOOR,
        venue_description="College ground",
        is_active=False,
    )
    game_format = GameFormat(
        sport=sport, name="API Test Format", min_players=2, max_players=6, is_active=True
    )
    inactive_format = GameFormat(
        sport=sport, name="Inactive API Test Format", min_players=2, max_players=6, is_active=False
    )
    inactive_sport_format = GameFormat(
        sport=inactive_sport,
        name="Inactive Sport Format",
        min_players=2,
        max_players=6,
        is_active=True,
    )
    session.add_all(
        [
            student,
            coordinator,
            inactive_coordinator,
            unverified_coordinator,
            other_student,
            administrator,
            inactive_student,
            unverified_student,
            sport,
            inactive_sport,
            game_format,
            inactive_format,
            inactive_sport_format,
        ]
    )
    session.commit()

    def override_get_db() -> Generator[Session, None, None]:
        yield session

    from app.main import app

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app, raise_server_exceptions=False)
    student_token, _ = create_access_token(subject=student.id, role=UserRole.STUDENT)
    coordinator_token, _ = create_access_token(
        subject=coordinator.id, role=UserRole.SPORTS_COORDINATOR
    )
    inactive_coordinator_token, _ = create_access_token(
        subject=inactive_coordinator.id, role=UserRole.SPORTS_COORDINATOR
    )
    unverified_coordinator_token, _ = create_access_token(
        subject=unverified_coordinator.id, role=UserRole.SPORTS_COORDINATOR
    )
    other_student_token, _ = create_access_token(
        subject=other_student.id, role=UserRole.STUDENT
    )
    administrator_token, _ = create_access_token(
        subject=administrator.id, role=UserRole.ADMINISTRATOR
    )
    inactive_token, _ = create_access_token(
        subject=inactive_student.id, role=UserRole.STUDENT
    )
    unverified_token, _ = create_access_token(
        subject=unverified_student.id, role=UserRole.STUDENT
    )
    try:
        yield {
            "client": client,
            "engine": engine,
            "session": session,
            "student": student,
            "coordinator": coordinator,
            "other_student": other_student,
            "administrator": administrator,
            "sport": sport,
            "format": game_format,
            "inactive_format": inactive_format,
            "inactive_sport_format": inactive_sport_format,
            "student_headers": {"Authorization": f"Bearer {student_token}"},
            "coordinator_headers": {"Authorization": f"Bearer {coordinator_token}"},
            "inactive_coordinator_headers": {
                "Authorization": f"Bearer {inactive_coordinator_token}"
            },
            "unverified_coordinator_headers": {
                "Authorization": f"Bearer {unverified_coordinator_token}"
            },
            "other_student_headers": {"Authorization": f"Bearer {other_student_token}"},
            "administrator_headers": {"Authorization": f"Bearer {administrator_token}"},
            "inactive_headers": {"Authorization": f"Bearer {inactive_token}"},
            "unverified_headers": {"Authorization": f"Bearer {unverified_token}"},
        }
    finally:
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _payload(game_format_id: str, *, start: datetime | None = None, target: int = 4) -> dict:
    return {
        "game_format_id": game_format_id,
        "scheduled_start_at": (start or (FIXED_NOW + timedelta(hours=5))).isoformat(),
        "target_player_count": target,
    }


def _create(env: dict, *, game_format_id: str | None = None, **overrides):
    body = _payload(game_format_id or env["format"].id, **overrides)
    return env["client"].post(
        "/api/v1/games", json=body, headers=env["student_headers"]
    )


def _seed_confirmed_game(
    env: dict,
    *,
    creator: User | None = None,
    status: GameStatus = GameStatus.CONFIRMED,
    scheduled_start: datetime | None = None,
) -> Game:
    creator = creator or env["student"]
    game = Game(
        creator=creator,
        game_format=env["format"],
        scheduled_start_at=scheduled_start or FIXED_NOW + timedelta(hours=6),
        venue_description=env["sport"].venue_description,
        target_player_count=4,
        minimum_player_count=2,
        status=status,
        created_at=FIXED_NOW,
        updated_at=FIXED_NOW,
    )
    participant = GameParticipant(
        game=game,
        user=creator,
        status=ParticipantStatus.CONFIRMED,
        created_at=FIXED_NOW,
        updated_at=FIXED_NOW,
    )
    created_event = GameLifecycleEvent(
        game=game,
        actor=creator,
        event_type="GAME_CREATED",
        to_status=GameStatus.CONFIRMED,
        occurred_at=FIXED_NOW,
    )
    env["session"].add_all((game, participant, created_event))
    env["session"].commit()
    return game


def _cancel_creator(env: dict, game: Game, *, reason: str | None = None):
    kwargs = {} if reason is None else {"json": {"reason": reason}}
    return env["client"].post(
        f"/api/v1/games/{game.id}/cancel",
        headers=env["student_headers"],
        **kwargs,
    )


def _cancel_coordinator(env: dict, game: Game, *, reason: str | None = "Emergency"):
    body = {} if reason is None else {"reason": reason}
    return env["client"].post(
        f"/api/v1/games/{game.id}/coordinator-cancel",
        json=body,
        headers=env["coordinator_headers"],
    )


def test_create_game_is_atomic_and_creates_creator_seat_and_event(games_env: dict) -> None:
    env = games_env
    response = _create(env)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["minimum_player_count"] == 2
    assert body["target_player_count"] == 4
    assert body["confirmed_player_count"] == 1
    assert body["is_creator"] is True
    assert body["venue_description"] == env["sport"].venue_description
    assert body["scheduled_start_at"].endswith("Z")
    assert "creator_id" not in body and "participants" not in body
    assert "actor_user_id" not in body and "password_hash" not in body

    game = env["session"].get(Game, body["id"])
    assert game is not None
    assert game.creator_id == env["student"].id
    assert game.minimum_player_count == env["format"].min_players
    participants = env["session"].scalars(
        select(GameParticipant).where(GameParticipant.game_id == game.id)
    ).all()
    events = env["session"].scalars(
        select(GameLifecycleEvent).where(GameLifecycleEvent.game_id == game.id)
    ).all()
    assert len(participants) == 1
    assert participants[0].user_id == env["student"].id
    assert participants[0].status is ParticipantStatus.CONFIRMED
    assert len(events) == 1
    assert events[0].event_type == "GAME_CREATED"
    assert events[0].actor_user_id == env["student"].id
    assert events[0].to_status is GameStatus.CONFIRMED


def test_create_rejects_missing_inactive_format_or_sport(games_env: dict) -> None:
    env = games_env
    missing = _create(env, game_format_id="00000000-0000-0000-0000-000000000001")
    inactive = _create(env, game_format_id=env["inactive_format"].id)
    inactive_sport = _create(env, game_format_id=env["inactive_sport_format"].id)
    assert [missing.status_code, inactive.status_code, inactive_sport.status_code] == [404, 404, 404]


@pytest.mark.parametrize("target", [2, 6])
def test_create_accepts_inclusive_format_target_boundaries(games_env: dict, target: int) -> None:
    response = _create(games_env, target=target)
    assert response.status_code == 201, response.text


@pytest.mark.parametrize("target", [1, 7])
def test_create_rejects_target_outside_format_range(games_env: dict, target: int) -> None:
    response = _create(games_env, target=target)
    assert response.status_code == 422


def test_create_rejects_extra_fields_and_naive_timestamp(games_env: dict) -> None:
    env = games_env
    extra = _payload(env["format"].id)
    extra["creator_id"] = env["student"].id
    assert env["client"].post(
        "/api/v1/games", json=extra, headers=env["student_headers"]
    ).status_code == 422
    naive = _payload(env["format"].id)
    naive["scheduled_start_at"] = "2026-12-12T09:00:00"
    assert env["client"].post(
        "/api/v1/games", json=naive, headers=env["student_headers"]
    ).status_code == 422


@pytest.mark.parametrize(
    "offset",
    [timedelta(hours=4), timedelta(hours=4, microseconds=0) - timedelta(microseconds=1)],
)
def test_create_requires_start_strictly_more_than_four_hours(games_env: dict, offset: timedelta) -> None:
    response = _create(games_env, start=FIXED_NOW + offset)
    assert response.status_code == 422


def test_create_accepts_start_just_over_four_hours(games_env: dict) -> None:
    response = _create(
        games_env,
        start=FIXED_NOW + timedelta(hours=4, microseconds=1),
    )
    assert response.status_code == 201, response.text


@pytest.mark.parametrize("days", [0, 4])
def test_create_accepts_today_and_fourth_campus_date(games_env: dict, days: int) -> None:
    start = FIXED_NOW + timedelta(days=days, hours=6)
    assert _create(games_env, start=start).status_code == 201


def test_create_rejects_fifth_campus_date(games_env: dict) -> None:
    response = _create(games_env, start=FIXED_NOW + timedelta(days=5, hours=6))
    assert response.status_code == 422


def test_create_rejects_unauthenticated_and_nonstudent(games_env: dict) -> None:
    env = games_env
    assert env["client"].post("/api/v1/games", json=_payload(env["format"].id)).status_code == 401
    response = env["client"].post(
        "/api/v1/games", json=_payload(env["format"].id), headers=env["coordinator_headers"]
    )
    assert response.status_code == 403
    assert env["client"].post(
        "/api/v1/games", json=_payload(env["format"].id), headers=env["inactive_headers"]
    ).status_code == 403
    assert env["client"].post(
        "/api/v1/games", json=_payload(env["format"].id), headers=env["unverified_headers"]
    ).status_code == 403


def test_third_active_owned_game_conflicts_but_terminal_games_do_not_count(games_env: dict) -> None:
    env = games_env
    for index in range(2):
        response = _create(env, start=FIXED_NOW + timedelta(hours=5 + index))
        assert response.status_code == 201
    assert _create(env, start=FIXED_NOW + timedelta(hours=8)).status_code == 409


def test_terminal_owned_games_do_not_count_toward_active_limit(games_env: dict) -> None:
    env = games_env
    terminal = Game(
        creator_id=env["student"].id,
        game_format_id=env["format"].id,
        scheduled_start_at=FIXED_NOW + timedelta(hours=5),
        venue_description=env["sport"].venue_description,
        target_player_count=4,
        minimum_player_count=2,
        status=GameStatus.CANCELLED,
    )
    env["session"].add(terminal)
    env["session"].commit()
    assert _create(env, start=FIXED_NOW + timedelta(hours=6)).status_code == 201


def test_read_endpoints_auth_filters_pagination_and_privacy(games_env: dict) -> None:
    env = games_env
    first = _create(env, start=FIXED_NOW + timedelta(hours=5)).json()
    second = _create(env, start=FIXED_NOW + timedelta(hours=6)).json()
    assert env["client"].get("/api/v1/games").status_code == 401

    read_statements: list[str] = []

    def record_read(_connection, _cursor, statement, _parameters, _context, _executemany) -> None:
        if statement.lstrip().upper().startswith("SELECT"):
            read_statements.append(statement)

    event.listen(env["engine"], "before_cursor_execute", record_read)
    first_page = env["client"].get(
        "/api/v1/games?limit=1", headers=env["coordinator_headers"]
    )
    event.remove(env["engine"], "before_cursor_execute", record_read)
    # One user lookup for authentication and one joined/count query for the page.
    assert len(read_statements) == 2
    assert first_page.status_code == 200
    data = first_page.json()
    assert [item["id"] for item in data["items"]] == [first["id"]]
    assert data["next_cursor"]
    assert "total" not in data
    assert "creator_id" not in data["items"][0]
    assert "participants" not in data["items"][0]
    assert "actor_user_id" not in data["items"][0]
    assert "password_hash" not in data["items"][0]
    next_page = env["client"].get(
        f"/api/v1/games?limit=1&cursor={data['next_cursor']}",
        headers=env["coordinator_headers"],
    )
    assert [item["id"] for item in next_page.json()["items"]] == [second["id"]]
    assert next_page.json()["next_cursor"] is None

    detail = env["client"].get(
        f"/api/v1/games/{first['id']}", headers=env["coordinator_headers"]
    )
    assert detail.status_code == 200
    assert detail.json()["is_creator"] is False
    assert env["client"].get(
        "/api/v1/games/00000000-0000-0000-0000-000000000099",
        headers=env["student_headers"],
    ).status_code == 404
    assert env["client"].get(
        "/api/v1/games?cursor=not-a-cursor", headers=env["student_headers"]
    ).status_code == 422
    assert env["client"].get(
        f"/api/v1/games?sport_id={env['sport'].id}", headers=env["student_headers"]
    ).json()["items"]
    assert env["client"].get(
        "/api/v1/games?status=COMPLETED", headers=env["student_headers"]
    ).status_code == 200


def test_failed_commit_rolls_back_all_creation_records(games_env: dict, monkeypatch) -> None:
    env = games_env
    original_commit = env["session"].commit

    def fail_commit() -> None:
        raise RuntimeError("simulated commit failure")

    monkeypatch.setattr(env["session"], "commit", fail_commit)
    response = _create(env)
    monkeypatch.setattr(env["session"], "commit", original_commit)
    assert response.status_code == 500
    assert env["session"].scalars(select(Game)).all() == []
    assert env["session"].scalars(select(GameParticipant)).all() == []
    assert env["session"].scalars(select(GameLifecycleEvent)).all() == []


def test_creator_cancellation_records_event_and_one_penalty(games_env: dict) -> None:
    env = games_env
    game = _seed_confirmed_game(
        env, scheduled_start=FIXED_NOW + timedelta(hours=5)
    )

    response = _cancel_creator(env, game, reason="  schedule conflict  ")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == GameStatus.CANCELLED.value
    env["session"].expire_all()
    persisted_game = env["session"].get(Game, game.id)
    assert persisted_game is not None and persisted_game.status is GameStatus.CANCELLED
    cancellation_events = env["session"].scalars(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
        )
    ).all()
    penalties = env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all()
    assert len(cancellation_events) == 1
    audit = cancellation_events[0]
    assert audit.actor_user_id == env["student"].id
    assert audit.from_status is GameStatus.CONFIRMED
    assert audit.to_status is GameStatus.CANCELLED
    assert audit.reason == "schedule conflict"
    assert audit.occurred_at == FIXED_NOW
    assert len(penalties) == 1
    assert penalties[0].user_id == env["student"].id
    assert penalties[0].source_event_id == audit.id
    assert penalties[0].points_delta == 1
    assert penalties[0].created_at == FIXED_NOW


@pytest.mark.parametrize(
    ("remaining", "expected_points"),
    [
        (timedelta(hours=4, microseconds=1), 1),
        (timedelta(hours=4), 2),
        (timedelta(hours=3, minutes=59), 2),
    ],
)
def test_creator_penalty_four_hour_boundaries(
    games_env: dict, remaining: timedelta, expected_points: int
) -> None:
    env = games_env
    game = _seed_confirmed_game(env, scheduled_start=FIXED_NOW + remaining)
    response = _cancel_creator(env, game)
    assert response.status_code == 200, response.text
    penalty = env["session"].scalar(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    )
    assert penalty is not None and penalty.points_delta == expected_points


def test_creator_cancellation_accepts_absent_reason(games_env: dict) -> None:
    env = games_env
    game = _seed_confirmed_game(env, scheduled_start=FIXED_NOW + timedelta(hours=4))
    response = _cancel_creator(env, game)
    assert response.status_code == 200
    event_record = env["session"].scalar(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
        )
    )
    assert event_record is not None and event_record.reason is None
    penalty = env["session"].scalar(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    )
    assert penalty is not None and penalty.points_delta == 2


@pytest.mark.parametrize("start_offset", [timedelta(0), -timedelta(microseconds=1)])
def test_creator_cannot_cancel_at_or_after_scheduled_start(
    games_env: dict, start_offset: timedelta
) -> None:
    env = games_env
    game = _seed_confirmed_game(env, scheduled_start=FIXED_NOW + start_offset)
    response = _cancel_creator(env, game)
    assert response.status_code == 409
    env["session"].expire_all()
    assert env["session"].get(Game, game.id).status is GameStatus.CONFIRMED
    assert env["session"].scalars(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
        )
    ).all() == []
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []


@pytest.mark.parametrize(
    "game_status",
    [
        GameStatus.IN_PROGRESS,
        GameStatus.COMPLETED,
        GameStatus.CANCELLED,
        GameStatus.CLOSED,
        GameStatus.ENDED_EARLY,
    ],
)
def test_creator_cancellation_rejects_nonconfirmed_games(
    games_env: dict, game_status: GameStatus
) -> None:
    env = games_env
    game = _seed_confirmed_game(env, status=game_status)
    response = _cancel_creator(env, game)
    assert response.status_code == 409
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []
    assert env["session"].scalars(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
        )
    ).all() == []


def test_creator_cancellation_authentication_and_ownership(games_env: dict) -> None:
    env = games_env
    game = _seed_confirmed_game(env)
    path = f"/api/v1/games/{game.id}/cancel"
    assert env["client"].post(path).status_code == 401
    for headers in (
        env["other_student_headers"],
        env["coordinator_headers"],
        env["administrator_headers"],
        env["inactive_headers"],
        env["unverified_headers"],
    ):
        assert env["client"].post(path, headers=headers).status_code == 403
    assert env["client"].post(
        "/api/v1/games/00000000-0000-0000-0000-000000000099/cancel",
        headers=env["student_headers"],
    ).status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"reason": "   "},
        {"reason": "x" * 1001},
        {"actor_user_id": "forged"},
        {"points_delta": 2},
        {"cancelled_at": FIXED_NOW.isoformat()},
        {"status": "CANCELLED"},
    ],
)
def test_creator_cancellation_rejects_invalid_reason_and_client_control_fields(
    games_env: dict, body: dict
) -> None:
    env = games_env
    game = _seed_confirmed_game(env)
    response = env["client"].post(
        f"/api/v1/games/{game.id}/cancel", json=body, headers=env["student_headers"]
    )
    assert response.status_code == 422
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []


def test_creator_cancellation_reason_trim_and_maximum(games_env: dict) -> None:
    env = games_env
    accepted_game = _seed_confirmed_game(env)
    response = _cancel_creator(env, accepted_game, reason=f"  {'x' * 1000}  ")
    assert response.status_code == 200
    audit = env["session"].scalar(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == accepted_game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
        )
    )
    assert audit is not None and audit.reason == "x" * 1000


def test_repeated_creator_cancellation_has_no_duplicate_side_effects(games_env: dict) -> None:
    env = games_env
    game = _seed_confirmed_game(env)
    assert _cancel_creator(env, game).status_code == 200
    assert _cancel_creator(env, game).status_code == 409
    assert len(
        env["session"].scalars(
            select(GameLifecycleEvent).where(
                GameLifecycleEvent.game_id == game.id,
                GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
            )
        ).all()
    ) == 1
    assert len(
        env["session"].scalars(
            select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
        ).all()
    ) == 1


def test_coordinator_cancellation_accepts_past_confirmed_game_without_penalty(
    games_env: dict,
) -> None:
    env = games_env
    game = _seed_confirmed_game(
        env, scheduled_start=FIXED_NOW - timedelta(hours=1)
    )
    response = _cancel_coordinator(env, game, reason="  campus emergency  ")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == GameStatus.CANCELLED.value
    event_record = env["session"].scalar(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_COORDINATOR",
        )
    )
    assert event_record is not None
    assert event_record.actor_user_id == env["coordinator"].id
    assert event_record.from_status is GameStatus.CONFIRMED
    assert event_record.to_status is GameStatus.CANCELLED
    assert event_record.reason == "campus emergency"
    assert event_record.occurred_at == FIXED_NOW
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []


@pytest.mark.parametrize("body", [None, {}, {"reason": ""}, {"reason": "  "}, {"reason": "x" * 1001}])
def test_coordinator_requires_trimmed_nonblank_reason(games_env: dict, body: dict | None) -> None:
    env = games_env
    game = _seed_confirmed_game(env)
    kwargs = {} if body is None else {"json": body}
    response = env["client"].post(
        f"/api/v1/games/{game.id}/coordinator-cancel",
        headers=env["coordinator_headers"],
        **kwargs,
    )
    assert response.status_code == 422
    assert env["session"].scalars(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_COORDINATOR",
        )
    ).all() == []
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []


def test_coordinator_rejects_client_control_fields(games_env: dict) -> None:
    env = games_env
    game = _seed_confirmed_game(env)
    response = env["client"].post(
        f"/api/v1/games/{game.id}/coordinator-cancel",
        json={
            "reason": "emergency",
            "actor_user_id": env["student"].id,
            "points_delta": 2,
            "status": "CANCELLED",
            "occurred_at": FIXED_NOW.isoformat(),
        },
        headers=env["coordinator_headers"],
    )
    assert response.status_code == 422
    assert env["session"].scalars(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_COORDINATOR",
        )
    ).all() == []


def test_coordinator_reason_is_trimmed_and_accepts_maximum(games_env: dict) -> None:
    env = games_env
    game = _seed_confirmed_game(env)
    response = _cancel_coordinator(env, game, reason=f"  {'r' * 1000}  ")
    assert response.status_code == 200
    event_record = env["session"].scalar(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_COORDINATOR",
        )
    )
    assert event_record is not None and event_record.reason == "r" * 1000
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []


def test_coordinator_authorization_and_repeated_cancellation(games_env: dict) -> None:
    env = games_env
    game = _seed_confirmed_game(env)
    path = f"/api/v1/games/{game.id}/coordinator-cancel"
    assert env["client"].post(path, json={"reason": "Emergency"}).status_code == 401
    for headers in (
        env["student_headers"],
        env["administrator_headers"],
        env["inactive_coordinator_headers"],
        env["unverified_coordinator_headers"],
    ):
        assert env["client"].post(
            path, json={"reason": "Emergency"}, headers=headers
        ).status_code == 403
    assert _cancel_coordinator(env, game).status_code == 200
    assert _cancel_coordinator(env, game).status_code == 409
    assert len(
        env["session"].scalars(
            select(GameLifecycleEvent).where(
                GameLifecycleEvent.game_id == game.id,
                GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_COORDINATOR",
            )
        ).all()
    ) == 1
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []


@pytest.mark.parametrize(
    "game_status",
    [
        GameStatus.IN_PROGRESS,
        GameStatus.COMPLETED,
        GameStatus.CANCELLED,
        GameStatus.CLOSED,
        GameStatus.ENDED_EARLY,
    ],
)
def test_coordinator_cancellation_rejects_nonconfirmed_games(
    games_env: dict, game_status: GameStatus
) -> None:
    env = games_env
    game = _seed_confirmed_game(
        env, status=game_status, scheduled_start=FIXED_NOW - timedelta(hours=1)
    )
    assert _cancel_coordinator(env, game).status_code == 409
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []
    assert env["session"].scalars(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_COORDINATOR",
        )
    ).all() == []


def test_cancellation_event_failure_rolls_back_status(games_env: dict) -> None:
    env = games_env
    game = _seed_confirmed_game(env)
    env["session"].execute(
        text(
            "CREATE TRIGGER fail_creator_cancel_event BEFORE INSERT ON game_lifecycle_events "
            "WHEN NEW.event_type = 'GAME_CANCELLED_BY_CREATOR' "
            "BEGIN SELECT RAISE(ABORT, 'injected event failure'); END"
        )
    )
    env["session"].commit()

    response = _cancel_creator(env, game)

    assert response.status_code == 500
    env["session"].expire_all()
    assert env["session"].get(Game, game.id).status is GameStatus.CONFIRMED
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []
    assert env["session"].scalars(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
        )
    ).all() == []


def test_penalty_flush_failure_rolls_back_status_and_event(games_env: dict) -> None:
    env = games_env
    game = _seed_confirmed_game(env)
    env["session"].execute(
        text(
            "CREATE TRIGGER fail_penalty_insert BEFORE INSERT ON game_penalty_ledger "
            "BEGIN SELECT RAISE(ABORT, 'injected penalty failure'); END"
        )
    )
    env["session"].commit()

    response = _cancel_creator(env, game)

    assert response.status_code == 500
    env["session"].expire_all()
    assert env["session"].get(Game, game.id).status is GameStatus.CONFIRMED
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []
    assert env["session"].scalars(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
        )
    ).all() == []


def test_commit_failure_rolls_back_status_event_and_penalty(
    games_env: dict,
) -> None:
    env = games_env
    game = _seed_confirmed_game(env)

    def fail_before_commit(_session) -> None:
        raise RuntimeError("injected commit failure")

    event.listen(env["session"], "before_commit", fail_before_commit)
    try:
        response = _cancel_creator(env, game)
    finally:
        event.remove(env["session"], "before_commit", fail_before_commit)

    assert response.status_code == 500
    env["session"].expire_all()
    assert env["session"].get(Game, game.id).status is GameStatus.CONFIRMED
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []
    assert env["session"].scalars(
        select(GameLifecycleEvent).where(
            GameLifecycleEvent.game_id == game.id,
            GameLifecycleEvent.event_type == "GAME_CANCELLED_BY_CREATOR",
        )
    ).all() == []


@pytest.mark.parametrize("error_code", [1205, 1213])
def test_mysql_lock_timeout_and_deadlock_return_retryable_503(
    games_env: dict, monkeypatch: pytest.MonkeyPatch, error_code: int
) -> None:
    env = games_env
    game = _seed_confirmed_game(env)

    def raise_lock_error(_self, _game_id: str) -> Game | None:
        raise OperationalError("SELECT ... FOR UPDATE", {}, Exception(error_code, "internal driver text"))

    monkeypatch.setattr(
        "app.services.game_service.GameRepository.get_by_id_for_update",
        raise_lock_error,
    )
    response = _cancel_creator(env, game)
    assert response.status_code == 503
    assert "internal driver text" not in response.text
    env["session"].expire_all()
    assert env["session"].get(Game, game.id).status is GameStatus.CONFIRMED
    assert env["session"].scalars(
        select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == game.id)
    ).all() == []


def test_creation_deadlock_is_rolled_back_and_returns_retryable_503(
    games_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = games_env

    def raise_deadlock(_self, _creator_id: str) -> list[str]:
        raise OperationalError("SELECT ... FOR UPDATE", {}, Exception(1213, "driver detail"))

    monkeypatch.setattr(
        "app.services.game_service.GameRepository.lock_active_owned_games",
        raise_deadlock,
    )
    response = _create(env)
    assert response.status_code == 503
    assert "driver detail" not in response.text
    assert env["session"].scalars(select(Game)).all() == []

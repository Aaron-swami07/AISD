"""Isolated in-memory tests only. No MySQL connections, migrations or emails."""
from datetime import datetime, timedelta, timezone, time
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from pydantic import ValidationError

from app.api.v1.attendance import get_attendance_service
from app.core.config import settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import engine as application_engine, get_db
from app.main import create_app
from app.models.attendance import AttendanceCheckin, NoShowReport, NoShowStatement, NoShowResponse, NoShowDecision
from app.models.enums import CollegeTimeSlotStatus, GameStatus, ParticipantStatus, SportCategory, UserRole
from app.models.game import Game, GameParticipant, GameLifecycleEvent
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.game_slot import CollegeTimeSlot
from app.models.notifications import Notification, NotificationDelivery
from app.models.sport import GameFormat, Sport
from app.models.user import User
from app.schemas.attendance import AttendanceCommand, EvidenceCommand, NoShowReportCommand, NoShowDecisionCommand
from app.services.attendance import AttendanceService, AttendanceUnavailable, AttendanceForbidden, AttendanceConflict, AttendanceNotFound
from app.services.notifications import stage_game_events
from app.services.restrictions import RestrictionService, RestrictionUnavailable


@pytest.fixture
def env(monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    @event.listens_for(engine, "connect")
    def sqlite_keys(dbapi, record):
        dbapi.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    db = factory()
    clock = [datetime(2026, 12, 14, 8, 45, tzinfo=timezone.utc)]
    class IsolatedAttendance(AttendanceService):
        def require_activation(self):
            pass  # Test-only injected service; production gate remains closed.
        def now(self):
            return clock[0]
    service = IsolatedAttendance(db)
    def forbidden(*args, **kwargs):
        raise RuntimeError("Real database/email access forbidden in isolated tests")
    event.listen(application_engine, "do_connect", forbidden)
    monkeypatch.setattr("smtplib.SMTP", forbidden)
    monkeypatch.setattr("smtplib.SMTP_SSL", forbidden)
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "isolated-attendance-test-secret-only-at-least-32-bytes")
    users = {}
    for name, role in (("owner", UserRole.STUDENT), ("target", UserRole.STUDENT), ("witness", UserRole.STUDENT), ("coordinator", UserRole.SPORTS_COORDINATOR), ("admin", UserRole.ADMINISTRATOR)):
        row = User(id=str(uuid4()), full_name=name, email=name+"@example.test", password_hash="not-a-login-fixture", role=role, is_active=True, is_email_verified=True)
        db.add(row)
        users[name] = row
    sport = Sport(name="Isolated sport", category=SportCategory.OUTDOOR, venue_description="Fixture")
    db.add(sport)
    db.flush()
    format = GameFormat(sport_id=sport.id, name="Isolated format", min_players=2, max_players=8)
    slot = CollegeTimeSlot(slot_code="20261214_1400", campus_date=clock[0].date(), start_time=time(14), end_time=time(15), status=CollegeTimeSlotStatus.AVAILABLE)
    db.add_all([format, slot])
    db.flush()
    game = Game(creator_id=users["owner"].id, game_format_id=format.id, scheduled_start_at=clock[0]-timedelta(minutes=15), actual_end_at=clock[0]+timedelta(minutes=45), starting_slot_id=slot.id, extension_minutes=0, booked_slot_count=1, minimum_player_count=2, target_player_count=8, status=GameStatus.IN_PROGRESS)
    db.add(game)
    db.flush()
    members = {}
    for name in ("owner", "target", "witness", "coordinator"):
        member = GameParticipant(game_id=game.id, user_id=users[name].id, status=ParticipantStatus.CONFIRMED)
        members[name] = member
        db.add(member)
    db.commit()
    application = create_app()
    def database():
        try:
            yield db
        except Exception:
            db.rollback()
            raise
    application.dependency_overrides[get_db] = database
    application.dependency_overrides[get_attendance_service] = lambda: service
    with TestClient(application) as client:
        yield SimpleNamespace(db=db, service=service, clock=clock, users=users, members=members, game=game, client=client, application=application)
    application.dependency_overrides.clear()
    db.close()
    engine.dispose()
    event.remove(application_engine, "do_connect", forbidden)


def payload(**values):
    return {"request_id": uuid4(), **values}


def act(e, action, actor="owner", report=None, **values):
    schema = {"checkin": AttendanceCommand, "report": NoShowReportCommand, "statement": EvidenceCommand, "response": EvidenceCommand, "decision": NoShowDecisionCommand}[action]
    if action == "report":
        values.setdefault("participant_id", UUID(e.members["target"].id))
    if action in ("report", "statement", "response"):
        values.setdefault("statement", "Observed statement")
    return e.service.execute(action=action, actor_id=e.users[actor].id, game_id=e.game.id if report is None else None, report_id=report, command=schema(**payload(**values)))


def headers(e, name):
    user = e.users[name]
    token, _ = create_access_token(subject=user.id, role=user.role)
    return {"Authorization": "Bearer " + token}


def count(e, model):
    return e.db.scalar(select(func.count()).select_from(model))


def test_checkin_records_present_and_no_penalty(env):
    result = act(env, "checkin")
    assert result["participant_id"] == env.members["owner"].id
    own = env.service.attendance(game_id=env.game.id, actor_id=env.users["owner"].id)
    assert own["records"][0]["state"] == "PRESENT" and not own["can_check_in"]
    assert count(env, GamePenaltyLedgerEntry) == 0


@pytest.mark.parametrize("boundary,allowed", [("before", False), ("start", True), ("end", False)])
def test_checkin_boundaries(env, boundary, allowed):
    env.clock[0] = {"before": env.game.scheduled_start_at-timedelta(microseconds=1), "start": env.game.scheduled_start_at, "end": env.game.actual_end_at}[boundary]
    if allowed:
        act(env, "checkin")
    else:
        with pytest.raises(AttendanceConflict):
            act(env, "checkin")


@pytest.mark.parametrize("kind", ["left", "outsider", "cancelled", "legacy"])
def test_checkin_eligibility(env, kind):
    if kind == "left":
        env.members["owner"].status = ParticipantStatus.LEFT
    elif kind == "cancelled":
        env.game.status = GameStatus.CANCELLED
    elif kind == "legacy":
        env.game.actual_end_at = env.game.starting_slot_id = env.game.extension_minutes = env.game.booked_slot_count = None
    env.db.commit()
    with pytest.raises((AttendanceForbidden, AttendanceConflict)):
        act(env, "checkin", actor="admin" if kind == "outsider" else "owner")


def test_reporting_needs_no_prior_checkin(env):
    report = act(env, "report")
    assert count(env, AttendanceCheckin) == 0
    assert report["dispute_deadline"] == env.clock[0] + timedelta(hours=24)
    assert env.service.attendance(game_id=env.game.id, actor_id=env.users["target"].id)["records"][0]["state"] == "NO_SHOW_REPORTED"


def test_checkin_is_preserved_as_contradictory_evidence(env):
    act(env, "checkin", actor="target")
    report = act(env, "report")
    assert count(env, AttendanceCheckin) == 1
    assert env.service.case(report_id=report["id"], actor_id=env.users["target"].id)["stage"] == "AWAITING_RESPONSE"


@pytest.mark.parametrize("kind", ["self", "left_target", "outsider", "before_start", "duplicate"])
def test_report_rejections(env, kind):
    values = {}
    if kind == "self":
        values["participant_id"] = UUID(env.members["owner"].id)
    elif kind == "left_target":
        env.members["target"].status = ParticipantStatus.LEFT
        env.db.commit()
    elif kind == "before_start":
        env.clock[0] = env.game.scheduled_start_at-timedelta(microseconds=1)
    elif kind == "duplicate":
        act(env, "report")
    with pytest.raises((AttendanceConflict, AttendanceForbidden)):
        act(env, "report", actor="admin" if kind == "outsider" else "owner", **values)


def test_request_replay_has_one_fact_audit_and_notification(env):
    command = AttendanceCommand(**payload())
    first = env.service.execute(action="checkin", actor_id=env.users["owner"].id, game_id=env.game.id, command=command)
    second = env.service.execute(action="checkin", actor_id=env.users["owner"].id, game_id=env.game.id, command=command)
    assert first == second
    assert count(env, AttendanceCheckin) == count(env, GameLifecycleEvent) == count(env, Notification) == count(env, NotificationDelivery) == 1


def test_reused_request_id_different_body_conflicts(env):
    command = NoShowReportCommand(**payload(participant_id=UUID(env.members["target"].id), statement="First"))
    env.service.execute(action="report", actor_id=env.users["owner"].id, game_id=env.game.id, command=command)
    changed = command.model_copy(update={"statement": "Changed"})
    with pytest.raises(AttendanceConflict):
        env.service.execute(action="report", actor_id=env.users["owner"].id, game_id=env.game.id, command=changed)
    assert count(env, NoShowReport) == 1


def test_response_does_not_open_early_review(env):
    report = act(env, "report")
    act(env, "response", actor="target", report=report["id"])
    assert not env.service.cases(actor_id=env.users["coordinator"].id, coordinator=True)["items"]
    with pytest.raises(AttendanceConflict):
        act(env, "decision", actor="coordinator", report=report["id"], outcome="CONFIRMED", reason="Too early")


@pytest.mark.parametrize("responded", [False, True])
@pytest.mark.parametrize("outcome", ["CONFIRMED", "OVERTURNED"])
def test_after_24h_both_case_types_need_manual_review_without_points(env, responded, outcome):
    report = act(env, "report")
    if responded:
        act(env, "response", actor="target", report=report["id"])
    env.clock[0] = report["dispute_deadline"]
    assert count(env, NoShowDecision) == count(env, GamePenaltyLedgerEntry) == 0
    queue = env.service.cases(actor_id=env.users["coordinator"].id, coordinator=True)
    assert queue["items"][0]["can_review"]
    act(env, "decision", actor="coordinator", report=report["id"], outcome=outcome, reason="Reviewed all evidence")
    assert count(env, GamePenaltyLedgerEntry) == 0
    assert env.service.attendance(game_id=env.game.id, actor_id=env.users["target"].id)["records"][0]["state"] == "NO_SHOW_"+outcome
    with pytest.raises(AttendanceConflict):
        act(env, "decision", actor="coordinator", report=report["id"], outcome=outcome, reason="Again")


def test_response_exact_deadline_and_target_only(env):
    report = act(env, "report")
    with pytest.raises(AttendanceForbidden):
        act(env, "response", actor="owner", report=report["id"])
    env.clock[0] = report["dispute_deadline"]
    with pytest.raises(AttendanceConflict):
        act(env, "response", actor="target", report=report["id"])


def test_witness_once_and_private_evidence_redaction(env):
    report = act(env, "report", evidence="Reporter private evidence")
    act(env, "statement", actor="witness", report=report["id"], evidence="Own evidence")
    act(env, "response", actor="target", report=report["id"], evidence="Target private evidence")
    view = env.service.case(report_id=report["id"], actor_id=env.users["witness"].id)
    assert "evidence" not in view and view["response"] is None
    assert len(view["statements"]) == 1 and view["statements"][0]["evidence"] == "Own evidence"
    with pytest.raises(AttendanceConflict):
        act(env, "statement", actor="witness", report=report["id"])
    with pytest.raises(AttendanceNotFound):
        env.service.case(report_id=report["id"], actor_id=env.users["admin"].id)


@pytest.mark.parametrize("involvement", ["reporter", "target", "witness"])
def test_coordinator_recusal(env, involvement):
    if involvement == "reporter":
        report = act(env, "report", actor="coordinator")
    elif involvement == "target":
        report = act(env, "report", participant_id=UUID(env.members["coordinator"].id))
    else:
        report = act(env, "report")
        act(env, "statement", actor="coordinator", report=report["id"])
    env.clock[0] = report["dispute_deadline"]
    with pytest.raises(AttendanceForbidden):
        act(env, "decision", actor="coordinator", report=report["id"], outcome="CONFIRMED", reason="Involved")


def test_broadcaster_does_not_leak_case_events(env):
    report = act(env, "report")
    original = list(env.db.scalars(select(Notification.id)))
    stage_game_events(env.db, env.game, env.clock[0]-timedelta(seconds=1), env.clock[0])
    env.db.commit()
    assert list(env.db.scalars(select(Notification.id))) == original
    recipients = set(env.db.scalars(select(Notification.user_id)))
    assert recipients == {env.users["owner"].id, env.users["target"].id}
    assert all(d.status == "PENDING" and d.attempt_count == 0 for d in env.db.scalars(select(NotificationDelivery)))


def test_stage_failure_rolls_back_fact_audit_and_outbox(env, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("Injected staging failure")
    monkeypatch.setattr("app.services.attendance.stage", broken)
    with pytest.raises(RuntimeError, match="Injected"):
        act(env, "report")
    assert count(env, NoShowReport) == count(env, GameLifecycleEvent) == count(env, Notification) == 0


@pytest.mark.parametrize("model", [AttendanceCheckin, NoShowReport, NoShowStatement, NoShowResponse, NoShowDecision])
def test_facts_immutable(env, model):
    act(env, "checkin")
    report = act(env, "report")
    act(env, "statement", actor="witness", report=report["id"])
    act(env, "response", actor="target", report=report["id"])
    env.clock[0] = report["dispute_deadline"]
    act(env, "decision", actor="coordinator", report=report["id"], outcome="OVERTURNED", reason="Reviewed")
    row = env.db.scalar(select(model))
    row.payload_hash = "changed"
    with pytest.raises(ValueError, match="immutable"):
        env.db.flush()
    env.db.rollback()
    env.db.delete(env.db.scalar(select(model)))
    with pytest.raises(ValueError, match="immutable"):
        env.db.flush()
    env.db.rollback()


def test_historical_unknown_attendance_is_not_invented(env):
    env.clock[0] = env.game.actual_end_at + timedelta(days=1)
    assert env.service.attendance(game_id=env.game.id, actor_id=env.users["target"].id)["records"][0]["state"] is None
    assert count(env, AttendanceCheckin) == count(env, NoShowReport) == 0


def test_reads_do_not_insert_or_advance_cases(env):
    report = act(env, "report")
    before = [count(env, m) for m in (NoShowReport, GameLifecycleEvent, Notification, NotificationDelivery)]
    env.clock[0] = report["dispute_deadline"]
    for _ in range(2):
        env.service.case(report_id=report["id"], actor_id=env.users["target"].id)
        env.service.cases(actor_id=env.users["coordinator"].id, coordinator=True)
        env.service.attendance(game_id=env.game.id, actor_id=env.users["owner"].id, roster=True)
    assert [count(env, m) for m in (NoShowReport, GameLifecycleEvent, Notification, NotificationDelivery)] == before


def test_http_routes_validation_roles_and_closed_production_gate(env):
    game = env.game.id
    assert env.client.get(f"/api/v1/games/{game}/attendance/me").status_code == 401
    assert env.client.get("/api/v1/coordinator/no-show-reports", headers=headers(env, "admin")).status_code == 403
    assert env.client.post(f"/api/v1/games/{game}/attendance/check-in", json={"request_id": str(uuid4()), "actor_id": env.users["target"].id}, headers=headers(env, "owner")).status_code == 422
    response = env.client.post(f"/api/v1/games/{game}/no-show-reports", json={"request_id": str(uuid4()), "participant_id": env.members["target"].id, "statement": "Observed"}, headers=headers(env, "owner"))
    assert response.status_code == 200
    assert env.client.get("/api/v1/no-show-reports/"+response.json()["id"], headers=headers(env, "target")).status_code == 200
    env.application.dependency_overrides[get_attendance_service] = lambda: AttendanceService(env.db)
    assert env.client.get(f"/api/v1/games/{game}/attendance/me", headers=headers(env, "owner")).status_code == 503
    with pytest.raises(RestrictionUnavailable):
        RestrictionService(env.db).require_activation()


def test_nonblank_bounded_evidence_schema():
    with pytest.raises(ValidationError):
        EvidenceCommand(**payload(statement="   "))
    with pytest.raises(ValidationError):
        EvidenceCommand(**payload(statement="valid", evidence="x"*4001))


@pytest.mark.parametrize("query", ["before_id=00000000-0000-4000-8000-000000000001", "before_at=2026-12-14T10:00:00&before_id=00000000-0000-4000-8000-000000000001"])
def test_case_cursor_validation(env, query):
    response = env.client.get('/api/v1/no-show-reports/me?'+query, headers=headers(env, 'owner'))
    assert response.status_code == 422

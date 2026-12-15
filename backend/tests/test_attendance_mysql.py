"""Prepared MySQL acceptance. Do not execute before migration/write approval.

Collection is read-only. Each fixture verifies revision e70701000001 and the
empty dedicated test DB before writing UUID-scoped records. Existing restriction
and public attendance gates stay closed; only the isolated service is injected.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from datetime import datetime, time, timedelta, timezone
from threading import Barrier
from types import SimpleNamespace
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import String, delete, event, func, inspect, select, text
from sqlalchemy.orm import sessionmaker

from tests.mysql_fixture_cleanup import cleanup_user_children
from app.api.v1.attendance import get_attendance_service
from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import engine as application_engine, get_db
from app.main import create_app
from app.models.attendance import AttendanceCheckin, NoShowReport, NoShowStatement, NoShowResponse, NoShowDecision
from app.models.enums import GameStatus, ParticipantStatus, SportCategory, UserRole
from app.models.game import Game, GameParticipant, GameLifecycleEvent
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.game_slot import CollegeTimeSlot
from app.models.notifications import NotificationDelivery
from app.models.sport import Sport, GameFormat
from app.models.user import User
from app.schemas.attendance import AttendanceCommand, NoShowReportCommand, EvidenceCommand, NoShowDecisionCommand
from app.services.attendance import AttendanceService, AttendanceUnavailable, AttendanceConflict
from app.services.restrictions import RestrictionService, RestrictionUnavailable
from app.utils.datetime import utc_now

pytestmark = pytest.mark.integration
FACTS = (NoShowDecision, NoShowResponse, NoShowStatement, NoShowReport, AttendanceCheckin)


@pytest.fixture
def scenario(test_db_engine, monkeypatch):
    engine = test_db_engine
    assert engine.url.database == 'unisport_ai_test'
    with engine.connect() as connection:
        assert connection.scalar(text('SELECT DATABASE()')) == 'unisport_ai_test'
        revision = connection.scalar(text('SELECT version_num FROM alembic_version'))
        from tests.acceptance_schema import FINAL_TEST_REVISION, verify_test_schema
        assert revision == FINAL_TEST_REVISION, 'Final test schema required; no fixture writes performed'
        verify_test_schema(connection)
        inspector = inspect(connection)
        tables = inspector.get_table_names()
        for model in FACTS:
            table = model.__table__
            assert table.name in tables, 'Migration revision exists but attendance schema is incomplete'
            columns = {c['name']: c for c in inspector.get_columns(table.name)}
            assert set(columns) == set(table.columns.keys())
            for column in table.columns:
                assert columns[column.name]['nullable'] == column.nullable
                reflected_type = columns[column.name]['type'].copy()
                if isinstance(column.type, String):
                    # MySQL reflection spells out the inherited table collation.
                    # Verify it separately instead of treating it as a type change.
                    assert reflected_type.collation == (column.type.collation or table.dialect_options['mysql']['collate'])
                    reflected_type.collation = column.type.collation
                assert reflected_type.compile(dialect=engine.dialect) == column.type.compile(dialect=engine.dialect)
            unique_keys = {tuple(key['column_names']) for key in inspector.get_unique_constraints(table.name)}
            assert ('actor_user_id', 'request_id') in unique_keys
        baseline = {name: connection.scalar(text(f'SELECT COUNT(*) FROM `{name}`')) for name in tables}
        def schema_snapshot(inspector):
            return json.dumps({name: {kind: getattr(inspector, 'get_'+kind)(name) for kind in
                              ('columns', 'pk_constraint', 'foreign_keys', 'indexes', 'unique_constraints', 'check_constraints')} for name in tables}, sort_keys=True, default=str)
        baseline_schema = schema_snapshot(inspector)
        assert all(n == 0 for name, n in baseline.items() if name != 'alembic_version'), 'Test DB must be exclusively available and empty.'
    factory = sessionmaker(bind=engine, autoflush=False)
    users = {name: str(uuid4()) for name in ('owner', 'target', 'witness', 'first', 'second')}
    participants = {name: str(uuid4()) for name in users}
    ids = {name: str(uuid4()) for name in ('game', 'sport', 'format', 'slot')}
    clock = [datetime.combine(utc_now().astimezone(ZoneInfo(settings.CAMPUS_TIMEZONE)).date(), time(14, 15, 0, 123456), ZoneInfo(settings.CAMPUS_TIMEZONE)).astimezone(timezone.utc)]
    class IsolatedService(AttendanceService):
        def require_activation(self):
            pass
        def now(self):
            return clock[0]
    def blocked(*args, **kwargs):
        raise RuntimeError('Application DB/email access forbidden in attendance acceptance')
    event.listen(application_engine, 'do_connect', blocked)
    monkeypatch.setattr('smtplib.SMTP', blocked)
    monkeypatch.setattr('smtplib.SMTP_SSL', blocked)
    try:
        with factory() as db:
            for name, ident in users.items():
                db.add(User(id=ident, full_name='Attendance fixture '+name, email=ident+'@kletech.ac.in', password_hash='not-a-login-fixture',
                            role=UserRole.SPORTS_COORDINATOR if name in ('first', 'second') else UserRole.STUDENT, is_active=True, is_email_verified=True))
            db.add(Sport(id=ids['sport'], name='Attendance fixture '+ids['sport'], category=SportCategory.OUTDOOR, venue_description='Fixture'))
            db.flush()
            db.add(GameFormat(id=ids['format'], sport_id=ids['sport'], name='Fixture', min_players=2, max_players=8))
            db.add(CollegeTimeSlot(id=ids['slot'], slot_code=clock[0].strftime('%Y%m%d')+'_1400', campus_date=clock[0].astimezone(ZoneInfo(settings.CAMPUS_TIMEZONE)).date(), start_time=time(14), end_time=time(15)))
            db.flush()
            db.add(Game(id=ids['game'], creator_id=users['owner'], game_format_id=ids['format'], starting_slot_id=ids['slot'], scheduled_start_at=(clock[0]-timedelta(minutes=15)).replace(microsecond=0), actual_end_at=(clock[0]+timedelta(minutes=45)).replace(microsecond=0), extension_minutes=0, booked_slot_count=1, status=GameStatus.IN_PROGRESS, minimum_player_count=2, target_player_count=8))
            db.flush()
            for name in users:
                db.add(GameParticipant(id=participants[name], game_id=ids['game'], user_id=users[name], status=ParticipantStatus.CONFIRMED))
            db.commit()
        yield SimpleNamespace(engine=engine, factory=factory, service=IsolatedService, clock=clock, users=users, participants=participants, ids=ids)
    finally:
        try:
            with factory() as db:
                deliveries_unsent = all(d.status == 'PENDING' and d.attempt_count == 0 and d.sent_at is None for d in db.scalars(select(NotificationDelivery)))
                cleanup_user_children(db, users.values())
                for model in FACTS:
                    db.execute(delete(model).where(model.game_id == ids['game']))
                db.execute(delete(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id == ids['game']))
                db.execute(delete(GameLifecycleEvent).where(GameLifecycleEvent.game_id == ids['game']))
                db.execute(delete(GameParticipant).where(GameParticipant.game_id == ids['game']))
                db.execute(delete(Game).where(Game.id == ids['game']))
                db.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id == ids['slot']))
                db.execute(delete(GameFormat).where(GameFormat.id == ids['format']))
                db.execute(delete(Sport).where(Sport.id == ids['sport']))
                db.execute(delete(User).where(User.id.in_(users.values())))
                db.commit()
            with engine.connect() as connection:
                assert {name: connection.scalar(text(f'SELECT COUNT(*) FROM `{name}`')) for name in tables} == baseline
                assert connection.scalar(text('SELECT version_num FROM alembic_version')) == FINAL_TEST_REVISION
                assert schema_snapshot(inspect(connection)) == baseline_schema
            assert deliveries_unsent, 'Acceptance must not deliver external emails'
        finally:
            event.remove(application_engine, 'do_connect', blocked)


def execute(s, action, who, report=None, **values):
    schema = {'checkin': AttendanceCommand, 'report': NoShowReportCommand, 'response': EvidenceCommand, 'statement': EvidenceCommand, 'decision': NoShowDecisionCommand}[action]
    if action == 'report':
        values.setdefault('participant_id', s.participants['target'])
    if action in ('report', 'response', 'statement'):
        values.setdefault('statement', 'MySQL acceptance evidence')
    command = schema(request_id=uuid4(), **values)
    with s.factory() as db:
        try:
            return s.service(db).execute(action=action, actor_id=s.users[who], game_id=s.ids['game'] if not report else None, report_id=report, command=command)
        except AttendanceConflict:
            return 'CONFLICT'


def race(*operations):
    barrier = Barrier(len(operations))
    def run(operation):
        barrier.wait(timeout=10)
        return operation()
    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        futures = [pool.submit(run, operation) for operation in operations]
        return [future.result(timeout=30) for future in futures]


def test_simultaneous_checkins_have_one_fact(scenario):
    s = scenario
    results = race(lambda: execute(s, 'checkin', 'target'), lambda: execute(s, 'checkin', 'target'))
    assert results.count('CONFLICT') == 1
    with s.factory() as db:
        assert db.scalar(select(func.count()).select_from(AttendanceCheckin)) == 1


def test_simultaneous_reports_have_one_case(scenario):
    s = scenario
    results = race(lambda: execute(s, 'report', 'owner'), lambda: execute(s, 'report', 'witness'))
    assert results.count('CONFLICT') == 1
    with s.factory() as db:
        assert db.scalar(select(func.count()).select_from(NoShowReport)) == 1


def test_checkin_and_report_preserve_both_facts(scenario):
    s = scenario
    results = race(lambda: execute(s, 'checkin', 'target'), lambda: execute(s, 'report', 'owner'))
    assert 'CONFLICT' not in results
    with s.factory() as db:
        assert db.scalar(select(func.count()).select_from(AttendanceCheckin)) == db.scalar(select(func.count()).select_from(NoShowReport)) == 1


def test_simultaneous_target_responses(scenario):
    s = scenario
    report = execute(s, 'report', 'owner')['id']
    results = race(lambda: execute(s, 'response', 'target', report), lambda: execute(s, 'response', 'target', report))
    assert results.count('CONFLICT') == 1
    with s.factory() as db:
        assert db.scalar(select(func.count()).select_from(NoShowResponse)) == 1


def test_conflicting_reviews_are_single_final_fact(scenario):
    s = scenario
    report = execute(s, 'report', 'owner')
    s.clock[0] = report['dispute_deadline']
    results = race(lambda: execute(s, 'decision', 'first', report['id'], outcome='CONFIRMED', reason='Reviewed'),
                   lambda: execute(s, 'decision', 'second', report['id'], outcome='OVERTURNED', reason='Reviewed'))
    assert results.count('CONFLICT') == 1
    with s.factory() as db:
        assert db.scalar(select(func.count()).select_from(NoShowDecision)) == 1
        assert db.scalar(select(func.count()).select_from(GamePenaltyLedgerEntry)) == 0


def test_response_vs_review_at_deadline(scenario):
    s = scenario
    report = execute(s, 'report', 'owner')
    s.clock[0] = report['dispute_deadline']
    response, decision = race(lambda: execute(s, 'response', 'target', report['id']),
                              lambda: execute(s, 'decision', 'first', report['id'], outcome='CONFIRMED', reason='Reviewed'))
    assert response == 'CONFLICT' and decision['outcome'] == 'CONFIRMED'


def test_mysql_utc_precision_and_public_gates(scenario):
    s = scenario
    report = execute(s, 'report', 'owner')
    with s.factory() as db:
        stored = db.get(NoShowReport, report['id'])
        assert stored.dispute_deadline == report['dispute_deadline']
        assert stored.occurred_at.utcoffset() == timedelta(0)
        assert abs((AttendanceService(db).now()-utc_now()).total_seconds()) < 10
        with pytest.raises(AttendanceUnavailable):
            AttendanceService(db).attendance(game_id=s.ids['game'], actor_id=s.users['owner'])
        with pytest.raises(RestrictionUnavailable):
            RestrictionService(db).require_activation()


def test_mysql_http_authorization_and_evidence(scenario):
    s = scenario
    app = create_app()
    def database():
        with s.factory() as db:
            try:
                yield db
            except Exception:
                db.rollback()
                raise
    app.dependency_overrides[get_db] = database
    def service(db=Depends(get_db)):
        return s.service(db)
    app.dependency_overrides[get_attendance_service] = service
    def headers(who):
        with s.factory() as db:
            user = db.get(User, s.users[who])
            token, _ = create_access_token(subject=user.id, role=user.role)
        return {'Authorization': 'Bearer '+token}
    with TestClient(app) as client:
        response = client.post('/api/v1/games/'+s.ids['game']+'/no-show-reports', json={'request_id': str(uuid4()), 'participant_id': s.participants['target'], 'statement': 'Observed'}, headers=headers('owner'))
        assert response.status_code == 200
        case = response.json()['id']
        assert client.get('/api/v1/no-show-reports/'+case, headers=headers('target')).status_code == 200
        assert client.get('/api/v1/no-show-reports/'+case, headers=headers('witness')).status_code == 404
        assert client.get('/api/v1/coordinator/no-show-reports', headers=headers('target')).status_code == 403
        s.clock[0] = datetime.fromisoformat(response.json()['dispute_deadline'])
        decision = client.post('/api/v1/coordinator/no-show-reports/'+case+'/decision', json={'request_id': str(uuid4()), 'outcome': 'OVERTURNED', 'reason': 'Evidence reviewed'}, headers=headers('first'))
        assert decision.status_code == 200
    app.dependency_overrides.clear()

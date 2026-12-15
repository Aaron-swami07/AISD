"""Prepared only. Requires separate owner approval for migration and fixture writes.

Run only after f80801000001 is approved/applied on exclusively available test DB.
Collection writes nothing. ADMIN_MYSQL_WRITE_APPROVED=1 is an additional guard,
not a substitute for owner permission. No schema creation/migration in this file.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import delete, event, inspect, select, text
from sqlalchemy.orm import Session

from app.db.session import engine as application_engine
from app.models.administration import AdministrativeAuditEvent, UniversitySettings
from app.models.enums import UserRole
from app.models.user import User
from app.services.administration import AdminConflict, AdminForbidden, AdminUnavailable
from tests.test_administration_unit import (AcceptedAdministration, access_command, settings_command,
    test_settings_initialization_replay_and_fingerprint, test_stale_version_and_noop,
    test_role_change_redaction_and_stale_access, test_current_authority_and_self_change,
    test_audit_failure_rolls_back_access, test_audit_immutable_and_cursor_validation,
    test_settings_failure_rolls_back_version, test_missing_settings_and_unverified_promotion,
    test_audit_pagination_does_not_rewrite_history)

pytestmark = pytest.mark.integration


@pytest.fixture
def admin_env(test_db_engine, monkeypatch):
    if os.getenv('ADMIN_MYSQL_WRITE_APPROVED') != '1':
        pytest.skip('Separate administrator fixture-write approval required.')
    engine = test_db_engine
    assert engine.url.database == 'unisport_ai_test'
    def blocked(*args, **kwargs): raise RuntimeError('Application database/email forbidden')
    event.listen(application_engine, 'do_connect', blocked)
    event.listen(application_engine, 'checkout', blocked)
    monkeypatch.setattr('smtplib.SMTP', blocked)
    monkeypatch.setattr('smtplib.SMTP_SSL', blocked)
    ids = {name: str(uuid4()) for name in ('first', 'second', 'student')}
    baseline = None
    def snapshot(connection):
        inspector = inspect(connection)
        tables = inspector.get_table_names()
        schema = json.dumps({name: {key: getattr(inspector,'get_'+key)(name) for key in
            ('columns','pk_constraint','foreign_keys','indexes','unique_constraints','check_constraints')} for name in tables},sort_keys=True,default=str)
        counts = {name: connection.scalar(text('SELECT COUNT(*) FROM `'+name+'`')) for name in tables}
        return schema, counts
    try:
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT DATABASE()')) == 'unisport_ai_test'
            assert connection.scalar(text('SELECT version_num FROM alembic_version')) == 'f80801000001', 'No migration will be applied by tests'
            baseline = snapshot(connection)
            assert all(count == 0 for name,count in baseline[1].items() if name != 'alembic_version'), 'Exclusive empty test database required'
        with Session(engine) as db:
            for name, ident in ids.items():
                db.add(User(id=ident, full_name='Administrator fixture '+name, email=ident+'@kletech.ac.in',
                    password_hash='never-return', role=UserRole.STUDENT if name == 'student' else UserRole.ADMINISTRATOR,
                    is_active=True, is_email_verified=True))
            db.commit()
        def execute(actor='first', command=None, target=None):
            with Session(engine, autoflush=False) as db:
                return AcceptedAdministration(db).execute(actor_id=ids[actor], command=command,
                                                          target_id=ids[target] if target else None)
        yield SimpleNamespace(engine=engine, ids=ids, execute=execute)
    finally:
        try:
            if baseline is not None and all(count == 0 for name,count in baseline[1].items() if name != 'alembic_version'):
                with Session(engine) as db:
                    db.execute(delete(AdministrativeAuditEvent).where(AdministrativeAuditEvent.actor_user_id.in_(ids.values())))
                    db.execute(delete(UniversitySettings).where(UniversitySettings.id == 1, UniversitySettings.updated_by_user_id.in_(ids.values())))
                    db.execute(delete(User).where(User.id.in_(ids.values())))
                    db.commit()
                with engine.connect() as connection:
                    assert snapshot(connection) == baseline, 'Schema/data baseline mismatch after scoped cleanup'
        finally:
            event.remove(application_engine, 'do_connect', blocked)
            event.remove(application_engine, 'checkout', blocked)


def race(first, second):
    barrier = Barrier(2)
    def run(operation):
        barrier.wait(timeout=10)
        try: return operation()
        except (AdminConflict, AdminForbidden, AdminUnavailable) as exc: return exc
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, operation) for operation in (first, second)]
        return [future.result(timeout=30) for future in futures]


def test_simultaneous_settings_version(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    commands = [settings_command().model_copy(update={'expected_version':1, 'announcement':value}) for value in ('First','Second')]
    results = race(*(lambda command=command: env.execute(command=command) for command in commands))
    assert sum(isinstance(result,dict) for result in results) == 1
    assert sum(isinstance(result,AdminConflict) for result in results) == 1


def test_cross_admin_demotion_rechecks_authority(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    results = race(lambda: env.execute(command=access_command(expected_role='ADMINISTRATOR', role='STUDENT'), target='second'),
                   lambda: env.execute(actor='second', command=access_command(expected_role='ADMINISTRATOR', role='STUDENT'), target='first'))
    assert sum(isinstance(result,dict) for result in results) == 1
    assert sum(isinstance(result,AdminForbidden) for result in results) == 1
    with Session(env.engine) as db:
        admins = list(db.scalars(select(User).where(User.role == UserRole.ADMINISTRATOR, User.is_active.is_(True))))
        assert len(admins) == 1


def test_simultaneous_access_stale_snapshot(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    results = race(lambda: env.execute(command=access_command(), target='student'),
                   lambda: env.execute(actor='second', command=access_command(role='ADMINISTRATOR'), target='student'))
    assert sum(isinstance(result,dict) for result in results) == 1
    assert sum(isinstance(result,AdminConflict) for result in results) == 1


def test_public_gate_still_closed_mysql(admin_env):
    from app.services.administration import AdministrationService
    env = admin_env
    with Session(env.engine) as db:
        with pytest.raises(AdminUnavailable): AdministrationService(db).execute(actor_id=env.ids['first'], command=settings_command())
        assert not db.in_transaction()


def test_shared_request_id_claim(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    command = access_command()
    results = race(lambda: env.execute(command=command,target='student'), lambda: env.execute(command=command,target='student'))
    assert all(isinstance(result,dict) for result in results)
    assert results[0]['id'] == results[1]['id']


def test_simultaneous_initialization(admin_env):
    env = admin_env
    commands = [settings_command(), settings_command()]
    results = race(*(lambda command=command: env.execute(command=command) for command in commands))
    assert sum(isinstance(result,dict) for result in results) == 1
    assert sum(isinstance(result,(AdminConflict,AdminUnavailable)) for result in results) == 1
    with Session(env.engine) as db:
        assert db.get(UniversitySettings,1).version == 1


def test_real_jwt_http_privacy_and_revocation(admin_env, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.core.config import settings
    from app.core.security import create_access_token
    from app.db.session import get_db
    from app.api.v1.admin import get_administration_service
    env = admin_env
    monkeypatch.setattr(settings,'JWT_SECRET_KEY','admin-acceptance-test-signing-secret-32chars')
    monkeypatch.setattr(settings,'JWT_ALGORITHM','HS256')
    app = create_app()
    def database():
        with Session(env.engine,autoflush=False) as db: yield db
    def accepted():
        with Session(env.engine,autoflush=False) as db: yield AcceptedAdministration(db)
    app.dependency_overrides[get_db] = database
    # Test application only. Public service class remains gated.
    app.dependency_overrides[get_administration_service] = accepted
    def headers(name):
        token, _ = create_access_token(subject=env.ids[name],role=UserRole.STUDENT if name == 'student' else UserRole.ADMINISTRATOR)
        return {'Authorization':'Bearer '+token}
    env.execute(command=settings_command())
    with TestClient(app) as client:
        assert client.get('/api/v1/admin/audit').status_code == 401
        assert client.get('/api/v1/admin/audit',headers=headers('student')).status_code == 403
        response = client.get('/api/v1/admin/audit?limit=1',headers=headers('first'))
        assert response.status_code == 200
        assert 'never-return' not in response.text and 'payload_hash' not in response.text
        assert response.headers['cache-control'] == 'no-store'
        command = access_command(expected_role='ADMINISTRATOR',role='STUDENT')
        assert client.patch('/api/v1/admin/users/'+env.ids['second']+'/access',headers=headers('first'),json=command.model_dump(mode='json')).status_code == 200
        assert client.get('/api/v1/admin/settings',headers=headers('second')).status_code == 403
        assert client.get('/api/v1/admin/audit?before_id='+str(uuid4()),headers=headers('first')).status_code == 422
        app.dependency_overrides.pop(get_administration_service)
        assert client.get('/api/v1/admin/audit',headers=headers('first')).status_code == 503


@pytest.mark.parametrize('ownership', [True, False])
def test_active_game_access_guard(admin_env, ownership):
    from datetime import datetime, timedelta, timezone
    from app.models.game import Game, GameParticipant
    from app.models.sport import Sport, GameFormat
    from app.models.enums import GameStatus, SportCategory, ParticipantStatus
    env = admin_env
    ids = {name:str(uuid4()) for name in ('game','sport','format','participant')}
    env.execute(command=settings_command())
    try:
        with Session(env.engine) as db:
            db.add(Sport(id=ids['sport'],name='Admin fixture '+ids['sport'],category=SportCategory.OUTDOOR,venue_description='Fixture'))
            db.flush()
            db.add(GameFormat(id=ids['format'],sport_id=ids['sport'],name='Fixture',min_players=2,max_players=8))
            db.flush()
            # Explicit preserved legacy-style schedule: no invented slot/extension.
            db.add(Game(id=ids['game'],creator_id=env.ids['student' if ownership else 'first'],
                game_format_id=ids['format'],scheduled_start_at=datetime.now(timezone.utc)+timedelta(days=1),
                target_player_count=4,minimum_player_count=2,status=GameStatus.CONFIRMED))
            db.flush()
            if not ownership:
                db.add(GameParticipant(id=ids['participant'],game_id=ids['game'],user_id=env.ids['student'],status=ParticipantStatus.CONFIRMED))
            db.commit()
        with pytest.raises(AdminConflict): env.execute(command=access_command(is_active=False),target='student')
        with Session(env.engine) as db:
            assert db.get(User,env.ids['student']).is_active
            assert db.get(Game,ids['game']).creator_id == env.ids['student' if ownership else 'first']
    finally:
        with Session(env.engine) as db:
            db.execute(delete(GameParticipant).where(GameParticipant.id == ids['participant']))
            db.execute(delete(Game).where(Game.id == ids['game']))
            db.execute(delete(GameFormat).where(GameFormat.id == ids['format']))
            db.execute(delete(Sport).where(Sport.id == ids['sport']))
            db.commit()

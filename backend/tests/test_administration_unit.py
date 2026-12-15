"""Isolated in-memory SQLite checks; no MySQL or application DB access."""
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, select, func
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.administration import AdministrativeAuditEvent, UniversitySettings
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.administration import SettingsCommand, UserAccessCommand
from app.services.administration import AdministrationService, AdminConflict, AdminForbidden, AdminUnavailable


def settings_command(**values):
    return SettingsCommand(request_id=uuid4(), reason='Approved fixture settings', expected_version=0,
        campus_name='Test campus', announcement='', registration_enabled=True, lobby_creation_enabled=False, **values)


def access_command(**values):
    return UserAccessCommand(**dict(dict(request_id=uuid4(), reason='Fixture access review',
        expected_role='STUDENT', expected_active=True, role='SPORTS_COORDINATOR', is_active=True), **values))


class AcceptedAdministration(AdministrationService):
    """Test-local injection only; public class is never patched."""
    def require_activation(self):
        pass


@pytest.fixture
def admin_env():
    engine = create_engine('sqlite://')
    @event.listens_for(engine, 'connect')
    def foreign_keys(connection, record):
        connection.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(engine)
    ids = {name: str(uuid4()) for name in ('first', 'second', 'student')}
    with Session(engine) as db:
        for name, ident in ids.items():
            db.add(User(id=ident, full_name=name, email=ident+'@kletech.ac.in', password_hash='never-return',
                role=UserRole.STUDENT if name == 'student' else UserRole.ADMINISTRATOR,
                is_active=True, is_email_verified=True))
        db.commit()
    def execute(actor='first', command=None, target=None):
        with Session(engine, autoflush=False) as db:
            return AcceptedAdministration(db).execute(actor_id=ids[actor], command=command,
                                                       target_id=ids[target] if target else None)
    yield SimpleNamespace(engine=engine, ids=ids, execute=execute)
    engine.dispose()


def test_public_gate_precedes_database():
    from unittest.mock import MagicMock
    db = MagicMock()
    service = AdministrationService(db)
    for operation in (lambda: service.execute(actor_id='x', command=settings_command()),
                      lambda: service.settings('x'), lambda: service.audit('x')):
        with pytest.raises(AdminUnavailable): operation()
    assert not db.mock_calls


def test_settings_initialization_replay_and_fingerprint(admin_env):
    env = admin_env
    command = settings_command()
    first = env.execute(command=command)
    assert first['before_state'] == {}
    assert first['after_state']['version'] == 1
    assert env.execute(command=command)['id'] == first['id']
    with pytest.raises(AdminConflict):
        env.execute(command=command.model_copy(update={'reason':'Different content'}))
    with Session(env.engine) as db:
        assert db.scalar(select(func.count()).select_from(AdministrativeAuditEvent)) == 1


def test_stale_version_and_noop(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    for version in (0, 1):
        command = settings_command().model_copy(update={'expected_version':version})
        with pytest.raises(AdminConflict): env.execute(command=command)
    result = env.execute(command=settings_command().model_copy(update={'expected_version':1, 'announcement':'Campus update'}))
    assert result['after_state']['version'] == 2


def test_role_change_redaction_and_stale_access(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    command = access_command()
    result = env.execute(command=command, target='student')
    assert result['before_state'] == {'role':'STUDENT', 'is_active':True}
    assert set(result['after_state']) == {'role','is_active'}
    assert 'never-return' not in str(result)
    assert env.execute(command=command, target='student')['id'] == result['id']
    with pytest.raises(AdminConflict): env.execute(command=access_command(), target='student')


def test_current_authority_and_self_change(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    with pytest.raises(AdminForbidden): env.execute(actor='student', command=access_command(), target='second')
    with pytest.raises(AdminForbidden): env.execute(command=access_command(expected_role='ADMINISTRATOR', role='STUDENT'), target='first')
    env.execute(command=access_command(expected_role='ADMINISTRATOR', role='STUDENT'), target='second')
    with pytest.raises(AdminForbidden): env.execute(actor='second', command=settings_command())


def test_audit_failure_rolls_back_access(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    def fail_insert(*args): raise RuntimeError('Injected audit failure')
    event.listen(AdministrativeAuditEvent, 'before_insert', fail_insert)
    try:
        with pytest.raises(RuntimeError): env.execute(command=access_command(), target='student')
    finally:
        event.remove(AdministrativeAuditEvent, 'before_insert', fail_insert)
    with Session(env.engine) as db:
        assert db.get(User, env.ids['student']).role == UserRole.STUDENT
        assert db.scalar(select(func.count()).select_from(AdministrativeAuditEvent)) == 1


def test_audit_immutable_and_cursor_validation(admin_env):
    from app.services.administration import AdminInvalidCursor
    from datetime import datetime
    env = admin_env
    env.execute(command=settings_command())
    with Session(env.engine) as db:
        service = AcceptedAdministration(db)
        with pytest.raises(AdminInvalidCursor): service.audit(env.ids['first'], before_at=datetime.now())
        row = db.scalar(select(AdministrativeAuditEvent))
        row.reason = 'Rewrite history'
        with pytest.raises(ValueError): db.flush()


def test_settings_failure_rolls_back_version(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    def fail_insert(*args): raise RuntimeError('Injected audit failure')
    event.listen(AdministrativeAuditEvent, 'before_insert', fail_insert)
    try:
        with pytest.raises(RuntimeError): env.execute(command=settings_command().model_copy(update={'expected_version':1, 'announcement':'Unsaved'}))
    finally:
        event.remove(AdministrativeAuditEvent, 'before_insert', fail_insert)
    with Session(env.engine) as db:
        assert db.get(UniversitySettings, 1).version == 1
        assert db.get(UniversitySettings, 1).announcement == ''


def test_service_api_gates_without_database():
    from unittest.mock import MagicMock
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.deps import get_current_user
    from app.api.v1.admin import router, get_administration_service
    app = FastAPI()
    app.include_router(router)
    db = MagicMock()
    actor = SimpleNamespace(id=str(uuid4()), role=UserRole.ADMINISTRATOR)
    app.dependency_overrides[get_current_user] = lambda: actor
    app.dependency_overrides[get_administration_service] = lambda: AdministrationService(db)
    with TestClient(app) as client:
        for method, path, payload in [('GET','/admin/settings',None), ('GET','/admin/audit',None),
            ('PUT','/admin/settings',settings_command().model_dump(mode='json')),
            ('PATCH','/admin/users/'+str(uuid4())+'/access',access_command().model_dump(mode='json'))]:
            assert client.request(method,path,**({'json':payload} if payload else {})).status_code == 503
        actor.role = UserRole.STUDENT
        assert client.get('/admin/audit').status_code == 403
    assert not db.mock_calls


def test_missing_settings_and_unverified_promotion(admin_env):
    env = admin_env
    with pytest.raises(AdminConflict): env.execute(command=access_command(),target='student')
    env.execute(command=settings_command())
    with Session(env.engine) as db:
        db.get(User,env.ids['student']).is_email_verified = False
        db.commit()
    with pytest.raises(AdminConflict): env.execute(command=access_command(role='ADMINISTRATOR'),target='student')


def test_command_validation_rejects_unknown_fields_and_coercion():
    from pydantic import ValidationError
    for changes in ({'is_active':'false'}, {'actor_id':str(uuid4())}, {'reason':'  '}):
        with pytest.raises(ValidationError): access_command(**changes)
    with pytest.raises(ValidationError):
        SettingsCommand(**{**settings_command().model_dump(mode='json'),'expected_version':True})


def test_audit_pagination_does_not_rewrite_history(admin_env):
    env = admin_env
    env.execute(command=settings_command())
    env.execute(command=access_command(),target='student')
    with Session(env.engine) as db:
        service = AcceptedAdministration(db)
        first = service.audit(env.ids['first'],limit=1)
        second = service.audit(env.ids['first'],limit=1,**first['next_cursor'])
        assert len(first['items']) == len(second['items']) == 1
        assert first['items'][0]['id'] != second['items'][0]['id']
        assert second['next_cursor'] is None

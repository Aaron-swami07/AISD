"""Database-free policy/HTTP checks. No SQLite, MySQL, schema writes or emails."""
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.dialects import mysql
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from app.api.deps import require_student
from app.api.v1.auth import router as auth_router
from app.api.v1.games import router as games_router, get_game_service
from app.db.session import get_db
from app.services.administration import AdministrationService, AdminUnavailable
from app.services.auth_service import AuthService, InvalidUniversityEmailError
from app.services.game_service import GameCreatorNotAuthorizedError, RestrictionServiceUnavailableError
from app.services.participation import ParticipationService
from app.services.restrictions import RestrictionService
from app.services.university_policy import UniversityPolicyService, UniversityPolicyUnavailable


@pytest.fixture(autouse=True)
def no_database_or_email(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError('Database connections and email sends are forbidden in these unit checks')
    event.listen(Engine, 'do_connect', blocked)
    event.listen(Engine, 'checkout', blocked)
    monkeypatch.setattr('smtplib.SMTP', blocked)
    monkeypatch.setattr('smtplib.SMTP_SSL', blocked)
    monkeypatch.setattr('app.services.email_service.EmailService.send_verification_email', blocked)
    yield
    event.remove(Engine, 'do_connect', blocked)
    event.remove(Engine, 'checkout', blocked)


@pytest.fixture
def accepted_policy(monkeypatch):
    # Isolated activation only; the production gate is never changed.
    monkeypatch.setattr(AdministrationService, 'require_activation', lambda self: None)


@pytest.mark.parametrize('operation', ['require_registration', 'require_lobby_creation'])
def test_pre_rollout_preserves_behavior_without_settings_access(operation):
    db = MagicMock()
    getattr(UniversityPolicyService(db), operation)()
    assert not db.mock_calls
    with pytest.raises(AdminUnavailable):
        AdministrationService(db).require_activation()


@pytest.mark.parametrize('field,operation', [
    ('registration_enabled', 'require_registration'), ('lobby_creation_enabled', 'require_lobby_creation')])
@pytest.mark.parametrize('enabled', [True, False])
def test_switch_is_authoritative_and_transaction_owned_by_caller(accepted_policy, field, operation, enabled):
    db = MagicMock()
    db.scalar.return_value = SimpleNamespace(**{field: enabled})
    if enabled:
        getattr(UniversityPolicyService(db), operation)()
    else:
        with pytest.raises(UniversityPolicyUnavailable, match='paused'):
            getattr(UniversityPolicyService(db), operation)()
    query = db.scalar.call_args.args[0]
    sql = str(query.compile(dialect=mysql.dialect()))
    assert 'LOCK IN SHARE MODE' in sql
    assert query.get_execution_options()['populate_existing'] is True
    db.add.assert_not_called()
    db.flush.assert_not_called()
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


@pytest.mark.parametrize('operation', ['require_registration', 'require_lobby_creation'])
def test_missing_settings_does_not_seed_defaults(accepted_policy, operation):
    db = MagicMock()
    db.scalar.return_value = None
    with pytest.raises(UniversityPolicyUnavailable, match='explicit initialization'):
        getattr(UniversityPolicyService(db), operation)()
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_active_policy_storage_failure_is_redacted(accepted_policy):
    db = MagicMock()
    db.scalar.side_effect = OperationalError('private SQL', {'private': 'value'}, Exception('private credentials'))
    with pytest.raises(UniversityPolicyUnavailable) as result:
        UniversityPolicyService(db).require_registration()
    assert str(result.value) == 'University policy is currently unavailable.'


def test_only_explicit_pending_activation_preserves_registration(monkeypatch):
    db = MagicMock()
    def unavailable(self):
        raise AdminUnavailable('unexpected outage')
    monkeypatch.setattr(AdministrationService, 'require_activation', unavailable)
    with pytest.raises(UniversityPolicyUnavailable):
        UniversityPolicyService(db).require_registration()
    db.scalar.assert_not_called()


def test_paused_registration_has_no_user_token_or_email_side_effects(accepted_policy):
    db = MagicMock()
    db.scalar.return_value = SimpleNamespace(registration_enabled=False)
    with patch('app.services.auth_service.UserRepository') as users, patch('app.services.auth_service.hash_password') as password:
        with pytest.raises(UniversityPolicyUnavailable, match='registration.*paused'):
            AuthService.register_student(db, full_name='Unit student', email='unit@kletech.ac.in',
                password='UnitPassword123', allowed_domains=['kletech.ac.in'])
        users.assert_not_called()
        password.assert_not_called()
    db.rollback.assert_called_once()
    db.add.assert_not_called()
    db.flush.assert_not_called()
    db.commit.assert_not_called()


def test_active_switch_does_not_bypass_domain_validation(accepted_policy):
    db = MagicMock()
    with pytest.raises(InvalidUniversityEmailError):
        AuthService.register_student(db, full_name='Unit student', email='unit@gmail.com',
            password='UnitPassword123', allowed_domains=['kletech.ac.in'])
    db.scalar.assert_not_called()


def test_creation_deployment_gate_still_precedes_settings(accepted_policy):
    db = MagicMock()
    db.scalar.return_value = SimpleNamespace(lobby_creation_enabled=True)
    with pytest.raises(RestrictionServiceUnavailableError):
        ParticipationService(db).execute('actor', request=object())
    db.scalar.assert_not_called()
    db.commit.assert_not_called()


def test_creation_policy_lock_precedes_actor_and_slot_changes(accepted_policy, monkeypatch):
    db = MagicMock()
    db.scalar.return_value = SimpleNamespace(lobby_creation_enabled=False)
    monkeypatch.setattr(RestrictionService, 'require_activation', lambda self: None)
    with patch('app.services.participation.UserRepository') as users, patch('app.services.participation.SlotService') as slots:
        with pytest.raises(UniversityPolicyUnavailable, match='Lobby creation.*paused'):
            ParticipationService(db).execute('actor', request=object())
        users.assert_not_called()
        slots.assert_not_called()
    assert db.mock_calls[0][0] == 'rollback'
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_join_does_not_use_lobby_creation_switch(accepted_policy, monkeypatch):
    db = MagicMock()
    monkeypatch.setattr(RestrictionService, 'require_activation', lambda self: None)
    with patch('app.services.participation.UserRepository') as users:
        users.return_value.get_by_id.return_value = None
        with pytest.raises(GameCreatorNotAuthorizedError):
            ParticipationService(db).execute('actor', game_id=uuid4())
    db.scalar.assert_not_called()


def test_registration_http_reports_paused_without_storage_or_email(accepted_policy, monkeypatch):
    monkeypatch.setattr('app.services.auth_service.settings.UNIVERSITY_EMAIL_DOMAINS', ['kletech.ac.in'])
    db = MagicMock()
    db.scalar.return_value = SimpleNamespace(registration_enabled=False)
    app = FastAPI()
    app.include_router(auth_router)
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        response = client.post('/auth/register', json=dict(full_name='Unit student', email='unit@kletech.ac.in', password='UnitPassword123'))
    assert response.status_code == 503
    assert response.json() == {'detail': 'Student registration is currently paused.'}
    db.commit.assert_not_called()


def test_creation_http_reports_policy_unavailable():
    app = FastAPI()
    app.include_router(games_router)
    service = MagicMock()
    service.create.side_effect = UniversityPolicyUnavailable('Lobby creation is currently paused.')
    app.dependency_overrides[get_game_service] = lambda: service
    app.dependency_overrides[require_student] = lambda: SimpleNamespace(id=str(uuid4()))
    with TestClient(app) as client:
        response = client.post('/games', json=dict(game_format_id=str(uuid4()), starting_slot_id=str(uuid4()), target_player_count=2))
    assert response.status_code == 503
    assert response.json() == {'detail': 'Lobby creation is currently paused.'}

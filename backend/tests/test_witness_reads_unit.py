"""No database connections/writes, SQLite schema setup or email sends."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import OperationalError

from tests.test_university_policy_unit import no_database_or_email
from app.api.deps import get_current_user
from app.api.v1.attendance import router, get_attendance_service
from app.models.enums import UserRole
from app.services.attendance import AttendanceService, AttendanceUnavailable, AttendanceNotFound, AttendanceInvalidCursor

NOW = datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
ACTOR, GAME, REPORT = str(uuid4()), str(uuid4()), str(uuid4())


class AcceptedWitness(AttendanceService):
    def require_activation(self):
        pass  # Isolated instance only; public gate is unchanged.
    def now(self):
        return NOW


def database():
    db = MagicMock()
    db.get.return_value = SimpleNamespace(id=ACTOR, is_active=True, is_email_verified=True, role=UserRole.STUDENT)
    return db


def opportunity(**changes):
    return {**dict(report_id=REPORT, game_id=GAME, target_name='Observed player', reported_at=NOW), **changes}


def client_for(db, service=None, authenticated=True):
    app = FastAPI()
    app.include_router(router)
    if authenticated:
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=ACTOR)
    app.dependency_overrides[get_attendance_service] = lambda: service or AcceptedWitness(db)
    return TestClient(app)


@pytest.mark.parametrize('operation', ['list', 'eligibility'])
def test_public_gate_precedes_all_queries(operation):
    db = MagicMock()
    with pytest.raises(AttendanceUnavailable):
        if operation == 'list':
            AttendanceService(db).witness_opportunities(game_id=GAME, actor_id=ACTOR)
        else:
            AttendanceService(db).witness_eligibility(report_id=REPORT, actor_id=ACTOR)
    assert not db.mock_calls


def test_query_projects_minimum_context_and_checks_membership_case_state_and_prior_statement():
    query = AcceptedWitness(MagicMock())._witness_query(ACTOR)
    compiled = query.compile(dialect=mysql.dialect())
    sql = str(compiled)
    assert set(query.selected_columns.keys()) == {'report_id', 'game_id', 'target_name', 'reported_at'}
    for private in ('no_show_reports.statement', 'no_show_reports.evidence', 'no_show_responses', 'password_hash', 'users.email'):
        assert private not in sql
    assert 'game_participants.status' in sql and 'no_show_decisions' in sql and 'no_show_statements' in sql
    assert 'EXISTS' in sql and 'FOR UPDATE' not in sql
    assert ACTOR in compiled.params.values()


@pytest.mark.parametrize('role', list(UserRole))
def test_staff_role_alone_cannot_discover_game_cases(role):
    db = database()
    db.get.return_value.role = role
    db.scalar.return_value = None
    with pytest.raises(AttendanceNotFound, match='Witness opportunities unavailable'):
        AcceptedWitness(db).witness_opportunities(game_id=GAME, actor_id=ACTOR)
    db.execute.assert_not_called()


def test_discovery_pagination_and_private_projection():
    db = database()
    second = opportunity(report_id=str(uuid4()))
    db.execute.return_value.mappings.return_value = [opportunity(), second]
    with client_for(db) as client:
        response = client.get(f'/games/{GAME}/witness-opportunities?limit=1')
    assert response.status_code == 200
    result = response.json()
    assert set(result['items'][0]) == {'report_id', 'game_id', 'target_name', 'reported_at', 'can_submit'}
    assert result['items'][0]['can_submit'] is True
    assert result['next_cursor'] == {'before_at': NOW.isoformat().replace('+00:00', 'Z'), 'before_id': REPORT}
    assert response.headers['cache-control'] == 'private, no-store'
    assert response.headers['vary'] == 'Authorization'
    for method in ('add', 'flush', 'commit', 'rollback', 'delete'):
        getattr(db, method).assert_not_called()


def test_eligibility_returns_only_minimal_form_context():
    db = database()
    db.execute.return_value.mappings.return_value.one_or_none.return_value = opportunity()
    with client_for(db) as client:
        response = client.get(f'/no-show-reports/{REPORT}/witness-eligibility')
    assert response.status_code == 200
    assert set(response.json()) == {'report_id', 'game_id', 'target_name', 'reported_at', 'can_submit', 'server_time'}
    db.scalar.assert_not_called()
    db.commit.assert_not_called()


def test_ineligible_or_missing_case_uniform_404():
    db = database()
    db.execute.return_value.mappings.return_value.one_or_none.return_value = None
    with client_for(db) as client:
        first = client.get(f'/no-show-reports/{REPORT}/witness-eligibility')
        missing = client.get(f'/no-show-reports/{uuid4()}/witness-eligibility')
    assert first.status_code == missing.status_code == 404
    assert first.json() == missing.json() == {'detail': 'Witness opportunity unavailable.'}


@pytest.mark.parametrize('path', [f'/games/{GAME}/witness-opportunities', f'/no-show-reports/{REPORT}/witness-eligibility'])
def test_missing_authentication_denied(path):
    db = database()
    with client_for(db, authenticated=False) as client:
        response = client.get(path)
    assert response.status_code == 401
    assert not db.mock_calls


@pytest.mark.parametrize('query', ['limit=51', 'before_id='+REPORT, 'before_at=2026-12-14T10:00:00&before_id='+REPORT])
def test_invalid_witness_cursor_before_sql(query):
    db = database()
    with client_for(db) as client:
        response = client.get(f'/games/{GAME}/witness-opportunities?'+query)
    assert response.status_code == 422
    assert not db.mock_calls


def test_paired_cursor_query_and_empty_results():
    db = database()
    db.execute.return_value.mappings.return_value = []
    result = AcceptedWitness(db).witness_opportunities(game_id=GAME, actor_id=ACTOR, before_at=NOW, before_id=REPORT)
    assert result['items'] == [] and result['next_cursor'] is None
    sql = str(db.execute.call_args.args[0].compile(dialect=mysql.dialect()))
    assert 'no_show_reports.occurred_at <' in sql and 'no_show_reports.id <' in sql


def test_storage_failure_does_not_expose_evidence_or_connection_details():
    db = database()
    db.execute.side_effect = OperationalError('private query', {'evidence': 'private evidence'}, Exception('private credentials'))
    with client_for(db) as client:
        response = client.get(f'/no-show-reports/{REPORT}/witness-eligibility')
    assert response.status_code == 503
    assert response.json() == {'detail': 'Witness opportunities could not be loaded. Please refresh.'}

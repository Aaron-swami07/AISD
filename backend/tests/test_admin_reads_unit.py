"""No database connections, fixture writes or schema creation."""
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.api.v1.admin import router, campus_bounds
from app.db.session import get_db
from app.models.enums import UserRole


def client_for(role):
    app = FastAPI()
    app.include_router(router)
    db = MagicMock()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role=role)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app), db


@pytest.mark.parametrize('role', [UserRole.STUDENT, UserRole.SPORTS_COORDINATOR])
@pytest.mark.parametrize('path', ['/admin/users', '/admin/analytics?start_date=2026-12-01&end_date=2026-12-14', '/admin/capabilities'])
def test_non_admin_denied_without_query(role, path):
    client, db = client_for(role)
    assert client.get(path).status_code == 403
    db.execute.assert_not_called()


def test_directory_redaction_and_pagination():
    client, db = client_for(UserRole.ADMINISTRATOR)
    row = dict(id='11111111-1111-4111-8111-111111111111', full_name='Test',
               email='test@kletech.ac.in', role='STUDENT', is_active=True,
               is_email_verified=False)
    db.execute.return_value.mappings.return_value.all.return_value = [row, {**row, 'id':'22222222-2222-4222-8222-222222222222'}]
    response = client.get('/admin/users?limit=1&q=%25')
    assert response.status_code == 200
    assert response.json()['next_after_id'] == row['id']
    assert set(response.json()['items'][0]) == set(row)
    assert response.headers['cache-control'] == 'no-store'
    query = db.execute.call_args.args[0]
    assert 'password_hash' not in str(query)
    db.commit.assert_not_called()
    db.flush.assert_not_called()


def test_date_bounds_and_invalid_ranges():
    start, end = campus_bounds(date(2026,12,14), date(2026,12,14))
    assert start.isoformat() == '2026-12-13T18:30:00+00:00'
    assert (end-start).total_seconds() == 86400
    client, db = client_for(UserRole.ADMINISTRATOR)
    assert client.get('/admin/analytics?start_date=2026-12-14&end_date=2026-12-01').status_code == 422
    db.execute.assert_not_called()


def test_capabilities_do_not_enable_writes():
    client, db = client_for(UserRole.ADMINISTRATOR)
    result = client.get('/admin/capabilities').json()
    assert result['user_management'] is False
    assert result['configuration'] is False
    assert result['administrative_audit'] is False
    db.execute.assert_not_called()

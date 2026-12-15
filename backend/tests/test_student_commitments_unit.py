"""Mocked service/HTTP/SQL checks only; connections, maintenance and email blocked."""
import base64
import json
from datetime import datetime, timedelta, timezone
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
from app.api.v1.student_commitments import router
from app.db.session import get_db
from app.models.enums import UserRole
from app.services.student_commitments import StudentCommitmentsService, InvalidStudentCursor, decode_cursor, encode_cursor, project_offer

NOW = datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
ACTOR = str(uuid4())


def row(**changes):
    return dict(dict(game_id=str(uuid4()), scheduled_start_at=NOW+timedelta(hours=3), actual_end_at=None,
        game_status='CONFIRMED', target_player_count=4, confirmed_count=2, owner_id=ACTOR,
        format_id=str(uuid4()), format_name='Doubles', sport_id=str(uuid4()), sport_name='Badminton', category='INDOOR',
        entry_id=str(uuid4()), joined_at=NOW-timedelta(hours=1), entry_offer_id=None,
        offer_id=None, offer_status=None, opened_at=None, expires_at=None), **changes)


def database(rows=(), total=0):
    db = MagicMock()
    db.get_bind.return_value.dialect.name = 'mysql'
    db.scalar.side_effect = [NOW, total]
    db.execute.return_value.mappings.return_value = rows
    return db


def client_for(db, role=UserRole.STUDENT):
    app = FastAPI()
    app.include_router(router)
    if role is not None:
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=ACTOR, role=role)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


@pytest.fixture(autouse=True)
def no_maintenance(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('Personal reads must not perform lifecycle/restriction/booking/waitlist operations')
    for path in ('app.services.lifecycle.advance_locked', 'app.services.waitlist.WaitlistService.maintain_locked',
                 'app.services.restrictions.RestrictionService.require_activation', 'app.services.slot_service.SlotService.ensure_window'):
        monkeypatch.setattr(path, forbidden)


@pytest.mark.parametrize('kind', ['schedule', 'waitlist'])
@pytest.mark.parametrize('role', [None, UserRole.ADMINISTRATOR, UserRole.SPORTS_COORDINATOR])
def test_missing_jwt_or_non_student_denied_without_personal_query(kind, role):
    db = MagicMock()
    with client_for(db, role) as client:
        response = client.get('/students/me/'+kind)
    assert response.status_code == (401 if role is None else 403)
    db.execute.assert_not_called()
    db.scalar.assert_not_called()


@pytest.mark.parametrize('kind', ['schedule', 'waitlist'])
def test_actor_scoped_selects_and_no_locks(kind):
    query = StudentCommitmentsService(MagicMock()).statement(ACTOR, kind, NOW)
    compiled = query.compile(dialect=mysql.dialect())
    sql = str(compiled)
    assert sql.startswith('SELECT') and 'FOR UPDATE' not in sql
    assert ACTOR in compiled.params.values()
    assert 'password_hash' not in sql and 'email' not in sql
    if kind == 'schedule':
        assert 'EXISTS' in sql and 'game_participants.user_id' in sql
    else:
        assert 'waitlist_entries.user_id' in sql
        assert 'waitlist_offers.game_id = games.id' in sql
        assert 'games.scheduled_start_at >' in sql


@pytest.mark.parametrize('kind', ['schedule', 'waitlist'])
def test_http_projection_counts_and_legacy_values_without_writes(kind):
    db = database([row()], 15)
    with client_for(db) as client:
        response = client.get('/students/me/'+kind+'?user_id=somebody-else')
    assert response.status_code == 200
    result = response.json()
    assert result['total'] == 15 and result['timezone'] == 'Asia/Kolkata'
    assert result['server_time'].endswith('Z')
    assert response.headers['cache-control'] == 'private, no-store'
    assert response.headers['vary'] == 'Authorization'
    game = result['items'][0] if kind == 'schedule' else result['items'][0]['game']
    assert game['actual_end_at'] is None and game['is_owner'] is True
    assert set(game) == {'id', 'sport', 'game_format', 'scheduled_start_at', 'actual_end_at', 'status', 'confirmed_player_count', 'target_player_count', 'is_owner'}
    if kind == 'waitlist':
        assert result['items'][0]['offer_state'] == 'NONE'
    query = db.execute.call_args.args[0].compile(dialect=mysql.dialect())
    assert ACTOR in query.params.values() and 'somebody-else' not in query.params.values()
    for method in ('add', 'flush', 'commit', 'rollback', 'delete'):
        getattr(db, method).assert_not_called()


@pytest.mark.parametrize('kind', ['schedule', 'waitlist'])
def test_cursor_pagination_does_not_turn_total_into_loaded_count(kind):
    first, second = row(), row()
    db = database([first, second], 24)
    result = StudentCommitmentsService(db).page(ACTOR, kind, limit=1)
    assert result.total == 24 and len(result.items) == 1
    assert decode_cursor(result.next_cursor, kind) == (first['scheduled_start_at'], first['game_id'])
    next_db = database([second], 24)
    result = StudentCommitmentsService(next_db).page(ACTOR, kind, limit=1, cursor=result.next_cursor)
    assert result.next_cursor is None and result.total == 24
    count_query = next_db.scalar.call_args_list[-1].args[0]
    page_query = next_db.execute.call_args.args[0]
    assert 'games.id >' not in str(count_query)
    assert 'games.id >' in str(page_query)


@pytest.mark.parametrize('bad', ['!', '', 'x'*1025,
    {'kind': 'waitlist', 'start': NOW.isoformat(), 'id': ACTOR},
    {'kind': 'schedule', 'start': '2026-12-14T10:00:00', 'id': ACTOR},
    {'kind': 'schedule', 'start': NOW.isoformat(), 'id': 7},
    {'kind': 'schedule', 'start': NOW.isoformat(), 'id': 'invalid'},
    {'kind': 'schedule', 'start': NOW.isoformat(), 'id': ACTOR, 'extra': True}])
def test_invalid_cursor_rejected_before_any_sql(bad):
    cursor = base64.urlsafe_b64encode(json.dumps(bad).encode()).decode() if isinstance(bad, dict) else bad
    db = MagicMock()
    with pytest.raises(InvalidStudentCursor):
        StudentCommitmentsService(db).page(ACTOR, 'schedule', cursor=cursor)
    assert not db.mock_calls


@pytest.mark.parametrize('status,minutes,expected', [('OPEN', 5, 'OPEN'), ('OPEN', 0, 'EXPIRED'),
    ('OPEN', -1, 'EXPIRED'), ('TAKEN', 5, 'UNAVAILABLE'), ('EXPIRED', 5, 'EXPIRED'), ('OPEN', 20, 'UNAVAILABLE')])
def test_offer_expires_at_exact_boundary_without_extending_or_mutating(status, minutes, expected):
    ident = str(uuid4())
    entry = row(entry_offer_id=ident, offer_id=ident, offer_status=status,
        opened_at=NOW-timedelta(minutes=1), expires_at=NOW+timedelta(minutes=minutes))
    state, offer = project_offer(entry, NOW)
    assert state == expected
    assert (offer is not None) == (expected == 'OPEN')
    if offer:
        assert offer['expires_at'] == entry['expires_at']
    assert entry['offer_status'] == status


def test_cross_game_or_missing_offer_not_exposed():
    state, offer = project_offer(row(entry_offer_id=str(uuid4()), offer_id=None), NOW)
    assert state == 'UNAVAILABLE' and offer is None


def test_api_invalid_limit_and_cursor_do_not_query():
    db = MagicMock()
    with client_for(db) as client:
        assert client.get('/students/me/schedule?limit=51').status_code == 422
        assert client.get('/students/me/schedule?cursor=invalid').status_code == 422
    db.scalar.assert_not_called()


def test_storage_failure_is_redacted():
    db = database()
    db.scalar.side_effect = OperationalError('private SQL', {'password': 'private'}, Exception('private connection'))
    with client_for(db) as client:
        response = client.get('/students/me/waitlist')
    assert response.status_code == 503
    assert response.json() == {'detail': 'Your personal games could not be loaded. Please refresh.'}

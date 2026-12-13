from datetime import date, time
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.v1 import games as games_api
from app.api.v1.games import RESTRICTION_GATE_UNAVAILABLE_DETAIL, create_game, join_game
from app.models.enums import CollegeTimeSlotStatus
from app.models.user import User
from app.schemas.game import GameCreateRequest
from app.services.game_service import GameService, RestrictionServiceUnavailableError
from app.services.slot_service import SlotCancellationError


def test_game_service_creation_fails_closed_and_rolls_back_without_database_work() -> None:
    db = Mock()
    service = GameService(db)
    actor = Mock(spec=User)
    request = GameCreateRequest(
        game_format_id=uuid4(), starting_slot_id=uuid4(), extension_minutes=0, target_player_count=4,
    )

    with pytest.raises(RestrictionServiceUnavailableError):
        service.create(actor, request)

    db.rollback.assert_called_once_with()
    db.add.assert_not_called()
    db.add_all.assert_not_called()
    db.execute.assert_not_called()
    db.flush.assert_not_called()
    db.commit.assert_not_called()


def test_create_and_join_routes_return_the_same_restriction_503() -> None:
    actor = SimpleNamespace(id=str(uuid4()))
    request = GameCreateRequest(
        game_format_id=uuid4(), starting_slot_id=uuid4(), extension_minutes=0, target_player_count=4,
    )
    create_service = Mock()
    create_service.create.side_effect = RestrictionServiceUnavailableError
    join_service = Mock()
    join_service.join_game.side_effect = RestrictionServiceUnavailableError

    for invoke in (
        lambda: create_game(request, create_service, actor),
        lambda: join_game(uuid4(), join_service, actor),
    ):
        with pytest.raises(HTTPException) as exc_info:
            invoke()
        assert exc_info.value.status_code == 503
        assert exc_info.value.detail == RESTRICTION_GATE_UNAVAILABLE_DETAIL


def test_date_slot_cancellation_route_commits_only_its_operation_session(monkeypatch) -> None:
    operation_db = Mock()
    request_db = Mock()
    service = SimpleNamespace(db=request_db)
    actor = SimpleNamespace(id=str(uuid4()))
    slot = SimpleNamespace(
        id=str(uuid4()), slot_code="20261214-1400", campus_date=date(2026, 12, 14),
        start_time=time(14), end_time=time(15), status=CollegeTimeSlotStatus.CANCELLED,
    )

    class FakeSlotService:
        def __init__(self, db):
            assert db is operation_db

        def cancel(self, **_kwargs):
            return [slot]

    monkeypatch.setattr(games_api, "_new_slot_cancellation_session", lambda _service: operation_db)
    monkeypatch.setattr(games_api, "SlotService", FakeSlotService)

    response = games_api.cancel_slots_for_date(
        date(2026, 12, 14), SimpleNamespace(reason="Maintenance"), service, actor
    )

    assert str(response.items[0].id) == slot.id
    operation_db.commit.assert_called_once_with()
    operation_db.close.assert_called_once_with()
    request_db.commit.assert_not_called()
    request_db.rollback.assert_not_called()


def test_date_slot_cancellation_route_rolls_back_operation_session_on_conflict(monkeypatch) -> None:
    operation_db = Mock()
    request_db = Mock()
    service = SimpleNamespace(db=request_db)
    actor = SimpleNamespace(id=str(uuid4()))

    class FakeSlotService:
        def __init__(self, db):
            assert db is operation_db

        def cancel(self, **_kwargs):
            raise SlotCancellationError

    monkeypatch.setattr(games_api, "_new_slot_cancellation_session", lambda _service: operation_db)
    monkeypatch.setattr(games_api, "SlotService", FakeSlotService)

    with pytest.raises(HTTPException) as exc_info:
        games_api.cancel_slots_for_date(
            date(2026, 12, 14), SimpleNamespace(reason="Maintenance"), service, actor
        )

    assert exc_info.value.status_code == 409
    operation_db.rollback.assert_called_once_with()
    operation_db.close.assert_called_once_with()
    request_db.commit.assert_not_called()
    request_db.rollback.assert_not_called()

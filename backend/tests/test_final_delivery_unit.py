"""Database-free reminder regression checks; no engine, sender or schema setup."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from tests.test_university_policy_unit import no_database_or_email
from app.models.enums import GameStatus
from app.services.notifications import actionable


@pytest.mark.parametrize('kind,seconds,expected', [
    ('GAME_REMINDER_24H', 3601, True), ('GAME_REMINDER_24H', 3600, False),
    ('GAME_REMINDER_24H', 1, False), ('GAME_REMINDER_1H', 3600, True),
    ('GAME_REMINDER_1H', 0, False)])
def test_reminder_supersession_uses_exact_cutoff(kind, seconds, expected):
    now = datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
    db = MagicMock()
    db.get.return_value = SimpleNamespace(status=GameStatus.CONFIRMED, scheduled_start_at=now+timedelta(seconds=seconds))
    assert actionable(db, SimpleNamespace(kind=kind, game_id='fixture'), now) is expected
    db.add.assert_not_called()
    db.commit.assert_not_called()

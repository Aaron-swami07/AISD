"""Prepared only: remaining outbox/reminder checks; never sends real emails."""
import os
import smtplib
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from tests.test_worker_mysql import worker_case, real_scenario, scenario
from app.models.game import Game
from app.models.notifications import Notification, NotificationDelivery
from app.services.delivery_policy import MAX_DELIVERY_ATTEMPTS, email_message_id
from app.services.lifecycle import database_now
from app.services.notification_delivery import DeliveryService
from app.services.notifications import actionable, stage, stage_reminders

pytestmark = pytest.mark.integration


@pytest.fixture
def delivery_case(request):
    if os.getenv('FINAL_DELIVERY_MYSQL_WRITE_APPROVED') != '1':
        pytest.skip('Separate final delivery fixture-write approval required.')
    return request.getfixturevalue('worker_case')


@pytest.mark.parametrize('hours,kind', [(25, None), (24, 'GAME_REMINDER_24H'), (1, 'GAME_REMINDER_1H'), (0, None)])
def test_reminder_cutoffs_and_idempotency(delivery_case, hours, kind):
    engine, ids = delivery_case
    with Session(engine) as db:
        now = database_now(db)
        game = db.get(Game, ids['game'])
        game.scheduled_start_at, game.actual_end_at = now+timedelta(hours=hours), now+timedelta(hours=hours+1)
        stage_reminders(db, game, now)
        stage_reminders(db, game, now)
        db.commit()
        notices = list(db.scalars(select(Notification).where(Notification.kind.like('GAME_REMINDER%'))))
        assert len(notices) == (1 if kind else 0)  # Fixture has exactly one confirmed member.
        assert {row.kind for row in notices} == ({kind} if kind else set())


def test_delayed_24h_reminder_suppressed_when_1h_due(delivery_case):
    engine, ids = delivery_case
    with Session(engine) as db:
        now = database_now(db)
        game = db.get(Game, ids['game'])
        game.scheduled_start_at, game.actual_end_at = now+timedelta(hours=1), now+timedelta(hours=2)
        stage(db, source='fixture:24h:'+ids['game'], user_id=ids['owner'], game_id=game.id, kind='GAME_REMINDER_24H', at=now)
        db.commit()
        notice = db.scalar(select(Notification))
        assert not actionable(db, notice, now)
    calls = []
    assert DeliveryService(sessionmaker(bind=engine)).deliver_one(lambda **payload: calls.append(payload['notification_id']))
    assert calls == []
    with Session(engine) as db:
        row = db.scalar(select(NotificationDelivery))
        assert row.status == 'DEAD' and row.failure_category == 'STALE_OR_INELIGIBLE' and row.sent_at is None


def test_transient_failures_exhaust_bounded_attempts_without_smtp(delivery_case, monkeypatch):
    engine, ids = delivery_case
    with Session(engine) as db:
        clock = [database_now(db)]
        stage(db, source='fixture:retry:'+ids['game'], user_id=ids['owner'], game_id=ids['game'], kind='TEST', at=clock[0])
        db.commit()
    monkeypatch.setattr('app.services.notification_delivery.database_now', lambda db: clock[0])
    service = DeliveryService(sessionmaker(bind=engine))
    attempts = []
    def failed_sender(**payload):
        attempts.append(payload['notification_id'])
        raise OSError('Simulated transport failure')
    for attempt in range(1, MAX_DELIVERY_ATTEMPTS+1):
        assert service.deliver_one(failed_sender)
        with Session(engine) as db:
            row = db.scalar(select(NotificationDelivery))
            assert row.attempt_count == attempt and row.sent_at is None
            assert row.lease_token is None and row.lease_until is None
            assert row.status == ('DEAD' if attempt == MAX_DELIVERY_ATTEMPTS else 'PENDING')
            clock[0] = row.next_attempt_at
    assert len(attempts) == MAX_DELIVERY_ATTEMPTS and not service.deliver_one(failed_sender)


def test_crash_after_mock_transport_recovers_lease_and_keeps_message_identity(delivery_case, monkeypatch):
    engine, ids = delivery_case
    with Session(engine) as db:
        clock = [database_now(db)]
        stage(db, source='fixture:crash:'+ids['game'], user_id=ids['owner'], game_id=ids['game'], kind='TEST', at=clock[0])
        db.commit()
    monkeypatch.setattr('app.services.notification_delivery.database_now', lambda db: clock[0])
    service = DeliveryService(sessionmaker(bind=engine), lease_seconds=1)
    mock_message_ids = []
    def crashed_sender(**payload):
        mock_message_ids.append(email_message_id(payload['notification_id']))
        raise SystemExit('Simulated transport acknowledgement crash')
    with pytest.raises(SystemExit):
        service.deliver_one(crashed_sender)
    with Session(engine) as db:
        row = db.scalar(select(NotificationDelivery))
        assert row.status == 'IN_FLIGHT' and row.attempt_count == 1 and row.sent_at is None
        old_token, ident = row.lease_token, row.id
    clock[0] += timedelta(seconds=2)
    assert service.deliver_one(lambda **payload: mock_message_ids.append(email_message_id(payload['notification_id'])))
    assert len(mock_message_ids) == 2 and mock_message_ids[0] == mock_message_ids[1]
    assert not service.finish(ident, old_token)
    with Session(engine) as db:
        row = db.get(NotificationDelivery, ident)
        assert row.status == 'SENT' and row.attempt_count == 2 and row.sent_at == clock[0]
    # SENT represents only a completed in-memory fake sender, never external email.


def test_permanent_transport_response_stops_after_one_mock_attempt(delivery_case):
    engine, ids = delivery_case
    with Session(engine) as db:
        stage(db, source='fixture:permanent:'+ids['game'], user_id=ids['owner'], game_id=ids['game'], kind='TEST', at=database_now(db))
        db.commit()
    service = DeliveryService(sessionmaker(bind=engine))
    def rejected_sender(**payload):
        raise smtplib.SMTPResponseException(550, b'Simulated refusal')
    assert service.deliver_one(rejected_sender)
    assert not service.deliver_one(rejected_sender)
    with Session(engine) as db:
        row = db.scalar(select(NotificationDelivery))
        assert row.status == 'DEAD' and row.attempt_count == 1 and row.failure_category == 'SMTP_RESPONSE'

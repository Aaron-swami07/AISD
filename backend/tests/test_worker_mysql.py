"""Prepared Milestone 6 DB acceptance. Requires explicit migration/write approval.

No migration or schema creation occurs here. Existing UUID-scoped disposable
fixtures are used; network email is never sent by these tests.
"""
from datetime import timedelta
from uuid import uuid4
import pytest
from sqlalchemy import select,delete,inspect
from sqlalchemy.orm import Session,sessionmaker
from tests.test_real_restrictions_mysql import real_scenario,scenario
from tests.test_leave_recovery_mysql import race
from app.models.game import Game,GameParticipant,GameParticipationEvent,GameLifecycleEvent
from app.models.enums import GameStatus,ParticipantStatus,GameParticipationEventType,UserRole
from app.models.notifications import Notification,NotificationDelivery
from app.repositories.user_repository import UserRepository
from app.services.lifecycle import advance_locked,database_now
from app.services.notification_delivery import DeliveryService
from app.services.notifications import stage

pytestmark=pytest.mark.integration


@pytest.fixture
def worker_case(real_scenario):
    engine,ids,_=real_scenario
    assert {"notifications","notification_deliveries"}<=set(inspect(engine).get_table_names()),"Approve/apply Milestone 6 test migration first."
    users=[ids[key] for key in ("owner","first","second","coordinator")]
    try:
        yield engine,ids
    finally:
        with Session(engine) as db:
            notices=select(Notification.id).where(Notification.user_id.in_(users))
            db.execute(delete(NotificationDelivery).where(NotificationDelivery.notification_id.in_(notices)))
            db.execute(delete(Notification).where(Notification.user_id.in_(users)))
            db.commit()


def setup_clock(engine,ids,*,ready=True):
    with Session(engine) as db:
        now=database_now(db);game=db.get(Game,ids["game"])
        game.scheduled_start_at=now+timedelta(hours=4);game.actual_end_at=now+timedelta(hours=5)
        db.execute(delete(GameParticipationEvent).where(GameParticipationEvent.game_id==game.id))
        db.execute(delete(GameParticipant).where(GameParticipant.id==ids["psecond"]))
        first=db.get(GameParticipant,ids["pfirst"])
        first.status=ParticipantStatus.CONFIRMED if ready else ParticipantStatus.LEFT
        for key in ("owner","first"):
            db.add(GameParticipationEvent(game_id=game.id,participant_id=ids["p"+key],actor_user_id=ids[key],
                event_type=GameParticipationEventType.JOINED,new_status=ParticipantStatus.CONFIRMED,
                sequence_number=1,occurred_at=now-timedelta(hours=1)))
        if not ready:
            db.add(GameParticipationEvent(game_id=game.id,participant_id=ids["pfirst"],actor_user_id=ids["first"],
                event_type=GameParticipationEventType.LEFT,previous_status=ParticipantStatus.CONFIRMED,
                new_status=ParticipantStatus.LEFT,sequence_number=2,occurred_at=now-timedelta(seconds=1)))
        db.commit();return now


def advance(engine,ids,now):
    with Session(engine) as db:
        UserRepository(db).lock_many_by_id([ids[key] for key in ("owner","first","second","coordinator")])
        game=db.scalar(select(Game).where(Game.id==ids["game"]).with_for_update())
        result=advance_locked(db,game,now);db.commit();return result


def test_checkpoint_persisted_once_under_competing_workers(worker_case):
    engine,ids=worker_case;now=setup_clock(engine,ids)
    race([lambda:advance(engine,ids,now),lambda:advance(engine,ids,now)])
    with Session(engine) as db:
        game=db.get(Game,ids["game"])
        assert game.readiness_player_count==2
        assert len(list(db.scalars(select(GameLifecycleEvent.id).where(GameLifecycleEvent.game_id==game.id,GameLifecycleEvent.event_type=="GAME_READINESS_CONFIRMED"))))==1


def test_under_minimum_cancels_without_penalty(worker_case):
    engine,ids=worker_case;now=setup_clock(engine,ids,ready=False)
    advance(engine,ids,now)
    from app.models.game_penalty import GamePenaltyLedgerEntry
    with Session(engine) as db:
        assert db.get(Game,ids["game"]).status is GameStatus.CANCELLED
        assert not list(db.scalars(select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id==ids["game"])))


def test_downtime_catch_up_completes_and_never_reopens(worker_case):
    engine,ids=worker_case;now=setup_clock(engine,ids)
    advance(engine,ids,now+timedelta(hours=6));advance(engine,ids,now+timedelta(hours=7))
    with Session(engine) as db:
        assert db.get(Game,ids["game"]).status is GameStatus.COMPLETED
        events=list(db.scalars(select(GameLifecycleEvent.event_type).where(GameLifecycleEvent.game_id==ids["game"],GameLifecycleEvent.event_type.in_(["GAME_STARTED","GAME_COMPLETED"]))))
        assert sorted(events)==["GAME_COMPLETED","GAME_STARTED"]


def test_unknown_legacy_history_needs_review(worker_case):
    engine,ids=worker_case;now=setup_clock(engine,ids)
    with Session(engine) as db:
        db.execute(delete(GameParticipationEvent).where(GameParticipationEvent.participant_id==ids["pfirst"]));db.commit()
    result=advance(engine,ids,now)
    assert result.review_reason is not None
    with Session(engine) as db:assert db.get(Game,ids["game"]).readiness_checked_at is None


def test_outbox_deduplicates_and_competing_leases_do_not_share_job(worker_case):
    engine,ids=worker_case
    with Session(engine) as db:
        now=database_now(db)
        for _ in range(2):stage(db,source="fixture:"+ids["game"],user_id=ids["first"],game_id=ids["game"],kind="TEST",at=now)
        db.commit()
    service=DeliveryService(sessionmaker(bind=engine,autoflush=False))
    jobs=race([service.claim,service.claim])
    assert sum(job is not None for job in jobs)==1
    with Session(engine) as db:assert len(list(db.scalars(select(Notification.id).where(Notification.game_id==ids["game"]))))==1


def test_expired_lease_cannot_ack_new_workers_job(worker_case):
    engine,ids=worker_case
    with Session(engine) as db:
        stage(db,source="fixture:"+ids["game"],user_id=ids["first"],game_id=ids["game"],kind="TEST",at=database_now(db));db.commit()
    service=DeliveryService(sessionmaker(bind=engine,autoflush=False));first=service.claim()
    with Session(engine) as db:
        db.get(NotificationDelivery,first[0]).lease_until=database_now(db)-timedelta(seconds=1);db.commit()
    second=service.claim()
    assert second[0]==first[0] and second[1]!=first[1]
    assert not service.finish(first[0],first[1])
    assert service.finish(second[0],second[1])


def test_transport_failure_retries_without_sending_real_email(worker_case):
    engine,ids=worker_case
    with Session(engine) as db:
        stage(db,source="fixture:"+ids["game"],user_id=ids["first"],game_id=ids["game"],kind="TEST",at=database_now(db));db.commit()
    def failed_sender(**_payload):raise OSError("Injected transport failure")
    service=DeliveryService(sessionmaker(bind=engine,autoflush=False))
    assert service.deliver_one(failed_sender)
    with Session(engine) as db:
        row=db.scalar(select(NotificationDelivery))
        assert row.status=="PENDING" and row.attempt_count==1
        assert row.failure_category=="TRANSPORT_UNAVAILABLE" and row.lease_token is None


def test_inbox_idor_and_read_flag_are_scoped_to_authenticated_user(worker_case,monkeypatch):
    engine,ids=worker_case
    from app.core.config import settings
    from app.core.security import create_access_token
    from app.main import app
    from app.db.session import get_db
    from fastapi.testclient import TestClient
    monkeypatch.setattr(settings,"JWT_SECRET_KEY","worker-acceptance-jwt-key-not-for-production")
    with Session(engine) as db:
        stage(db,source="fixture:"+ids["game"],user_id=ids["first"],game_id=ids["game"],kind="TEST",at=database_now(db));db.commit()
        ident=db.scalar(select(Notification.id))
    def request_db():
        with Session(engine) as db:
            try:yield db
            finally:db.rollback()
    old=dict(app.dependency_overrides);app.dependency_overrides[get_db]=request_db
    try:
        with TestClient(app) as client:
            def headers(who):
                token,_=create_access_token(subject=ids[who],role=UserRole.STUDENT)
                return {"Authorization":"Bearer "+token}
            assert client.get("/api/v1/notifications",headers=headers("second")).json()["items"]==[]
            assert client.patch(f"/api/v1/notifications/{ident}/read",headers=headers("second"),json={"read":True}).status_code==404
            assert client.patch(f"/api/v1/notifications/{ident}/read",headers=headers("first"),json={"read":True}).status_code==200
    finally:app.dependency_overrides.clear();app.dependency_overrides.update(old)

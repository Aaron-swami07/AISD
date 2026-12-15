"""Opt-in tests against an ALREADY MIGRATED disposable MySQL database.

Never creates a schema or runs migrations. Deletes only this fixture's UUID rows
after explicit TEST_DB_ALLOW_RECOVERY_WRITES=YES approval. Not run by default.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta, time
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, inspect, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.enums import GameStatus, ParticipantStatus, GameParticipationEventType as EventType, UserRole, SportCategory
from app.models.game import Game, GameParticipant, GameParticipationEvent, GameLifecycleEvent
from app.models.game_slot import CollegeTimeSlot
from app.models.leave_recovery import LeaveRecoveryAttempt
from app.models.sport import Sport, GameFormat
from app.models.user import User
from app.services.leave_recovery import LeaveRecoveryService
from app.services.game_service import GameService
from app.utils.datetime import utc_now

pytestmark = pytest.mark.integration


class EligibleRecovery(LeaveRecoveryService):
    # Explicit test double. Does not enable the HTTP route or real join service.
    def require_restriction_service(self):
        pass

    def restriction_allows(self, actor, now):
        return True


@pytest.fixture
def scenario(test_db_engine):
    if os.getenv("TEST_DB_ALLOW_RECOVERY_WRITES") != "YES":
        pytest.skip("Recovery MySQL tests require explicit TEST_DB_ALLOW_RECOVERY_WRITES=YES.")
    assert test_db_engine.dialect.name == "mysql"
    assert test_db_engine.url.database == "unisport_ai_test"
    if "leave_recovery_attempts" not in inspect(test_db_engine).get_table_names():
        pytest.fail("Apply the approved recovery migration to the dedicated test DB first; tests never migrate.")
    ids = {key: str(uuid4()) for key in ("owner","first","second","coordinator","sport","format","slot","game","powner","pfirst","psecond","efirst","esecond")}
    now = utc_now()
    # Distinct date avoids overwriting any existing college timetable row.
    campus_date = now.date() + timedelta(days=1000 + uuid4().int % 100000)
    with Session(test_db_engine) as db:
        try:
            for key in ("owner","first","second","coordinator"):
                db.add(User(id=ids[key], full_name="Recovery test", email=ids[key]+"@kletech.ac.in",
                    password_hash="unused-test-hash", role=UserRole.SPORTS_COORDINATOR if key=="coordinator" else UserRole.STUDENT,
                    is_active=True,is_email_verified=True))
            db.add(Sport(id=ids["sport"],name=ids["sport"],category=SportCategory.INDOOR,venue_description="Test only",is_active=True))
            db.flush()
            db.add(GameFormat(id=ids["format"],sport_id=ids["sport"],name="Test",min_players=2,max_players=4,is_active=True))
            db.add(CollegeTimeSlot(id=ids["slot"],slot_code=f"{campus_date:%Y%m%d}-1400",campus_date=campus_date,start_time=time(14),end_time=time(15)))
            db.flush()
            db.add(Game(id=ids["game"],creator_id=ids["owner"],game_format_id=ids["format"],
                starting_slot_id=ids["slot"],scheduled_start_at=now+timedelta(hours=6),actual_end_at=now+timedelta(hours=7),
                booked_slot_count=1,extension_minutes=0,minimum_player_count=2,target_player_count=2,status=GameStatus.CONFIRMED))
            db.flush()
            for key in ("owner","first","second"):
                db.add(GameParticipant(id=ids["p"+key],game_id=ids["game"],user_id=ids[key],
                    status=ParticipantStatus.CONFIRMED if key=="owner" else ParticipantStatus.LEFT))
            db.flush()
            for key in ("first","second"):
                db.add(GameParticipationEvent(id=ids["e"+key],game_id=ids["game"],participant_id=ids["p"+key],actor_user_id=ids[key],
                    event_type=EventType.LEFT,previous_status=ParticipantStatus.CONFIRMED,new_status=ParticipantStatus.LEFT,
                    sequence_number=2,occurred_at=now))
            db.commit()
            yield test_db_engine, ids
        finally:
            db.rollback()
            from app.models.notifications import Notification,NotificationDelivery
            if "notifications" in inspect(test_db_engine).get_table_names():
                users=[ids[k] for k in ("owner","first","second","coordinator")]
                notices=select(Notification.id).where(Notification.user_id.in_(users))
                db.execute(delete(NotificationDelivery).where(NotificationDelivery.notification_id.in_(notices)))
                db.execute(delete(Notification).where(Notification.user_id.in_(users)))
            # Test fixture rows only, in FK order; never schema-wide cleanup.
            for model in (LeaveRecoveryAttempt, GameParticipationEvent, GameLifecycleEvent, GameParticipant):
                db.execute(delete(model).where(model.game_id == ids["game"]))
            db.execute(delete(Game).where(Game.id == ids["game"]))
            db.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id == ids["slot"]))
            db.execute(delete(GameFormat).where(GameFormat.id == ids["format"]))
            db.execute(delete(Sport).where(Sport.id == ids["sport"]))
            db.execute(delete(User).where(User.id.in_([ids[k] for k in ("owner","first","second","coordinator")])))
            db.commit()


def race(functions):
    barrier = Barrier(len(functions))
    def run(fn):
        barrier.wait(timeout=15)
        return fn()
    with ThreadPoolExecutor(max_workers=len(functions)) as pool:
        futures = [pool.submit(run,fn) for fn in functions]
        return [future.result(timeout=30) for future in futures]


def recover(engine, ids, who, request):
    with Session(engine) as db:
        return EligibleRecovery(db).recover(game_id=UUID(ids["game"]),actor_id=ids[who],
            leave_event_id=UUID(ids["e"+who]),request_id=request)


def test_two_recoveries_compete_for_last_seat(scenario):
    engine, ids = scenario
    results = race([lambda:recover(engine,ids,"first",uuid4()),lambda:recover(engine,ids,"second",uuid4())])
    assert sorted(r["outcome"] for r in results) == ["RESTORED","SEAT_UNAVAILABLE"]
    with Session(engine) as db:
        assert len(list(db.scalars(select(GameParticipant.id).where(GameParticipant.game_id==ids["game"],GameParticipant.status==ParticipantStatus.CONFIRMED)))) == 2
        assert len(list(db.scalars(select(LeaveRecoveryAttempt).where(LeaveRecoveryAttempt.game_id==ids["game"])))) == 2
        assert len(list(db.scalars(select(GameParticipationEvent.id).where(
            GameParticipationEvent.game_id==ids["game"],GameParticipationEvent.event_type==EventType.UNDO_LEFT)))) == 1


def test_duplicate_concurrent_requests_have_one_effect(scenario):
    engine, ids = scenario
    request = uuid4()
    results = race([lambda:recover(engine,ids,"first",request),lambda:recover(engine,ids,"first",request)])
    assert results[0] == results[1]
    with Session(engine) as db:
        assert len(list(db.scalars(select(LeaveRecoveryAttempt).where(LeaveRecoveryAttempt.game_id==ids["game"])))) == 1
        assert len(list(db.scalars(select(GameParticipationEvent).where(GameParticipationEvent.game_id==ids["game"],GameParticipationEvent.event_type==EventType.UNDO_LEFT)))) == 1


def test_recovery_racing_coordinator_cancellation(scenario):
    engine, ids = scenario
    def cancel():
        with Session(engine) as db:
            actor=db.get(User,ids["coordinator"])
            GameService(db).cancel_by_coordinator(game_id=UUID(ids["game"]),authenticated_actor=actor,reason="Test cancellation")
    results=race([lambda:recover(engine,ids,"first",uuid4()),cancel])
    assert results[0]["outcome"] in {"RESTORED","GAME_UNAVAILABLE"}
    with Session(engine) as db:
        assert db.get(Game,ids["game"]).status is GameStatus.CANCELLED


def test_database_failure_rolls_back_restoration(scenario, monkeypatch):
    engine, ids = scenario
    with Session(engine) as db:
        def fail():
            raise RuntimeError("injected commit failure")
        monkeypatch.setattr(db,"commit",fail)
        with pytest.raises(RuntimeError):
            EligibleRecovery(db).recover(game_id=UUID(ids["game"]),actor_id=ids["first"],leave_event_id=UUID(ids["efirst"]),request_id=uuid4())
    with Session(engine) as db:
        assert db.get(GameParticipant,ids["pfirst"]).status is ParticipantStatus.LEFT
        assert not list(db.scalars(select(LeaveRecoveryAttempt).where(LeaveRecoveryAttempt.game_id==ids["game"])))


def test_recovery_competes_with_test_seat_allocator(scenario):
    """Capacity protocol test only: the production join endpoint remains gated."""
    engine, ids = scenario
    def allocate():
        with Session(engine) as db:
            db.scalar(select(User).where(User.id==ids["second"]).with_for_update())
            game=db.scalar(select(Game).where(Game.id==ids["game"]).with_for_update())
            seats=list(db.scalars(select(GameParticipant).where(
                GameParticipant.game_id==game.id,GameParticipant.status==ParticipantStatus.CONFIRMED,
            ).with_for_update()))
            if len(seats) < game.target_player_count:
                db.get(GameParticipant,ids["psecond"]).status=ParticipantStatus.CONFIRMED
            db.commit()
    result=race([lambda:recover(engine,ids,"first",uuid4()),allocate])[0]
    assert result["outcome"] in {"RESTORED","SEAT_UNAVAILABLE"}
    with Session(engine) as db:
        seats=list(db.scalars(select(GameParticipant.id).where(
            GameParticipant.game_id==ids["game"],GameParticipant.status==ParticipantStatus.CONFIRMED)))
        assert len(seats)==2


def test_scoped_leave_fk_and_request_uniqueness(scenario):
    engine, ids = scenario
    request=uuid4()
    recover(engine,ids,"first",request)
    with Session(engine) as db:
        db.add(LeaveRecoveryAttempt(game_id=ids["game"],participant_id=ids["psecond"],
            leave_event_id=ids["efirst"],actor_user_id=ids["second"],request_id=str(uuid4()),
            outcome="SEAT_UNAVAILABLE",occurred_at=utc_now()))
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()
        db.add(LeaveRecoveryAttempt(game_id=ids["game"],participant_id=ids["pfirst"],
            leave_event_id=ids["efirst"],actor_user_id=ids["first"],request_id=str(request),
            outcome="SEAT_UNAVAILABLE",occurred_at=utc_now()))
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

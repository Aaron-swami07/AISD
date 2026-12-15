"""Opt-in MySQL threshold race; never runs migrations or schema-wide cleanup."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from tests.test_leave_recovery_mysql import scenario
from app.models.restrictions import RestrictionState, RestrictionEvent
from app.repositories.user_repository import UserRepository
from app.services.restrictions import RestrictionService

pytestmark=pytest.mark.integration


def test_simultaneous_points_activate_one_restriction_without_extension(scenario):
    engine,ids=scenario;barrier=Barrier(2)
    try:
        with Session(engine) as db:
            UserRepository(db).get_by_id(ids["first"],for_update=True)
            service=RestrictionService(db)
            service.apply_penalty_locked(ids["first"],4,service.now());db.commit()
        def add():
            with Session(engine) as db:
                barrier.wait(timeout=10)
                UserRepository(db).get_by_id(ids["first"],for_update=True)
                service=RestrictionService(db)
                service.apply_penalty_locked(ids["first"],1,service.now());db.commit()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(add) for _ in range(2)]
            for future in futures: future.result(timeout=30)
        with Session(engine) as db:
            assert db.get(RestrictionState,ids["first"]).points==6
            events=list(db.scalars(select(RestrictionEvent).where(RestrictionEvent.user_id==ids["first"],RestrictionEvent.kind=="RESTRICTION_STARTED")))
            assert len(events)==1
    finally:
        with Session(engine) as db:
            db.execute(delete(RestrictionEvent).where(RestrictionEvent.user_id==ids["first"]))
            db.execute(delete(RestrictionState).where(RestrictionState.user_id==ids["first"]))
            db.commit()


def test_simultaneous_waiver_decisions_compensate_once(scenario):
    engine,ids=scenario;barrier=Barrier(2)
    from app.models.game import GameLifecycleEvent
    from app.models.game_penalty import GamePenaltyLedgerEntry
    from app.models.restrictions import PenaltyWaiver
    from app.services.restrictions import WaiverConflict
    try:
        with Session(engine) as db:
            UserRepository(db).get_by_id(ids["first"],for_update=True)
            service=RestrictionService(db);now=service.now()
            service.apply_penalty_locked(ids["first"],1,now)
            event=GameLifecycleEvent(game_id=ids["game"],actor_user_id=ids["first"],event_type="TEST_PENALTY",occurred_at=now)
            db.add(event);db.flush()
            penalty=GamePenaltyLedgerEntry(user_id=ids["first"],game_id=ids["game"],source_event_id=event.id,points_delta=1,created_at=now)
            db.add(penalty);db.commit();penalty_id=penalty.id
            waiver=service.request_waiver(actor_id=ids["first"],penalty_id=penalty_id,reason="Test emergency")
        def review():
            with Session(engine) as db:
                barrier.wait(timeout=10)
                try:
                    return RestrictionService(db).review_waiver(actor_id=ids["coordinator"],waiver_id=waiver["id"],approve=True,reason="Verified")["status"]
                except WaiverConflict: return "CONFLICT"
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(review) for _ in range(2)]
            assert sorted(f.result(timeout=30) for f in futures)==["APPROVED","CONFLICT"]
        with Session(engine) as db:
            assert db.get(RestrictionState,ids["first"]).points==0
            assert sum(db.scalars(select(GamePenaltyLedgerEntry.points_delta).where(GamePenaltyLedgerEntry.game_id==ids["game"])))==0
    finally:
        with Session(engine) as db:
            db.execute(delete(PenaltyWaiver).where(PenaltyWaiver.requested_by==ids["first"]))
            db.execute(delete(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id==ids["game"]))
            db.execute(delete(RestrictionEvent).where(RestrictionEvent.user_id==ids["first"]))
            db.execute(delete(RestrictionState).where(RestrictionState.user_id==ids["first"]))
            db.commit()

"""Opt-in races using 4C's UUID-scoped, approved disposable MySQL fixture."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta
import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from tests.test_leave_recovery_mysql import scenario
from app.models.waitlist import WaitlistEntry, WaitlistOffer, WaitlistNotice
from app.models.game import GameParticipant
from app.models.enums import ParticipantStatus
from app.services.waitlist import WaitlistService, WaitlistConflict
from app.utils.datetime import utc_now

pytestmark=pytest.mark.integration


class Eligible(WaitlistService):
    def require_restrictions(self,actor): pass


@pytest.fixture
def offered(scenario):
    engine,ids=scenario
    with Session(engine) as db:
        try:
            # 4C fixture LEFT rows would require Undo; remove only these fixture rows
            # and their fixture events to represent never-joined waitlisted students.
            from app.models.game import GameParticipationEvent
            db.execute(delete(GameParticipationEvent).where(GameParticipationEvent.participant_id.in_([ids["pfirst"],ids["psecond"]])))
            db.execute(delete(GameParticipant).where(GameParticipant.id.in_([ids["pfirst"],ids["psecond"]])))
            offer=WaitlistOffer(game_id=ids["game"],opened_at=utc_now(),expires_at=utc_now()+timedelta(minutes=10),status="OPEN")
            db.add(offer);db.flush();offer_id=offer.id
            for who in ("first","second"):
                db.add(WaitlistEntry(game_id=ids["game"],user_id=ids[who],status="WAITING",joined_at=utc_now(),offer_id=offer_id))
            db.commit()
            yield engine,ids,offer_id
        finally:
            db.rollback()
            offers=select(WaitlistOffer.id).where(WaitlistOffer.game_id==ids["game"])
            db.execute(delete(WaitlistNotice).where(WaitlistNotice.offer_id.in_(offers)))
            db.execute(delete(WaitlistEntry).where(WaitlistEntry.game_id==ids["game"]))
            db.execute(delete(WaitlistOffer).where(WaitlistOffer.game_id==ids["game"]))
            db.commit()


def test_simultaneous_claims_never_overfill(offered):
    engine,ids,offer=offered;barrier=Barrier(2)
    def claim(who):
        with Session(engine) as db:
            barrier.wait(timeout=10)
            try:
                return Eligible(db).operate(game_id=ids["game"],actor_id=ids[who],action="claim",offer_id=offer)["status"]
            except WaitlistConflict:
                return "CONFLICT"
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(claim,who) for who in ("first","second")]
        results=[f.result(timeout=30) for f in futures]
    assert sorted(results)==["CONFIRMED","CONFLICT"]
    with Session(engine) as db:
        assert len(list(db.scalars(select(GameParticipant.id).where(GameParticipant.game_id==ids["game"],GameParticipant.status==ParticipantStatus.CONFIRMED))))==2
        from app.models.game import GameParticipationEvent
        assert len(list(db.scalars(select(GameParticipationEvent.id).where(GameParticipationEvent.game_id==ids["game"]))))==1
        assert db.get(WaitlistOffer,offer).status=="TAKEN"
        assert len(list(db.scalars(select(WaitlistEntry.id).where(WaitlistEntry.game_id==ids["game"],WaitlistEntry.status=="CLAIMED"))))==1

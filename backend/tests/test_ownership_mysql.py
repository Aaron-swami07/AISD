"""Opt-in tests only, using existing UUID-scoped disposable MySQL fixture."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from tests.test_leave_recovery_mysql import scenario
from app.models.game import GameParticipant, Game
from app.models.enums import ParticipantStatus, GameStatus
from app.models.ownership import OwnershipOffer, OwnershipNotice
from app.services.ownership import OwnershipService, OwnershipConflict

pytestmark=pytest.mark.integration


class Eligible(OwnershipService):
    def require_restrictions(self,actor): pass


@pytest.fixture
def offered(scenario):
    engine,ids=scenario
    with Session(engine) as db:
        try:
            for key in ("first","second"):
                db.get(GameParticipant,ids["p"+key]).status=ParticipantStatus.CONFIRMED
            db.commit()
            offer=Eligible(db).operate(game_id=ids["game"],actor_id=ids["owner"],action="open",reason="Test inability")
            yield engine,ids,offer["offer_id"]
        finally:
            db.rollback()
            offers=select(OwnershipOffer.id).where(OwnershipOffer.game_id==ids["game"])
            db.execute(delete(OwnershipNotice).where(OwnershipNotice.offer_id.in_(offers)))
            db.execute(delete(OwnershipOffer).where(OwnershipOffer.game_id==ids["game"]))
            db.commit()


def test_first_concurrent_eligible_claim_wins(offered):
    engine,ids,offer=offered;barrier=Barrier(2)
    def claim(who):
        with Session(engine) as db:
            barrier.wait(timeout=10)
            try:
                return Eligible(db).operate(game_id=ids["game"],actor_id=ids[who],action="claim",offer_id=offer)["status"]
            except OwnershipConflict: return "CONFLICT"
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(claim,key) for key in ("first","second")]
        results=[f.result(timeout=30) for f in futures]
    assert sorted(results)==["CLAIMED","CONFLICT"]
    with Session(engine) as db:
        game=db.get(Game,ids["game"])
        assert game.creator_id==ids["owner"]
        assert game.current_owner_id in (ids["first"],ids["second"])
        from app.models.game import GameLifecycleEvent
        assert len(list(db.scalars(select(GameLifecycleEvent.id).where(
            GameLifecycleEvent.game_id==ids["game"],GameLifecycleEvent.event_type=="OWNERSHIP_TRANSFERRED"))))==1
        assert db.get(OwnershipOffer,offer).status=="CLAIMED"


def test_mysql_transfer_failure_rolls_back(offered,monkeypatch):
    engine,ids,offer=offered
    with Session(engine) as db:
        def fail(): raise RuntimeError("injected failure")
        monkeypatch.setattr(db,"commit",fail)
        with pytest.raises(RuntimeError):
            Eligible(db).operate(game_id=ids["game"],actor_id=ids["first"],action="claim",offer_id=offer)
    with Session(engine) as db:
        assert db.get(Game,ids["game"]).current_owner_id is None
        assert db.get(OwnershipOffer,offer).status=="OPEN"

"""Prepared worker/HTTP races. Execution requires owner-approved fixture writes."""
import time
from datetime import timedelta
from uuid import uuid4
import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session,sessionmaker
from fastapi.testclient import TestClient
from tests.test_worker_mysql import worker_case,real_scenario,scenario,setup_clock
from tests.test_leave_recovery_mysql import race
from app.worker import process_game,process_restriction
from app.models.game import Game,GameParticipant,GameLifecycleEvent
from app.models.enums import GameStatus,ParticipantStatus,UserRole
from app.models.waitlist import WaitlistEntry,WaitlistOffer
from app.models.ownership import OwnershipOffer,OwnershipNotice
from app.models.notifications import Notification,NotificationDelivery
from app.models.restrictions import RestrictionState
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.services.lifecycle import database_now
from app.services.ownership import OwnershipService

pytestmark=pytest.mark.integration


@pytest.fixture
def race_case(worker_case,monkeypatch):
    engine,ids=worker_case
    from app.main import app
    from app.db.session import get_db
    from app.core.config import settings
    from app.core.security import create_access_token
    monkeypatch.setattr(settings,"JWT_SECRET_KEY","worker-api-race-test-key-never-for-deployment")
    factory=sessionmaker(bind=engine,autoflush=False)
    def request_db():
        with factory() as db:
            try:yield db
            finally:db.rollback()
    old=dict(app.dependency_overrides);app.dependency_overrides[get_db]=request_db
    tokens={key:create_access_token(subject=ids[key],role=UserRole.SPORTS_COORDINATOR if key=="coordinator" else UserRole.STUDENT)[0]
            for key in ("owner","first","second","coordinator")}
    try:
        with TestClient(app,raise_server_exceptions=False) as client:
            yield engine,ids,factory,client,tokens
    finally:
        app.dependency_overrides.clear();app.dependency_overrides.update(old)


def request(client,tokens,who,path,payload=None):
    # Documented transient responses are retried, never counted as success.
    for attempt in range(3):
        response=client.post(path,headers={"Authorization":"Bearer "+tokens[who]},json=payload or {})
        if response.status_code!=503:return response
        if attempt==2:raise AssertionError("API remained unavailable after bounded retries: "+response.text)
        time.sleep(.01)


def worker(factory,gid,cutoff):
    for attempt in range(3):
        try:return process_game(factory,gid,cutoff)
        except OperationalError as exc:
            code=getattr(exc.orig,"args",(None,))[0]
            if code not in (1205,1213) or attempt==2:raise
        except RuntimeError as exc:
            if "Membership changed" not in str(exc) or attempt==2:raise
        time.sleep(.01)


@pytest.mark.parametrize("ready,expected",[(True,200),(False,409)])
def test_worker_checkpoint_vs_http_join(race_case,ready,expected):
    engine,ids,factory,client,tokens=race_case;cutoff=setup_clock(engine,ids,ready=ready)
    with Session(engine) as db:
        db.get(Game,ids["game"]).target_player_count=3;db.commit()
    results=race([lambda:worker(factory,ids["game"],cutoff),
        lambda:request(client,tokens,"second",f"/api/v1/games/{ids['game']}/participants")])
    assert results[1].status_code==expected,results[1].text
    with Session(engine) as db:
        game=db.get(Game,ids["game"])
        if ready:
            assert game.readiness_player_count==2
            assert len(list(db.scalars(select(GameParticipant.id).where(GameParticipant.game_id==game.id,GameParticipant.status==ParticipantStatus.CONFIRMED))))==3
        else:
            assert game.status is GameStatus.CANCELLED
            assert not list(db.scalars(select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id==game.id)))


def test_worker_completion_vs_late_http_join(race_case):
    engine,ids,factory,client,tokens=race_case;cutoff=setup_clock(engine,ids)
    with Session(engine) as db:
        game=db.get(Game,ids["game"]);now=database_now(db)
        game.status=GameStatus.IN_PROGRESS;game.readiness_checked_at=now-timedelta(hours=6);game.readiness_player_count=2
        game.scheduled_start_at=now-timedelta(hours=2);game.actual_end_at=now-timedelta(hours=1)
        db.commit()
    results=race([lambda:worker(factory,ids["game"],cutoff),lambda:request(client,tokens,"second",f"/api/v1/games/{ids['game']}/participants")])
    assert results[1].status_code==409
    with Session(engine) as db:assert db.get(Game,ids["game"]).status is GameStatus.COMPLETED


def test_worker_waitlist_expiry_vs_http_claim(race_case):
    engine,ids,factory,client,tokens=race_case;cutoff=setup_clock(engine,ids)
    with Session(engine) as db:
        game=db.get(Game,ids["game"]);game.target_player_count=3;now=database_now(db)
        offer=WaitlistOffer(game_id=game.id,opened_at=now-timedelta(minutes=11),expires_at=now-timedelta(minutes=1),status="OPEN")
        db.add(offer);db.flush();offer_id=offer.id
        db.add(WaitlistEntry(game_id=game.id,user_id=ids["second"],status="WAITING",joined_at=now-timedelta(minutes=12),offer_id=offer.id));db.commit()
    results=race([lambda:worker(factory,ids["game"],cutoff),lambda:request(client,tokens,"second",f"/api/v1/games/{ids['game']}/waitlist/claim",{"offer_id":offer_id})])
    assert results[1].status_code==409
    with Session(engine) as db:
        assert db.get(WaitlistOffer,offer_id).status=="EXPIRED"
        assert db.scalar(select(WaitlistEntry).where(WaitlistEntry.game_id==ids["game"])).status=="EXPIRED"


@pytest.mark.parametrize("expired,expected",[(False,200),(True,409)])
def test_worker_vs_http_ownership_claim(race_case,expired,expected):
    engine,ids,factory,client,tokens=race_case;cutoff=setup_clock(engine,ids)
    with Session(engine) as db:
        result=OwnershipService(db).operate(game_id=ids["game"],actor_id=ids["owner"],action="open",reason="Test explicit inability")
        if expired:db.get(OwnershipOffer,result["offer_id"]).expires_at=database_now(db)-timedelta(seconds=1);db.commit()
    results=race([lambda:worker(factory,ids["game"],cutoff),lambda:request(client,tokens,"first",f"/api/v1/games/{ids['game']}/ownership/claim",{"offer_id":result["offer_id"]})])
    assert results[1].status_code==expected,results[1].text
    with Session(engine) as db:
        game=db.get(Game,ids["game"])
        assert game.creator_id==ids["owner"]
        if expired:assert game.status is GameStatus.CLOSED
        else:assert game.current_owner_id==ids["first"]


def test_worker_restriction_expiry_vs_http_join(race_case):
    engine,ids,factory,client,tokens=race_case;cutoff=setup_clock(engine,ids)
    with Session(engine) as db:
        db.get(Game,ids["game"]).target_player_count=3
        now=database_now(db)
        db.add(RestrictionState(user_id=ids["second"],points=5,restricted_until=now-timedelta(seconds=1),cycle_started_at=now-timedelta(hours=73),reviewed=True));db.commit()
    results=race([lambda:process_restriction(factory,ids["second"],cutoff),lambda:request(client,tokens,"second",f"/api/v1/games/{ids['game']}/participants")])
    assert results[1].status_code==200,results[1].text
    with Session(engine) as db:
        row=db.get(RestrictionState,ids["second"]);assert row.points==0 and row.restricted_until is None


def test_worker_readiness_vs_coordinator_http_cancellation(race_case):
    engine,ids,factory,client,tokens=race_case;cutoff=setup_clock(engine,ids)
    results=race([lambda:worker(factory,ids["game"],cutoff),lambda:request(client,tokens,"coordinator",f"/api/v1/games/{ids['game']}/coordinator-cancel",{"reason":"Test operational cancellation"})])
    assert results[1].status_code==200,results[1].text
    with Session(engine) as db:
        assert db.get(Game,ids["game"]).status is GameStatus.CANCELLED
        assert not list(db.scalars(select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id==ids["game"])))

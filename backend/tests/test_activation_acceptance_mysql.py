"""Activation blockers: real restrictions, cross-workflow races and HTTP checks.

Collection is read-only. Execution requires separate approval for test-owned
writes/timetable generation/cleanup in the exclusively used unisport_ai_test.
"""
from datetime import timedelta
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL

import pytest
from sqlalchemy import select, delete
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from tests.test_real_restrictions_mysql import real_scenario, scenario, prepare_action, restrict, invoke
from tests.test_leave_recovery_mysql import race
from app.models.game import Game, GameParticipant, GameParticipationEvent, GameLifecycleEvent
from app.models.enums import GameStatus, ParticipantStatus, UserRole
from app.models.waitlist import WaitlistEntry, WaitlistOffer
from app.models.restrictions import RestrictionState
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.user import User
from app.models.leave_recovery import LeaveRecoveryAttempt
from app.services.game_service import GameService, ParticipationConflictError, GameOwnershipLimitError, GameLockUnavailableError, GameScheduleConflictError
from app.services.ownership import OwnershipService, OwnershipConflict
from app.services.waitlist import WaitlistService, WaitlistConflict
from app.services.leave_recovery import LeaveRecoveryService
from app.services.restrictions import RestrictionService, WaiverConflict
from app.repositories.user_repository import UserRepository
from app.services.slot_service import campus_today, slot_code, DAILY_SLOTS
from app.schemas.game import GameCreateRequest

pytestmark=pytest.mark.integration


def request_for(db,ids,index=0):
    # Two days out avoids overlap with the fixture's six-hour-away game.
    day=campus_today(RestrictionService(db).now())+timedelta(days=2)
    code=slot_code(day,DAILY_SLOTS[index][0])
    return GameCreateRequest(game_format_id=ids["format"],
        starting_slot_id=str(uuid5(NAMESPACE_URL,f"unisport-slot:{code}")),target_player_count=2)


def client_retry(operation):
    """Exercise documented retryable errors; never treat them as success."""
    for attempt in range(3):
        try: return operation()
        except GameLockUnavailableError:
            if attempt==2: raise


def concurrent_creation_quota(real_scenario):
    engine,ids,_=real_scenario
    with Session(engine) as db:
        db.get(Game,ids["game"]).current_owner_id=ids["first"];db.commit()
    def create(index):
        def operation():
            with Session(engine) as db:
                actor=db.get(User,ids["first"])
                try: return GameService(db).create(actor,request_for(db,ids,index)).id
                except GameOwnershipLimitError: return "LIMIT"
        return client_retry(operation)
    results=race([lambda:create(0),lambda:create(1)])
    assert results.count("LIMIT")==1
    with Session(engine) as db:
        owned=list(db.scalars(select(Game.id).where(Game.current_owner_id==ids["first"],Game.status==GameStatus.CONFIRMED)))
        assert len(owned)==2


def creation_vs_cancellation(real_scenario):
    engine,ids,_=real_scenario
    def create():
        def operation():
            with Session(engine) as db:
                return GameService(db).create(db.get(User,ids["owner"]),request_for(db,ids)).id
        return client_retry(operation)
    def cancel():
        def operation():
            with Session(engine) as db:
                return GameService(db).cancel_by_creator(game_id=UUID(ids["game"]),authenticated_actor=db.get(User,ids["owner"]),reason="Fixture cancellation").status
        return client_retry(operation)
    results=race([create,cancel])
    assert results[1] is GameStatus.CANCELLED
    with Session(engine) as db:
        assert db.get(Game,results[0]).status is GameStatus.CONFIRMED
        assert len(list(db.scalars(select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id==ids["game"]))))==1


@pytest.mark.parametrize("other_state",["WAITING","REMOVED","EXPIRED","OFFER_EXPIRED","COMPLETED"])
def test_undo_leave_rechecks_waitlist_commitments(real_scenario,other_state):
    engine,ids,_=real_scenario
    with Session(engine) as db:
        base=db.get(Game,ids["game"])
        other=Game(creator_id=ids["owner"],game_format_id=ids["format"],starting_slot_id=base.starting_slot_id,
            scheduled_start_at=base.scheduled_start_at,actual_end_at=base.actual_end_at,
            booked_slot_count=1,extension_minutes=0,minimum_player_count=2,target_player_count=2,
            status=GameStatus.COMPLETED if other_state=="COMPLETED" else GameStatus.CONFIRMED)
        db.add(other);db.flush()
        entry=WaitlistEntry(game_id=other.id,user_id=ids["first"],joined_at=RestrictionService(db).now(),
            status=other_state if other_state in ("REMOVED","EXPIRED") else "WAITING")
        if other_state=="OFFER_EXPIRED":
            now=RestrictionService(db).now()
            offer=WaitlistOffer(game_id=other.id,opened_at=now-timedelta(minutes=10),expires_at=now-timedelta(microseconds=1),status="OPEN")
            db.add(offer);db.flush();entry.offer_id=offer.id
        db.add(entry);db.commit()
    result=invoke(engine,ids,"recovery")
    assert result["outcome"]==("SCHEDULE_CONFLICT" if other_state=="WAITING" else "RESTORED")


@pytest.mark.parametrize("competitor",["recovery","waitlist_claim"])
def test_real_join_vs_last_seat_claim(real_scenario,competitor):
    engine,ids,_=real_scenario
    with Session(engine) as db:
        db.execute(delete(GameParticipationEvent).where(GameParticipationEvent.participant_id==ids["psecond"]))
        db.execute(delete(GameParticipant).where(GameParticipant.id==ids["psecond"]))
        if competitor=="waitlist_claim":
            db.execute(delete(GameParticipationEvent).where(GameParticipationEvent.participant_id==ids["pfirst"]))
            db.execute(delete(GameParticipant).where(GameParticipant.id==ids["pfirst"]))
            now=RestrictionService(db).now()
            offer=WaitlistOffer(game_id=ids["game"],opened_at=now,expires_at=now+timedelta(minutes=10),status="OPEN")
            db.add(offer);db.flush();ids["offer"]=offer.id
            db.add(WaitlistEntry(game_id=ids["game"],user_id=ids["first"],status="WAITING",joined_at=now,offer_id=offer.id))
        db.commit()
    def join():
        def operation():
            with Session(engine) as db:
                try: return GameService(db).join_game(game_id=UUID(ids["game"]),authenticated_actor=db.get(User,ids["second"])).id
                except ParticipationConflictError: return "CONFLICT"
        return client_retry(operation)
    def claim():
        try:
            result=invoke(engine,ids,"recovery" if competitor=="recovery" else "claim")
            return result.get("outcome",result.get("status"))
        except WaitlistConflict: return "CONFLICT"
    results=race([join,claim])
    assert sum(value in ("RESTORED","CONFIRMED") or value==ids["game"] for value in results)==1
    with Session(engine) as db:
        assert len(list(db.scalars(select(GameParticipant.id).where(GameParticipant.game_id==ids["game"],GameParticipant.status==ParticipantStatus.CONFIRMED))))==2


def test_real_simultaneous_ownership_claims(real_scenario):
    engine,ids,_=real_scenario
    with Session(engine) as db:
        for who in ("first","second"): db.get(GameParticipant,ids["p"+who]).status=ParticipantStatus.CONFIRMED
        db.commit()
        offer=OwnershipService(db).operate(game_id=ids["game"],actor_id=ids["owner"],action="open",reason="Fixture absence")
    def claim(who):
        with Session(engine) as db:
            try: return OwnershipService(db).operate(game_id=ids["game"],actor_id=ids[who],action="claim",offer_id=offer["offer_id"])["status"]
            except OwnershipConflict: return "CONFLICT"
    assert sorted(race([lambda:claim("first"),lambda:claim("second")]))==["CLAIMED","CONFLICT"]


def test_restriction_threshold_racing_join_preserves_existing_commitment(real_scenario):
    engine,ids,_=real_scenario;prepare_action(engine,ids,"join")
    def join():
        def operation():
            try: invoke(engine,ids,"join");return "JOINED"
            except ParticipationConflictError: return "RESTRICTED"
        return client_retry(operation)
    results=race([join,lambda:restrict(engine,ids["first"])])
    with Session(engine) as db:
        assert db.get(RestrictionState,ids["first"]).points==5
        member=db.scalar(select(GameParticipant).where(GameParticipant.game_id==ids["game"],GameParticipant.user_id==ids["first"]))
        assert (member is not None)==(results[0]=="JOINED")
    with pytest.raises(ParticipationConflictError,match="restricted"): invoke(engine,ids,"join")


def test_waiver_approval_racing_join_rechecks_eligibility(real_scenario):
    engine,ids,_=real_scenario;prepare_action(engine,ids,"join")
    with Session(engine) as db:
        UserRepository(db).get_by_id(ids["first"],for_update=True)
        service=RestrictionService(db);now=service.now()
        service.apply_penalty_locked(ids["first"],5,now)
        event=GameLifecycleEvent(game_id=ids["game"],actor_user_id=ids["first"],event_type="TEST_CANCELLATION",occurred_at=now)
        db.add(event);db.flush()
        penalty=GamePenaltyLedgerEntry(user_id=ids["first"],game_id=ids["game"],source_event_id=event.id,points_delta=1,created_at=now)
        db.add(penalty);db.commit()
        waiver=service.request_waiver(actor_id=ids["first"],penalty_id=penalty.id,reason="Fixture emergency")
    def approve():
        with Session(engine) as db:
            return RestrictionService(db).review_waiver(actor_id=ids["coordinator"],waiver_id=waiver["id"],approve=True,reason="Verified fixture evidence")["status"]
    def join():
        def operation():
            try: invoke(engine,ids,"join");return "JOINED"
            except ParticipationConflictError: return "RESTRICTED"
        return client_retry(operation)
    results=race([join,approve])
    assert results[1]=="APPROVED"
    if results[0]=="RESTRICTED": assert invoke(engine,ids,"join").confirmed_player_count==2
    with Session(engine) as db:
        assert db.get(RestrictionState,ids["first"]).points==4
        assert len(list(db.scalars(select(GameParticipant.id).where(GameParticipant.game_id==ids["game"],GameParticipant.user_id==ids["first"],GameParticipant.status==ParticipantStatus.CONFIRMED))))==1


@pytest.fixture
def http_client(real_scenario,monkeypatch):
    engine,ids,gate=real_scenario
    from app.main import app
    from app.db.session import get_db
    from app.core.config import settings
    monkeypatch.setattr(settings,"JWT_SECRET_KEY","acceptance-only-jwt-secret-not-for-deployment")
    def db_session():
        with Session(engine,autoflush=False) as db:
            try: yield db
            finally: db.rollback()
    old=dict(app.dependency_overrides)
    app.dependency_overrides[get_db]=db_session
    try:
        with TestClient(app,raise_server_exceptions=False) as client:
            yield client,engine,ids,gate
    finally:
        app.dependency_overrides.clear();app.dependency_overrides.update(old)


def headers(ids,who="first"):
    from app.core.security import create_access_token
    token,_=create_access_token(subject=ids[who],role=UserRole.STUDENT if who!="coordinator" else UserRole.SPORTS_COORDINATOR)
    return {"Authorization":"Bearer "+token}


@pytest.mark.parametrize("operation",["join","waitlist","claim","ownership","recovery"])
@pytest.mark.parametrize("restricted",[False,True])
def test_http_real_restriction_contract(http_client,operation,restricted):
    client,engine,ids,_=http_client
    prepare_action(engine,ids,operation)
    if restricted: restrict(engine,ids["first"])
    paths={"join":"participants","waitlist":"waitlist","claim":"waitlist/claim","ownership":"ownership/claim","recovery":"participants/me/undo-leave"}
    payload={"offer_id":ids["offer"]} if operation in ("claim","ownership") else {}
    if operation=="recovery": payload={"leave_event_id":ids["efirst"],"request_id":str(uuid4())}
    response=client.post(f"/api/v1/games/{ids['game']}/{paths[operation]}",headers=headers(ids),json=payload)
    assert response.status_code==(409 if restricted else 200),response.text
    if restricted: assert "restrict" in response.text.lower()


def test_http_auth_validation_and_gate_stay_enforced(http_client,monkeypatch):
    client,engine,ids,gate=http_client
    path=f"/api/v1/games/{ids['game']}/participants/me/undo-leave"
    payload={"leave_event_id":ids["efirst"],"request_id":str(uuid4())}
    assert client.post(path,json=payload).status_code==401
    assert client.post(path,headers=headers(ids,"coordinator"),json=payload).status_code==403
    assert client.post(path,headers=headers(ids),json={**payload,"actor_id":ids["owner"]}).status_code==422
    monkeypatch.setattr(RestrictionService,"require_activation",gate)
    assert client.post(path,headers=headers(ids),json=payload).status_code==503

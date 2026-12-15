"""Real restriction integration; additional writes require explicit approval.

The process-local activation seam permits exercise of otherwise gated paths.
No eligibility method is replaced; production source/gates remain unchanged.
"""
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from tests.test_leave_recovery_mysql import scenario, race
from app.models.game import Game, GameParticipant, GameParticipationEvent, GameLifecycleEvent
from app.models.game_slot import CollegeTimeSlot, GameSlotReservation
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.leave_recovery import LeaveRecoveryAttempt
from app.models.waitlist import WaitlistEntry, WaitlistOffer, WaitlistNotice
from app.models.ownership import OwnershipOffer, OwnershipNotice
from app.models.restrictions import RestrictionState, RestrictionEvent, PenaltyWaiver
from app.models.enums import ParticipantStatus, GameStatus
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.game import GameCreateRequest
from app.services.game_service import GameService, ParticipationConflictError, RestrictionServiceUnavailableError
from app.services.leave_recovery import LeaveRecoveryService
from app.services.waitlist import WaitlistService, WaitlistConflict
from app.services.ownership import OwnershipService, OwnershipConflict
from app.services.restrictions import RestrictionService
from app.services.slot_service import SlotService, campus_today, DAILY_SLOTS, slot_code
from uuid import NAMESPACE_URL, uuid5

pytestmark=pytest.mark.integration


@pytest.fixture
def real_scenario(scenario,monkeypatch):
    engine,ids=scenario
    # This module is allowed only on the named, empty disposable database.
    # Current fixture rows exist, but unrelated games/slots may not be touched.
    with Session(engine) as db:
        assert not list(db.scalars(select(Game.id).where(Game.id!=ids["game"])))
        original_slots=set(db.scalars(select(CollegeTimeSlot.id)))
    original_gate=RestrictionService.require_activation
    monkeypatch.setattr(RestrictionService,"require_activation",lambda self:None)
    try:
        yield engine,ids,original_gate
    finally:
        # Restore activation even if assertions fail; clean only UUID-owned facts.
        monkeypatch.setattr(RestrictionService,"require_activation",original_gate)
        users=[ids[key] for key in ("owner","first","second","coordinator")]
        with Session(engine) as db:
            games=list(db.scalars(select(Game.id).where(Game.creator_id.in_(users))))
            from sqlalchemy import inspect
            from app.models.notifications import Notification,NotificationDelivery
            if "notifications" in inspect(engine).get_table_names():
                notices=select(Notification.id).where(Notification.user_id.in_(users))
                db.execute(delete(NotificationDelivery).where(NotificationDelivery.notification_id.in_(notices)))
                db.execute(delete(Notification).where(Notification.user_id.in_(users)))
            db.execute(delete(PenaltyWaiver).where(PenaltyWaiver.requested_by.in_(users)))
            db.execute(delete(RestrictionEvent).where(RestrictionEvent.user_id.in_(users)))
            db.execute(delete(RestrictionState).where(RestrictionState.user_id.in_(users)))
            for notice,offer in ((WaitlistNotice,WaitlistOffer),(OwnershipNotice,OwnershipOffer)):
                db.execute(delete(notice).where(notice.offer_id.in_(select(offer.id).where(offer.game_id.in_(games)))))
            db.execute(delete(WaitlistEntry).where(WaitlistEntry.game_id.in_(games)))
            db.execute(delete(WaitlistOffer).where(WaitlistOffer.game_id.in_(games)))
            db.execute(delete(OwnershipOffer).where(OwnershipOffer.game_id.in_(games)))
            for model in (LeaveRecoveryAttempt,GamePenaltyLedgerEntry,GameParticipationEvent,GameLifecycleEvent,GameSlotReservation,GameParticipant):
                db.execute(delete(model).where(model.game_id.in_(games)))
            db.execute(delete(Game).where(Game.id.in_(games),Game.id!=ids["game"]))
            # Only generated timetable rows absent at setup, with no references.
            generated=set(db.scalars(select(CollegeTimeSlot.id)))-original_slots
            for slot_id in generated:
                assert not db.scalar(select(Game.id).where(Game.starting_slot_id==slot_id))
                assert not db.scalar(select(GameSlotReservation.id).where(GameSlotReservation.slot_id==slot_id))
            if generated: db.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id.in_(generated)))
            db.commit()


def restrict(engine,uid,points=5):
    with Session(engine) as db:
        UserRepository(db).get_by_id(uid,for_update=True,populate_existing=True)
        service=RestrictionService(db)
        service.apply_penalty_locked(uid,points,service.now());db.commit()


def prepare_action(engine,ids,operation):
    with Session(engine) as db:
        game=db.get(Game,ids["game"])
        if operation in ("join","waitlist","claim"):
            db.execute(delete(GameParticipationEvent).where(GameParticipationEvent.participant_id==ids["pfirst"]))
            db.execute(delete(GameParticipant).where(GameParticipant.id==ids["pfirst"]))
        if operation in ("waitlist","claim"):
            db.get(GameParticipant,ids["psecond"]).status=ParticipantStatus.CONFIRMED
        db.commit()
        if operation=="claim":
            WaitlistService(db).operate(game_id=game.id,actor_id=ids["first"],action="join")
            db.get(GameParticipant,ids["psecond"]).status=ParticipantStatus.LEFT
            WaitlistService(db).maintain_locked(game,RestrictionService(db).now());db.commit()
            ids["offer"]=db.scalar(select(WaitlistOffer.id).where(WaitlistOffer.game_id==game.id))
        if operation=="ownership":
            db.get(GameParticipant,ids["pfirst"]).status=ParticipantStatus.CONFIRMED;db.commit()
            ids["offer"]=OwnershipService(db).operate(game_id=game.id,actor_id=ids["owner"],action="open",reason="Verified test absence")["offer_id"]


def invoke(engine,ids,operation):
    with Session(engine) as db:
        if operation=="join":
            return GameService(db).join_game(game_id=UUID(ids["game"]),authenticated_actor=db.get(User,ids["first"]))
        if operation in ("waitlist","claim"):
            return WaitlistService(db).operate(game_id=ids["game"],actor_id=ids["first"],action="join" if operation=="waitlist" else "claim",offer_id=ids.get("offer"))
        if operation=="ownership":
            return OwnershipService(db).operate(game_id=ids["game"],actor_id=ids["first"],action="claim",offer_id=ids["offer"])
        return LeaveRecoveryService(db).recover(game_id=UUID(ids["game"]),actor_id=ids["first"],leave_event_id=UUID(ids["efirst"]),request_id=uuid4())


@pytest.mark.parametrize("operation",["join","waitlist","claim","ownership","recovery"])
@pytest.mark.parametrize("restricted",[False,True])
def test_real_restrictions_allow_or_deny_each_operation(real_scenario,operation,restricted):
    engine,ids,_=real_scenario
    prepare_action(engine,ids,operation)
    if restricted: restrict(engine,ids["first"])
    if restricted and operation!="recovery":
        with pytest.raises((ParticipationConflictError,WaitlistConflict,OwnershipConflict),match="restricted"):
            invoke(engine,ids,operation)
    else:
        result=invoke(engine,ids,operation)
        if operation=="recovery": assert result["outcome"]==("RESTRICTED" if restricted else "RESTORED")
        elif operation=="join": assert result.confirmed_player_count==2
        else: assert result["status"] in ("WAITING","CONFIRMED","CLAIMED")
    if restricted:
        with Session(engine) as db:
            assert db.get(RestrictionState,ids["first"]).points==5
            assert db.get(Game,ids["game"]).creator_id==ids["owner"]


def test_expired_restriction_resets_and_allows_real_claim(real_scenario):
    engine,ids,_=real_scenario
    prepare_action(engine,ids,"claim");restrict(engine,ids["first"])
    with Session(engine) as db:
        state=db.get(RestrictionState,ids["first"])
        state.restricted_until=RestrictionService(db).now()-timedelta(microseconds=1);db.commit()
    assert invoke(engine,ids,"claim")["status"]=="CONFIRMED"
    with Session(engine) as db:
        assert db.get(RestrictionState,ids["first"]).points==0


def test_real_checks_serialize_competing_recovery(real_scenario):
    engine,ids,_=real_scenario
    def claim(who):
        with Session(engine) as db:
            return LeaveRecoveryService(db).recover(game_id=UUID(ids["game"]),actor_id=ids[who],leave_event_id=UUID(ids["e"+who]),request_id=uuid4())["outcome"]
    assert sorted(race([lambda:claim("first"),lambda:claim("second")]))==["RESTORED","SEAT_UNAVAILABLE"]


def test_production_activation_still_denies_real_claim(real_scenario,monkeypatch):
    engine,ids,original_gate=real_scenario
    monkeypatch.setattr(RestrictionService,"require_activation",original_gate)
    with pytest.raises(RestrictionServiceUnavailableError): invoke(engine,ids,"recovery")


@pytest.mark.parametrize("restricted",[False,True])
def test_real_creation_restriction_and_transactional_reservations(real_scenario,restricted):
    engine,ids,_=real_scenario
    if restricted: restrict(engine,ids["first"])
    with Session(engine) as db:
        tomorrow=campus_today(RestrictionService(db).now())+timedelta(days=1)
        code=slot_code(tomorrow,DAILY_SLOTS[0][0])
        request=GameCreateRequest(game_format_id=ids["format"],
            starting_slot_id=str(uuid5(NAMESPACE_URL,f"unisport-slot:{code}")),extension_minutes=30,target_player_count=2)
        actor=db.get(User,ids["first"])
        if restricted:
            with pytest.raises(ParticipationConflictError,match="restricted"): GameService(db).create(actor,request)
            assert not list(db.scalars(select(Game.id).where(Game.creator_id==ids["first"])))
        else:
            result=GameService(db).create(actor,request)
            assert result.confirmed_player_count==1 and result.booked_slot_count==2
            assert len(list(db.scalars(select(GameSlotReservation.id).where(GameSlotReservation.game_id==result.id))))==2


def test_two_owned_games_limit_with_real_restrictions(real_scenario):
    engine,ids,_=real_scenario
    prepare_action(engine,ids,"ownership")
    with Session(engine) as db:
        game=db.get(Game,ids["game"])
        for _ in range(2):
            db.add(Game(creator_id=ids["first"],current_owner_id=ids["first"],game_format_id=game.game_format_id,
                scheduled_start_at=game.scheduled_start_at,minimum_player_count=2,target_player_count=2,status=GameStatus.CONFIRMED))
        db.commit()
    with pytest.raises(OwnershipConflict,match="Maximum two"): invoke(engine,ids,"ownership")


def test_real_waiver_restores_claim_eligibility(real_scenario):
    engine,ids,_=real_scenario
    prepare_action(engine,ids,"claim")
    with Session(engine) as db:
        UserRepository(db).get_by_id(ids["first"],for_update=True)
        service=RestrictionService(db);now=service.now()
        service.apply_penalty_locked(ids["first"],5,now)
        event=GameLifecycleEvent(game_id=ids["game"],actor_user_id=ids["first"],event_type="TEST_CANCELLATION",occurred_at=now)
        db.add(event);db.flush()
        penalty=GamePenaltyLedgerEntry(user_id=ids["first"],game_id=ids["game"],source_event_id=event.id,points_delta=1,created_at=now)
        db.add(penalty);db.commit()
        waiver=service.request_waiver(actor_id=ids["first"],penalty_id=penalty.id,reason="Verified fixture emergency")
        service.review_waiver(actor_id=ids["coordinator"],waiver_id=waiver["id"],approve=True,reason="Fixture evidence accepted")
    assert invoke(engine,ids,"claim")["status"]=="CONFIRMED"

from datetime import timedelta
from uuid import uuid4, UUID
import pytest
from sqlalchemy import select
from tests.test_games_api import games_env, FIXED_NOW, _seed_confirmed_game
from app.models.game import Game, GameParticipant, GameLifecycleEvent, GameParticipationEvent
from app.models.game_slot import CollegeTimeSlot
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.ownership import OwnershipOffer, OwnershipNotice
from app.models.enums import GameStatus, ParticipantStatus, GameParticipationEventType
from app.services.ownership import OwnershipService, OwnershipConflict, owner_id
from app.services.game_service import GameService, RestrictionServiceUnavailableError, GameCancellationForbiddenError


class Eligible(OwnershipService):
    def require_restrictions(self,actor): pass
    def now(self): return FIXED_NOW


@pytest.fixture
def scenario(games_env):
    env=games_env;db=env["session"]
    created=FIXED_NOW-timedelta(days=1)
    game=_seed_confirmed_game(env,created_at=created)
    slot=db.scalar(select(CollegeTimeSlot).order_by(CollegeTimeSlot.start_time).limit(1))
    game.starting_slot_id=slot.id;game.booked_slot_count=1;game.extension_minutes=0
    game.actual_end_at=game.scheduled_start_at+timedelta(hours=1)
    member=GameParticipant(game_id=game.id,user_id=env["other_student"].id,status=ParticipantStatus.CONFIRMED,created_at=created)
    db.add(member);db.flush()
    db.add(GameParticipationEvent(game_id=game.id,participant_id=member.id,actor_user_id=member.user_id,
        event_type=GameParticipationEventType.JOINED,new_status=ParticipantStatus.CONFIRMED,sequence_number=1,occurred_at=created))
    db.commit()
    return env,game


def open_offer(env,game):
    return Eligible(env["session"]).operate(game_id=game.id,actor_id=env["student"].id,action="open",reason="Cannot attend")


def test_shared_window_and_gate(scenario):
    env,game=scenario;result=open_offer(env,game)
    assert result["expires_at"]==FIXED_NOW+timedelta(minutes=10)
    notices=list(env["session"].scalars(select(OwnershipNotice)))
    assert [n.user_id for n in notices]==[env["other_student"].id]
    with pytest.raises(RestrictionServiceUnavailableError):
        OwnershipService(env["session"]).operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=result["offer_id"])
    assert game.current_owner_id is None


def test_transfer_preserves_creator_and_moves_authority_and_penalty(scenario):
    env,game=scenario;result=open_offer(env,game);original=game.creator_id
    result=Eligible(env["session"]).operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=result["offer_id"])
    assert result["status"]=="CLAIMED" and game.creator_id==original
    assert game.current_owner_id==env["other_student"].id
    service=GameService(env["session"])
    with pytest.raises(GameCancellationForbiddenError):
        service.cancel_by_creator(game_id=UUID(game.id),authenticated_actor=env["student"],reason=None)
    service.cancel_by_creator(game_id=UUID(game.id),authenticated_actor=env["other_student"],reason=None)
    assert env["session"].scalar(select(GamePenaltyLedgerEntry)).user_id==env["other_student"].id


def test_two_owned_games_reject_third(scenario):
    env,game=scenario;db=env["session"];result=open_offer(env,game)
    for _ in range(2):
        db.add(Game(creator_id=env["student"].id,current_owner_id=env["other_student"].id,
            game_format_id=game.game_format_id,scheduled_start_at=game.scheduled_start_at,
            minimum_player_count=2,target_player_count=4,status=GameStatus.CONFIRMED))
    db.commit()
    with pytest.raises(OwnershipConflict,match="Maximum two"):
        Eligible(db).operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=result["offer_id"])
    assert owner_id(game)==env["student"].id


def test_exact_expiry_closes_without_penalty(scenario):
    env,game=scenario;result=open_offer(env,game);db=env["session"]
    class Expired(Eligible):
        def now(self): return FIXED_NOW+timedelta(minutes=10)
    with pytest.raises(OwnershipConflict):
        Expired(db).operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=result["offer_id"])
    assert game.status is GameStatus.CLOSED
    assert db.get(OwnershipOffer,result["offer_id"]).status=="EXPIRED"
    assert not list(db.scalars(select(GamePenaltyLedgerEntry)))


def test_final_four_hours_and_verified_coordinator(scenario):
    env,game=scenario;db=env["session"]
    game.scheduled_start_at=FIXED_NOW+timedelta(hours=1)
    game.actual_end_at=game.scheduled_start_at+timedelta(hours=1);db.commit()
    result=Eligible(db).operate(game_id=game.id,actor_id=env["coordinator"].id,action="open",reason="Verified inability")
    with pytest.raises(OwnershipConflict):
        Eligible(db).operate(game_id=game.id,actor_id=env["coordinator"].id,action="claim",offer_id=result["offer_id"])
    assert Eligible(db).operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=result["offer_id"])["status"]=="CLAIMED"


def test_unauthorized_and_duplicate_open(scenario):
    env,game=scenario
    with pytest.raises(OwnershipConflict):
        Eligible(env["session"]).operate(game_id=game.id,actor_id=env["other_student"].id,action="open",reason="No")
    open_offer(env,game)
    with pytest.raises(OwnershipConflict,match="already open"): open_offer(env,game)


def test_transfer_rollback(scenario,monkeypatch):
    env,game=scenario;result=open_offer(env,game);db=env["session"]
    def fail(): raise RuntimeError("injected")
    monkeypatch.setattr(db,"commit",fail)
    with pytest.raises(RuntimeError):
        Eligible(db).operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=result["offer_id"])
    assert game.current_owner_id is None
    assert db.get(OwnershipOffer,result["offer_id"]).status=="OPEN"


def test_api_gate_and_forged_successor(scenario,monkeypatch):
    monkeypatch.setattr("app.services.ownership.utc_now",lambda:FIXED_NOW)
    env,game=scenario;url=f"/api/v1/games/{game.id}/ownership"
    result=env["client"].post(url+"/relinquish",headers=env["student_headers"],json={"reason":"Unavailable"})
    assert result.status_code==200
    assert env["client"].post(url+"/claim",headers=env["other_student_headers"],json={"offer_id":result.json()["offer_id"]}).status_code==503
    assert env["client"].post(url+"/relinquish",headers=env["coordinator_headers"],json={"reason":"Verified","successor_id":env["other_student"].id}).status_code==422


def test_creator_identity_immutable(scenario):
    env,game=scenario
    game.creator_id=env["other_student"].id
    with pytest.raises(ValueError,match="immutable"):
        env["session"].flush()
    env["session"].rollback()


def test_no_successor_closes_immediately(scenario):
    env,game=scenario;db=env["session"]
    member=db.scalar(select(GameParticipant).where(GameParticipant.game_id==game.id,GameParticipant.user_id==env["other_student"].id))
    member.status=ParticipantStatus.LEFT;db.commit()
    assert open_offer(env,game)["status"]=="EXPIRED"
    assert game.status is GameStatus.CLOSED


def test_migration_compiles_without_backfill():
    from pathlib import Path
    from io import StringIO
    import runpy
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    migration=runpy.run_path(str(Path(__file__).resolve().parents[1]/"alembic/versions/be4e01000001_add_ownership.py"))
    output=StringIO()
    context=MigrationContext.configure(dialect_name="mysql",opts={"as_sql":True,"output_buffer":output})
    with Operations.context(context): migration["upgrade"]()
    sql=output.getvalue()
    assert "current_owner_id" in sql and "uq_ownership_active_game" in sql
    assert "UPDATE games" not in sql and "DELETE FROM" not in sql
    from alembic.util import CommandError
    with Operations.context(context),pytest.raises(CommandError): migration["downgrade"]()


def test_terminal_games_do_not_consume_quota_and_old_creator_can_leave(scenario):
    env,game=scenario;db=env["session"]
    for _ in range(2):
        db.add(Game(creator_id=env["other_student"].id,game_format_id=game.game_format_id,
            scheduled_start_at=game.scheduled_start_at,minimum_player_count=2,
            target_player_count=4,status=GameStatus.COMPLETED))
    db.commit()
    result=open_offer(env,game)
    Eligible(db).operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=result["offer_id"])
    with pytest.raises(Exception) as caught:
        GameService(db).leave_game(game_id=UUID(game.id),authenticated_actor=env["other_student"])
    from app.services.game_service import ParticipationConflictError
    assert isinstance(caught.value,ParticipationConflictError)
    assert GameService(db).leave_game(game_id=UUID(game.id),authenticated_actor=env["student"]).is_creator


def test_only_one_invited_participant_can_win(scenario):
    env,game=scenario;db=env["session"]
    # A second verified student uses the fixture's otherwise inactive student.
    from app.models.user import User
    candidate=User(full_name="Second claimant",email=str(uuid4())+"@kletech.ac.in",
        password_hash="test",is_active=True,is_email_verified=True)
    db.add(candidate);db.flush()
    db.add(GameParticipant(game_id=game.id,user_id=candidate.id,status=ParticipantStatus.CONFIRMED));db.commit()
    result=open_offer(env,game)
    assert len(list(db.scalars(select(OwnershipNotice))))==2
    Eligible(db).operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=result["offer_id"])
    with pytest.raises(OwnershipConflict):
        Eligible(db).operate(game_id=game.id,actor_id=candidate.id,action="claim",offer_id=result["offer_id"])
    assert game.current_owner_id==env["other_student"].id

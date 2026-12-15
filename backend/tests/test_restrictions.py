from datetime import timedelta
from uuid import UUID
import pytest
from sqlalchemy import select
from tests.test_games_api import games_env, FIXED_NOW, _seed_confirmed_game
from app.models.restrictions import RestrictionState, PenaltyWaiver
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.services.restrictions import RestrictionService, StudentRestricted, WaiverConflict
from app.services.game_service import GameService


@pytest.fixture
def scenario(games_env,monkeypatch):
    monkeypatch.setattr("app.services.restrictions.utc_now",lambda:FIXED_NOW)
    env=games_env
    return env,RestrictionService(env["session"])


def test_five_points_restrict_72_hours_and_exact_expiry_resets(scenario):
    env,service=scenario;db=env["session"];uid=env["student"].id
    service.apply_penalty_locked(uid,4,FIXED_NOW);db.commit()
    assert service.assert_allowed_locked(uid).points==4
    service.apply_penalty_locked(uid,1,FIXED_NOW);db.commit()
    state=db.get(RestrictionState,uid)
    assert state.restricted_until==FIXED_NOW+timedelta(hours=72)
    with pytest.raises(StudentRestricted): service.assert_allowed_locked(uid)
    state=service.state_locked(uid,FIXED_NOW+timedelta(hours=72));db.commit()
    assert state.points==0 and state.restricted_until is None


def cancel(env):
    game=_seed_confirmed_game(env)
    GameService(env["session"]).cancel_by_creator(game_id=UUID(game.id),authenticated_actor=env["student"],reason=None)
    return env["session"].scalar(select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id==game.id))


def test_approved_waiver_compensates_ledger_and_clears_restriction(scenario):
    env,service=scenario;db=env["session"];uid=env["student"].id
    service.apply_penalty_locked(uid,4,FIXED_NOW);db.commit()
    penalty=cancel(env)
    assert db.get(RestrictionState,uid).points==5
    result=service.request_waiver(actor_id=uid,penalty_id=penalty.id,reason="Verified emergency")
    service.review_waiver(actor_id=env["coordinator"].id,waiver_id=result["id"],approve=True,reason="Evidence accepted")
    assert db.get(RestrictionState,uid).points==4
    assert db.get(RestrictionState,uid).restricted_until is None
    assert penalty.points_delta==1
    assert sum(db.scalars(select(GamePenaltyLedgerEntry.points_delta)))==0
    with pytest.raises(WaiverConflict):
        service.review_waiver(actor_id=env["coordinator"].id,waiver_id=result["id"],approve=True,reason="Again")


def test_rejected_waiver_retains_points(scenario):
    env,service=scenario;penalty=cancel(env)
    result=service.request_waiver(actor_id=env["student"].id,penalty_id=penalty.id,reason="Emergency")
    service.review_waiver(actor_id=env["coordinator"].id,waiver_id=result["id"],approve=False,reason="Insufficient evidence")
    assert env["session"].get(RestrictionState,env["student"].id).points==1


def test_student_cannot_review_or_waive_others_penalty(scenario):
    env,service=scenario;penalty=cancel(env)
    with pytest.raises(WaiverConflict): service.request_waiver(actor_id=env["other_student"].id,penalty_id=penalty.id,reason="No")
    result=service.request_waiver(actor_id=env["student"].id,penalty_id=penalty.id,reason="Emergency")
    with pytest.raises(WaiverConflict): service.review_waiver(actor_id=env["student"].id,waiver_id=result["id"],approve=True,reason="Forged")


def test_old_cycle_waiver_never_reduces_new_cycle(scenario):
    env,service=scenario;db=env["session"];penalty=cancel(env);uid=env["student"].id
    result=service.request_waiver(actor_id=uid,penalty_id=penalty.id,reason="Emergency")
    state=db.get(RestrictionState,uid);state.cycle_started_at=FIXED_NOW+timedelta(seconds=1);state.points=3;db.commit()
    service.review_waiver(actor_id=env["coordinator"].id,waiver_id=result["id"],approve=True,reason="Accepted")
    assert db.get(RestrictionState,uid).points==3


def test_failed_review_rolls_back_compensation(scenario,monkeypatch):
    env,service=scenario;db=env["session"];penalty=cancel(env)
    result=service.request_waiver(actor_id=env["student"].id,penalty_id=penalty.id,reason="Emergency")
    def fail(): raise RuntimeError("injected")
    monkeypatch.setattr(db,"commit",fail)
    with pytest.raises(RuntimeError): service.review_waiver(actor_id=env["coordinator"].id,waiver_id=result["id"],approve=True,reason="Accepted")
    assert db.get(PenaltyWaiver,result["id"]).status=="PENDING"
    assert len(list(db.scalars(select(GamePenaltyLedgerEntry))))==1


def test_existing_legacy_penalties_require_review(scenario):
    env,service=scenario;db=env["session"];penalty=cancel(env)
    from sqlalchemy import delete
    db.execute(delete(RestrictionState));db.commit()
    from app.services.restrictions import RestrictionUnavailable
    with pytest.raises(RestrictionUnavailable): service.assert_allowed_locked(env["student"].id)


def test_create_and_join_with_restrictions_integrated_in_isolated_test(scenario,monkeypatch):
    env,service=scenario;db=env["session"]
    # Test-only acceptance bypass. Production has no runtime switch.
    monkeypatch.setattr(RestrictionService,"require_activation",lambda self:None)
    from app.models.game_slot import CollegeTimeSlot
    from app.schemas.game import GameCreateRequest
    slot=db.scalar(select(CollegeTimeSlot).order_by(CollegeTimeSlot.start_time).limit(1))
    created=GameService(db).create(env["student"],GameCreateRequest(game_format_id=env["format"].id,
        starting_slot_id=slot.id,extension_minutes=0,target_player_count=4))
    assert created.confirmed_player_count==1
    joined=GameService(db).join_game(game_id=UUID(created.id),authenticated_actor=env["other_student"])
    assert joined.confirmed_player_count==2
    service.apply_penalty_locked(env["other_student"].id,5,FIXED_NOW);db.commit()
    from app.services.game_service import ParticipationConflictError
    with pytest.raises(ParticipationConflictError,match="restricted"):
        GameService(db).join_game(game_id=UUID(created.id),authenticated_actor=env["other_student"])


def test_migration_compiles_without_inventing_restriction_history():
    import runpy
    from pathlib import Path
    from io import StringIO
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    migration=runpy.run_path(str(Path(__file__).resolve().parents[1]/"alembic/versions/cf0501000001_add_restrictions.py"))
    output=StringIO();context=MigrationContext.configure(dialect_name="mysql",opts={"as_sql":True,"output_buffer":output})
    with Operations.context(context): migration["upgrade"]()
    sql=output.getvalue()
    assert sql.count("CREATE TABLE")==3
    assert "UPDATE games" not in sql and "DELETE FROM" not in sql


def test_restrictions_cover_claim_services_and_preserve_commitments(scenario,monkeypatch):
    env,service=scenario;db=env["session"];actor=env["student"]
    monkeypatch.setattr(RestrictionService,"require_activation",lambda self:None)
    service.apply_penalty_locked(actor.id,5,FIXED_NOW);db.commit()
    game=_seed_confirmed_game(env)
    from app.services.ownership import OwnershipService,OwnershipConflict
    from app.services.waitlist import WaitlistService,WaitlistConflict
    from app.services.leave_recovery import LeaveRecoveryService
    with pytest.raises(OwnershipConflict,match="restricted"): OwnershipService(db).require_restrictions(actor)
    with pytest.raises(WaitlistConflict,match="restricted"): WaitlistService(db).require_restrictions(actor)
    assert not LeaveRecoveryService(db).restriction_allows(actor,FIXED_NOW)
    from app.models.game import GameParticipant
    assert db.scalar(select(GameParticipant).where(GameParticipant.game_id==game.id)) is not None


def test_waiver_api_authorization_and_student_history(scenario):
    env,service=scenario;penalty=cancel(env);client=env["client"]
    result=client.post("/api/v1/penalty-waivers",headers=env["student_headers"],json={"penalty_id":penalty.id,"reason":"Emergency"})
    assert result.status_code==200
    ident=result.json()["id"]
    assert client.post(f"/api/v1/penalty-waivers/{ident}/review",headers=env["student_headers"],json={"decision":"APPROVE","reason":"Self"}).status_code==403
    assert client.get("/api/v1/penalty-waivers/me",headers=env["other_student_headers"]).json()==[]
    reviewed=client.post(f"/api/v1/penalty-waivers/{ident}/review",headers=env["coordinator_headers"],json={"decision":"APPROVE","reason":"Verified"})
    assert reviewed.status_code==200
    assert client.get("/api/v1/restrictions/me",headers=env["student_headers"]).json()["points"]==0

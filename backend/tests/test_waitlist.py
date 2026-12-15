from datetime import timedelta
from uuid import uuid4
import pytest
from sqlalchemy import select
from tests.test_games_api import games_env, FIXED_NOW, _seed_confirmed_game
from app.models.game import GameParticipant
from app.models.game_slot import CollegeTimeSlot
from app.models.enums import ParticipantStatus
from app.models.waitlist import WaitlistEntry, WaitlistOffer, WaitlistNotice
from app.services.waitlist import WaitlistService, WaitlistConflict
from app.services.game_service import RestrictionServiceUnavailableError


class Eligible(WaitlistService):
    def require_restrictions(self,actor): pass
    def now(self): return FIXED_NOW


@pytest.fixture
def scenario(games_env):
    env=games_env;db=env["session"]
    game=_seed_confirmed_game(env)
    game.target_player_count=2
    game.starting_slot_id=db.scalar(select(CollegeTimeSlot.id).limit(1))
    game.actual_end_at=game.scheduled_start_at+timedelta(hours=1)
    game.booked_slot_count=1
    game.extension_minutes=0
    # Legacy schedules may offer seats but can never be claimed without review.
    for key in ("other_student","inactive_format"):
        if key=="inactive_format": continue
        db.add(WaitlistEntry(game_id=game.id,user_id=env[key].id,status="WAITING",joined_at=FIXED_NOW))
    db.commit()
    return env,game


def test_gate_has_no_waitlist_side_effects(scenario):
    env,game=scenario
    with pytest.raises(RestrictionServiceUnavailableError):
        WaitlistService(env["session"]).operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=uuid4())
    assert not list(env["session"].scalars(select(WaitlistOffer)))


def test_offer_shared_deadline_and_idempotent_generation(scenario):
    env,game=scenario;db=env["session"]
    db.add(WaitlistEntry(game_id=game.id,user_id=env["student"].id,status="WAITING",joined_at=FIXED_NOW))
    db.commit()
    service=Eligible(db)
    service.maintain_locked(game,FIXED_NOW);db.flush()
    service.maintain_locked(game,FIXED_NOW);db.commit()
    offers=list(db.scalars(select(WaitlistOffer)))
    assert len(offers)==1
    assert offers[0].expires_at==FIXED_NOW+timedelta(minutes=10)
    assert len(list(db.scalars(select(WaitlistNotice))))==2
    assert {e.offer_id for e in db.scalars(select(WaitlistEntry))}=={offers[0].id}


def test_exact_expiry_deactivates_entries_and_preserves_history(scenario):
    env,game=scenario;db=env["session"];service=Eligible(db)
    service.maintain_locked(game,FIXED_NOW);db.flush()
    service.maintain_locked(game,FIXED_NOW+timedelta(minutes=10));db.commit()
    assert db.scalar(select(WaitlistEntry)).status=="EXPIRED"
    assert db.scalar(select(WaitlistOffer)).status=="EXPIRED"


def test_remove_allowed_without_restriction_service(scenario):
    env,game=scenario
    assert WaitlistService(env["session"]).operate(game_id=game.id,actor_id=env["other_student"].id,action="remove")=={"status":"REMOVED"}


def test_join_only_when_full_and_no_duplicate(scenario):
    env,game=scenario;db=env["session"];service=Eligible(db)
    with pytest.raises(WaitlistConflict,match="available seat"):
        service.operate(game_id=game.id,actor_id=env["other_student"].id,action="join")
    db.add(GameParticipant(game_id=game.id,user_id=env["coordinator"].id,status=ParticipantStatus.CONFIRMED));db.commit()
    with pytest.raises(WaitlistConflict,match="Already"):
        service.operate(game_id=game.id,actor_id=env["other_student"].id,action="join")


def test_claim_allocates_one_seat_and_rejects_repeat(scenario):
    env,game=scenario;db=env["session"];service=Eligible(db)
    service.maintain_locked(game,FIXED_NOW);db.commit()
    offer=db.scalar(select(WaitlistOffer))
    assert service.operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=offer.id)=={"status":"CONFIRMED"}
    assert db.scalar(select(WaitlistOffer)).status=="TAKEN"
    with pytest.raises(WaitlistConflict):
        service.operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=offer.id)
    assert len(list(db.scalars(select(GameParticipant).where(GameParticipant.game_id==game.id))))==2


def test_expired_claim_commits_expiry(scenario):
    env,game=scenario;db=env["session"];service=Eligible(db)
    service.maintain_locked(game,FIXED_NOW-timedelta(minutes=10));db.commit()
    offer=db.scalar(select(WaitlistOffer))
    with pytest.raises(WaitlistConflict,match="expired"):
        service.operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=offer.id)
    assert db.scalar(select(WaitlistEntry)).status=="EXPIRED"


def test_claim_failure_rolls_back_seat_and_offer(scenario,monkeypatch):
    env,game=scenario;db=env["session"];service=Eligible(db)
    service.maintain_locked(game,FIXED_NOW);db.commit()
    offer=db.scalar(select(WaitlistOffer));offer_id=offer.id
    def fail(): raise RuntimeError("injected commit failure")
    monkeypatch.setattr(db,"commit",fail)
    with pytest.raises(RuntimeError):
        service.operate(game_id=game.id,actor_id=env["other_student"].id,action="claim",offer_id=offer_id)
    assert db.get(WaitlistOffer,offer_id).status=="OPEN"
    assert db.scalar(select(WaitlistEntry)).status=="WAITING"
    assert len(list(db.scalars(select(GameParticipant).where(GameParticipant.game_id==game.id))))==1


def test_waitlist_routes_preserve_gate_and_private_state(scenario):
    env,game=scenario;client=env["client"];headers=env["other_student_headers"]
    url=f"/api/v1/games/{game.id}/waitlist"
    assert client.post(url,headers=headers).status_code==503
    assert client.post(url+"/claim",headers=headers,json={"offer_id":str(uuid4())}).status_code==503
    assert client.get(url+"/me",headers=headers).json()["status"]=="WAITING"
    assert client.get(url+"/me",headers=env["student_headers"]).json()["status"]=="NONE"
    assert client.delete(url+"/me",headers=headers).status_code==200


def test_migration_mysql_sql_does_not_touch_existing_data():
    from io import StringIO
    from pathlib import Path
    import runpy
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    migration=runpy.run_path(str(Path(__file__).resolve().parents[1]/"alembic/versions/ab4d01000001_add_waitlist.py"))
    output=StringIO()
    context=MigrationContext.configure(dialect_name="mysql",opts={"as_sql":True,"output_buffer":output})
    with Operations.context(context): migration["upgrade"]()
    sql=output.getvalue()
    assert sql.count("CREATE TABLE")==3
    assert "DELETE FROM" not in sql and "UPDATE games" not in sql and "DROP TABLE" not in sql

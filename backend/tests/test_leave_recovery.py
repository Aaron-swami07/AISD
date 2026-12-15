from datetime import timedelta, time
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from tests.test_games_api import games_env, FIXED_NOW, _seed_confirmed_game
from app.models.enums import GameParticipationEventType as EventType, ParticipantStatus, GameStatus
from app.models.game import Game, GameParticipant, GameParticipationEvent
from app.models.game_slot import CollegeTimeSlot
from app.models.leave_recovery import LeaveRecoveryAttempt
from app.services.leave_recovery import LeaveRecoveryService, RecoveryNotFoundError, RecoveryRequestConflictError
from app.services.game_service import RestrictionServiceUnavailableError


class EligibleRecovery(LeaveRecoveryService):
    """Test double only. Production has no switch to enable recovery."""
    def require_restriction_service(self):
        pass

    def restriction_allows(self, actor, now):
        return True

    def _now(self):
        return FIXED_NOW


@pytest.fixture
def recovery(games_env):
    env = games_env
    db = env["session"]
    game = _seed_confirmed_game(env)
    slot = db.scalar(select(CollegeTimeSlot).where(CollegeTimeSlot.slot_code == "20261212-1400"))
    game.starting_slot_id = slot.id
    game.actual_end_at = game.scheduled_start_at + timedelta(hours=1)
    game.booked_slot_count = 1
    game.extension_minutes = 0
    game.target_player_count = 2
    participant = GameParticipant(game_id=game.id, user_id=env["other_student"].id, status=ParticipantStatus.LEFT)
    db.add(participant)
    db.flush()
    leave = GameParticipationEvent(game_id=game.id, participant_id=participant.id,
        actor_user_id=participant.user_id, event_type=EventType.LEFT,
        previous_status=ParticipantStatus.CONFIRMED, new_status=ParticipantStatus.LEFT,
        sequence_number=2, occurred_at=FIXED_NOW-timedelta(seconds=30))
    db.add(leave)
    db.commit()
    args = dict(game_id=UUID(game.id), actor_id=participant.user_id, leave_event_id=UUID(leave.id), request_id=uuid4())
    return env, game, participant, leave, args


def test_default_service_and_api_fail_closed(recovery):
    env, game, participant, leave, args = recovery
    with pytest.raises(RestrictionServiceUnavailableError):
        LeaveRecoveryService(env["session"]).recover(**args)
    response = env["client"].post(f"/api/v1/games/{game.id}/participants/me/undo-leave",
        headers=env["other_student_headers"], json={"leave_event_id":leave.id,"request_id":str(args["request_id"])})
    assert response.status_code == 503
    assert env["session"].scalar(select(func.count()).select_from(LeaveRecoveryAttempt)) == 0
    assert participant.status is ParticipantStatus.LEFT


def test_restore_same_row_and_replay(recovery):
    env, game, participant, leave, args = recovery
    service = EligibleRecovery(env["session"])
    first = service.recover(**args)
    assert first["outcome"] == "RESTORED"
    assert service.recover(**args) == first
    assert participant.status is ParticipantStatus.CONFIRMED
    events = list(env["session"].scalars(select(GameParticipationEvent).where(GameParticipationEvent.participant_id == participant.id)))
    assert len(events) == 2
    assert events[-1].event_type is EventType.UNDO_LEFT
    with pytest.raises(RecoveryRequestConflictError):
        service.recover(**{**args, "leave_event_id":uuid4()})


@pytest.mark.parametrize("age,expected", [(119.999999,"RESTORED"),(120,"WINDOW_EXPIRED"),(121,"WINDOW_EXPIRED")])
def test_deadline(recovery, age, expected):
    env, game, participant, leave, args = recovery
    class Clock(EligibleRecovery):
        def _now(self):
            return leave.occurred_at + timedelta(seconds=age)
    assert Clock(env["session"]).recover(**args)["outcome"] == expected


def test_recovery_can_cross_four_hour_cutoff(recovery):
    env, game, participant, leave, args = recovery
    from sqlalchemy import delete
    from app.models.user import User
    db=env["session"]
    # A valid confirmed game still met minimum at the checkpoint without the
    # leaving student. Complete fixture history, not a bypassed readiness check.
    extra=User(full_name="Cutoff fixture student",email=str(uuid4())+"@kletech.ac.in",
        password_hash="unused",is_active=True,is_email_verified=True)
    db.add(extra);db.flush()
    third=GameParticipant(game_id=game.id,user_id=extra.id,status=ParticipantStatus.CONFIRMED)
    db.add(third);db.flush()
    owner=db.scalar(select(GameParticipant).where(GameParticipant.game_id==game.id,GameParticipant.user_id==game.creator_id))
    leave_id=leave.id
    db.execute(delete(GameParticipationEvent).where(GameParticipationEvent.game_id==game.id))
    for member in (owner,participant,third):
        db.add(GameParticipationEvent(game_id=game.id,participant_id=member.id,actor_user_id=member.user_id,
            event_type=EventType.JOINED,new_status=ParticipantStatus.CONFIRMED,sequence_number=1,
            occurred_at=FIXED_NOW-timedelta(hours=1)))
    db.add(GameParticipationEvent(id=leave_id,game_id=game.id,participant_id=participant.id,actor_user_id=participant.user_id,
        event_type=EventType.LEFT,previous_status=ParticipantStatus.CONFIRMED,new_status=ParticipantStatus.LEFT,
        sequence_number=2,occurred_at=FIXED_NOW-timedelta(seconds=30)))
    game.target_player_count=3
    game.scheduled_start_at = FIXED_NOW + timedelta(hours=4) - timedelta(seconds=10)
    game.actual_end_at = game.scheduled_start_at + timedelta(hours=1)
    env["session"].commit()
    assert EligibleRecovery(env["session"]).recover(**args)["outcome"] == "RESTORED"


@pytest.mark.parametrize("status", [GameStatus.CANCELLED,GameStatus.COMPLETED,GameStatus.IN_PROGRESS])
def test_game_state_rejection_is_recorded(recovery, status):
    env, game, participant, leave, args = recovery
    game.status = status
    env["session"].commit()
    result = EligibleRecovery(env["session"]).recover(**args)
    assert result["outcome"] == "GAME_UNAVAILABLE"
    assert env["session"].get(LeaveRecoveryAttempt,result["attempt_id"]) is not None
    assert participant.status is ParticipantStatus.LEFT


def test_full_game_does_not_displace_player(recovery):
    env, game, participant, leave, args = recovery
    env["session"].add(GameParticipant(game_id=game.id,user_id=env["administrator"].id,status=ParticipantStatus.CONFIRMED))
    env["session"].commit()
    assert EligibleRecovery(env["session"]).recover(**args)["outcome"] == "SEAT_UNAVAILABLE"
    assert participant.status is ParticipantStatus.LEFT


def test_restricted_recovery_rejected(recovery):
    env, game, participant, leave, args = recovery
    class Restricted(EligibleRecovery):
        def restriction_allows(self, actor, now):
            return False
    assert Restricted(env["session"]).recover(**args)["outcome"] == "RESTRICTED"


def test_wrong_student_cannot_recover(recovery):
    env, game, participant, leave, args = recovery
    with pytest.raises(RecoveryNotFoundError):
        EligibleRecovery(env["session"]).recover(**{**args,"actor_id":env["student"].id})


def test_failed_commit_rolls_back_everything(recovery, monkeypatch):
    env, game, participant, leave, args = recovery
    def fail():
        raise RuntimeError("injected commit failure")
    monkeypatch.setattr(env["session"],"commit",fail)
    with pytest.raises(RuntimeError):
        EligibleRecovery(env["session"]).recover(**args)
    assert participant.status is ParticipantStatus.LEFT
    assert env["session"].scalar(select(func.count()).select_from(LeaveRecoveryAttempt)) == 0


def test_creator_leave_rejected_and_coordinator_investigation_only(recovery):
    env, game, participant, leave, args = recovery
    response=env["client"].delete(f"/api/v1/games/{game.id}/participants/me",headers=env["student_headers"])
    assert response.status_code == 409
    url=f"/api/v1/games/{game.id}/leave-recovery-attempts"
    assert env["client"].get(url,headers=env["student_headers"]).status_code == 403
    assert env["client"].get(url,headers=env["coordinator_headers"]).status_code == 200


@pytest.mark.parametrize("remaining,expected",[(timedelta(hours=4),409),(timedelta(hours=4,microseconds=1),200)])
def test_non_owner_leave_boundary_returns_deadline(recovery, remaining, expected):
    env, game, participant, leave, args = recovery
    participant.status = ParticipantStatus.CONFIRMED
    game.scheduled_start_at = FIXED_NOW + remaining
    game.actual_end_at = game.scheduled_start_at + timedelta(hours=1)
    env["session"].commit()
    response=env["client"].delete(f"/api/v1/games/{game.id}/participants/me",headers=env["other_student_headers"])
    assert response.status_code == expected
    if expected == 200:
        assert response.json()["leave_event_id"] != leave.id
        assert response.json()["undo_leave_deadline"] is not None


def test_conflicting_commitment_is_rejected(recovery):
    env, game, participant, leave, args = recovery
    other=Game(creator_id=env["student"].id,game_format_id=game.game_format_id,
        scheduled_start_at=game.scheduled_start_at,actual_end_at=game.actual_end_at,
        starting_slot_id=game.starting_slot_id,booked_slot_count=1,extension_minutes=0,
        minimum_player_count=2,target_player_count=4,status=GameStatus.CONFIRMED)
    env["session"].add(other)
    env["session"].flush()
    env["session"].add(GameParticipant(game_id=other.id,user_id=participant.user_id,status=ParticipantStatus.CONFIRMED))
    env["session"].commit()
    assert EligibleRecovery(env["session"]).recover(**args)["outcome"] == "SCHEDULE_CONFLICT"


def test_stale_leave_and_legacy_metadata_are_not_invented(recovery):
    env, game, participant, leave, args = recovery
    game.starting_slot_id=game.actual_end_at=game.booked_slot_count=game.extension_minutes=None
    env["session"].commit()
    assert EligibleRecovery(env["session"]).recover(**args)["outcome"] == "LEGACY_REVIEW_REQUIRED"
    participant.status=ParticipantStatus.CONFIRMED
    env["session"].commit()
    assert EligibleRecovery(env["session"]).recover(**{**args,"request_id":uuid4()})["outcome"] == "STALE_LEAVE"


def test_recovery_attempt_is_immutable(recovery):
    env, game, participant, leave, args = recovery
    result=EligibleRecovery(env["session"]).recover(**args)
    attempt=env["session"].get(LeaveRecoveryAttempt,result["attempt_id"])
    attempt.outcome="RESTRICTED"
    with pytest.raises(ValueError,match="immutable"):
        env["session"].flush()
    env["session"].rollback()


def test_api_restore_replay_and_coordinator_record(recovery, monkeypatch):
    env, game, participant, leave, args = recovery
    monkeypatch.setattr("app.api.v1.leave_recovery.LeaveRecoveryService",EligibleRecovery)
    url=f"/api/v1/games/{game.id}/participants/me/undo-leave"
    body={"leave_event_id":leave.id,"request_id":str(args["request_id"])}
    response=env["client"].post(url,headers=env["other_student_headers"],json=body)
    assert response.status_code==200
    assert response.json()["outcome"]=="RESTORED"
    assert env["client"].post(url,headers=env["other_student_headers"],json=body).json()==response.json()
    records=env["client"].get(f"/api/v1/games/{game.id}/leave-recovery-attempts",headers=env["coordinator_headers"])
    assert records.status_code==200
    assert records.json()[0]["actor_user_id"]==participant.user_id


def test_api_rejection_commits_attempt_and_blocks_forged_identity(recovery,monkeypatch):
    env, game, participant, leave, args = recovery
    monkeypatch.setattr("app.api.v1.leave_recovery.LeaveRecoveryService",EligibleRecovery)
    game.status=GameStatus.CANCELLED
    env["session"].commit()
    url=f"/api/v1/games/{game.id}/participants/me/undo-leave"
    body={"leave_event_id":leave.id,"request_id":str(args["request_id"])}
    assert env["client"].post(url,headers=env["other_student_headers"],json={**body,"actor_id":env["student"].id}).status_code==422
    result=env["client"].post(url,headers=env["other_student_headers"],json=body)
    assert result.status_code==409
    assert result.json()["detail"]["outcome"]=="GAME_UNAVAILABLE"
    assert env["session"].get(LeaveRecoveryAttempt,result.json()["detail"]["attempt_id"]) is not None


@pytest.mark.parametrize("code",[1205,1213])
def test_transient_lock_failure_retries_whole_recovery_without_duplicate_effect(recovery,monkeypatch,code):
    from sqlalchemy.exc import OperationalError
    env,game,participant,leave,args=recovery
    db=env["session"];flush=db.flush;failures=[]
    def fail_once(*values,**kwargs):
        if not failures and any(isinstance(row,LeaveRecoveryAttempt) for row in db.new):
            failures.append(True)
            raise OperationalError("injected",{},Exception(code,"test lock failure"))
        return flush(*values,**kwargs)
    monkeypatch.setattr(db,"flush",fail_once)
    result=EligibleRecovery(db).recover(**args)
    assert failures and result["outcome"]=="RESTORED"
    assert participant.status is ParticipantStatus.CONFIRMED
    assert len(list(db.scalars(select(LeaveRecoveryAttempt))))==1
    assert len(list(db.scalars(select(GameParticipationEvent).where(GameParticipationEvent.event_type==EventType.UNDO_LEFT))))==1


def test_retry_exhaustion_preserves_leave_and_reports_retryable_error(recovery,monkeypatch):
    from sqlalchemy.exc import OperationalError
    from app.services.game_service import GameLockUnavailableError
    env,game,participant,leave,args=recovery
    db=env["session"];flush=db.flush;failures=[]
    def always_fail(*values,**kwargs):
        if any(isinstance(row,LeaveRecoveryAttempt) for row in db.new):
            failures.append(True)
            raise OperationalError("injected",{},Exception(1213,"test deadlock"))
        return flush(*values,**kwargs)
    monkeypatch.setattr(db,"flush",always_fail)
    with pytest.raises(GameLockUnavailableError): EligibleRecovery(db).recover(**args)
    assert len(failures)==3
    assert participant.status is ParticipantStatus.LEFT
    assert not list(db.scalars(select(LeaveRecoveryAttempt)))


def test_non_lock_database_error_is_not_retried(recovery,monkeypatch):
    from sqlalchemy.exc import OperationalError
    env,game,participant,leave,args=recovery
    db=env["session"];flush=db.flush;failures=[]
    def fail(*values,**kwargs):
        if any(isinstance(row,LeaveRecoveryAttempt) for row in db.new):
            failures.append(True)
            raise OperationalError("injected",{},Exception(2006,"test lost connection"))
        return flush(*values,**kwargs)
    monkeypatch.setattr(db,"flush",fail)
    with pytest.raises(OperationalError): EligibleRecovery(db).recover(**args)
    assert len(failures)==1
    assert participant.status is ParticipantStatus.LEFT


@pytest.mark.parametrize("status,expected",[("WAITING","SCHEDULE_CONFLICT"),("REMOVED","RESTORED"),("EXPIRED","RESTORED")])
def test_recovery_checks_waitlist_commitments(recovery,status,expected):
    from app.models.waitlist import WaitlistEntry
    env,game,participant,leave,args=recovery;db=env["session"]
    other=Game(creator_id=env["student"].id,game_format_id=game.game_format_id,
        starting_slot_id=game.starting_slot_id,booked_slot_count=1,extension_minutes=0,
        scheduled_start_at=game.scheduled_start_at,actual_end_at=game.actual_end_at,
        minimum_player_count=2,target_player_count=4,status=GameStatus.CONFIRMED)
    db.add(other);db.flush()
    db.add(WaitlistEntry(game_id=other.id,user_id=participant.user_id,status=status,joined_at=FIXED_NOW));db.commit()
    result=EligibleRecovery(db).recover(**args)
    assert result["outcome"]==expected
    assert participant.status is (ParticipantStatus.LEFT if expected=="SCHEDULE_CONFLICT" else ParticipantStatus.CONFIRMED)

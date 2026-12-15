"""Transaction-owned lifecycle advancement; never commits the caller's session."""
import json
from datetime import timedelta
from sqlalchemy import select,func
from app.models.game import GameParticipant,GameParticipationEvent,GameLifecycleEvent
from app.models.enums import GameStatus
from app.services.lifecycle_policy import ParticipationFact,readiness_count,plan_lifecycle
from app.services.slot_service import SlotService
from app.services.ownership import OwnershipService
from app.services.waitlist import WaitlistService
from app.services.notifications import stage_game_events,stage_reminders
from app.utils.datetime import from_db_utc,utc_now,to_utc
from app.services.game_service import LegacyScheduleUnavailableError


class LifecycleReviewRequired(LegacyScheduleUnavailableError):pass


def database_now(db):
    return from_db_utc(db.scalar(select(func.utc_timestamp(6)))) if db.get_bind().dialect.name=="mysql" else utc_now()


def advance_locked(db,game,now=None,*,strict=False,bridge_since=None):
    """Caller owns game lock, user lock order, rollback and commit.

strict blocks mutations when legacy history cannot establish readiness. Worker
logs review cases and continues other games without inventing facts.
"""
    now=now or database_now(db)
    minimum_count=None
    deadline=to_utc(game.scheduled_start_at)-timedelta(hours=4)
    if game.status is GameStatus.CONFIRMED and game.readiness_checked_at is None and now>=deadline:
        histories={key:[] for key in db.scalars(select(GameParticipant.id).where(GameParticipant.game_id==game.id).with_for_update())}
        for fact in db.scalars(select(GameParticipationEvent).where(GameParticipationEvent.game_id==game.id).order_by(GameParticipationEvent.participant_id,GameParticipationEvent.sequence_number).with_for_update().execution_options(populate_existing=True)):
            histories.setdefault(fact.participant_id,[]).append(ParticipationFact(fact.sequence_number,fact.event_type.value,fact.occurred_at))
        minimum_count=readiness_count({key:tuple(value) for key,value in histories.items()},deadline)
    # Resolve ownership expiry before starting a game, including catch-up downtime.
    OwnershipService(db).maintain_locked(game,now)
    plan=plan_lifecycle(status=game.status.value,start=game.scheduled_start_at,end=game.actual_end_at,
        minimum=game.minimum_player_count,now=now,players_at_deadline=minimum_count,
        readiness_recorded=game.readiness_checked_at is not None)
    if plan.review_reason:
        if strict:raise LifecycleReviewRequired(plan.review_reason)
        return plan
    if plan.record_readiness:
        game.readiness_checked_at=now;game.readiness_player_count=minimum_count
        db.add(GameLifecycleEvent(game_id=game.id,event_type="GAME_READINESS_CONFIRMED",occurred_at=now,
            reason=json.dumps({"effective_at":deadline.isoformat(),"players":minimum_count,"processed_at":now.isoformat()})))
    for transition in plan.transitions:
        previous=game.status;game.status=GameStatus(transition.status);game.updated_at=now
        db.add(GameLifecycleEvent(game_id=game.id,event_type=transition.event,from_status=previous,to_status=game.status,
            occurred_at=now,reason=json.dumps({"effective_at":transition.effective_at.isoformat(),"processed_at":now.isoformat()})))
        if game.status in (GameStatus.CANCELLED,GameStatus.COMPLETED):
            SlotService(db).release_game(game.id,reason=transition.event,now=now)
    WaitlistService(db).maintain_locked(game,now)
    db.flush()
    stage_game_events(db,game,bridge_since or now,now)
    if game.status is GameStatus.CONFIRMED:stage_reminders(db,game,now)
    return plan

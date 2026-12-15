"""Stage inbox/outbox facts inside the caller's business transaction."""
from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5
from sqlalchemy import select
from app.models.notifications import Notification, NotificationDelivery
from app.models.game import GameParticipant, GameLifecycleEvent, GameParticipationEvent
from app.models.enums import ParticipantStatus
from app.models.waitlist import WaitlistNotice, WaitlistOffer
from app.models.ownership import OwnershipNotice, OwnershipOffer
from app.models.restrictions import RestrictionEvent
from app.utils.datetime import to_utc


def insert_once(db,model,values):
    dialect=db.get_bind().dialect.name
    if dialect=="mysql":
        from sqlalchemy.dialects.mysql import insert
        statement=insert(model).values(**values)
        db.execute(statement.on_duplicate_key_update(id=model.id))
    elif dialect=="sqlite":
        from sqlalchemy.dialects.sqlite import insert
        db.execute(insert(model).values(**values).on_conflict_do_nothing())
    else:
        raise RuntimeError("Notification outbox requires MySQL; SQLite is supported only for tests.")


def stage(db,*,source,user_id,game_id,kind,at,email=True):
    ident=str(uuid5(NAMESPACE_URL,f"unisport-notification:{source}:{user_id}"))
    title=kind.replace("_"," ").capitalize()[:200]
    insert_once(db,Notification,dict(id=ident,source_key=source,user_id=user_id,game_id=game_id,
        kind=kind,title=title,body=f"{title}. Open UniSport to review the latest details.",created_at=at,read_at=None))
    if email:
        insert_once(db,NotificationDelivery,dict(id=str(uuid5(NAMESPACE_URL,f"unisport-email:{ident}")),
            notification_id=ident,channel="EMAIL",status="PENDING",attempt_count=0,next_attempt_at=at,
            lease_token=None,lease_until=None,sent_at=None,failure_category=None))


def stage_restriction_events(db,user_id,since):
    db.flush()
    for item in db.scalars(select(RestrictionEvent).where(RestrictionEvent.user_id==user_id,RestrictionEvent.occurred_at>=since)):
        stage(db,source="restriction:"+item.id,user_id=user_id,game_id=None,kind=item.kind,at=item.occurred_at)


def stage_game_events(db,game,since,now):
    """Game lock serializes bridge/producer work. Existing source rows are preserved."""
    db.flush()
    recipients=set(db.scalars(select(GameParticipant.user_id).where(GameParticipant.game_id==game.id,
        GameParticipant.status==ParticipantStatus.CONFIRMED)))|{game.current_owner_id or game.creator_id}
    for item in db.scalars(select(GameLifecycleEvent).where(GameLifecycleEvent.game_id==game.id,GameLifecycleEvent.occurred_at>=since)):
        # Private attendance/case facts have explicit recipients in their own transaction.
        # The worker/other game actions must never rebroadcast them to the roster.
        if item.event_type.startswith("NO_SHOW_") or item.event_type == "ATTENDANCE_CHECKED_IN":
            continue
        for uid in recipients:
            stage(db,source="lifecycle:"+item.id,user_id=uid,game_id=game.id,kind=item.event_type,at=item.occurred_at)
    for item in db.scalars(select(GameParticipationEvent).where(GameParticipationEvent.game_id==game.id,GameParticipationEvent.occurred_at>=since)):
        actor=db.get(GameParticipant,item.participant_id)
        for uid in recipients|{actor.user_id}:
            stage(db,source="participation:"+item.id,user_id=uid,game_id=game.id,kind=item.event_type,at=item.occurred_at)
    for notice_model,offer_model,prefix,available in (
        (WaitlistNotice,WaitlistOffer,"waitlist:","SEAT_AVAILABLE"),
        (OwnershipNotice,OwnershipOffer,"ownership:","OWNERSHIP_AVAILABLE"),
    ):
        rows=db.execute(select(notice_model,offer_model).join(offer_model,notice_model.offer_id==offer_model.id).where(
            offer_model.game_id==game.id,notice_model.created_at>=since))
        for notice,offer in rows:
            active=offer.status=="OPEN" and now<to_utc(offer.expires_at)
            stage(db,source=prefix+notice.id,user_id=notice.user_id,game_id=game.id,kind=notice.kind,
                at=notice.created_at,email=notice.kind!=available or active)


def stage_reminders(db,game,now):
    # After downtime, discard a missed 24h reminder once the 1h reminder is due.
    remaining=to_utc(game.scheduled_start_at)-now
    if remaining<=timedelta(0):return
    hours=1 if remaining<=timedelta(hours=1) else 24 if remaining<=timedelta(hours=24) else None
    if hours is None:return
    for uid in db.scalars(select(GameParticipant.user_id).where(GameParticipant.game_id==game.id,
        GameParticipant.status==ParticipantStatus.CONFIRMED)):
        stage(db,source=f"reminder:{game.id}:{hours}h",user_id=uid,game_id=game.id,
              kind=f"GAME_REMINDER_{hours}H",at=now)


def actionable(db,notice,now):
    """Suppress stale actionable emails again at send time."""
    if notice.kind in ("SEAT_AVAILABLE","OWNERSHIP_AVAILABLE"):
        model,offer=(WaitlistNotice,WaitlistOffer) if notice.kind=="SEAT_AVAILABLE" else (OwnershipNotice,OwnershipOffer)
        source=notice.source_key.split(":",1)[1]
        row=db.get(model,source)
        current=db.get(offer,row.offer_id) if row else None
        if current is None or current.status!="OPEN" or now>=to_utc(current.expires_at):return False
    if notice.game_id:
        from app.models.game import Game
        from app.models.enums import GameStatus
        game=db.get(Game,notice.game_id)
        if game is None:return False
        if notice.kind.startswith("GAME_REMINDER"):
            remaining = to_utc(game.scheduled_start_at)-now
            if notice.kind == 'GAME_REMINDER_24H' and remaining <= timedelta(hours=1):
                return False  # The 1h reminder supersedes a queued, unsent 24h reminder.
            return game.status is GameStatus.CONFIRMED and remaining > timedelta(0)
    return True

from datetime import timedelta
from sqlalchemy import select, func
from sqlalchemy.exc import OperationalError
from app.models.game import Game, GameParticipant, GameParticipationEvent
from app.models.waitlist import WaitlistEntry, WaitlistOffer, WaitlistNotice
from app.models.enums import GameStatus, ParticipantStatus, GameParticipationEventType, UserRole
from app.repositories.user_repository import UserRepository
from app.services.game_service import RestrictionServiceUnavailableError, GameLockUnavailableError, _is_mysql_lock_error
from app.services.game_scheduling import intervals_overlap
from app.utils.datetime import utc_now, from_db_utc, to_utc
from app.services.transaction_retry import retry_mysql_claim


class WaitlistConflict(Exception):
    pass


class WaitlistService:
    def __init__(self, db):
        self.db=db

    def require_restrictions(self, actor):
        from app.services.restrictions import RestrictionService, RestrictionUnavailable, StudentRestricted
        service=RestrictionService(self.db)
        try:
            service.require_activation()
            service.assert_allowed_locked(actor.id)
        except RestrictionUnavailable as exc: raise RestrictionServiceUnavailableError from exc
        except StudentRestricted as exc: raise WaitlistConflict(str(exc)) from exc

    def now(self):
        return from_db_utc(self.db.scalar(select(func.utc_timestamp(6)))) if self.db.get_bind().dialect.name=="mysql" else utc_now()

    def seats(self, game):
        return len(list(self.db.scalars(select(GameParticipant.id).where(
            GameParticipant.game_id==game.id,GameParticipant.status==ParticipantStatus.CONFIRMED
        ).order_by(GameParticipant.id).with_for_update())))

    def entries(self, game):
        return list(self.db.scalars(select(WaitlistEntry).where(WaitlistEntry.game_id==game.id).order_by(WaitlistEntry.id).with_for_update().execution_options(populate_existing=True)))

    def notice(self, offer, entry, kind, now):
        self.db.add(WaitlistNotice(offer_id=offer.id,user_id=entry.user_id,kind=kind,created_at=now))

    def maintain_locked(self, game, now):
        """Caller owns game lock and transaction. Never commits independently."""
        entries=self.entries(game)
        offers=list(self.db.scalars(select(WaitlistOffer).where(WaitlistOffer.game_id==game.id,WaitlistOffer.status=="OPEN").with_for_update()))
        unavailable=game.status is not GameStatus.CONFIRMED or now>=to_utc(game.scheduled_start_at)
        for offer in offers:
            if unavailable or now>=to_utc(offer.expires_at):
                offer.status="CLOSED" if unavailable else "EXPIRED"
                for entry in entries:
                    if entry.offer_id==offer.id and entry.status=="WAITING":
                        entry.status="EXPIRED"
                        self.notice(offer,entry,offer.status,now)
        if unavailable or any(o.status=="OPEN" for o in offers) or self.seats(game)>=game.target_player_count:
            return
        recipients=[e for e in entries if e.status=="WAITING"]
        if not recipients:
            return
        offer=WaitlistOffer(game_id=game.id,opened_at=now,expires_at=min(now+timedelta(minutes=10),to_utc(game.scheduled_start_at)),status="OPEN")
        self.db.add(offer);self.db.flush()
        for entry in recipients:
            entry.offer_id=offer.id
            self.notice(offer,entry,"SEAT_AVAILABLE",now)

    @retry_mysql_claim
    def operate(self, *, game_id, actor_id, action, offer_id=None):
        try:
            self.db.rollback()
            actor=UserRepository(self.db).get_by_id(actor_id,for_update=True,populate_existing=True)
            if actor is None or actor.role is not UserRole.STUDENT or not actor.is_active or not actor.is_email_verified:
                raise WaitlistConflict("Active verified student required.")
            if action!="remove":
                self.require_restrictions(actor)
            # Same user lock must be used by future joins/ownership/restrictions.
            confirmed=select(GameParticipant.game_id).where(GameParticipant.user_id==actor_id,GameParticipant.status==ParticipantStatus.CONFIRMED)
            waiting=select(WaitlistEntry.game_id).where(WaitlistEntry.user_id==actor_id,WaitlistEntry.status=="WAITING")
            ids=set(self.db.scalars(confirmed))|set(self.db.scalars(waiting))|{str(game_id)}
            games={}
            for ident in sorted(ids):
                game=self.db.scalar(select(Game).where(Game.id==ident).with_for_update().execution_options(populate_existing=True))
                if game: games[ident]=game
            game=games.get(str(game_id))
            if game is None: raise WaitlistConflict("Game unavailable.")
            now=self.now()
            from app.services.lifecycle import advance_locked
            plan=advance_locked(self.db,game,now)
            if plan.review_reason and action!="remove":return self.reject("Lifecycle history requires review.")
            self.maintain_locked(game,now)
            self.db.flush()
            entries=self.entries(game)
            entry=next((e for e in entries if e.user_id==actor_id),None)
            if action=="remove":
                if entry and entry.status=="WAITING": entry.status="REMOVED"
                self.db.commit();return {"status":"REMOVED"}
            if game.status is not GameStatus.CONFIRMED or now>=to_utc(game.scheduled_start_at):
                return self.reject("Game unavailable.")
            participant=self.db.scalar(select(GameParticipant).where(GameParticipant.game_id==game.id,GameParticipant.user_id==actor_id).with_for_update().execution_options(populate_existing=True))
            if participant:
                return self.reject("Existing participation requires its own recovery workflow.")
            if game.actual_end_at is None: return self.reject("Legacy schedule requires review.")
            for other in games.values():
                if other.id==game.id or other.status not in (GameStatus.CONFIRMED,GameStatus.IN_PROGRESS): continue
                if other.actual_end_at is None or intervals_overlap(game.scheduled_start_at,game.actual_end_at,other.scheduled_start_at,other.actual_end_at):
                    return self.reject("Conflicting game or waitlist commitment.")
            if action=="join":
                if self.seats(game)<game.target_player_count: return self.reject("Join an available seat instead.")
                if entry and entry.status=="WAITING": return self.reject("Already waitlisted.")
                if entry:
                    entry.status="WAITING";entry.offer_id=None;entry.joined_at=now
                else:
                    entry=WaitlistEntry(game_id=game.id,user_id=actor_id,status="WAITING",joined_at=now);self.db.add(entry)
                self.db.commit();return {"status":"WAITING"}
            offer=self.db.get(WaitlistOffer,str(offer_id))
            if not entry or entry.status!="WAITING" or entry.offer_id!=str(offer_id) or not offer or offer.game_id!=game.id or offer.status!="OPEN" or now>=to_utc(offer.expires_at):
                return self.reject("Offer unavailable or expired.")
            if self.seats(game)>=game.target_player_count: return self.reject("Seat already claimed.")
            participant=GameParticipant(game_id=game.id,user_id=actor_id,status=ParticipantStatus.CONFIRMED)
            self.db.add(participant);self.db.flush()
            self.db.add(GameParticipationEvent(game_id=game.id,participant_id=participant.id,actor_user_id=actor_id,event_type=GameParticipationEventType.JOINED,new_status=ParticipantStatus.CONFIRMED,sequence_number=1,occurred_at=now))
            entry.status="CLAIMED"
            if self.seats(game)>=game.target_player_count:
                offer.status="TAKEN"
                for remaining in entries:
                    if remaining.status=="WAITING" and remaining.offer_id==offer.id:
                        self.notice(offer,remaining,"SEAT_TAKEN",now)
                        remaining.offer_id=None
            from app.services.notifications import stage_game_events
            stage_game_events(self.db,game,now,now)
            self.db.commit();return {"status":"CONFIRMED"}
        except OperationalError as exc:
            self.db.rollback()
            if _is_mysql_lock_error(exc): raise GameLockUnavailableError from exc
            raise
        except Exception:
            self.db.rollback();raise

    def reject(self, message):
        # Persist lazy offer expiry even when a claim is rejected.
        self.db.commit()
        raise WaitlistConflict(message)

"""Shared claims. Public claims fail closed until Milestone 5 restrictions."""
from datetime import timedelta
from sqlalchemy import select, func
from sqlalchemy.exc import OperationalError
from app.models.game import Game, GameParticipant, GameLifecycleEvent
from app.models.ownership import OwnershipOffer, OwnershipNotice
from app.models.enums import GameStatus, ParticipantStatus, UserRole
from app.repositories.user_repository import UserRepository
from app.services.game_service import RestrictionServiceUnavailableError, GameLockUnavailableError, _is_mysql_lock_error
from app.services.slot_service import SlotService
from app.utils.datetime import utc_now, from_db_utc, to_utc
from app.services.transaction_retry import retry_mysql_claim


def owner_id(game):
    return game.current_owner_id or game.creator_id


class OwnershipConflict(Exception):
    pass


class OwnershipService:
    def __init__(self,db): self.db=db

    def now(self):
        return from_db_utc(self.db.scalar(select(func.utc_timestamp(6)))) if self.db.get_bind().dialect.name=="mysql" else utc_now()

    def require_restrictions(self,actor):
        from app.services.restrictions import RestrictionService, RestrictionUnavailable, StudentRestricted
        service=RestrictionService(self.db)
        try:
            service.require_activation()
            service.assert_allowed_locked(actor.id)
        except RestrictionUnavailable as exc: raise RestrictionServiceUnavailableError from exc
        except StudentRestricted as exc: raise OwnershipConflict(str(exc)) from exc

    def participants(self,game):
        return list(self.db.scalars(select(GameParticipant.user_id).where(
            GameParticipant.game_id==game.id,GameParticipant.status==ParticipantStatus.CONFIRMED,
        ).order_by(GameParticipant.id).with_for_update()))

    def notify(self,offer,recipients,kind,now):
        for user_id in set(recipients):
            self.db.add(OwnershipNotice(offer_id=offer.id,user_id=user_id,kind=kind,created_at=now))

    def event(self,game,actor,kind,now,reason):
        self.db.add(GameLifecycleEvent(game_id=game.id,actor_user_id=actor,event_type=kind,occurred_at=now,reason=reason))

    def maintain_locked(self,game,now):
        """Caller must lock the game and own commit/rollback; worker integration later."""
        offer=self.db.scalar(select(OwnershipOffer).where(OwnershipOffer.active_game_id==game.id).with_for_update())
        if not offer: return None
        if game.status is not GameStatus.CONFIRMED:
            offer.status="CANCELLED";offer.active_game_id=None;offer.resolved_at=now
        elif now>=to_utc(offer.expires_at):
            offer.status="EXPIRED";offer.active_game_id=None;offer.resolved_at=now
            game.status=GameStatus.CLOSED;game.updated_at=now
            SlotService(self.db).release_game(game.id,reason="Ownership claim window expired",now=now)
            self.event(game,None,"OWNERSHIP_EXPIRED_GAME_CLOSED",now,"No eligible successor claimed ownership.")
            self.notify(offer,self.participants(game),"EXPIRED",now)
        self.db.flush()
        return offer

    @retry_mysql_claim
    def operate(self,*,game_id,actor_id,action,reason=None,offer_id=None):
        try:
            self.db.rollback()
            # Discover only lock keys; revalidate ownership under game lock.
            previous=self.db.scalar(select(func.coalesce(Game.current_owner_id,Game.creator_id)).where(Game.id==str(game_id)))
            if previous is None: raise OwnershipConflict("Game unavailable.")
            self.db.rollback()  # Key discovery must not pin quota reads to an old snapshot.
            users=UserRepository(self.db).lock_many_by_id((previous,actor_id))
            actor=users.get(actor_id)
            if not actor or not actor.is_active or not actor.is_email_verified:
                raise OwnershipConflict("Active verified account required.")
            if action=="claim":
                if actor.role is not UserRole.STUDENT: raise OwnershipConflict("Student required.")
                self.require_restrictions(actor)
            owned=set(self.db.scalars(select(Game.id).where(
                func.coalesce(Game.current_owner_id,Game.creator_id)==actor_id,
                Game.status.in_((GameStatus.CONFIRMED,GameStatus.IN_PROGRESS)),
            ))) if action=="claim" else set()
            games={}
            for ident in sorted(owned|{str(game_id)}):
                row=self.db.scalar(select(Game).where(Game.id==ident).with_for_update().execution_options(populate_existing=True))
                if row: games[ident]=row
            game=games.get(str(game_id))
            if not game or owner_id(game)!=previous: raise OwnershipConflict("Ownership changed; refresh and retry.")
            now=self.now()
            from app.services.lifecycle import advance_locked
            for ident in sorted(owned-{str(game_id)}):
                if ident in games:advance_locked(self.db,games[ident],now)
            plan=advance_locked(self.db,game,now)
            if plan.review_reason:return self.reject("Lifecycle history requires review.")
            existing=self.maintain_locked(game,now)
            if game.status is not GameStatus.CONFIRMED or now>=to_utc(game.scheduled_start_at):
                return self.reject("Game unavailable.")
            recipients=self.participants(game)
            if action=="open":
                if not ((actor.role is UserRole.STUDENT and actor_id==previous) or actor.role is UserRole.SPORTS_COORDINATOR):
                    return self.reject("Only the current owner or verifying Coordinator may initiate recovery.")
                reason=(reason or "").strip()
                if not reason or len(reason)>1000: return self.reject("A reason is required (maximum 1000 characters).")
                if existing and existing.status=="OPEN": return self.reject("Ownership window already open.")
                offer=OwnershipOffer(game_id=game.id,active_game_id=game.id,previous_owner_id=previous,
                    initiated_by=actor_id,opened_at=now,expires_at=min(now+timedelta(minutes=10),to_utc(game.scheduled_start_at)),status="OPEN",reason=reason)
                self.db.add(offer);self.db.flush()
                self.notify(offer,[p for p in recipients if p!=previous],"OWNERSHIP_AVAILABLE",now)
                self.event(game,actor_id,"OWNERSHIP_RELINQUISHED" if actor_id==previous else "OWNER_INABILITY_VERIFIED",now,reason)
                if not any(p!=previous for p in recipients):
                    offer.expires_at=now;self.maintain_locked(game,now)
            else:
                offer=existing
                if not offer or offer.id!=str(offer_id) or offer.status!="OPEN": return self.reject("Claim window unavailable.")
                if actor_id==previous or actor_id not in recipients: return self.reject("An existing confirmed participant must claim.")
                invited=self.db.scalar(select(OwnershipNotice.id).where(OwnershipNotice.offer_id==offer.id,OwnershipNotice.user_id==actor_id,OwnershipNotice.kind=="OWNERSHIP_AVAILABLE"))
                if not invited: return self.reject("Participant was not invited to this window.")
                active=sum(1 for row in games.values() if owner_id(row)==actor_id and row.status in (GameStatus.CONFIRMED,GameStatus.IN_PROGRESS))
                if active>=2: return self.reject("Maximum two active owned games.")
                game.current_owner_id=actor_id;game.updated_at=now
                offer.status="CLAIMED";offer.claimed_by=actor_id;offer.active_game_id=None;offer.resolved_at=now
                self.event(game,actor_id,"OWNERSHIP_TRANSFERRED",now,f"{previous} -> {actor_id}; offer {offer.id}")
                self.notify(offer,recipients,"OWNERSHIP_TRANSFERRED",now)
            self.db.flush()
            from app.services.notifications import stage_game_events
            stage_game_events(self.db,game,now,now)
            result={"offer_id":offer.id,"status":offer.status,"expires_at":offer.expires_at,"is_owner":owner_id(game)==actor_id}
            self.db.commit();return result
        except OperationalError as exc:
            self.db.rollback()
            if _is_mysql_lock_error(exc): raise GameLockUnavailableError from exc
            raise
        except Exception:
            self.db.rollback();raise

    def reject(self,message):
        self.db.commit()
        raise OwnershipConflict(message)

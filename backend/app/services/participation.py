"""Creation/join transactions, deployment-gated until MySQL acceptance."""
from sqlalchemy import select, func
from sqlalchemy.exc import OperationalError
from app.models.game import Game, GameParticipant, GameParticipationEvent, GameLifecycleEvent
from app.models.sport import GameFormat, Sport
from app.models.waitlist import WaitlistEntry, WaitlistOffer
from app.models.enums import UserRole, GameStatus, ParticipantStatus, GameParticipationEventType
from app.repositories.user_repository import UserRepository
from app.services.restrictions import RestrictionService, RestrictionUnavailable, StudentRestricted
from app.services.game_service import (RestrictionServiceUnavailableError, GameCreatorNotAuthorizedError,
    GameNotFoundError, ParticipationConflictError, GameOwnershipLimitError, InvalidGameRequestError,
    GameScheduleConflictError, GameSlotUnavailableError, LegacyScheduleUnavailableError,
    GameLockUnavailableError, _is_mysql_lock_error)
from app.services.game_scheduling import intervals_overlap
from app.services.slot_service import SlotService, SlotUnavailableError, LegacyGameScheduleError
from app.services.university_policy import UniversityPolicyService


class ParticipationService:
    def __init__(self,db): self.db=db

    def execute(self,actor_id,request=None,game_id=None):
        try:
            restrictions=RestrictionService(self.db)
            restrictions.require_activation()
            # Discard authentication's REPEATABLE READ snapshot before user locks.
            self.db.rollback()
            if request is not None:
                UniversityPolicyService(self.db).require_lobby_creation()
            actor=UserRepository(self.db).get_by_id(actor_id,for_update=True,populate_existing=True)
            if not actor or actor.role is not UserRole.STUDENT or not actor.is_active or not actor.is_email_verified:
                raise GameCreatorNotAuthorizedError
            restrictions.assert_allowed_locked(actor_id)
            now=restrictions.now()
            from app.repositories.game_repository import GameRepository
            repository=GameRepository(self.db)
            confirmed=set(self.db.scalars(select(GameParticipant.game_id).where(GameParticipant.user_id==actor_id,GameParticipant.status==ParticipantStatus.CONFIRMED)))
            waiting=set(self.db.scalars(select(WaitlistEntry.game_id).where(WaitlistEntry.user_id==actor_id,WaitlistEntry.status=="WAITING")))
            owned=set(self.db.scalars(select(Game.id).where(func.coalesce(Game.current_owner_id,Game.creator_id)==actor_id,Game.status.in_((GameStatus.CONFIRMED,GameStatus.IN_PROGRESS)))))
            games={}
            for ident in sorted(confirmed|waiting|owned|({str(game_id)} if game_id else set())):
                row=repository.get_by_id_for_update(ident)
                if row: games[ident]=row
            from app.services.lifecycle import advance_locked
            for ident in sorted(owned):
                if ident in games and ident!=str(game_id):
                    advance_locked(self.db,games[ident],now)
            if request is not None:
                if sum(1 for g in games.values() if (g.current_owner_id or g.creator_id)==actor_id and g.status in (GameStatus.CONFIRMED,GameStatus.IN_PROGRESS))>=2:
                    raise GameOwnershipLimitError
                fmt=self.db.get(GameFormat,str(request.game_format_id))
                sport=self.db.get(Sport,fmt.sport_id) if fmt else None
                if not fmt or not sport or not fmt.is_active or not sport.is_active: raise GameNotFoundError
                if not fmt.min_players<=request.target_player_count<=fmt.max_players: raise InvalidGameRequestError("Target outside configured format range.")
                game=Game(creator_id=actor_id,current_owner_id=actor_id,game_format_id=fmt.id,
                    target_player_count=request.target_player_count,minimum_player_count=fmt.min_players,
                    venue_description=sport.venue_description,status=GameStatus.CONFIRMED)
                slots=SlotService(self.db);slots.ensure_window(now)
                slots.reserve_for_game(game,starting_slot_id=str(request.starting_slot_id),extension_minutes=request.extension_minutes,now=now)
                self.db.add(game)
            else:
                game=games.get(str(game_id))
                if not game: raise GameNotFoundError
                from app.services.lifecycle import advance_locked
                advance_locked(self.db,game,now,strict=True)
                if game.status is not GameStatus.CONFIRMED or now>=game.scheduled_start_at:
                    self.db.commit()
                    raise ParticipationConflictError("Game unavailable.")
                fmt=self.db.get(GameFormat,game.game_format_id)
                if not fmt or not fmt.is_active or not self.db.get(Sport,fmt.sport_id).is_active: raise ParticipationConflictError("Format unavailable.")
                if not fmt.min_players<=game.target_player_count<=fmt.max_players: raise ParticipationConflictError("Invalid capacity.")
                if self.db.scalar(select(GameParticipant.id).where(GameParticipant.game_id==game.id,GameParticipant.user_id==actor_id)):
                    raise ParticipationConflictError("Existing participation requires its recovery workflow.")
                from app.services.waitlist import WaitlistService
                waitlist=WaitlistService(self.db);waitlist.maintain_locked(game,now);self.db.flush()
                offers=list(self.db.scalars(select(WaitlistOffer).where(WaitlistOffer.game_id==game.id,WaitlistOffer.status=="OPEN")))
                if offers: raise ParticipationConflictError("Claim the active waitlist offer.")
                if waitlist.seats(game)>=game.target_player_count: raise ParticipationConflictError("Game full.")
            if game.actual_end_at is None: raise LegacyScheduleUnavailableError
            for ident in confirmed|waiting:
                other=games.get(ident)
                if not other or other.id==game.id or other.status not in (GameStatus.CONFIRMED,GameStatus.IN_PROGRESS): continue
                if other.actual_end_at is None: raise LegacyScheduleUnavailableError
                if intervals_overlap(game.scheduled_start_at,game.actual_end_at,other.scheduled_start_at,other.actual_end_at): raise GameScheduleConflictError
            self.db.flush()
            member=GameParticipant(game_id=game.id,user_id=actor_id,status=ParticipantStatus.CONFIRMED)
            self.db.add(member);self.db.flush()
            self.db.add(GameParticipationEvent(game_id=game.id,participant_id=member.id,actor_user_id=actor_id,
                event_type=GameParticipationEventType.JOINED,new_status=ParticipantStatus.CONFIRMED,sequence_number=1,occurred_at=now))
            if request is not None:
                self.db.add(GameLifecycleEvent(game_id=game.id,actor_user_id=actor_id,event_type="GAME_CREATED",to_status=GameStatus.CONFIRMED,occurred_at=now))
            self.db.flush()
            from app.services.notifications import stage_game_events
            stage_game_events(self.db,game,now,now)
            from app.services.game_service import GameService
            result=GameService(self.db).get_game(game_id=game.id,reader=actor)
            self.db.commit();return result
        except RestrictionUnavailable as exc:
            self.db.rollback();raise RestrictionServiceUnavailableError from exc
        except StudentRestricted as exc:
            self.db.rollback();raise ParticipationConflictError(str(exc)) from exc
        except SlotUnavailableError as exc:
            self.db.rollback();raise GameSlotUnavailableError from exc
        except LegacyGameScheduleError as exc:
            self.db.rollback();raise LegacyScheduleUnavailableError from exc
        except OperationalError as exc:
            self.db.rollback()
            if _is_mysql_lock_error(exc): raise GameLockUnavailableError from exc
            raise
        except Exception:
            self.db.rollback();raise

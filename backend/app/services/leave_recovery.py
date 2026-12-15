"""Milestone 4C recovery; public restoration remains gated until Milestone 5."""
import logging
from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.models.enums import GameParticipationEventType, GameStatus, ParticipantStatus, UserRole
from app.models.game import Game, GameParticipant, GameParticipationEvent
from app.models.leave_recovery import LeaveRecoveryAttempt
from app.models.waitlist import WaitlistEntry, WaitlistOffer
from app.repositories.user_repository import UserRepository
from app.services.game_service import RestrictionServiceUnavailableError, GameLockUnavailableError, _is_mysql_lock_error
from app.services.game_scheduling import intervals_overlap
from app.utils.datetime import from_db_utc, to_utc, utc_now
from app.services.transaction_retry import retry_mysql_claim

logger = logging.getLogger(__name__)
UNDO_WINDOW = timedelta(minutes=2)


class RecoveryNotFoundError(Exception):
    """No recoverable event belonging to the authenticated student."""


class RecoveryRequestConflictError(Exception):
    """An idempotency key was already used for a different operation."""


class LeaveRecoveryService:
    def __init__(self, db):
        self.db = db

    def require_restriction_service(self):
        from app.services.restrictions import RestrictionService, RestrictionUnavailable
        try: RestrictionService(self.db).require_activation()
        except RestrictionUnavailable as exc: raise RestrictionServiceUnavailableError from exc

    def restriction_allows(self, actor, now):
        from app.services.restrictions import RestrictionService, RestrictionUnavailable, StudentRestricted
        try:
            RestrictionService(self.db).assert_allowed_locked(actor.id)
            return True
        except StudentRestricted: return False
        except RestrictionUnavailable as exc: raise RestrictionServiceUnavailableError from exc

    @retry_mysql_claim
    def recover(self, *, game_id: UUID, actor_id: str, leave_event_id: UUID, request_id: UUID):
        try:
            self.db.rollback()
            self.require_restriction_service()
            actor = UserRepository(self.db).get_by_id(actor_id, for_update=True, populate_existing=True)
            if actor is None or actor.role is not UserRole.STUDENT or not actor.is_active or not actor.is_email_verified:
                raise RecoveryNotFoundError
            # The actor row already serializes this actor's idempotency keys.
            # A locking read of an absent key adds an unnecessary InnoDB gap lock.
            previous = self.db.scalar(select(LeaveRecoveryAttempt).where(
                LeaveRecoveryAttempt.actor_user_id == actor_id,
                LeaveRecoveryAttempt.request_id == str(request_id),
            ).execution_options(populate_existing=True))
            if previous is not None:
                if previous.game_id != str(game_id) or previous.leave_event_id != str(leave_event_id):
                    raise RecoveryRequestConflictError
                result = self._result(previous)
                self.db.rollback()
                return result

            # User lock serializes this student's commitment changes. Acquire all
            # affected game locks in UUID order, then participant locks.
            commitments = select(GameParticipant.game_id).where(
                GameParticipant.user_id == actor_id,
                GameParticipant.status == ParticipantStatus.CONFIRMED,
            )
            confirmed_ids = set(self.db.scalars(select(Game.id).where(
                Game.id.in_(commitments), Game.status.in_((GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)),
            )))
            waiting_ids = set(self.db.scalars(select(WaitlistEntry.game_id).where(
                WaitlistEntry.user_id == actor_id, WaitlistEntry.status == "WAITING",
            )))
            ids = confirmed_ids | waiting_ids | {str(game_id)}
            games = {}
            for ident in sorted(ids):
                row = self.db.scalar(select(Game).where(Game.id == ident).with_for_update().execution_options(populate_existing=True))
                if row is not None:
                    games[ident] = row
            game = games.get(str(game_id))
            participant = self.db.scalar(select(GameParticipant).where(
                GameParticipant.game_id == str(game_id), GameParticipant.user_id == actor_id,
            ).with_for_update().execution_options(populate_existing=True))
            if game is None or participant is None:
                raise RecoveryNotFoundError
            leave = self.db.scalar(select(GameParticipationEvent).where(
                GameParticipationEvent.id == str(leave_event_id),
                GameParticipationEvent.game_id == game.id,
                GameParticipationEvent.participant_id == participant.id,
                GameParticipationEvent.event_type == GameParticipationEventType.LEFT,
                GameParticipationEvent.previous_status == ParticipantStatus.CONFIRMED,
                GameParticipationEvent.new_status == ParticipantStatus.LEFT,
            ))
            if leave is None:
                raise RecoveryNotFoundError
            latest = self.db.scalar(select(GameParticipationEvent).where(
                GameParticipationEvent.participant_id == participant.id,
            ).order_by(GameParticipationEvent.sequence_number.desc()).limit(1))
            now = self._now()
            from app.services.lifecycle import advance_locked
            plan = advance_locked(self.db, game, now)
            outcome = "RESTORED"
            if (game.current_owner_id or game.creator_id) == actor_id:
                outcome = "OWNER_REVIEW_REQUIRED"
            elif latest.id != leave.id or participant.status is not ParticipantStatus.LEFT:
                outcome = "STALE_LEAVE"
            elif now < to_utc(leave.occurred_at) or now >= to_utc(leave.occurred_at) + UNDO_WINDOW:
                outcome = "WINDOW_EXPIRED"
            elif game.status is not GameStatus.CONFIRMED or now >= to_utc(game.scheduled_start_at):
                outcome = "GAME_UNAVAILABLE"
            elif not self.restriction_allows(actor, now):
                outcome = "RESTRICTED"
            elif game.actual_end_at is None or plan.review_reason:
                outcome = "LEGACY_REVIEW_REQUIRED"
            else:
                # All candidate games are locked in UUID order above. Refresh
                # memberships/offers with current reads rather than an older RR
                # snapshot. Expired offers no longer create active commitments.
                active_waiting = set()
                for ident in sorted(waiting_ids - {game.id}):
                    entry = self.db.scalar(select(WaitlistEntry).where(
                        WaitlistEntry.game_id == ident, WaitlistEntry.user_id == actor_id,
                    ).with_for_update().execution_options(populate_existing=True))
                    if entry is None or entry.status != "WAITING":
                        continue
                    if entry.offer_id is not None:
                        offer = self.db.scalar(select(WaitlistOffer).where(
                            WaitlistOffer.id == entry.offer_id,
                        ).with_for_update().execution_options(populate_existing=True))
                        if offer is None or offer.status != "OPEN" or now >= to_utc(offer.expires_at):
                            continue
                    active_waiting.add(ident)
                for other in games.values():
                    if other.id == game.id or other.status not in (GameStatus.CONFIRMED, GameStatus.IN_PROGRESS):
                        continue
                    if other.id not in confirmed_ids:
                        if other.id not in active_waiting or now >= to_utc(other.scheduled_start_at):
                            continue
                    if other.actual_end_at is None:
                        outcome = "LEGACY_REVIEW_REQUIRED"
                        break
                    if intervals_overlap(game.scheduled_start_at, game.actual_end_at, other.scheduled_start_at, other.actual_end_at):
                        outcome = "SCHEDULE_CONFLICT"
                        break
                # A locking read avoids a stale REPEATABLE READ capacity snapshot.
                confirmed = list(self.db.scalars(select(GameParticipant.id).where(
                    GameParticipant.game_id == game.id, GameParticipant.status == ParticipantStatus.CONFIRMED,
                ).order_by(GameParticipant.id).with_for_update()))
                if outcome == "RESTORED" and len(confirmed) >= game.target_player_count:
                    outcome = "SEAT_UNAVAILABLE"
            if outcome == "RESTORED":
                participant.status = ParticipantStatus.CONFIRMED
                participant.updated_at = now
                self.db.add(GameParticipationEvent(
                    game_id=game.id, participant_id=participant.id, actor_user_id=actor_id,
                    event_type=GameParticipationEventType.UNDO_LEFT,
                    previous_status=ParticipantStatus.LEFT, new_status=ParticipantStatus.CONFIRMED,
                    sequence_number=latest.sequence_number + 1, occurred_at=now,
                ))
            attempt = LeaveRecoveryAttempt(
                game_id=game.id, participant_id=participant.id, leave_event_id=leave.id,
                actor_user_id=actor_id, request_id=str(request_id), outcome=outcome, occurred_at=now,
            )
            self.db.add(attempt)
            self.db.flush()
            from app.services.notifications import stage_game_events
            stage_game_events(self.db, game, now, now)
            result = self._result(attempt)
            self.db.commit()
            return result
        except OperationalError as exc:
            self.db.rollback()
            logger.warning("Undo Leave database failure request_id=%s", request_id)
            if _is_mysql_lock_error(exc):
                raise GameLockUnavailableError from exc
            raise
        except Exception:
            self.db.rollback()
            raise

    def _now(self):
        if self.db.get_bind().dialect.name == "mysql":
            return from_db_utc(self.db.scalar(select(func.utc_timestamp(6))))
        return utc_now()

    @staticmethod
    def _result(attempt):
        return {"attempt_id": attempt.id, "request_id": attempt.request_id,
                "game_id": attempt.game_id, "leave_event_id": attempt.leave_event_id,
                "outcome": attempt.outcome, "occurred_at": attempt.occurred_at}

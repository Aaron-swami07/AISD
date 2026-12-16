"""Authoritative points and waiver transactions; no inferred legacy restriction dates."""
from datetime import timedelta
from sqlalchemy import select, func
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.game import GameLifecycleEvent
from app.models.restrictions import RestrictionState, RestrictionEvent, PenaltyWaiver
from app.models.enums import UserRole
from app.repositories.user_repository import UserRepository
from app.utils.datetime import utc_now, from_db_utc, to_utc


class RestrictionUnavailable(Exception): pass
class StudentRestricted(Exception): pass
class WaiverConflict(Exception): pass



from collections import deque
import logging
import re
from sqlalchemy.exc import DBAPIError, IntegrityError

_waiver_diagnostics = deque(maxlen=32)


def waiver_diagnostics():
    return list(_waiver_diagnostics)


def record_waiver_database_error(operation, exc):
    # Never format exceptions, SQL, parameters, driver messages or user values.
    args = getattr(exc.orig, 'args', ())
    code = args[0] if args and type(args[0]) is int and 1000 <= args[0] <= 9999 else None
    row = dict(operation=operation if operation in ('request', 'review') else 'unknown',
               exception_type='IntegrityError' if isinstance(exc, IntegrityError) else 'DBAPIError', mysql_code=code)
    _waiver_diagnostics.append(row)
    logging.getLogger(__name__).warning('waiver_database_error operation=%s type=%s mysql_code=%s',
        row['operation'], row['exception_type'], code)


def duplicate_waiver_constraint(exc):
    args = getattr(exc.orig, 'args', ())
    if not isinstance(exc, IntegrityError) or len(args) < 2 or type(args[0]) is not int or args[0] != 1062:
        return False
    # MySQL's existing unnamed UNIQUE(penalty_id) is named penalty_id.
    # Inspect the key suffix only in memory; never log the driver message.
    if not isinstance(args[1], str):
        return False
    match = re.search(r"for key ['`]([^'`]+)['`]\s*$", args[1], re.I)
    return bool(match and match[1] in ('penalty_id', 'penalty_waivers.penalty_id'))


class RestrictionService:
    def __init__(self,db): self.db=db

    def require_activation(self):
        # Remove only after approved MySQL migration/concurrency acceptance.
        # No environment flag or public endpoint bypasses this deployment gate.
        from app.services.deployment_scope import require_capability,SPORTS_WRITE,DeploymentUnavailable
        try:require_capability(self.db.get_bind(),SPORTS_WRITE)
        except DeploymentUnavailable as exc:raise RestrictionUnavailable('Sports mutations are unavailable.') from exc

    def now(self):
        return from_db_utc(self.db.scalar(select(func.utc_timestamp(6)))) if self.db.get_bind().dialect.name=="mysql" else utc_now()

    def event(self,user_id,kind,now,detail):
        self.db.add(RestrictionEvent(user_id=user_id,kind=kind,occurred_at=now,detail=detail))

    def state_locked(self,user_id,now):
        # Caller MUST hold the user's row lock. No lazy legacy reconstruction.
        state=self.db.scalar(select(RestrictionState).where(RestrictionState.user_id==user_id).with_for_update().execution_options(populate_existing=True))
        if state is None:
            legacy=self.db.scalar(select(GamePenaltyLedgerEntry.id).where(GamePenaltyLedgerEntry.user_id==user_id).limit(1).with_for_update())
            if legacy: raise RestrictionUnavailable("Existing penalties require approved restriction-state reconciliation.")
            state=RestrictionState(user_id=user_id,points=0,restricted_until=None,cycle_started_at=now,reviewed=True)
            self.db.add(state);self.db.flush()
        if not state.reviewed: raise RestrictionUnavailable("Restriction state requires review.")
        if state.restricted_until is not None and now>=to_utc(state.restricted_until):
            state.points=0;state.restricted_until=None;state.cycle_started_at=now
            self.event(user_id,"RESTRICTION_EXPIRED",now,"72-hour restriction expired; points reset.")
            self.db.flush()
        return state

    def assert_allowed_locked(self,user_id):
        now=self.now();state=self.state_locked(user_id,now)
        if state.restricted_until is not None and now<to_utc(state.restricted_until):
            raise StudentRestricted("Student is restricted for 72 hours from threshold activation.")
        return state

    def apply_penalty_locked(self,user_id,points,now):
        state=self.state_locked(user_id,now)
        state.points+=points
        self.event(user_id,"POINTS_ADDED",now,f"Cancellation points +{points}.")
        if state.points>=5 and state.restricted_until is None:
            state.restricted_until=now+timedelta(hours=72)
            self.event(user_id,"RESTRICTION_STARTED",now,"Five-point threshold reached; 72 hours.")
        self.db.flush()

    def request_waiver(self,*,actor_id,penalty_id,reason):
        self.require_activation()
        try:
            self.db.rollback()  # Discard authentication snapshot before command locks.
            actor=UserRepository(self.db).get_by_id(actor_id,for_update=True,populate_existing=True)
            if not actor or actor.role is not UserRole.STUDENT or not actor.is_active or not actor.is_email_verified: raise WaiverConflict("Active verified student required.")
            reason=reason.strip()
            if not reason or len(reason)>1000: raise WaiverConflict("A reason is required (maximum 1000 characters).")
            penalty=self.db.get(GamePenaltyLedgerEntry,str(penalty_id))
            if not penalty or penalty.user_id!=actor_id or penalty.points_delta<=0: raise WaiverConflict("Penalty unavailable.")
            previous=self.db.scalar(select(PenaltyWaiver).where(PenaltyWaiver.penalty_id==penalty.id).with_for_update().execution_options(populate_existing=True))
            if previous: raise WaiverConflict("A waiver was already requested for this penalty.")
            waiver=PenaltyWaiver(penalty_id=penalty.id,requested_by=actor_id,reason=reason,status="PENDING",requested_at=self.now())
            self.db.add(waiver);self.db.flush()
            self.event(actor_id,"WAIVER_REQUESTED",waiver.requested_at,f"Waiver {waiver.id} requested.")
            from app.services.notifications import stage_restriction_events
            stage_restriction_events(self.db,actor_id,waiver.requested_at)
            result=self.public(waiver);self.db.commit();return result
        except DBAPIError as exc:
            self.db.rollback()
            record_waiver_database_error('request', exc)
            if duplicate_waiver_constraint(exc):
                raise WaiverConflict("A waiver was already requested for this penalty.") from None
            raise
        except Exception:
            self.db.rollback();raise

    def review_waiver(self,*,actor_id,waiver_id,approve,reason):
        self.require_activation()
        try:
            self.db.rollback()  # Discard authentication snapshot before discovering lock targets.
            target=self.db.scalar(select(PenaltyWaiver.requested_by).where(PenaltyWaiver.id==str(waiver_id)))
            if target is None: raise WaiverConflict("Waiver unavailable.")
            users=UserRepository(self.db).lock_many_by_id((actor_id,target));actor=users.get(actor_id)
            if not actor or actor.role is not UserRole.SPORTS_COORDINATOR or not actor.is_active or not actor.is_email_verified: raise WaiverConflict("Verified Coordinator required.")
            reason=reason.strip()
            if not reason or len(reason)>1000: raise WaiverConflict("Decision reason required (maximum 1000 characters).")
            waiver=self.db.scalar(select(PenaltyWaiver).where(PenaltyWaiver.id==str(waiver_id)).with_for_update().execution_options(populate_existing=True))
            if waiver is None or waiver.requested_by!=target: raise WaiverConflict("Waiver unavailable.")
            if waiver.status!="PENDING": raise WaiverConflict("Waiver already decided.")
            penalty=self.db.get(GamePenaltyLedgerEntry,waiver.penalty_id)
            now=self.now()
            if approve:
                state=self.state_locked(target,now)
                # Previous-cycle waivers reverse history without subtracting new-cycle points.
                if to_utc(penalty.created_at)>=to_utc(state.cycle_started_at):
                    state.points=max(0,state.points-penalty.points_delta)
                    if state.points<5: state.restricted_until=None
                event=GameLifecycleEvent(game_id=penalty.game_id,actor_user_id=actor_id,event_type="PENALTY_WAIVED",occurred_at=now,reason=reason)
                self.db.add(event);self.db.flush()
                self.db.add(GamePenaltyLedgerEntry(user_id=target,game_id=penalty.game_id,source_event_id=event.id,points_delta=-penalty.points_delta,created_at=now))
            waiver.status="APPROVED" if approve else "REJECTED"
            waiver.reviewed_by=actor_id;waiver.reviewed_at=now;waiver.decision_reason=reason
            self.event(target,"WAIVER_"+waiver.status,now,f"Waiver {waiver.id}; {reason}")
            from app.services.notifications import stage_restriction_events
            stage_restriction_events(self.db,target,now)
            self.db.flush();result=self.public(waiver);self.db.commit();return result
        except DBAPIError as exc:
            self.db.rollback()
            record_waiver_database_error('review', exc)
            raise
        except Exception:
            self.db.rollback();raise

    @staticmethod
    def public(waiver):
        return {"id":waiver.id,"penalty_id":waiver.penalty_id,"requested_by":waiver.requested_by,"status":waiver.status,"reason":waiver.reason,
                "requested_at":waiver.requested_at,"reviewed_at":waiver.reviewed_at,"decision_reason":waiver.decision_reason}

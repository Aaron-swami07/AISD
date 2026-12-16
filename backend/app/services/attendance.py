"""Attendance and private case transactions; deployment activation stays closed."""
import hashlib
import json
from datetime import timedelta

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import aliased

from app.models.attendance import AttendanceCheckin, NoShowReport, NoShowStatement, NoShowResponse, NoShowDecision
from app.models.game import Game, GameParticipant, GameLifecycleEvent
from app.models.enums import GameStatus, ParticipantStatus, UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.game_service import GameLockUnavailableError, _is_mysql_lock_error
from app.services.notifications import stage
from app.services.transaction_retry import retry_mysql_claim
from app.utils.datetime import from_db_utc, to_utc, utc_now


class AttendanceUnavailable(Exception):
    pass


class AttendanceForbidden(Exception):
    pass


class AttendanceConflict(Exception):
    pass


class AttendanceNotFound(Exception):
    pass


class AttendanceInvalidCursor(Exception):
    pass


MODELS = {"checkin": AttendanceCheckin, "report": NoShowReport, "statement": NoShowStatement,
          "response": NoShowResponse, "decision": NoShowDecision}
PRIVATE_EVENT_TYPES = frozenset({"ATTENDANCE_CHECKED_IN", "NO_SHOW_REPORTED", "NO_SHOW_STATEMENT_ADDED",
                                 "NO_SHOW_RESPONSE_SUBMITTED", "NO_SHOW_CONFIRMED", "NO_SHOW_OVERTURNED"})


class AttendanceService:
    def __init__(self, db):
        self.db = db

    def require_activation(self,*,write=False):
        # No public flag may bypass migration/acceptance approval.
        from app.services.deployment_scope import require_capability,ATTENDANCE_READ,ATTENDANCE_WRITE,DeploymentUnavailable
        try:require_capability(self.db.get_bind(),ATTENDANCE_WRITE if write else ATTENDANCE_READ)
        except DeploymentUnavailable as exc:raise AttendanceUnavailable('Attendance operation is unavailable.') from exc

    def now(self):
        return from_db_utc(self.db.scalar(select(func.utc_timestamp(6)))) if self.db.get_bind().dialect.name == "mysql" else utc_now()

    def actor(self, ident):
        actor = self.db.get(User, str(ident))
        if actor is None or not actor.is_active or not actor.is_email_verified:
            raise AttendanceForbidden("An active verified account is required.")
        return actor

    def member(self, game_id, user_id):
        return self.db.scalar(select(GameParticipant).where(GameParticipant.game_id == game_id,
                              GameParticipant.user_id == user_id, GameParticipant.status == ParticipantStatus.CONFIRMED))

    def target(self, report):
        target = self.db.get(GameParticipant, report.participant_id)
        if target is None or target.game_id != report.game_id:
            raise AttendanceConflict("Case participation history requires review.")
        return target

    @staticmethod
    def public(row):
        result = {"id": row.id, "game_id": row.game_id, "actor_user_id": row.actor_user_id,
                  "request_id": row.request_id, "occurred_at": row.occurred_at}
        for field in ("participant_id", "report_id", "statement", "evidence", "dispute_deadline", "outcome", "reason"):
            if hasattr(row, field):
                result[field] = getattr(row, field)
        return result

    def attendance_state(self, game, participant, now):
        report = self.db.scalar(select(NoShowReport).where(NoShowReport.game_id == game.id, NoShowReport.participant_id == participant.id))
        if report:
            decision = self.db.scalar(select(NoShowDecision).where(NoShowDecision.report_id == report.id))
            return "NO_SHOW_" + decision.outcome if decision else "NO_SHOW_REPORTED"
        if self.db.scalar(select(AttendanceCheckin.id).where(AttendanceCheckin.game_id == game.id, AttendanceCheckin.participant_id == participant.id)):
            return "PRESENT"
        # No invented historical attendance, end time or backfill.
        if game.actual_end_at and now < to_utc(game.actual_end_at) and game.status in (GameStatus.CONFIRMED, GameStatus.IN_PROGRESS):
            return "PENDING"
        return None

    def attendance(self, *, game_id, actor_id, roster=False):
        self.require_activation()
        actor = self.actor(actor_id)
        game = self.db.get(Game, str(game_id))
        if game is None:
            raise AttendanceNotFound("Game unavailable.")
        member = self.member(game.id, actor.id)
        coordinator = actor.role is UserRole.SPORTS_COORDINATOR
        owner = (game.current_owner_id or game.creator_id) == actor.id
        if roster and not (member or owner or coordinator):
            raise AttendanceForbidden("Confirmed participation, current ownership or Coordinator access required.")
        now = self.now()
        participants = list(self.db.scalars(select(GameParticipant).where(GameParticipant.game_id == game.id, GameParticipant.status == ParticipantStatus.CONFIRMED).order_by(GameParticipant.id))) if roster else ([member] if member else [])
        records = []
        for participant in participants:
            own = participant.user_id == actor.id
            records.append({"participant_id": participant.id, "name": self.db.get(User, participant.user_id).full_name,
                            "state": self.attendance_state(game, participant, now) if own or coordinator else None,
                            "can_report": not own and bool(member or owner) and now >= to_utc(game.scheduled_start_at)
                                          and game.actual_end_at is not None and game.status not in (GameStatus.CANCELLED, GameStatus.CLOSED)})
        checked = bool(member and self.db.scalar(select(AttendanceCheckin.id).where(AttendanceCheckin.participant_id == member.id)))
        return {"game_id": game.id, "server_time": now, "records": records, "schedule_available": game.actual_end_at is not None,
                "can_check_in": bool(member and not checked and game.actual_end_at and to_utc(game.scheduled_start_at) <= now < to_utc(game.actual_end_at)
                                     and game.status in (GameStatus.CONFIRMED, GameStatus.IN_PROGRESS))}

    def _view(self, report, actor, now):
        target = self.target(report)
        statements = list(self.db.scalars(select(NoShowStatement).where(NoShowStatement.report_id == report.id).order_by(NoShowStatement.occurred_at, NoShowStatement.id)))
        full = actor.role is UserRole.SPORTS_COORDINATOR or actor.id in (report.actor_user_id, target.user_id)
        own_statement = next((s for s in statements if s.actor_user_id == actor.id), None)
        if not full and own_statement is None:
            raise AttendanceNotFound("Case unavailable.")
        response = self.db.scalar(select(NoShowResponse).where(NoShowResponse.report_id == report.id))
        decision = self.db.scalar(select(NoShowDecision).where(NoShowDecision.report_id == report.id))
        involved = actor.id in (report.actor_user_id, target.user_id) or own_statement is not None
        result = self.public(report)
        if not full:
            for field in ("statement", "evidence", "actor_user_id", "request_id"):
                result.pop(field, None)
        public_decision = self.public(decision) if decision and full else ({"outcome": decision.outcome, "occurred_at": decision.occurred_at} if decision else None)
        result.update(target_name=self.db.get(User, target.user_id).full_name,
                      statements=[self.public(s) for s in statements if full or s.actor_user_id == actor.id],
                      response=self.public(response) if response and full else None, decision=public_decision,
                      stage=decision.outcome if decision else "READY_FOR_REVIEW" if now >= to_utc(report.dispute_deadline) else "AWAITING_RESPONSE",
                      server_time=now, can_respond=actor.id == target.user_id and not response and not decision and now < to_utc(report.dispute_deadline),
                      can_review=actor.role is UserRole.SPORTS_COORDINATOR and not involved and not decision and now >= to_utc(report.dispute_deadline))
        return result

    def case(self, *, report_id, actor_id):
        self.require_activation()
        actor = self.actor(actor_id)
        report = self.db.get(NoShowReport, str(report_id))
        if report is None:
            raise AttendanceNotFound("Case unavailable.")
        return self._view(report, actor, self.now())

    def _witness_query(self, actor_id):
        """Minimal discoverable context, never original report/evidence columns."""
        target = aliased(GameParticipant)
        return select(NoShowReport.id.label('report_id'), NoShowReport.game_id,
                      User.full_name.label('target_name'), NoShowReport.occurred_at.label('reported_at')).join(
            target, and_(target.id == NoShowReport.participant_id, target.game_id == NoShowReport.game_id)).join(
            User, User.id == target.user_id).where(
                NoShowReport.actor_user_id != actor_id, target.user_id != actor_id,
                exists(select(GameParticipant.id).where(GameParticipant.game_id == NoShowReport.game_id,
                    GameParticipant.user_id == actor_id, GameParticipant.status == ParticipantStatus.CONFIRMED)),
                ~exists(select(NoShowStatement.id).where(NoShowStatement.report_id == NoShowReport.id,
                    NoShowStatement.actor_user_id == actor_id)),
                ~exists(select(NoShowDecision.id).where(NoShowDecision.report_id == NoShowReport.id)))

    def witness_opportunities(self, *, game_id, actor_id, limit=20, before_at=None, before_id=None):
        self.require_activation()  # Remains before SQL, including the clock read.
        if not 1 <= limit <= 50 or (before_at is None) != (before_id is None) or before_at is not None and before_at.utcoffset() is None:
            raise AttendanceInvalidCursor('Supply both witness cursor fields with a timezone and a limit from 1 to 50.')
        with self.db.no_autoflush:
            actor = self.actor(actor_id)
            # Ownership/staff role alone never grants witness discovery. Missing
            # and unrelated games share the same response to prevent enumeration.
            if not self.member(str(game_id), actor.id):
                raise AttendanceNotFound('Witness opportunities unavailable.')
            query = self._witness_query(actor.id).where(NoShowReport.game_id == str(game_id))
            if before_at is not None:
                query = query.where(or_(NoShowReport.occurred_at < before_at,
                    and_(NoShowReport.occurred_at == before_at, NoShowReport.id < str(before_id))))
            rows = list(self.db.execute(query.order_by(NoShowReport.occurred_at.desc(), NoShowReport.id.desc()).limit(limit+1)).mappings())
            items = [dict(row, can_submit=True) for row in rows[:limit]]
            return dict(items=items, next_cursor=dict(before_at=items[-1]['reported_at'], before_id=items[-1]['report_id'])
                if len(rows) > limit else None, server_time=self.now())

    def witness_eligibility(self, *, report_id, actor_id):
        self.require_activation()
        with self.db.no_autoflush:
            actor = self.actor(actor_id)
            row = self.db.execute(self._witness_query(actor.id).where(NoShowReport.id == str(report_id))).mappings().one_or_none()
            if row is None:
                # Identical for missing, unrelated, resolved, already submitted,
                # reporter/target, and former participant contexts.
                raise AttendanceNotFound('Witness opportunity unavailable.')
            return dict(row, can_submit=True, server_time=self.now())

    def cases(self, *, actor_id, coordinator=False, limit=50, before_at=None, before_id=None, queue="READY_FOR_REVIEW"):
        self.require_activation()
        actor = self.actor(actor_id)
        if coordinator and actor.role is not UserRole.SPORTS_COORDINATOR:
            raise AttendanceForbidden("Coordinator access required.")
        if (before_at is None) != (before_id is None) or before_at is not None and before_at.utcoffset() is None:
            raise AttendanceInvalidCursor("Both cursor fields and a timezone are required.")
        now = self.now()
        query = select(NoShowReport)
        if coordinator:
            final = exists(select(NoShowDecision.id).where(NoShowDecision.report_id == NoShowReport.id))
            if queue == "READY_FOR_REVIEW":
                query = query.where(NoShowReport.dispute_deadline <= now, ~final)
            elif queue == "AWAITING_RESPONSE":
                query = query.where(NoShowReport.dispute_deadline > now, ~final)
            elif queue == "RESOLVED":
                query = query.where(final)
        else:
            target_games = select(GameParticipant.id).where(GameParticipant.user_id == actor.id)
            witnessed = select(NoShowStatement.report_id).where(NoShowStatement.actor_user_id == actor.id)
            query = query.where(or_(NoShowReport.actor_user_id == actor.id, NoShowReport.participant_id.in_(target_games), NoShowReport.id.in_(witnessed)))
        if before_at is not None:
            query = query.where(or_(NoShowReport.occurred_at < before_at, and_(NoShowReport.occurred_at == before_at, NoShowReport.id < str(before_id))))
        rows = list(self.db.scalars(query.order_by(NoShowReport.occurred_at.desc(), NoShowReport.id.desc()).limit(limit + 1)))
        items = rows[:limit]
        return {"items": [self._view(row, actor, now) for row in items], "next_cursor":
                {"before_at": items[-1].occurred_at, "before_id": items[-1].id} if len(rows) > limit else None}

    @retry_mysql_claim
    def execute(self, *, action, actor_id, command, game_id=None, report_id=None):
        self.require_activation(write=True)
        try:
            self.db.rollback()  # Authentication must not pin an old REPEATABLE READ snapshot.
            model = MODELS[action]
            values = command.model_dump(mode="json")
            report = self.db.get(NoShowReport, str(report_id)) if report_id is not None else None
            if report_id is not None and report is None:
                raise AttendanceNotFound('Witness opportunity unavailable.' if action == 'statement' else 'Case unavailable.')
            ident = report.game_id if report else str(game_id)
            participant_id = report.participant_id if report else values.get("participant_id")
            participant = self.db.get(GameParticipant, participant_id) if participant_id else None
            if participant_id and (participant is None or participant.game_id != ident):
                raise AttendanceNotFound("Participant unavailable for this game.")
            target_user_id = participant.user_id if participant else None
            self.db.rollback()
            users = UserRepository(self.db).lock_many_by_id([str(actor_id)] + ([target_user_id] if target_user_id else []))
            actor = users.get(str(actor_id))
            if actor is None or not actor.is_active or not actor.is_email_verified:
                raise AttendanceForbidden("An active verified account is required.")
            game = self.db.scalar(select(Game).where(Game.id == ident).with_for_update().execution_options(populate_existing=True))
            if game is None:
                raise AttendanceNotFound("Game unavailable.")
            if report_id is not None:
                report = self.db.scalar(select(NoShowReport).where(NoShowReport.id == str(report_id)).with_for_update().execution_options(populate_existing=True))
                if report is None or report.game_id != game.id:
                    raise AttendanceConflict("Case changed; refresh before retrying.")
            if participant_id:
                participant = self.db.scalar(select(GameParticipant).where(GameParticipant.id == participant_id).with_for_update().execution_options(populate_existing=True))
                if participant is None or participant.game_id != game.id or participant.user_id != target_user_id:
                    raise AttendanceConflict("Participation changed; refresh before retrying.")
            fingerprint = hashlib.sha256(json.dumps({"action": action, "game": ident, "report": str(report_id) if report_id else None,
                                                     "values": {k: v for k, v in values.items() if k != "request_id"}}, sort_keys=True).encode()).hexdigest()
            previous = self.db.scalar(select(model).where(model.actor_user_id == actor.id, model.request_id == values["request_id"]))
            if previous:
                if previous.payload_hash != fingerprint:
                    raise AttendanceConflict("Request ID belongs to a different command.")
                result = self.public(previous)
                self.db.rollback()
                return result
            member = self.member(game.id, actor.id)
            if action == 'statement' and (not member or actor.id in (report.actor_user_id, participant.user_id)):
                # Reject unrelated commands before checking final state; do not
                # reveal whether somebody else's case has already been decided.
                raise AttendanceNotFound('Witness opportunity unavailable.')
            now = self.now()
            extra = {}
            if action == "checkin":
                if not member:
                    raise AttendanceForbidden("Confirmed participation required.")
                if game.actual_end_at is None:
                    raise AttendanceConflict("Recorded end time is unavailable; legacy attendance requires review.")
                if game.status not in (GameStatus.CONFIRMED, GameStatus.IN_PROGRESS) or not to_utc(game.scheduled_start_at) <= now < to_utc(game.actual_end_at):
                    raise AttendanceConflict("Check-in is available from the scheduled start until the recorded end.")
                if self.db.scalar(select(AttendanceCheckin.id).where(AttendanceCheckin.participant_id == member.id)):
                    raise AttendanceConflict("Check-in already recorded.")
                participant_id = member.id
                extra = {"participant_id": member.id}
                kind, recipients = "ATTENDANCE_CHECKED_IN", {actor.id}
            elif action == "report":
                if not (member or (game.current_owner_id or game.creator_id) == actor.id):
                    raise AttendanceForbidden("Current ownership or confirmed participation required.")
                if participant.status is not ParticipantStatus.CONFIRMED or participant.user_id == actor.id:
                    raise AttendanceConflict("Report another confirmed participant.")
                if game.actual_end_at is None or now < to_utc(game.scheduled_start_at) or game.status in (GameStatus.CANCELLED, GameStatus.CLOSED):
                    raise AttendanceConflict("Reporting requires a started game with a recorded schedule.")
                if self.db.scalar(select(NoShowReport.id).where(NoShowReport.game_id == game.id, NoShowReport.participant_id == participant.id)):
                    raise AttendanceConflict("A report already exists for this participant.")
                extra = {"participant_id": participant.id, "statement": values["statement"], "evidence": values["evidence"], "dispute_deadline": now + timedelta(hours=24)}
                kind, recipients = "NO_SHOW_REPORTED", {actor.id, participant.user_id}
            else:
                decision = self.db.scalar(select(NoShowDecision).where(NoShowDecision.report_id == report.id))
                if decision:
                    raise AttendanceConflict("This case already has a final decision.")
                extra = {"report_id": report.id}
                target = self.target(report)
                recipients = {report.actor_user_id, target.user_id, actor.id}
                if action == "statement":
                    if self.db.scalar(select(NoShowStatement.id).where(NoShowStatement.report_id == report.id, NoShowStatement.participant_id == member.id)):
                        raise AttendanceConflict("Your statement is already recorded.")
                    extra.update(participant_id=member.id, statement=values["statement"], evidence=values["evidence"])
                    kind = "NO_SHOW_STATEMENT_ADDED"
                elif action == "response":
                    if actor.id != target.user_id:
                        raise AttendanceForbidden("Only the reported account can respond.")
                    if now >= to_utc(report.dispute_deadline):
                        raise AttendanceConflict("The 24-hour response window has closed.")
                    if self.db.scalar(select(NoShowResponse.id).where(NoShowResponse.report_id == report.id)):
                        raise AttendanceConflict("A response is already recorded.")
                    extra.update(statement=values["statement"], evidence=values["evidence"])
                    kind = "NO_SHOW_RESPONSE_SUBMITTED"
                else:
                    if actor.role is not UserRole.SPORTS_COORDINATOR:
                        raise AttendanceForbidden("Coordinator access required.")
                    involved = self.db.scalar(select(NoShowStatement.id).where(NoShowStatement.report_id == report.id, NoShowStatement.actor_user_id == actor.id))
                    if actor.id in (report.actor_user_id, target.user_id) or involved:
                        raise AttendanceForbidden("A coordinator involved in the case cannot decide it.")
                    if now < to_utc(report.dispute_deadline):
                        raise AttendanceConflict("Review opens after the full 24-hour dispute window.")
                    extra.update(outcome=values["outcome"], reason=values["reason"])
                    kind = "NO_SHOW_" + values["outcome"]
                    # No no-show point value is specified. Never invent a penalty.
            audit = GameLifecycleEvent(game_id=game.id, participant_id=participant_id, actor_user_id=actor.id,
                                       event_type=kind, occurred_at=now, reason="Attendance/case fact; evidence is private.")
            self.db.add(audit)
            self.db.flush()
            fact = model(game_id=game.id, actor_user_id=actor.id, request_id=values["request_id"], payload_hash=fingerprint,
                         occurred_at=now, lifecycle_event_id=audit.id, **extra)
            self.db.add(fact)
            self.db.flush()
            for recipient in sorted(recipients):
                stage(self.db, source="attendance:" + fact.id, user_id=recipient, game_id=game.id, kind=kind, at=now)
            result = self.public(fact)
            self.db.commit()
            return result
        except OperationalError as exc:
            self.db.rollback()
            if _is_mysql_lock_error(exc):
                raise GameLockUnavailableError from exc
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise AttendanceConflict("This attendance or case action was already recorded; refresh before retrying.") from exc
        except Exception:
            self.db.rollback()
            raise

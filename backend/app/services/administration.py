"""Prepared administrator transactions. Public activation remains closed."""
import hashlib
import json

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, OperationalError

from app.models.administration import AdministrativeAuditEvent, UniversitySettings
from app.models.enums import GameStatus, ParticipantStatus, UserRole
from app.models.game import Game, GameParticipant
from app.models.user import User
from app.utils.datetime import from_db_utc, utc_now


class AdminUnavailable(Exception): pass
class AdminActivationPending(AdminUnavailable): pass
class AdminForbidden(Exception): pass
class AdminConflict(Exception): pass
class AdminNotFound(Exception): pass
class AdminInvalidCursor(Exception): pass


SETTINGS_FIELDS = ('campus_name', 'announcement', 'registration_enabled', 'lobby_creation_enabled')


class AdministrationService:
    """Own a fresh Session per command; never pass a session with pending writes."""
    def __init__(self, db):
        self.db = db

    def require_activation(self):
        from app.services.deployment_scope import require_capability,ADMIN_READ,DeploymentUnavailable
        try: require_capability(self.db.get_bind(),ADMIN_READ)
        except DeploymentUnavailable as exc: raise AdminUnavailable('Administrator inspection is unavailable.') from exc

    def require_management_activation(self):
        from app.services.deployment_scope import require_capability,ADMIN_WRITE,DeploymentUnavailable
        try:require_capability(self.db.get_bind(),ADMIN_WRITE)
        except DeploymentUnavailable as exc:raise AdminUnavailable('Administrator mutations are unavailable.') from exc

    def now(self):
        return from_db_utc(self.db.scalar(select(func.utc_timestamp(6)))) if self.db.get_bind().dialect.name == 'mysql' else utc_now()

    def actor(self, actor_id):
        actor = self.db.scalar(select(User).where(User.id == str(actor_id)).execution_options(populate_existing=True))
        if not actor or not actor.is_active or not actor.is_email_verified or actor.role != UserRole.ADMINISTRATOR:
            raise AdminForbidden('Active verified Administrator access required.')
        return actor

    @staticmethod
    def settings_public(row):
        return dict(version=row.version, **{key: getattr(row, key) for key in SETTINGS_FIELDS})

    @staticmethod
    def audit_public(row):
        # Deliberate allowlist; request fingerprint and credentials are never returned.
        return {key: getattr(row, key) for key in ('id', 'actor_user_id', 'target_user_id', 'settings_id',
                'action', 'reason', 'before_state', 'after_state', 'occurred_at')}

    def settings(self, actor_id):
        self.require_activation()
        self.actor(actor_id)
        row = self.db.get(UniversitySettings, 1)
        if row is None:
            raise AdminConflict('University settings require explicit initialization.')
        return self.settings_public(row)

    def audit(self, actor_id, *, limit=25, before_at=None, before_id=None, target_user_id=None):
        self.require_activation()
        self.actor(actor_id)
        if not 1 <= limit <= 100 or (before_at is None) != (before_id is None):
            raise AdminInvalidCursor('Supply both audit cursor fields and a limit from 1 to 100.')
        if before_at is not None and (before_at.tzinfo is None or before_at.utcoffset() is None):
            raise AdminInvalidCursor('Audit cursor time must include a timezone.')
        query = select(AdministrativeAuditEvent)
        if target_user_id is not None:
            query = query.where(AdministrativeAuditEvent.target_user_id == str(target_user_id))
        if before_at is not None:
            query = query.where(or_(AdministrativeAuditEvent.occurred_at < before_at,
                (AdministrativeAuditEvent.occurred_at == before_at) & (AdministrativeAuditEvent.id < str(before_id))))
        rows = list(self.db.scalars(query.order_by(AdministrativeAuditEvent.occurred_at.desc(), AdministrativeAuditEvent.id.desc()).limit(limit + 1)))
        last = rows[limit - 1] if len(rows) > limit else None
        return dict(items=[self.audit_public(row) for row in rows[:limit]],
                    next_cursor={'before_at': last.occurred_at, 'before_id': last.id} if last else None)

    def execute(self, *, actor_id, command, target_id=None):
        self.require_management_activation()  # Must precede SQL or session changes.
        action = 'USER_ACCESS_CHANGED' if target_id is not None else ('SETTINGS_INITIALIZED' if command.expected_version == 0 else 'SETTINGS_CHANGED')
        fingerprint = hashlib.sha256(json.dumps(dict(action=action, target_id=str(target_id) if target_id else None,
            payload=command.model_dump(mode='json')), sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        try:
            with self.db.begin():
                # All administrator mutations serialize here, including initial creation.
                # Missing singleton initialization can deadlock on MySQL gap locks;
                # roll back the whole command and require an explicit same-ID retry.
                settings = self.db.scalar(select(UniversitySettings).where(UniversitySettings.id == 1).with_for_update().execution_options(populate_existing=True))
                ids = sorted({str(actor_id), *([str(target_id)] if target_id is not None else [])})
                users = {user.id: user for user in self.db.scalars(select(User).where(User.id.in_(ids)).order_by(User.id).with_for_update().execution_options(populate_existing=True))}
                self.actor(actor_id)  # Current database authority, after locks.
                prior = self.db.scalar(select(AdministrativeAuditEvent).where(
                    AdministrativeAuditEvent.actor_user_id == str(actor_id),
                    AdministrativeAuditEvent.request_id == str(command.request_id)).with_for_update())
                if prior:
                    if prior.payload_hash != fingerprint:
                        raise AdminConflict('Request ID already used with different content.')
                    return self.audit_public(prior)
                if target_id is not None:
                    if settings is None:
                        raise AdminConflict('Initialize university settings before access changes.')
                    target = users.get(str(target_id))
                    if target is None:
                        raise AdminNotFound('User not found.')
                    if str(target_id) == str(actor_id):
                        raise AdminForbidden('You cannot change your own access.')
                    before = dict(role=target.role.value, is_active=target.is_active)
                    after = dict(role=command.role.value, is_active=command.is_active)
                    if target.role != command.expected_role or target.is_active != command.expected_active:
                        raise AdminConflict('User access changed; refresh before submitting.')
                    if before == after:
                        raise AdminConflict('No access change was requested.')
                    if command.is_active and command.role == UserRole.ADMINISTRATOR and not target.is_email_verified:
                        raise AdminConflict('An active administrator must have a verified university email.')
                    if target.role == UserRole.ADMINISTRATOR and target.is_active and (not command.is_active or command.role != UserRole.ADMINISTRATOR):
                        admins = list(self.db.scalars(select(User.id).where(User.role == UserRole.ADMINISTRATOR,
                            User.is_active.is_(True), User.is_email_verified.is_(True)).order_by(User.id).with_for_update()))
                        if len(admins) <= 1:
                            raise AdminConflict('The last active verified administrator must be retained.')
                    if not command.is_active or (target.role == UserRole.STUDENT and command.role != UserRole.STUDENT):
                        live = (GameStatus.CONFIRMED, GameStatus.IN_PROGRESS)
                        owner_game = self.db.scalar(select(Game.id).where(Game.status.in_(live),
                            func.coalesce(Game.current_owner_id, Game.creator_id) == target.id).limit(1))
                        membership = self.db.scalar(select(GameParticipant.id).join(Game, Game.id == GameParticipant.game_id).where(
                            GameParticipant.user_id == target.id, GameParticipant.status == ParticipantStatus.CONFIRMED,
                            Game.status.in_(live)).limit(1))
                        if owner_game or membership:
                            raise AdminConflict('Resolve active game ownership and participation before changing this access.')
                    target.role, target.is_active = command.role, command.is_active
                else:
                    after = {key: getattr(command, key) for key in SETTINGS_FIELDS}
                    if settings is None:
                        if command.expected_version != 0:
                            raise AdminConflict('Settings require explicit initialization with version zero.')
                        before = {}
                        settings = UniversitySettings(id=1, version=1, **after,
                            updated_by_user_id=str(actor_id), updated_at=self.now())
                        self.db.add(settings)
                    else:
                        if command.expected_version != settings.version:
                            raise AdminConflict('Settings version changed; refresh before submitting.')
                        before = self.settings_public(settings)
                        if all(getattr(settings, key) == value for key, value in after.items()):
                            raise AdminConflict('No settings change was requested.')
                        for key, value in after.items():
                            setattr(settings, key, value)
                        settings.version += 1
                        settings.updated_by_user_id, settings.updated_at = str(actor_id), self.now()
                    after = self.settings_public(settings)
                    self.db.flush()  # Ensure settings FK exists before its audit insert.
                audit = AdministrativeAuditEvent(actor_user_id=str(actor_id), target_user_id=str(target_id) if target_id else None,
                    settings_id=None if target_id else 1, action=action, reason=command.reason,
                    before_state=before, after_state=after, request_id=str(command.request_id),
                    payload_hash=fingerprint, occurred_at=self.now())
                self.db.add(audit)
                self.db.flush()
                result = self.audit_public(audit)
            return result
        except IntegrityError as exc:
            self.db.rollback()
            raise AdminConflict('Administrator command conflicted; refresh or retry the same request ID.') from exc
        except OperationalError as exc:
            self.db.rollback()
            raise AdminUnavailable('Administrator storage contention or outage; retry explicitly with the same request ID.') from exc

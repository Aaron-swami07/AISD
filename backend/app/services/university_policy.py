"""Operational switches, staged behind the existing administrator activation gate.

Inspection rollout requires engine-bound startup evidence.
Missing evidence or settings/storage fail closed; no pre-rollout fallback. This service never enables
booking, restriction checks or administrator management, and never seeds defaults.
"""
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.models.administration import UniversitySettings
from app.services.deployment_scope import require_capability,POLICY,DeploymentUnavailable


class UniversityPolicyUnavailable(Exception):
    """New operations are paused or their authoritative policy is unavailable."""


class UniversityPolicyService:
    def __init__(self, db):
        self.db = db

    def require_registration(self):
        self._require('registration_enabled', 'Student registration is currently paused.')

    def require_lobby_creation(self):
        self._require('lobby_creation_enabled', 'Lobby creation is currently paused.')

    def _require(self, field, paused_message):
        try:
            require_capability(self.db.get_bind(),POLICY)
        except DeploymentUnavailable as exc:
            raise UniversityPolicyUnavailable('University policy is currently unavailable.') from exc
        try:
            # Administrator updates take an exclusive singleton lock. Hold a
            # shared, current read through the caller's creation commit/rollback.
            # Settings -> users -> games/slots matches administrator lock order.
            with self.db.no_autoflush:
                row = self.db.scalar(select(UniversitySettings).where(UniversitySettings.id == 1)
                    .with_for_update(read=True).execution_options(populate_existing=True))
        except SQLAlchemyError as exc:
            raise UniversityPolicyUnavailable('University policy is currently unavailable.') from exc
        if row is None:
            raise UniversityPolicyUnavailable('University settings require explicit initialization.')
        if getattr(row, field) is not True:
            raise UniversityPolicyUnavailable(paused_message)

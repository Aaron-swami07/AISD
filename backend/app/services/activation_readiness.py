"""Dormant, read-only prerequisite inspection. This module never activates gates.

Future approved startup integration must use its own read-only connection and
close it before request handling; never query inside require_activation methods.
Not imported by the current API startup, services' gates, or worker loop.
"""
from dataclasses import dataclass

from sqlalchemy import text


@dataclass(frozen=True)
class ActivationReadiness:
    blockers: tuple[str,...]

    @property
    def ready(self):return not self.blockers


def inspect_activation_prerequisites(connection,*,schema_validator=None):
    """Return redacted blockers only; require a server-enforced read-only session.

    Storage/schema errors propagate to the caller so future startup fails closed.
    No commit, rollback, seeding, policy change, or global activation state.
    """
    if connection.dialect.name!='mysql':raise RuntimeError('MySQL readiness evidence required.')
    if connection.scalar(text('SELECT @@session.transaction_read_only'))!=1:
        raise RuntimeError('A dedicated read-only session is required.')
    if schema_validator is None:
        from app.worker import verify_worker_schema
        schema_validator=verify_worker_schema
    schema_validator(connection)
    checks={
        'VERIFIED_ADMINISTRATOR_REQUIRED': "SELECT COUNT(*) FROM users WHERE role='ADMINISTRATOR' AND is_active=1 AND is_email_verified=1",
        'VERIFIED_COORDINATOR_REQUIRED': "SELECT COUNT(*) FROM users WHERE role='SPORTS_COORDINATOR' AND is_active=1 AND is_email_verified=1",
        'UNIVERSITY_SETTINGS_REQUIRED': "SELECT COUNT(*) FROM university_settings WHERE id=1 AND version>=1 AND LENGTH(TRIM(campus_name))>0 AND registration_enabled IN (0,1) AND lobby_creation_enabled IN (0,1)",
        'ACTIVE_SPORT_FORMAT_REQUIRED': "SELECT COUNT(*) FROM game_formats f JOIN sports s ON s.id=f.sport_id WHERE s.is_active=1 AND f.is_active=1 AND f.min_players>0 AND f.max_players>=f.min_players",
    }
    blockers=[code for code,query in checks.items() if not connection.scalar(text(query))]
    reviews={
        'UNREVIEWED_RESTRICTION_STATE': 'SELECT COUNT(*) FROM restriction_states WHERE reviewed=0',
        'LEGACY_RESTRICTION_REVIEW_REQUIRED': 'SELECT COUNT(DISTINCT p.user_id) FROM game_penalty_ledger p LEFT JOIN restriction_states r ON r.user_id=p.user_id WHERE r.user_id IS NULL OR r.reviewed=0',
        'ACTIVE_GAME_SCHEDULE_REVIEW_REQUIRED': "SELECT COUNT(*) FROM games WHERE status IN ('CONFIRMED','IN_PROGRESS') AND actual_end_at IS NULL",
    }
    blockers.extend(code for code,query in reviews.items() if connection.scalar(text(query)))
    return ActivationReadiness(tuple(blockers))

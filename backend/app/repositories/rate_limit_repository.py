from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.auth_rate_limit import AuthRateLimit


class AuthRateLimitRepository:
    """Database persistence operations for shared authentication rate-limit buckets."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_hash(
        self,
        identifier_hash: str,
        *,
        for_update: bool = False,
    ) -> AuthRateLimit | None:
        statement = select(AuthRateLimit).where(AuthRateLimit.identifier_hash == identifier_hash)
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def count_active(self, *, now: datetime) -> int:
        statement = (
            select(func.count())
            .select_from(AuthRateLimit)
            .where(AuthRateLimit.expires_at > now)
        )
        return int(self.db.scalar(statement) or 0)

    def is_soft_capacity_reached(self, *, now: datetime, max_active_records: int) -> bool:
        """Return whether active buckets have reached the approximate soft cap.

        Uses an indexed `LIMIT 1 OFFSET (max_active_records - 1)` probe without
        acquiring a global table lock so concurrent resends do not serialize on one
        row; bursts arriving near the limit can briefly exceed `max_active_records`.
        """
        if max_active_records <= 0:
            return True
        statement = (
            select(AuthRateLimit.identifier_hash)
            .where(AuthRateLimit.expires_at > now)
            .limit(1)
            .offset(max_active_records - 1)
        )
        return self.db.scalar(statement) is not None

    def get_or_create_for_update(
        self,
        *,
        identifier_hash: str,
        now: datetime,
        expires_at: datetime,
    ) -> tuple[AuthRateLimit, bool]:
        """Return the locked rate-limit row, creating it safely on first sight.

        Returns `(bucket, created_now)`.
        """
        bucket = self.get_by_hash(identifier_hash, for_update=True)
        if bucket is not None:
            return bucket, False

        bucket = AuthRateLimit(
            identifier_hash=identifier_hash,
            window_started_at=now,
            attempt_count=0,
            last_attempt_at=None,
            expires_at=expires_at,
        )
        try:
            with self.db.begin_nested():
                self.db.add(bucket)
                self.db.flush()
            return bucket, True
        except IntegrityError:
            existing = self.get_by_hash(identifier_hash, for_update=True)
            if existing is None:
                raise
            return existing, False

    def cleanup_expired(
        self,
        *,
        now: datetime,
        batch_size: int = 500,
        max_batches: int = 5,
    ) -> int:
        """Delete expired rate-limit rows in bounded batches to drain backlogs safely."""
        total_deleted = 0
        for _ in range(max_batches):
            expired_ids = list(
                self.db.scalars(
                    select(AuthRateLimit.identifier_hash)
                    .where(AuthRateLimit.expires_at <= now)
                    .order_by(AuthRateLimit.expires_at.asc())
                    .limit(batch_size)
                )
            )
            if not expired_ids:
                break
            result = self.db.execute(
                delete(AuthRateLimit).where(AuthRateLimit.identifier_hash.in_(expired_ids)),
                execution_options={"synchronize_session": "fetch"},
            )
            deleted = int(result.rowcount or 0)
            total_deleted += deleted
            if len(expired_ids) < batch_size:
                break
        return total_deleted

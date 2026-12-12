from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.email_verification_token import EmailVerificationToken


class EmailVerificationRepository:
    """Database persistence operations for email verification tokens."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        user_id: str,
        token_hash: str,
        expires_at: datetime,
        delivery_status: str = "PENDING",
        created_at: datetime | None = None,
    ) -> EmailVerificationToken:
        kwargs: dict[str, object] = {
            "user_id": user_id,
            "token_hash": token_hash,
            "delivery_status": delivery_status,
            "expires_at": expires_at,
        }
        if created_at is not None:
            kwargs["created_at"] = created_at
        record = EmailVerificationToken(**kwargs)
        self.db.add(record)
        return record

    def get_by_token_hash(
        self,
        token_hash: str,
        *,
        for_update: bool = False,
    ) -> EmailVerificationToken | None:
        statement = select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == token_hash
        )
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def get_latest_for_user(self, user_id: str) -> EmailVerificationToken | None:
        statement = (
            select(EmailVerificationToken)
            .where(EmailVerificationToken.user_id == user_id)
            .order_by(EmailVerificationToken.created_at.desc())
            .limit(1)
        )
        return self.db.scalar(statement)

    def get_latest_pending_for_user(
        self,
        user_id: str,
        *,
        for_update: bool = False,
    ) -> EmailVerificationToken | None:
        statement = (
            select(EmailVerificationToken)
            .where(
                EmailVerificationToken.user_id == user_id,
                EmailVerificationToken.delivery_status == "PENDING",
                EmailVerificationToken.used_at.is_(None),
                EmailVerificationToken.revoked_at.is_(None),
            )
            .order_by(EmailVerificationToken.created_at.desc())
            .limit(1)
        )
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def count_since(
        self,
        user_id: str,
        since: datetime,
        *,
        delivery_statuses: tuple[str, ...] | None = None,
    ) -> int:
        statement = (
            select(func.count())
            .select_from(EmailVerificationToken)
            .where(
                EmailVerificationToken.user_id == user_id,
                EmailVerificationToken.created_at >= since,
            )
        )
        if delivery_statuses is not None:
            statement = statement.where(
                EmailVerificationToken.delivery_status.in_(delivery_statuses)
            )
        return int(self.db.scalar(statement) or 0)

    def revoke_stale_pending_for_user(
        self,
        user_id: str,
        *,
        stale_before: datetime,
        revoked_at: datetime,
    ) -> int:
        statement = (
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.user_id == user_id,
                EmailVerificationToken.delivery_status == "PENDING",
                EmailVerificationToken.used_at.is_(None),
                EmailVerificationToken.revoked_at.is_(None),
                EmailVerificationToken.created_at <= stale_before,
            )
            .values(delivery_status="FAILED", revoked_at=revoked_at)
        )
        result = self.db.execute(
            statement,
            execution_options={"synchronize_session": "fetch"},
        )
        return int(result.rowcount or 0)

    def revoke_outstanding_for_user(
        self,
        user_id: str,
        *,
        revoked_at: datetime,
        exclude_token_id: str | None = None,
        created_at_or_before: datetime | None = None,
    ) -> int:
        statement = (
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.user_id == user_id,
                EmailVerificationToken.used_at.is_(None),
                EmailVerificationToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        if exclude_token_id is not None:
            statement = statement.where(EmailVerificationToken.id != exclude_token_id)
        if created_at_or_before is not None:
            statement = statement.where(EmailVerificationToken.created_at <= created_at_or_before)
        result = self.db.execute(
            statement,
            execution_options={"synchronize_session": "fetch"},
        )
        return int(result.rowcount or 0)

    def consume_if_valid(self, token_id: str, *, used_at: datetime) -> bool:
        """Atomically mark a deliverable token as used only if unused and not revoked."""
        statement = (
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.id == token_id,
                EmailVerificationToken.used_at.is_(None),
                EmailVerificationToken.revoked_at.is_(None),
                EmailVerificationToken.delivery_status.in_(("PENDING", "SENT")),
            )
            .values(used_at=used_at)
        )
        result = self.db.execute(
            statement,
            execution_options={"synchronize_session": "fetch"},
        )
        return (result.rowcount or 0) == 1

    def mark_delivery_sent(self, token_id: str) -> bool:
        """Transition a still-PENDING, unrevoked token to SENT. Return True if owned."""
        statement = (
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.id == token_id,
                EmailVerificationToken.delivery_status == "PENDING",
                EmailVerificationToken.revoked_at.is_(None),
            )
            .values(delivery_status="SENT")
        )
        result = self.db.execute(statement, execution_options={"synchronize_session": "fetch"})
        return (result.rowcount or 0) == 1

    def mark_delivery_failed(self, token_id: str, *, failed_at: datetime) -> bool:
        """Transition a still-PENDING, unrevoked token to FAILED. Return True if owned."""
        statement = (
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.id == token_id,
                EmailVerificationToken.delivery_status == "PENDING",
                EmailVerificationToken.revoked_at.is_(None),
            )
            .values(delivery_status="FAILED", revoked_at=failed_at)
        )
        result = self.db.execute(statement, execution_options={"synchronize_session": "fetch"})
        return (result.rowcount or 0) == 1


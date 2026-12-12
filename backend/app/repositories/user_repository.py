from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.models.user import User


class UserRepository:
    """Database persistence operations for user accounts."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_email(self, email: str, *, for_update: bool = False) -> User | None:
        normalized_email = email.strip().lower()
        statement = select(User).where(User.email == normalized_email)
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def get_by_id(
        self,
        user_id: str,
        *,
        for_update: bool = False,
        populate_existing: bool = False,
    ) -> User | None:
        statement = select(User).where(User.id == user_id)
        if for_update:
            statement = statement.with_for_update()
        if populate_existing:
            statement = statement.execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def lock_many_by_id(self, user_ids: Iterable[str]) -> dict[str, User]:
        """Lock and refresh users in deterministic order to avoid lock cycles."""
        locked: dict[str, User] = {}
        for user_id in sorted(set(user_ids)):
            user = self.get_by_id(
                user_id,
                for_update=True,
                populate_existing=True,
            )
            if user is not None:
                locked[user_id] = user
        return locked

    def create(
        self,
        *,
        full_name: str,
        email: str,
        password_hash: str,
        role: UserRole = UserRole.STUDENT,
        is_email_verified: bool = False,
        is_active: bool = True,
    ) -> User:
        user = User(
            full_name=full_name.strip(),
            email=email.strip().lower(),
            password_hash=password_hash,
            role=role,
            is_email_verified=is_email_verified,
            is_active=is_active,
        )
        self.db.add(user)
        return user

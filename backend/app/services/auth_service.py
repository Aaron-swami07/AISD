import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository

logger = logging.getLogger(__name__)


class RegistrationConfigurationError(Exception):
    """Raised when required university email domain settings are missing."""


class InvalidUniversityEmailError(Exception):
    """Raised when an email address is outside the configured university allowlist."""


class DuplicateEmailError(Exception):
    """Raised when attempting to register an already-registered email address."""


class AuthService:
    """Authentication and student registration business rules."""

    @staticmethod
    def _validate_university_domain(email: str, allowed_domains: list[str]) -> None:
        normalized_domains = {
            domain.strip().lstrip("@").lower()
            for domain in allowed_domains
            if domain and domain.strip()
        }
        if not normalized_domains:
            logger.error(
                "Student registration rejected: UNIVERSITY_EMAIL_DOMAINS is not configured."
            )
            raise RegistrationConfigurationError(
                "Student registration is unavailable because university email domains are not configured."
            )

        cleaned_email = email.strip()
        if not cleaned_email or any(ch.isspace() for ch in cleaned_email):
            raise InvalidUniversityEmailError("A valid university email address is required.")

        if cleaned_email.count("@") != 1:
            raise InvalidUniversityEmailError("A valid university email address is required.")

        local_part, domain = cleaned_email.split("@", 1)
        if not local_part or not domain:
            raise InvalidUniversityEmailError("A valid university email address is required.")

        if domain.lower() not in normalized_domains:
            raise InvalidUniversityEmailError(
                "Registration requires an approved university email address."
            )

    @classmethod
    def register_student(
        cls,
        db: Session,
        *,
        full_name: str,
        email: str,
        password: str,
        allowed_domains: list[str] | None = None,
    ) -> User:
        """Register a new unverified STUDENT account."""
        configured_domains = (
            settings.UNIVERSITY_EMAIL_DOMAINS if allowed_domains is None else allowed_domains
        )
        normalized_email = email.strip().lower()
        cls._validate_university_domain(normalized_email, configured_domains)

        user_repo = UserRepository(db)
        if user_repo.get_by_email(normalized_email) is not None:
            raise DuplicateEmailError("An account with this email address already exists.")

        password_hash = hash_password(password)
        user = user_repo.create(
            full_name=full_name,
            email=normalized_email,
            password_hash=password_hash,
            role=UserRole.STUDENT,
            is_email_verified=False,
            is_active=True,
        )

        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise DuplicateEmailError(
                "An account with this email address already exists."
            ) from None

        db.refresh(user)
        return user

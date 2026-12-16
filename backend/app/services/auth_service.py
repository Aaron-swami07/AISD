import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    JWTConfigurationError,
    create_access_token,
    generate_verification_token,
    hash_password,
    hash_rate_limit_identifier,
    hash_verification_token,
    validate_password_strength,
    verify_dummy_password,
    verify_password,
)
from app.models.auth_rate_limit import AuthRateLimit
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.email_verification_repository import EmailVerificationRepository
from app.repositories.rate_limit_repository import AuthRateLimitRepository
from app.repositories.user_repository import UserRepository
from app.services.email_service import EmailDeliveryError, EmailService
from app.services.university_policy import UniversityPolicyService, UniversityPolicyUnavailable
from app.utils.datetime import to_utc, utc_now

logger = logging.getLogger(__name__)


def _utc_now_seconds() -> datetime:
    """Return current UTC timestamp truncated to whole seconds to match MySQL DATETIME(0)."""
    return utc_now().replace(microsecond=0)


def _db_utc_seconds(dt: datetime) -> datetime:
    """Normalize an ORM datetime to whole-second UTC precision."""
    return to_utc(dt).replace(microsecond=0)


class RegistrationConfigurationError(Exception):
    """Raised when required university email domain settings are missing."""


class InvalidUniversityEmailError(Exception):
    """Raised when an email address is outside the configured university allowlist."""


class DuplicateEmailError(Exception):
    """Raised when attempting to register an already-registered email address."""


class InvalidVerificationTokenError(Exception):
    """Raised when a verification token is missing, invalid, revoked, or already used."""


class ExpiredVerificationTokenError(Exception):
    """Raised when a verification token has expired."""


class VerificationRateLimitError(Exception):
    """Raised when resend verification exceeds cooldown or rate-limit thresholds."""


class InvalidCredentialsError(Exception):
    """Raised when login credentials do not match an existing account."""


class InactiveAccountError(Exception):
    """Raised when attempting to authenticate or verify an inactive account."""


class UnverifiedAccountError(Exception):
    """Raised when an unverified account attempts to log in."""


@dataclass(frozen=True)
class RegistrationResult:
    """Outcome of student registration including email delivery status."""

    user: User
    verification_email_sent: bool


class AuthService:
    """Authentication, registration, verification, and login business rules."""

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
    ) -> RegistrationResult:
        """Register a new unverified STUDENT account and issue a verification token."""
        configured_domains = (
            settings.UNIVERSITY_EMAIL_DOMAINS if allowed_domains is None else allowed_domains
        )
        normalized_email = email.strip().lower()
        cls._validate_university_domain(normalized_email, configured_domains)
        validate_password_strength(password)

        try:
            UniversityPolicyService(db).require_registration()
        except UniversityPolicyUnavailable:
            db.rollback()
            raise

        try:
            user_repo = UserRepository(db)
            if user_repo.get_by_email(normalized_email) is not None:
                raise DuplicateEmailError("An account with this email address already exists.")

            now = _utc_now_seconds()
            password_hash = hash_password(password)
            user = user_repo.create(
                full_name=full_name,
                email=normalized_email,
                password_hash=password_hash,
                role=UserRole.STUDENT,
                is_email_verified=False,
                is_active=True,
            )
            db.flush()

            raw_token = generate_verification_token()
            token_repo = EmailVerificationRepository(db)
            expires_minutes = settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES
            token_record = token_repo.create(
                user_id=user.id,
                token_hash=hash_verification_token(raw_token),
                delivery_status="PENDING",
                expires_at=now + timedelta(minutes=expires_minutes),
                created_at=now,
            )
            db.flush()

            # Capture attributes before commit to avoid post-commit lazy SELECT refreshes.
            user_id = user.id
            user_email = user.email
            user_full_name = user.full_name
            token_id = token_record.id

            db.commit()

        except IntegrityError as exc:
            db.rollback()
            args=getattr(exc.orig,'args',())
            import re
            duplicate=(len(args)>1 and args[0]==1062 and isinstance(args[1],str)
                and re.search(r"for key ['`](?:users\.)?uq_users_email['`]\s*$",args[1],re.I))
            if not duplicate:raise
            raise DuplicateEmailError("An account with this email address already exists.") from None

        verification_email_sent = True
        try:
            EmailService.send_verification_email(
                recipient_email=user_email,
                full_name=user_full_name,
                verification_token=raw_token,
                expires_in_minutes=expires_minutes,
            )
            token_repo.mark_delivery_sent(token_id)
            db.commit()
        except EmailDeliveryError:
            db.rollback()
            logger.error(
                "Verification email delivery failed after registration for user %s.",
                user_id,
            )
            token_repo.mark_delivery_failed(token_id, failed_at=_utc_now_seconds())
            db.commit()
            verification_email_sent = False

        db.refresh(user)
        return RegistrationResult(
            user=user,
            verification_email_sent=verification_email_sent,
        )

    @classmethod
    def verify_email(cls, db: Session, *, token: str) -> User:
        """Verify a student's university email using a single-use token."""
        cleaned_token = token.strip()
        if not cleaned_token:
            raise InvalidVerificationTokenError("Invalid verification token.")

        token_hash = hash_verification_token(cleaned_token)
        token_repo = EmailVerificationRepository(db)
        token_record = token_repo.get_by_token_hash(token_hash, for_update=True)
        if token_record is None:
            raise InvalidVerificationTokenError("Invalid verification token.")

        if token_record.revoked_at is not None:
            raise InvalidVerificationTokenError("Verification token is no longer valid.")

        if token_record.used_at is not None:
            raise InvalidVerificationTokenError("Verification token has already been used.")

        if token_record.delivery_status == "FAILED" or token_record.delivery_status not in {
            "PENDING",
            "SENT",
        }:
            raise InvalidVerificationTokenError("Verification token is no longer valid.")

        now = _utc_now_seconds()
        if _db_utc_seconds(token_record.expires_at) <= now:
            raise ExpiredVerificationTokenError("Verification token has expired.")

        user = UserRepository(db).get_by_id(token_record.user_id, for_update=True)
        if user is None:
            raise InvalidVerificationTokenError("Invalid verification token.")

        if not user.is_active:
            raise InactiveAccountError("Account is inactive.")

        if not token_repo.consume_if_valid(token_record.id, used_at=now):
            db.rollback()
            raise InvalidVerificationTokenError("Verification token has already been used.")

        user.is_email_verified = True
        token_repo.revoke_outstanding_for_user(
            user.id,
            revoked_at=now,
            exclude_token_id=token_record.id,
        )
        db.commit()
        db.refresh(user)
        return user

    @classmethod
    def resend_verification(
        cls,
        db: Session,
        *,
        email: str,
        client_ip: str | None = None,
        allowed_domains: list[str] | None = None,
    ) -> None:
        """Reissue a verification token with DB-backed rate limiting and PENDING lease safety.

        Phase 1 acquires shared DB row locks (`auth_rate_limits` and `users FOR UPDATE`),
        validates IP/email quotas, blocks overlapping in-progress `PENDING` deliveries
        (recovering stale crashed `PENDING` tokens once the SMTP lease expires), and
        commits a new `PENDING` token while keeping any earlier `SENT` token intact.
        Phase 2 performs SMTP delivery outside DB locks.
        Phase 3 marks the token `SENT` and revokes older tokens, or on `EmailDeliveryError`
        marks the undelivered token `FAILED` (revoked) and refunds the email bucket's
        cooldown/quota so transient SMTP errors use the bounded failed-retry allowance.
        """
        configured_domains = (
            settings.UNIVERSITY_EMAIL_DOMAINS if allowed_domains is None else allowed_domains
        )
        normalized_email = email.strip().lower()
        cls._validate_university_domain(normalized_email, configured_domains)

        now = _utc_now_seconds()
        cooldown_seconds = settings.EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS
        max_resends = settings.EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW
        max_failed_attempts = settings.EMAIL_VERIFICATION_MAX_FAILED_ATTEMPTS_PER_WINDOW
        window_minutes = settings.EMAIL_VERIFICATION_RATE_LIMIT_WINDOW_MINUTES
        window_delta = timedelta(minutes=window_minutes)

        rate_limit_repo = AuthRateLimitRepository(db)
        user_repo = UserRepository(db)
        cleanup_batch = settings.AUTH_RATE_LIMIT_CLEANUP_BATCH_SIZE
        rate_limit_repo.cleanup_expired(now=now, batch_size=cleanup_batch)

        max_active_records = settings.AUTH_RATE_LIMIT_MAX_ACTIVE_RECORDS
        table_at_capacity: bool | None = None

        # 1. Shared DB-backed IP rate limit when called from HTTP routes
        if client_ip:
            ip_hash = hash_rate_limit_identifier("resend_verification_ip", client_ip)
            ip_window_delta = timedelta(minutes=settings.RESEND_IP_RATE_LIMIT_WINDOW_MINUTES)
            ip_bucket = rate_limit_repo.get_by_hash(ip_hash, for_update=True)
            if ip_bucket is None:
                table_at_capacity = rate_limit_repo.is_soft_capacity_reached(
                    now=now,
                    max_active_records=max_active_records,
                )
                if not table_at_capacity:
                    ip_bucket, _ = rate_limit_repo.get_or_create_for_update(
                        identifier_hash=ip_hash,
                        now=now,
                        expires_at=now + ip_window_delta,
                    )

            if ip_bucket is not None:
                if _db_utc_seconds(ip_bucket.expires_at) <= now:
                    ip_bucket.window_started_at = now
                    ip_bucket.attempt_count = 0
                    ip_bucket.last_attempt_at = None
                    ip_bucket.expires_at = now + ip_window_delta

                if ip_bucket.attempt_count >= settings.RESEND_IP_RATE_LIMIT_MAX_REQUESTS:
                    db.commit()
                    raise VerificationRateLimitError(
                        "Too many verification email requests. Please try again later."
                    )

                ip_bucket.attempt_count += 1
                ip_bucket.last_attempt_at = now

        # 2. Shared DB-backed per-email rate limit (protects non-enumeration across workers)
        email_hash = hash_rate_limit_identifier("resend_verification", normalized_email)
        email_bucket: AuthRateLimit | None = rate_limit_repo.get_by_hash(
            email_hash,
            for_update=True,
        )
        if email_bucket is None:
            if table_at_capacity is None:
                table_at_capacity = rate_limit_repo.is_soft_capacity_reached(
                    now=now,
                    max_active_records=max_active_records,
                )

            if not table_at_capacity:
                email_bucket, _ = rate_limit_repo.get_or_create_for_update(
                    identifier_hash=email_hash,
                    now=now,
                    expires_at=now + window_delta,
                )

        if email_bucket is not None:
            if _db_utc_seconds(email_bucket.expires_at) <= now:
                email_bucket.window_started_at = now
                email_bucket.attempt_count = 0
                email_bucket.last_attempt_at = None
                email_bucket.expires_at = now + window_delta

            if email_bucket.last_attempt_at is not None and cooldown_seconds > 0:
                elapsed = (now - _db_utc_seconds(email_bucket.last_attempt_at)).total_seconds()
                if elapsed < cooldown_seconds:
                    db.commit()
                    raise VerificationRateLimitError(
                        "Please wait before requesting another verification email."
                    )

            if email_bucket.attempt_count >= max_resends:
                db.commit()
                raise VerificationRateLimitError(
                    "Too many verification email requests. Please try again later."
                )

        # 3. Lock authoritative user row before checking user state & token rotation
        user = user_repo.get_by_email(normalized_email, for_update=True)
        if user is None or not user.is_active or user.is_email_verified:
            if email_bucket is not None:
                email_bucket.attempt_count += 1
                email_bucket.last_attempt_at = now
                db.commit()
                return
            db.commit()
            # Table was at capacity for a nonexistent/ineligible account: fail closed.
            raise VerificationRateLimitError(
                "Too many verification email requests. Please try again later."
            )

        token_repo = EmailVerificationRepository(db)

        # Prevent overlapping PENDING deliveries even when cooldown_seconds == 0
        pending_lease_seconds = (
            settings.SMTP_TIMEOUT_SECONDS + settings.EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS
        )
        stale_before = now - timedelta(seconds=pending_lease_seconds)
        active_pending = token_repo.get_latest_pending_for_user(user.id, for_update=True)
        if active_pending is not None:
            if _db_utc_seconds(active_pending.created_at) > stale_before:
                db.commit()
                raise VerificationRateLimitError(
                    "A verification email is already being sent. Please wait a moment before trying again."
                )
            token_repo.revoke_stale_pending_for_user(
                user.id,
                stale_before=stale_before,
                revoked_at=now,
            )

        latest_token = token_repo.get_latest_for_user(user.id)
        if (
            latest_token is not None
            and latest_token.delivery_status != "FAILED"
            and cooldown_seconds > 0
        ):
            elapsed = (now - _db_utc_seconds(latest_token.created_at)).total_seconds()
            if elapsed < cooldown_seconds:
                if email_bucket is not None:
                    email_bucket.attempt_count += 1
                    email_bucket.last_attempt_at = now
                db.commit()
                raise VerificationRateLimitError(
                    "Please wait before requesting another verification email."
                )

        window_start = now - window_delta
        if (
            token_repo.count_since(
                user.id,
                window_start,
                delivery_statuses=("PENDING", "SENT"),
            )
            >= max_resends
        ):
            if email_bucket is not None:
                email_bucket.attempt_count += 1
                email_bucket.last_attempt_at = now
            db.commit()
            raise VerificationRateLimitError(
                "Too many verification email requests. Please try again later."
            )

        if (
            token_repo.count_since(
                user.id,
                window_start,
                delivery_statuses=("FAILED",),
            )
            >= max_failed_attempts
        ):
            db.commit()
            raise VerificationRateLimitError(
                "Verification email delivery failed repeatedly. Please try again later."
            )

        previous_email_last_attempt_at = (
            _db_utc_seconds(email_bucket.last_attempt_at)
            if email_bucket is not None and email_bucket.last_attempt_at is not None
            else None
        )
        if email_bucket is not None:
            email_bucket.attempt_count += 1
            email_bucket.last_attempt_at = now

        raw_token = generate_verification_token()
        expires_minutes = settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES
        new_token = token_repo.create(
            user_id=user.id,
            token_hash=hash_verification_token(raw_token),
            delivery_status="PENDING",
            expires_at=now + timedelta(minutes=expires_minutes),
            created_at=now,
        )
        db.flush()

        # Capture IDs and timestamps before commit to avoid lazy SELECT refreshes.
        user_id = user.id
        user_email = user.email
        user_full_name = user.full_name
        new_token_id = new_token.id
        new_token_created_at = now

        db.commit()

        try:
            EmailService.send_verification_email(
                recipient_email=user_email,
                full_name=user_full_name,
                verification_token=raw_token,
                expires_in_minutes=expires_minutes,
            )
        except EmailDeliveryError:
            db.rollback()
            failed_at = _utc_now_seconds()
            # Acquire auth_rate_limits lock before email_verification_tokens to match Phase 1 order.
            locked_bucket = (
                rate_limit_repo.get_by_hash(email_hash, for_update=True)
                if email_bucket is not None
                else None
            )
            transitioned = token_repo.mark_delivery_failed(new_token_id, failed_at=failed_at)
            if transitioned and locked_bucket is not None:
                if (
                    locked_bucket.last_attempt_at is not None
                    and _db_utc_seconds(locked_bucket.last_attempt_at) <= new_token_created_at
                ):
                    locked_bucket.last_attempt_at = previous_email_last_attempt_at
                locked_bucket.attempt_count = max(0, locked_bucket.attempt_count - 1)
            db.commit()
            raise

        sent_at = _utc_now_seconds()
        if token_repo.mark_delivery_sent(new_token_id):
            token_repo.revoke_outstanding_for_user(
                user_id,
                revoked_at=sent_at,
                exclude_token_id=new_token_id,
                created_at_or_before=new_token_created_at,
            )
        db.commit()

    @classmethod
    def authenticate_user(
        cls,
        db: Session,
        *,
        email: str,
        password: str,
    ) -> tuple[User, str, int]:
        """Authenticate a verified active user and issue a JWT access token."""
        normalized_email = email.strip().lower()
        user = UserRepository(db).get_by_email(normalized_email)
        if user is None:
            verify_dummy_password(password)
            raise InvalidCredentialsError("Invalid email or password.")

        if not verify_password(password, user.password_hash):
            raise InvalidCredentialsError("Invalid email or password.")

        if not user.is_active:
            raise InactiveAccountError("Account is inactive.")

        if not user.is_email_verified:
            raise UnverifiedAccountError(
                "Please verify your university email address before logging in."
            )

        try:
            access_token, expires_in = create_access_token(subject=user.id, role=user.role)
        except JWTConfigurationError:
            logger.error("JWT signing configuration is invalid or missing.")
            raise

        return user, access_token, expires_in

import hashlib
import secrets
import uuid
from datetime import timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from jwt import InvalidTokenError

from app.core.config import settings
from app.models.enums import UserRole
from app.utils.datetime import utc_now

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
MIN_JWT_SECRET_LENGTH = 32
ALLOWED_JWT_ALGORITHMS = frozenset({"HS256", "HS384", "HS512"})

_password_hasher = PasswordHasher()
# Precomputed dummy Argon2id hash used to equalize login timing when a user does not exist.
_DUMMY_PASSWORD_HASH = _password_hasher.hash("dummy-timing-equalizer-value-only")


class JWTConfigurationError(Exception):
    """Raised when JWT signing configuration is missing or unsafe."""


class InvalidAccessTokenError(Exception):
    """Raised when a JWT access token is missing, malformed, expired, or invalid."""


def validate_password_strength(password: str) -> str:
    """Validate password complexity rules before hashing."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at most {MAX_PASSWORD_LENGTH} characters long.")
    if not password.strip():
        raise ValueError("Password cannot be blank or whitespace-only.")
    if not any(ch.isalpha() for ch in password):
        raise ValueError("Password must contain at least one letter.")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Password must contain at least one number.")
    return password


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy_password(plain_password: str) -> None:
    """Run Argon2 verification against a dummy hash for timing consistency."""
    verify_password(plain_password, _DUMMY_PASSWORD_HASH)


def generate_verification_token() -> str:
    """Generate a cryptographically secure URL-safe email verification token."""
    return secrets.token_urlsafe(32)


def hash_verification_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest of a verification token for database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_rate_limit_identifier(namespace: str, identifier: str) -> str:
    """Hash a rate-limit key so raw email addresses are not stored in rate-limit tables."""
    normalized = f"{namespace.strip().lower()}:{identifier.strip().lower()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _get_jwt_signing_config() -> tuple[str, str]:
    secret_key = (settings.JWT_SECRET_KEY or "").strip()
    non_ws_count = sum(1 for ch in secret_key if not ch.isspace())
    if non_ws_count < MIN_JWT_SECRET_LENGTH:
        raise JWTConfigurationError(
            f"JWT_SECRET_KEY must be configured with at least {MIN_JWT_SECRET_LENGTH} non-whitespace characters."
        )
    algorithm = settings.JWT_ALGORITHM.strip().upper()
    if algorithm not in ALLOWED_JWT_ALGORITHMS:
        raise JWTConfigurationError("Configured JWT_ALGORITHM is not permitted.")
    return secret_key, algorithm


def create_access_token(
    *,
    subject: str,
    role: UserRole,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Create a signed JWT access token and return (token, expires_in_seconds)."""
    secret_key, algorithm = _get_jwt_signing_config()
    now = utc_now()
    lifetime = expires_delta or timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    expires_at = now + lifetime
    expires_in = max(1, int(lifetime.total_seconds()))

    payload: dict[str, Any] = {
        "sub": subject,
        "role": role.value,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    encoded = jwt.encode(payload, secret_key, algorithm=algorithm)
    return encoded, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate and decode a signed JWT access token."""
    if not token or not token.strip():
        raise InvalidAccessTokenError("Access token is missing.")
    secret_key, algorithm = _get_jwt_signing_config()
    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[algorithm],
            options={"require": ["sub", "exp", "iat", "jti"]},
        )
    except InvalidTokenError as exc:
        raise InvalidAccessTokenError("Invalid or expired access token.") from exc

    if payload.get("type") != "access":
        raise InvalidAccessTokenError("Invalid token type.")
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise InvalidAccessTokenError("Token subject is invalid.")
    return payload

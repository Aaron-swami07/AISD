from datetime import timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.security import (
    InvalidAccessTokenError,
    JWTConfigurationError,
    create_access_token,
    decode_access_token,
    generate_verification_token,
    hash_password,
    hash_rate_limit_identifier,
    hash_verification_token,
    validate_password_strength,
    verify_password,
)
from app.models.enums import UserRole


def test_hash_password_uses_argon2_and_not_plaintext() -> None:
    raw = "CampusPlay2026"
    hashed = hash_password(raw)

    assert hashed != raw
    assert raw not in hashed
    assert hashed.startswith("$argon2id$")


def test_verify_password_succeeds_for_match_and_fails_otherwise() -> None:
    raw = "CampusPlay2026"
    hashed = hash_password(raw)

    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass2026", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password(raw, "") is False
    assert verify_password(raw, "not-a-valid-hash") is False


@pytest.mark.parametrize(
    "bad_password",
    [
        "Short1",
        "        ",
        "NoNumbersHere",
        "1234567890",
        "a" * 129 + "1",
    ],
)
def test_validate_password_strength_rejects_weak_passwords(bad_password: str) -> None:
    with pytest.raises(ValueError):
        validate_password_strength(bad_password)


def test_verification_token_generation_and_hashing() -> None:
    t1 = generate_verification_token()
    t2 = generate_verification_token()
    assert t1 != t2
    assert len(t1) >= 32

    h1 = hash_verification_token(t1)
    assert len(h1) == 64
    assert h1 != t1
    assert h1 == hash_verification_token(t1)


def test_jwt_create_and_decode_valid_claims(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "test-jwt-signing-secret-with-at-least-32-bytes"
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", secret)
    monkeypatch.setattr(settings, "JWT_ALGORITHM", "HS256")
    monkeypatch.setattr(settings, "JWT_ACCESS_TOKEN_EXPIRE_MINUTES", 30)

    token, expires_in = create_access_token(subject="user-123", role=UserRole.STUDENT)
    assert expires_in == 1800

    payload = decode_access_token(token)
    assert payload["sub"] == "user-123"
    assert payload["role"] == "STUDENT"
    assert payload["type"] == "access"
    assert isinstance(payload["jti"], str) and payload["jti"]
    assert payload["exp"] > payload["iat"]


def test_jwt_rejects_expired_bad_signature_alg_none_and_missing_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "test-jwt-signing-secret-with-at-least-32-bytes"
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", secret)
    monkeypatch.setattr(settings, "JWT_ALGORITHM", "HS256")

    expired_token, _ = create_access_token(
        subject="user-123",
        role=UserRole.STUDENT,
        expires_delta=timedelta(seconds=-10),
    )
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(expired_token)

    wrong_sig_token = jwt.encode(
        {"sub": "user-123", "iat": 1, "exp": 9999999999, "jti": "1", "type": "access"},
        "another-completely-different-32-byte-secret",
        algorithm="HS256",
    )
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(wrong_sig_token)

    unsigned_token = jwt.encode(
        {"sub": "user-123", "iat": 1, "exp": 9999999999, "jti": "1", "type": "access"},
        "",
        algorithm="none",
    )
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(unsigned_token)

    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "   " + "a" * 10 + "   " * 10)
    with pytest.raises(JWTConfigurationError):
        create_access_token(subject="user-123", role=UserRole.STUDENT)


def test_rate_limit_identifier_hash_is_deterministic_and_hides_raw_email() -> None:
    h1 = hash_rate_limit_identifier("resend_verification", "Student@KLETECH.AC.IN")
    h2 = hash_rate_limit_identifier("resend_verification", " student@kletech.ac.in ")
    assert h1 == h2
    assert len(h1) == 64
    assert "kletech.ac.in" not in h1

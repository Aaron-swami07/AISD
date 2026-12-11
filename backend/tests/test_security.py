import pytest

from app.core.security import hash_password, validate_password_strength, verify_password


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

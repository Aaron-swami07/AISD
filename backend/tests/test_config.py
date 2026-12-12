import pytest
from pydantic import ValidationError

from app.core.config import DEFAULT_CORS_ORIGINS, Settings


def test_cors_origins_parsing_variants() -> None:
    csv_settings = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        CORS_ORIGINS="http://localhost:3000, https://app.example.edu",
    )
    assert csv_settings.CORS_ORIGINS == [
        "http://localhost:3000",
        "https://app.example.edu",
    ]

    json_settings = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        CORS_ORIGINS='["http://localhost:5173", "http://127.0.0.1:5173"]',
    )
    assert json_settings.CORS_ORIGINS == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    empty_settings = Settings(_env_file=None, DB_PASSWORD="dummy", CORS_ORIGINS="")
    assert empty_settings.CORS_ORIGINS == DEFAULT_CORS_ORIGINS


def test_university_email_domains_parsing_and_fail_closed_default() -> None:
    default_settings = Settings(_env_file=None, DB_PASSWORD="dummy")
    assert default_settings.UNIVERSITY_EMAIL_DOMAINS == []

    csv_settings = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        UNIVERSITY_EMAIL_DOMAINS="University.EDU, @Student.University.Edu ",
    )
    assert csv_settings.UNIVERSITY_EMAIL_DOMAINS == [
        "university.edu",
        "student.university.edu",
    ]

    json_settings = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        UNIVERSITY_EMAIL_DOMAINS='["Campus.Edu", "Alumni.Campus.Edu"]',
    )
    assert json_settings.UNIVERSITY_EMAIL_DOMAINS == [
        "campus.edu",
        "alumni.campus.edu",
    ]


def test_campus_timezone_defaults_to_kolkata_and_can_be_overridden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CAMPUS_TIMEZONE", raising=False)
    default_settings = Settings(_env_file=None, DB_PASSWORD="dummy")
    assert default_settings.CAMPUS_TIMEZONE == "Asia/Kolkata"

    monkeypatch.setenv("CAMPUS_TIMEZONE", "Europe/London")
    overridden_settings = Settings(_env_file=None, DB_PASSWORD="dummy")
    assert overridden_settings.CAMPUS_TIMEZONE == "Europe/London"


@pytest.mark.parametrize("prod_env", ["production", "  Production ", "prod", " PROD "])
@pytest.mark.parametrize(
    "bad_secret",
    [
        "",
        "   ",
        "short-secret",
        "   short   " + " " * 30,
        "replace_with_a_long_random_jwt_signing_secret_32plus_chars",
        "a" * 32,
        "0" * 64,
        "abababababababababababababababab",
        "12345678" * 4,
        "password" * 4,
    ],
)
def test_production_requires_strong_non_placeholder_jwt_secret(
    prod_env: str,
    bad_secret: str,
) -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(
            _env_file=None,
            DB_PASSWORD="dummy",
            APP_ENV=prod_env,
            JWT_SECRET_KEY=bad_secret,
            EMAIL_DELIVERY_MODE="smtp",
            SMTP_HOST="smtp.kletech.ac.in",
            SMTP_FROM_EMAIL="noreply@kletech.ac.in",
        )


@pytest.mark.parametrize("prod_env", ["production", "prod"])
@pytest.mark.parametrize(
    "smtp_host, from_email",
    [
        ("", "noreply@kletech.ac.in"),
        ("smtp.kletech.ac.in", ""),
    ],
)
def test_production_smtp_requires_host_and_from_email(
    prod_env: str,
    smtp_host: str,
    from_email: str,
) -> None:
    with pytest.raises(ValidationError, match="SMTP_HOST"):
        Settings(
            _env_file=None,
            DB_PASSWORD="dummy",
            APP_ENV=prod_env,
            JWT_SECRET_KEY="a-very-strong-production-secret-key-32-chars",
            EMAIL_DELIVERY_MODE="smtp",
            SMTP_HOST=smtp_host,
            SMTP_FROM_EMAIL=from_email,
        )


@pytest.mark.parametrize("bad_env", ["production", "Production", "prod", "staging", "qa", ""])
def test_console_email_mode_rejected_outside_allowed_envs(bad_env: str) -> None:
    with pytest.raises(ValidationError, match="Console email delivery mode"):
        Settings(
            _env_file=None,
            DB_PASSWORD="dummy",
            APP_ENV=bad_env,
            JWT_SECRET_KEY="a-very-strong-production-secret-key-32-chars",
            EMAIL_DELIVERY_MODE="console",
        )


@pytest.mark.parametrize("allowed_env", ["development", " dev ", "LOCAL", "Test"])
def test_console_email_mode_allowed_in_non_production_allowlist(allowed_env: str) -> None:
    cfg = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        APP_ENV=allowed_env,
        EMAIL_DELIVERY_MODE="console",
    )
    assert cfg.EMAIL_DELIVERY_MODE == "console"


def test_smtp_tls_and_ssl_mutual_exclusion_and_disallowed_jwt_algorithm() -> None:
    with pytest.raises(ValidationError, match="SMTP_USE_TLS and SMTP_USE_SSL"):
        Settings(
            _env_file=None,
            DB_PASSWORD="dummy",
            SMTP_USE_TLS=True,
            SMTP_USE_SSL=True,
        )

    with pytest.raises(ValidationError, match="JWT_ALGORITHM"):
        Settings(
            _env_file=None,
            DB_PASSWORD="dummy",
            JWT_ALGORITHM="none",
        )

    with pytest.raises(ValidationError, match="JWT_ALGORITHM"):
        Settings(
            _env_file=None,
            DB_PASSWORD="dummy",
            JWT_ALGORITHM="RS256",
        )


@pytest.mark.parametrize("prod_env", ["PRODUCTION", "prod"])
def test_valid_production_settings_succeeds(prod_env: str) -> None:
    cfg = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        APP_ENV=prod_env,
        JWT_SECRET_KEY="prod-signing-secret-with-more-than-32-nonws-chars",
        EMAIL_DELIVERY_MODE="smtp",
        SMTP_HOST="smtp.kletech.ac.in",
        SMTP_FROM_EMAIL="noreply@kletech.ac.in",
    )
    assert cfg.EMAIL_DELIVERY_MODE == "smtp"


def test_trusted_proxy_ips_validation_accepts_valid_and_rejects_malformed() -> None:
    default_cfg = Settings(_env_file=None, DB_PASSWORD="dummy")
    assert default_cfg.TRUSTED_PROXY_IPS == []

    valid_cfg = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        TRUSTED_PROXY_IPS="10.0.0.5, 10.0.0.5/24, 2001:0db8::1, fd00::/8",
    )
    assert valid_cfg.TRUSTED_PROXY_IPS == [
        "10.0.0.5",
        "10.0.0.0/24",
        "2001:db8::1",
        "fd00::/8",
    ]

    for bad_proxy in ["not-an-ip", "10.0.0.1/33", "2001:db8::/129", "proxy.internal"]:
        with pytest.raises(ValidationError, match="TRUSTED_PROXY_IPS"):
            Settings(
                _env_file=None,
                DB_PASSWORD="dummy",
                TRUSTED_PROXY_IPS=bad_proxy,
            )


def test_production_jwt_error_never_leaks_secret_value() -> None:
    repeated_secret = "z" * 40
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            DB_PASSWORD="dummy",
            APP_ENV="production",
            JWT_SECRET_KEY=repeated_secret,
            EMAIL_DELIVERY_MODE="smtp",
            SMTP_HOST="smtp.kletech.ac.in",
            SMTP_FROM_EMAIL="noreply@kletech.ac.in",
        )
    assert repeated_secret not in str(exc_info.value)


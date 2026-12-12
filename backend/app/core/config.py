
import ipaddress
import json
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


# Locate the .env file in the backend directory
BASE_DIR = Path(__file__).resolve().parents[2]

DEFAULT_CORS_ORIGINS: list[str] = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


ALLOWED_CONSOLE_EMAIL_ENVS = frozenset({"development", "dev", "local", "test"})
PLACEHOLDER_JWT_SECRETS = frozenset(
    {
        "replace_with_a_long_random_jwt_signing_secret_32plus_chars",
        "changeme",
        "secret",
        "your-secret-key",
        "replace-me",
    }
)


def _parse_str_list(
    value: Any,
    *,
    default: list[str],
    field_name: str,
    normalize_domain: bool = False,
) -> list[str]:
    """Parse a list setting from a JSON array string, CSV string, or sequence."""
    if value is None or value == "":
        return list(default)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return list(default)
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            if not isinstance(parsed, list):
                raise ValueError(f"{field_name} JSON value must be a list.")
            items = [str(item) for item in parsed]
        else:
            items = stripped.split(",")
    elif isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        raise ValueError(f"{field_name} must be a list or comma-separated string.")

    cleaned: list[str] = []
    for item in items:
        normalized = item.strip()
        if normalize_domain:
            normalized = normalized.lstrip("@").lower()
        if normalized:
            cleaned.append(normalized)
    return cleaned


class Settings(BaseSettings):
    APP_NAME: str = "UniSport AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: str = "INFO"
    CAMPUS_TIMEZONE: str = "Asia/Kolkata"

    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_NAME: str = "unisport_ai"
    DB_USER: str = "unisport_app"
    DB_PASSWORD: str

    CORS_ORIGINS: Annotated[list[str], NoDecode] = list(DEFAULT_CORS_ORIGINS)
    UNIVERSITY_EMAIL_DOMAINS: Annotated[list[str], NoDecode] = []

    # JWT configuration (signing secret must be provided via environment; never hardcoded)
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, ge=1, le=1440)

    # University email verification configuration
    EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=1, le=10080)
    EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS: int = Field(default=60, ge=0, le=86400)
    EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW: int = Field(default=5, ge=1, le=100)
    EMAIL_VERIFICATION_MAX_FAILED_ATTEMPTS_PER_WINDOW: int = Field(default=3, ge=1, le=50)
    EMAIL_VERIFICATION_RATE_LIMIT_WINDOW_MINUTES: int = Field(default=60, ge=1, le=1440)
    EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS: int = Field(default=15, ge=5, le=300)
    EMAIL_DELIVERY_MODE: Literal["smtp", "console"] = "smtp"
    FRONTEND_VERIFY_EMAIL_URL: str = "http://localhost:5173/verify-email"

    # Rate-limiting & reverse proxy trust configuration
    TRUSTED_PROXY_IPS: Annotated[list[str], NoDecode] = []
    RESEND_IP_RATE_LIMIT_MAX_REQUESTS: int = Field(default=20, ge=1, le=10000)
    RESEND_IP_RATE_LIMIT_WINDOW_MINUTES: int = Field(default=60, ge=1, le=1440)
    AUTH_RATE_LIMIT_MAX_ACTIVE_RECORDS: int = Field(default=10000, ge=10, le=1000000)
    AUTH_RATE_LIMIT_CLEANUP_BATCH_SIZE: int = Field(default=500, ge=10, le=5000)

    # SMTP configuration
    SMTP_HOST: str = ""
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_TIMEOUT_SECONDS: int = Field(default=10, ge=1, le=120)
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "UniSport AI"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False

    @field_validator("JWT_ALGORITHM")
    @classmethod
    def validate_jwt_algorithm(cls, value: str) -> str:
        allowed = {"HS256", "HS384", "HS512"}
        normalized = value.strip().upper()
        if normalized not in allowed:
            raise ValueError(f"JWT_ALGORITHM must be one of {sorted(allowed)}.")
        return normalized

    @model_validator(mode="after")
    def validate_security_and_delivery_settings(self) -> "Settings":
        app_env = self.APP_ENV.strip().lower()
        delivery_mode = self.EMAIL_DELIVERY_MODE.strip().lower()

        if delivery_mode == "console" and app_env not in ALLOWED_CONSOLE_EMAIL_ENVS:
            raise ValueError(
                "Console email delivery mode is only allowed in development, dev, local, or test environments."
            )
        if self.SMTP_USE_TLS and self.SMTP_USE_SSL:
            raise ValueError("SMTP_USE_TLS and SMTP_USE_SSL cannot both be enabled simultaneously.")

        if app_env in {"production", "prod"}:
            jwt_secret = (self.JWT_SECRET_KEY or "").strip()
            compact_chars = [ch for ch in jwt_secret if not ch.isspace()]
            compact_secret = "".join(compact_chars)
            # Heuristic sanity check only (not cryptographic entropy proof): reject short,
            # placeholder, low-variety, or strictly repeating secrets in production.
            repeat_period = (compact_secret + compact_secret).find(compact_secret, 1)
            is_repeating = 0 < repeat_period < len(compact_secret)
            if (
                len(compact_chars) < 32
                or len(set(compact_chars)) < 8
                or is_repeating
                or jwt_secret.lower() in PLACEHOLDER_JWT_SECRETS
                or "replace_with_" in jwt_secret.lower()
            ):
                raise ValueError(
                    "Production requires JWT_SECRET_KEY with at least 32 non-whitespace characters, "
                    "sufficient character variety (no repeated identical or repeating patterns), "
                    "and no placeholder values."
                )

            if delivery_mode == "smtp":
                if not self.SMTP_HOST.strip() or not self.SMTP_FROM_EMAIL.strip():
                    raise ValueError(
                        "Production SMTP delivery requires non-empty SMTP_HOST and SMTP_FROM_EMAIL."
                    )

        return self

    @field_validator("TRUSTED_PROXY_IPS", mode="before")
    @classmethod
    def parse_trusted_proxy_ips(cls, value: Any) -> list[str]:
        """Parse and validate trusted reverse-proxy IPv4/IPv6 addresses or CIDR ranges."""
        entries = _parse_str_list(
            value,
            default=[],
            field_name="TRUSTED_PROXY_IPS",
        )
        validated: list[str] = []
        for entry in entries:
            try:
                if "/" in entry:
                    validated.append(str(ipaddress.ip_network(entry, strict=False)))
                else:
                    validated.append(str(ipaddress.ip_address(entry)))
            except ValueError:
                raise ValueError(
                    f"Invalid TRUSTED_PROXY_IPS entry '{entry}': must be a valid IPv4/IPv6 address or CIDR network."
                ) from None
        return validated

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Accept either a JSON array string, comma-separated string, or list."""
        return _parse_str_list(
            value,
            default=DEFAULT_CORS_ORIGINS,
            field_name="CORS_ORIGINS",
        )

    @field_validator("UNIVERSITY_EMAIL_DOMAINS", mode="before")
    @classmethod
    def parse_university_email_domains(cls, value: Any) -> list[str]:
        """Parse allowed university email domains case-insensitively."""
        return _parse_str_list(
            value,
            default=[],
            field_name="UNIVERSITY_EMAIL_DOMAINS",
            normalize_domain=True,
        )

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

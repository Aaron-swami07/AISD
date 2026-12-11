
import json
from pathlib import Path
from typing import Annotated, Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


# Locate the .env file in the backend directory
BASE_DIR = Path(__file__).resolve().parents[2]

DEFAULT_CORS_ORIGINS: list[str] = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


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
    CAMPUS_TIMEZONE: str = "UTC"

    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_NAME: str = "unisport_ai"
    DB_USER: str = "unisport_app"
    DB_PASSWORD: str

    CORS_ORIGINS: Annotated[list[str], NoDecode] = list(DEFAULT_CORS_ORIGINS)
    UNIVERSITY_EMAIL_DOMAINS: Annotated[list[str], NoDecode] = []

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

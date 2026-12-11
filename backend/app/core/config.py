
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


# Locate the .env file in the backend directory
BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "UniSport AI"
    APP_ENV: str = "development"
    DEBUG: bool = True

    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_NAME: str = "unisport_ai"
    DB_USER: str = "unisport_app"
    DB_PASSWORD: str

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from app.models.enums import UserRole
from app.utils.datetime import from_db_utc


class UserPublicResponse(BaseModel):
    """Public-safe user representation excluding sensitive credentials."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: EmailStr
    role: UserRole
    is_email_verified: bool
    is_active: bool
    created_at: datetime

    @field_validator("created_at", mode="before")
    @classmethod
    def normalize_created_at_utc(cls, value: datetime) -> datetime:
        if isinstance(value, datetime):
            return from_db_utc(value)
        return value

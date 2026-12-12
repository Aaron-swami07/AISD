from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr

from app.models.enums import UserRole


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

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from app.models.enums import UserRole


class AdminCommand(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request_id: UUID
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator('reason')
    @classmethod
    def reason_required(cls, value):
        if not value.strip():
            raise ValueError('A reason is required.')
        return value.strip()


class UserAccessCommand(AdminCommand):
    expected_role: UserRole
    expected_active: StrictBool
    role: UserRole
    is_active: StrictBool


class SettingsCommand(AdminCommand):
    expected_version: int = Field(ge=0, le=2147483646, strict=True)
    campus_name: str = Field(min_length=1, max_length=80)
    announcement: str = Field(max_length=240)
    registration_enabled: StrictBool
    lobby_creation_enabled: StrictBool

    @field_validator('campus_name')
    @classmethod
    def campus_required(cls, value):
        if not value.strip():
            raise ValueError('A campus name is required.')
        return value.strip()

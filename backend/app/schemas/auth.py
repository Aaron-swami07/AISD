from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, validate_password_strength
from app.schemas.user import UserPublicResponse


class StudentRegisterRequest(BaseModel):
    """Request payload for public student registration."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(
        ...,
        min_length=2,
        max_length=150,
        description="Student's full name.",
        examples=["Aarav Sharma"],
    )
    email: EmailStr = Field(
        ...,
        max_length=255,
        description="Official university email address.",
        examples=["aarav.sharma@your-university.edu"],
    )
    password: str = Field(
        ...,
        min_length=MIN_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
        description=(
            f"Password ({MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH} characters, "
            "must include at least one letter and one number)."
        ),
        examples=["CampusPlay2026"],
    )

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_strength(value)


class StudentRegisterResponse(BaseModel):
    """Response payload returned after student registration."""

    user: UserPublicResponse
    message: str = Field(
        default=(
            "Registration successful. Account created as an unverified STUDENT; "
            "authenticated access remains unavailable until university email verification is completed."
        )
    )

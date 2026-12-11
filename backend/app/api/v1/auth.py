from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.auth import StudentRegisterRequest, StudentRegisterResponse
from app.schemas.user import UserPublicResponse
from app.services.auth_service import (
    AuthService,
    DuplicateEmailError,
    InvalidUniversityEmailError,
    RegistrationConfigurationError,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=StudentRegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student account",
    description=(
        "Creates a new unverified STUDENT account using an allowed university email domain. "
        "Newly registered accounts remain unverified (`is_email_verified=false`) and cannot "
        "be used for authenticated access until email verification is implemented and completed."
    ),
    responses={
        400: {"description": "Email domain is not in the configured university allowlist."},
        409: {"description": "An account with this email address already exists."},
        422: {"description": "Validation error or forbidden extra fields in request payload."},
        503: {"description": "University email domain allowlist is not configured."},
    },
)
def register_student(
    payload: StudentRegisterRequest,
    db: Session = Depends(get_db),
) -> StudentRegisterResponse:
    try:
        user = AuthService.register_student(
            db,
            full_name=payload.full_name,
            email=payload.email,
            password=payload.password,
        )
    except RegistrationConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except InvalidUniversityEmailError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except DuplicateEmailError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return StudentRegisterResponse(user=UserPublicResponse.model_validate(user))

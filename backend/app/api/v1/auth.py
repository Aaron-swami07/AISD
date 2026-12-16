from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.network import get_client_ip
from app.core.security import JWTConfigurationError
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    ResendVerificationRequest,
    ResendVerificationResponse,
    StudentRegisterRequest,
    StudentRegisterResponse,
    TokenResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.schemas.user import UserPublicResponse
from app.services.auth_service import (
    AuthService,
    DuplicateEmailError,
    ExpiredVerificationTokenError,
    InactiveAccountError,
    InvalidCredentialsError,
    InvalidUniversityEmailError,
    InvalidVerificationTokenError,
    RegistrationConfigurationError,
    UnverifiedAccountError,
    VerificationRateLimitError,
)
from app.services.email_service import EmailDeliveryError
from app.services.university_policy import UniversityPolicyUnavailable

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=StudentRegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student account",
    description=(
        "Creates a new unverified STUDENT account using an allowed university email domain "
        "and attempts to send a single-use verification email. If email delivery fails, the "
        "account is preserved so the student can request a new verification email."
    ),
    responses={
        400: {"description": "Email domain is not in the configured university allowlist."},
        409: {"description": "An account with this email address already exists."},
        422: {"description": "Validation error or forbidden extra fields in request payload."},
        503: {"description": "Registration is paused or university configuration is unavailable."},
    },
)
def register_student(
    payload: StudentRegisterRequest,
    db: Session = Depends(get_db),
) -> StudentRegisterResponse:
    try:
        result = AuthService.register_student(
            db,
            full_name=payload.full_name,
            email=payload.email,
            password=payload.password,
        )
    except (RegistrationConfigurationError, UniversityPolicyUnavailable) as exc:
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

    if result.verification_email_sent:
        message = (
            "Registration successful. Account created as an unverified STUDENT; "
            "please verify your university email before logging in."
        )
    else:
        message = (
            "Account created as an unverified STUDENT, but verification email delivery failed. "
            "Please request a new verification email using /api/v1/auth/resend-verification."
        )

    return StudentRegisterResponse(
        user=UserPublicResponse.model_validate(result.user),
        verification_email_sent=result.verification_email_sent,
        delivery_mode=settings.EMAIL_DELIVERY_MODE,
        message=message,
    )


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify university email address",
    description="Validates a single-use verification token and marks the student's email as verified.",
    responses={
        400: {"description": "Invalid, expired, revoked, or already-used verification token."},
        403: {"description": "Account is inactive."},
    },
)
def verify_email(
    payload: VerifyEmailRequest,
    db: Session = Depends(get_db),
) -> VerifyEmailResponse:
    try:
        user = AuthService.verify_email(db, token=payload.token)
    except (InvalidVerificationTokenError, ExpiredVerificationTokenError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except InactiveAccountError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    return VerifyEmailResponse(user=UserPublicResponse.model_validate(user))


@router.post(
    "/resend-verification",
    response_model=ResendVerificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Resend university email verification",
    description=(
        "Issues a fresh verification token for an eligible unverified account, invalidates "
        "earlier tokens, enforces cooldown/rate limiting, and avoids account enumeration."
    ),
    responses={
        400: {"description": "Email domain is not in the configured university allowlist."},
        429: {"description": "Cooldown or resend rate limit exceeded."},
        503: {"description": "University domain configuration missing or email delivery failed."},
    },
)
def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ResendVerificationResponse:
    client_ip = get_client_ip(request, settings.TRUSTED_PROXY_IPS)
    try:
        AuthService.resend_verification(db, email=payload.email, client_ip=client_ip)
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
    except VerificationRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to deliver verification email at this time. Please try again later.",
        ) from exc

    return ResendVerificationResponse()


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Log in with university email and password",
    description="Authenticates a verified, active user and returns a signed JWT access token.",
    responses={
        401: {"description": "Invalid email or password."},
        403: {"description": "Email is not verified or account is inactive."},
        503: {"description": "JWT signing configuration is unavailable."},
    },
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    try:
        user, access_token, expires_in = AuthService.authenticate_user(
            db,
            email=payload.email,
            password=payload.password,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except (UnverifiedAccountError, InactiveAccountError) as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except JWTConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is misconfigured.",
        ) from exc

    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserPublicResponse.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserPublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user",
    description="Returns safe profile details for the currently authenticated user.",
    responses={
        401: {"description": "Missing, malformed, invalid, or expired Bearer token."},
        403: {"description": "Account is inactive or university email is unverified."},
    },
)
def read_current_user(current_user: User = Depends(get_current_user)) -> UserPublicResponse:
    return UserPublicResponse.model_validate(current_user)

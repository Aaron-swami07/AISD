import logging
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import verify_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.enums import UserRole
from app.models.user import User
from app.services.auth_service import (
    AuthService,
    DuplicateEmailError,
    InvalidUniversityEmailError,
    RegistrationConfigurationError,
)


@pytest.fixture
def isolated_db_session() -> Generator[Session, None, None]:
    """Isolated in-memory SQLite session so tests never touch unisport_ai."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSessionLocal()

    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield session
        except Exception:
            session.rollback()
            raise

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield session
    finally:
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_register_student_success_and_no_password_exposure(
    client: TestClient,
    isolated_db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        settings,
        "UNIVERSITY_EMAIL_DOMAINS",
        ["university.edu", "student.university.edu"],
    )

    payload = {
        "full_name": "  Aarav   Sharma ",
        "email": "Aarav.Sharma@Student.University.EDU",
        "password": "CampusPlay2026",
    }
    response = client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert "password_hash" not in response.text
    assert "CampusPlay2026" not in response.text

    user_data = body["user"]
    assert user_data["full_name"] == "Aarav Sharma"
    assert user_data["email"] == "aarav.sharma@student.university.edu"
    assert user_data["role"] == "STUDENT"
    assert user_data["is_email_verified"] is False
    assert user_data["is_active"] is True
    assert "id" in user_data
    assert "created_at" in user_data
    assert "unverified" in body["message"].lower()

    stored = isolated_db_session.scalar(
        select(User).where(User.email == "aarav.sharma@student.university.edu")
    )
    assert stored is not None
    assert stored.password_hash != "CampusPlay2026"
    assert verify_password("CampusPlay2026", stored.password_hash) is True
    assert stored.role == UserRole.STUDENT
    assert stored.is_email_verified is False


def test_register_rejects_personal_email_domain(
    client: TestClient,
    isolated_db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "UNIVERSITY_EMAIL_DOMAINS", ["university.edu"])

    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Personal Email User",
            "email": "player@gmail.com",
            "password": "CampusPlay2026",
        },
    )

    assert response.status_code == 400
    assert "university email" in response.json()["detail"].lower()
    assert isolated_db_session.scalar(select(User)) is None


def test_register_fails_closed_when_university_domains_unconfigured(
    client: TestClient,
    isolated_db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(settings, "UNIVERSITY_EMAIL_DOMAINS", [])

    with caplog.at_level(logging.ERROR, logger="app.services.auth_service"):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Student User",
                "email": "student@university.edu",
                "password": "CampusPlay2026",
            },
        )

    assert response.status_code == 503
    assert "not configured" in response.json()["detail"].lower()
    assert "UNIVERSITY_EMAIL_DOMAINS is not configured" in caplog.text
    assert isolated_db_session.scalar(select(User)) is None


def test_register_duplicate_email_returns_409_case_insensitively(
    client: TestClient,
    isolated_db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "UNIVERSITY_EMAIL_DOMAINS", ["university.edu"])

    first = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Nair",
            "email": "priya@university.edu",
            "password": "CampusPlay2026",
        },
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Nair",
            "email": "PRIYA@UNIVERSITY.EDU",
            "password": "CampusPlay2026",
        },
    )
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"].lower()


def test_register_handles_concurrent_integrity_error_as_duplicate(
    isolated_db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_integrity_error() -> None:
        raise IntegrityError("INSERT", {}, Exception("Duplicate entry"))

    monkeypatch.setattr(isolated_db_session, "commit", raise_integrity_error)

    with pytest.raises(DuplicateEmailError):
        AuthService.register_student(
            isolated_db_session,
            full_name="Race Condition",
            email="race@university.edu",
            password="CampusPlay2026",
            allowed_domains=["university.edu"],
        )


@pytest.mark.parametrize(
    "extra_field",
    [
        {"role": "ADMINISTRATOR"},
        {"role": "SPORTS_COORDINATOR"},
        {"is_email_verified": True},
        {"is_active": False},
    ],
)
def test_register_forbids_privileged_or_extra_fields(
    client: TestClient,
    isolated_db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    extra_field: dict[str, object],
) -> None:
    monkeypatch.setattr(settings, "UNIVERSITY_EMAIL_DOMAINS", ["university.edu"])

    payload: dict[str, object] = {
        "full_name": "Sneaky User",
        "email": "sneaky@university.edu",
        "password": "CampusPlay2026",
        **extra_field,
    }
    response = client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 422
    assert isolated_db_session.scalar(select(User)) is None


def test_register_rejects_weak_password(
    client: TestClient,
    isolated_db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "UNIVERSITY_EMAIL_DOMAINS", ["university.edu"])

    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Weak Pass",
            "email": "weak@university.edu",
            "password": "passwordonly",
        },
    )
    assert response.status_code == 422
    assert isolated_db_session.scalar(select(User)) is None


def test_openapi_documents_only_implemented_auth_endpoints(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "post" in paths["/api/v1/auth/register"]
    assert "post" in paths["/api/v1/auth/verify-email"]
    assert "post" in paths["/api/v1/auth/resend-verification"]
    assert "post" in paths["/api/v1/auth/login"]
    assert "get" in paths["/api/v1/auth/me"]
    user_schema_props = schema["components"]["schemas"]["UserPublicResponse"]["properties"]
    assert "password_hash" not in user_schema_props


@pytest.mark.parametrize(
    "valid_email, expected_email",
    [
        ("student@kletech.ac.in", "student@kletech.ac.in"),
        ("student@KLETECH.AC.IN", "student@kletech.ac.in"),
    ],
)
def test_register_accepts_confirmed_kletech_domain_case_insensitively(
    client: TestClient,
    isolated_db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    valid_email: str,
    expected_email: str,
) -> None:
    monkeypatch.setattr(settings, "UNIVERSITY_EMAIL_DOMAINS", ["kletech.ac.in"])

    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "KLE Student",
            "email": valid_email,
            "password": "CampusPlay2026",
        },
    )

    assert response.status_code == 201
    assert response.json()["user"]["email"] == expected_email


@pytest.mark.parametrize(
    "rejected_email, expected_status",
    [
        ("student@gmail.com", 400),
        ("student@kletech.ac.in.fake.com", 400),
        ("student@department.kletech.ac.in", 400),
        ("@kletech.ac.in", 422),
        ("student@", 422),
        ("studentkletech.ac.in", 422),
        ("student@@kletech.ac.in", 422),
        ("", 422),
        ("   ", 422),
    ],
)
def test_register_api_rejects_disallowed_and_malformed_emails_for_kletech(
    client: TestClient,
    isolated_db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    rejected_email: str,
    expected_status: int,
) -> None:
    monkeypatch.setattr(settings, "UNIVERSITY_EMAIL_DOMAINS", ["kletech.ac.in"])

    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Invalid Student",
            "email": rejected_email,
            "password": "CampusPlay2026",
        },
    )

    assert response.status_code == expected_status
    assert isolated_db_session.scalar(select(User)) is None


@pytest.mark.parametrize(
    "malformed_or_disallowed_email",
    [
        "student@gmail.com",
        "student@kletech.ac.in.fake.com",
        "student@department.kletech.ac.in",
        "@kletech.ac.in",
        "student@",
        "studentkletech.ac.in",
        "student@@kletech.ac.in",
        "student @kletech.ac.in",
        "",
        "   ",
    ],
)
def test_auth_service_direct_call_cannot_bypass_email_validation(
    isolated_db_session: Session,
    malformed_or_disallowed_email: str,
) -> None:
    with pytest.raises(InvalidUniversityEmailError):
        AuthService.register_student(
            isolated_db_session,
            full_name="Direct Call",
            email=malformed_or_disallowed_email,
            password="CampusPlay2026",
            allowed_domains=["kletech.ac.in"],
        )

    assert isolated_db_session.scalar(select(User)) is None


def test_auth_service_direct_call_fails_closed_without_domains(
    isolated_db_session: Session,
) -> None:
    with pytest.raises(RegistrationConfigurationError):
        AuthService.register_student(
            isolated_db_session,
            full_name="Direct Call",
            email="student@kletech.ac.in",
            password="CampusPlay2026",
            allowed_domains=[],
        )

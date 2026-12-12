import logging
from collections.abc import Generator
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user, require_admin, require_coordinator, require_staff, require_student
from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_verification_token,
    hash_password,
    hash_rate_limit_identifier,
    hash_verification_token,
)
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.auth_rate_limit import AuthRateLimit
from app.models.email_verification_token import EmailVerificationToken
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.email_verification_repository import EmailVerificationRepository
from app.repositories.rate_limit_repository import AuthRateLimitRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import (
    AuthService,
    InactiveAccountError,
    InvalidVerificationTokenError,
    VerificationRateLimitError,
)
from app.services.email_service import EmailDeliveryError, EmailService
from app.utils.datetime import utc_now

TEST_JWT_SECRET = "test-unisport-jwt-signing-secret-key-32bytes-min"


@pytest.fixture
def auth_env(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[Session, list[dict[str, str]]], None, None]:
    """Isolated SQLite DB, test auth settings, and captured outbound emails."""
    monkeypatch.setattr(settings, "UNIVERSITY_EMAIL_DOMAINS", ["kletech.ac.in"])
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setattr(settings, "JWT_ALGORITHM", "HS256")
    monkeypatch.setattr(settings, "JWT_ACCESS_TOKEN_EXPIRE_MINUTES", 30)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES", 60)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 60)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW", 5)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_MAX_FAILED_ATTEMPTS_PER_WINDOW", 3)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RATE_LIMIT_WINDOW_MINUTES", 60)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS", 15)
    monkeypatch.setattr(settings, "SMTP_TIMEOUT_SECONDS", 10)
    monkeypatch.setattr(settings, "TRUSTED_PROXY_IPS", [])
    monkeypatch.setattr(settings, "RESEND_IP_RATE_LIMIT_MAX_REQUESTS", 20)
    monkeypatch.setattr(settings, "RESEND_IP_RATE_LIMIT_WINDOW_MINUTES", 60)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_MAX_ACTIVE_RECORDS", 10000)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_CLEANUP_BATCH_SIZE", 500)

    sent_emails: list[dict[str, str]] = []

    def fake_send_email(
        *,
        recipient_email: str,
        full_name: str,
        verification_token: str,
        expires_in_minutes: int,
    ) -> None:
        sent_emails.append(
            {
                "recipient_email": recipient_email,
                "full_name": full_name,
                "verification_token": verification_token,
                "expires_in_minutes": str(expires_in_minutes),
            }
        )

    monkeypatch.setattr(EmailService, "send_verification_email", staticmethod(fake_send_email))

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSessionLocal()
    session.info["session_factory"] = TestingSessionLocal

    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield session
        except Exception:
            session.rollback()
            raise

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield session, sent_emails
    finally:
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _register_and_get_token(
    client: TestClient,
    sent_emails: list[dict[str, str]],
    *,
    email: str = "student1@kletech.ac.in",
    password: str = "CampusPlay2026",
) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "KLE Student",
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 201
    return sent_emails[-1]["verification_token"]


def test_registration_stores_only_hashed_token_and_keeps_account_unverified(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, sent_emails = auth_env
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Aarav Sharma",
            "email": "aarav@kletech.ac.in",
            "password": "CampusPlay2026",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["verification_email_sent"] is True
    assert body["user"]["is_email_verified"] is False
    assert body["user"]["role"] == "STUDENT"
    assert len(sent_emails) == 1

    raw_token = sent_emails[0]["verification_token"]
    assert raw_token not in response.text

    token_row = session.scalar(select(EmailVerificationToken))
    assert token_row is not None
    assert token_row.token_hash != raw_token
    assert token_row.token_hash == hash_verification_token(raw_token)
    assert token_row.used_at is None
    assert token_row.revoked_at is None


def test_verify_email_flow_and_reuse_rejection(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, sent_emails = auth_env
    raw_token = _register_and_get_token(client, sent_emails)

    verify_resp = client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert verify_resp.status_code == 200
    assert verify_resp.json()["user"]["is_email_verified"] is True

    token_row = session.scalar(select(EmailVerificationToken))
    assert token_row is not None and token_row.used_at is not None

    reuse_resp = client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert reuse_resp.status_code == 400
    assert "already been used" in reuse_resp.json()["detail"].lower()


def test_verify_email_rejects_expired_and_invalid_tokens(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, sent_emails = auth_env
    raw_token = _register_and_get_token(client, sent_emails)

    invalid_resp = client.post("/api/v1/auth/verify-email", json={"token": "invalid-token-123"})
    assert invalid_resp.status_code == 400

    token_row = session.scalar(select(EmailVerificationToken))
    assert token_row is not None
    token_row.expires_at = utc_now() - timedelta(minutes=1)
    session.commit()

    expired_resp = client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert expired_resp.status_code == 400
    assert "expired" in expired_resp.json()["detail"].lower()


def test_atomic_token_consumption_prevents_concurrent_reuse(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, sent_emails = auth_env
    raw_token = _register_and_get_token(client, sent_emails)
    token_row = session.scalar(select(EmailVerificationToken))
    assert token_row is not None

    repo = EmailVerificationRepository(session)
    now = utc_now()
    assert repo.consume_if_valid(token_row.id, used_at=now) is True
    assert repo.consume_if_valid(token_row.id, used_at=now) is False


def test_resend_verification_invalidates_previous_token_and_enforces_cooldown_and_rate_limit(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, sent_emails = auth_env
    first_token = _register_and_get_token(client, sent_emails, email="resend@kletech.ac.in")

    # Immediate resend hits cooldown (60s)
    cooldown_resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "resend@kletech.ac.in"},
    )
    assert cooldown_resp.status_code == 429

    # Disable cooldown to test token invalidation and sliding-window max resends
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW", 2)

    # Clear first cooldown hit so the next test request verifies token rotation
    bucket = session.scalar(select(AuthRateLimit))
    if bucket is not None:
        bucket.attempt_count = 0
        bucket.last_attempt_at = None
        session.commit()

    resend_resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "resend@kletech.ac.in"},
    )
    assert resend_resp.status_code == 200
    second_token = sent_emails[-1]["verification_token"]
    assert second_token != first_token

    # Old token was revoked and must fail
    old_verify = client.post("/api/v1/auth/verify-email", json={"token": first_token})
    assert old_verify.status_code == 400

    # Hitting window max (registration issued 1 + resend issued 1 = 2) blocks next resend
    rate_limit_resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "resend@kletech.ac.in"},
    )
    assert rate_limit_resp.status_code == 429

    # Valid latest token still verifies cleanly
    ok_verify = client.post("/api/v1/auth/verify-email", json={"token": second_token})
    assert ok_verify.status_code == 200


def test_resend_verification_avoids_account_enumeration(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    _, sent_emails = auth_env
    token = _register_and_get_token(client, sent_emails, email="real@kletech.ac.in")
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    count_before = len(sent_emails)

    verified_resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "real@kletech.ac.in"},
    )
    unknown_resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "nobody@kletech.ac.in"},
    )

    assert verified_resp.status_code == 200
    assert unknown_resp.status_code == 200
    assert verified_resp.json() == unknown_resp.json()
    assert len(sent_emails) == count_before


def test_registration_and_resend_handle_email_delivery_failure_honestly(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _ = auth_env

    def fail_delivery(**_kwargs: object) -> None:
        raise EmailDeliveryError("SMTP unreachable")

    monkeypatch.setattr(EmailService, "send_verification_email", staticmethod(fail_delivery))

    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Delivery Fail",
            "email": "failmail@kletech.ac.in",
            "password": "CampusPlay2026",
        },
    )
    assert reg_resp.status_code == 201
    body = reg_resp.json()
    assert body["verification_email_sent"] is False
    assert "failed" in body["message"].lower()
    assert session.scalar(select(User).where(User.email == "failmail@kletech.ac.in")) is not None

    # Simulate cooldown elapsed, then verify resend fails honestly with 503 if SMTP is still down
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)
    resend_resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "failmail@kletech.ac.in"},
    )
    assert resend_resp.status_code == 503

    # Once email delivery recovers, the preserved account can request and verify cleanly
    recovered_tokens: list[str] = []
    monkeypatch.setattr(
        EmailService,
        "send_verification_email",
        staticmethod(lambda **kw: recovered_tokens.append(str(kw["verification_token"]))),
    )
    retry_resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "failmail@kletech.ac.in"},
    )
    assert retry_resp.status_code == 200
    assert len(recovered_tokens) == 1
    assert (
        client.post("/api/v1/auth/verify-email", json={"token": recovered_tokens[0]}).status_code
        == 200
    )


def test_email_service_console_mode_dev_only(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(settings, "EMAIL_DELIVERY_MODE", "console")

    with caplog.at_level(logging.INFO, logger="app.services.email_service"):
        EmailService.send_verification_email(
            recipient_email="dev@kletech.ac.in",
            full_name="Dev Student",
            verification_token="dev-token-xyz",
            expires_in_minutes=60,
        )
    assert "[DEV CONSOLE EMAIL]" in caplog.text
    assert "dev-token-xyz" in caplog.text

    monkeypatch.setattr(settings, "APP_ENV", "production")
    with pytest.raises(EmailDeliveryError):
        EmailService.send_verification_email(
            recipient_email="dev@kletech.ac.in",
            full_name="Dev Student",
            verification_token="dev-token-xyz",
            expires_in_minutes=60,
        )


def test_login_and_auth_me_success_and_rejection_cases(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, sent_emails = auth_env
    token = _register_and_get_token(client, sent_emails, email="login@kletech.ac.in")

    # Unverified login rejected
    unverified_login = client.post(
        "/api/v1/auth/login",
        json={"email": "login@kletech.ac.in", "password": "CampusPlay2026"},
    )
    assert unverified_login.status_code == 403

    # Verify account
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200

    # Wrong password and nonexistent account return identical generic 401
    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "login@kletech.ac.in", "password": "WrongPassword1"},
    )
    missing_acct = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@kletech.ac.in", "password": "CampusPlay2026"},
    )
    assert wrong_pw.status_code == 401
    assert missing_acct.status_code == 401
    assert wrong_pw.json()["detail"] == missing_acct.json()["detail"]

    # Successful login (case-insensitive email)
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "LOGIN@KLETECH.AC.IN", "password": "CampusPlay2026"},
    )
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    assert login_data["token_type"] == "bearer"
    assert login_data["expires_in"] == 1800
    assert "password_hash" not in login_resp.text
    jwt_token = login_data["access_token"]

    # Authenticated /auth/me
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {jwt_token}"})
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["email"] == "login@kletech.ac.in"
    assert me_data["role"] == "STUDENT"
    assert me_data["is_email_verified"] is True
    assert me_data["is_active"] is True
    assert "password_hash" not in me_resp.text

    # Inactive user rejected on both /auth/me and /login
    user = session.scalar(select(User).where(User.email == "login@kletech.ac.in"))
    assert user is not None
    user.is_active = False
    session.commit()

    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {jwt_token}"}).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "login@kletech.ac.in", "password": "CampusPlay2026"},
        ).status_code
        == 403
    )


def test_auth_me_rejects_missing_malformed_expired_bad_sig_and_deleted_user(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, sent_emails = auth_env
    token = _register_and_get_token(client, sent_emails, email="jwt@kletech.ac.in")
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    user = session.scalar(select(User).where(User.email == "jwt@kletech.ac.in"))
    assert user is not None

    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.jwt"}).status_code
        == 401
    )

    expired_jwt, _ = create_access_token(
        subject=user.id,
        role=UserRole.STUDENT,
        expires_delta=timedelta(seconds=-5),
    )
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_jwt}"}).status_code
        == 401
    )

    valid_jwt, _ = create_access_token(subject=user.id, role=UserRole.STUDENT)
    tampered_jwt = valid_jwt[:-4] + "XXXX"
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {tampered_jwt}"}
        ).status_code
        == 401
    )

    # Deleted user rejected even with valid signature
    session.delete(user)
    session.commit()
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {valid_jwt}"}).status_code
        == 401
    )


def test_rbac_dependencies_enforce_database_roles_and_block_escalation(
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, _ = auth_env

    student = User(
        full_name="Student",
        email="student@kletech.ac.in",
        password_hash=hash_password("CampusPlay2026"),
        role=UserRole.STUDENT,
        is_email_verified=True,
        is_active=True,
    )
    coordinator = User(
        full_name="Coordinator",
        email="coord@kletech.ac.in",
        password_hash=hash_password("CampusPlay2026"),
        role=UserRole.SPORTS_COORDINATOR,
        is_email_verified=True,
        is_active=True,
    )
    admin = User(
        full_name="Admin",
        email="admin@kletech.ac.in",
        password_hash=hash_password("CampusPlay2026"),
        role=UserRole.ADMINISTRATOR,
        is_email_verified=True,
        is_active=True,
    )
    session.add_all([student, coordinator, admin])
    session.commit()

    rbac_app = FastAPI()

    def override_db() -> Generator[Session, None, None]:
        yield session

    rbac_app.dependency_overrides[get_db] = override_db

    @rbac_app.get("/student-only")
    def student_only(user: User = Depends(require_student)) -> dict[str, str]:
        return {"role": user.role.value}

    @rbac_app.get("/coord-only")
    def coord_only(user: User = Depends(require_coordinator)) -> dict[str, str]:
        return {"role": user.role.value}

    @rbac_app.get("/admin-only")
    def admin_only(user: User = Depends(require_admin)) -> dict[str, str]:
        return {"role": user.role.value}

    @rbac_app.get("/staff-only")
    def staff_only(user: User = Depends(require_staff)) -> dict[str, str]:
        return {"role": user.role.value}

    @rbac_app.get("/any-auth")
    def any_auth(user: User = Depends(get_current_user)) -> dict[str, str]:
        return {"role": user.role.value}

    # Even if a token claims ADMINISTRATOR, DB authoritative role is STUDENT
    escalated_claim_for_student, _ = create_access_token(
        subject=student.id,
        role=UserRole.ADMINISTRATOR,
    )
    coord_token, _ = create_access_token(subject=coordinator.id, role=coordinator.role)
    admin_token, _ = create_access_token(subject=admin.id, role=admin.role)

    with TestClient(rbac_app) as rbac_client:
        assert rbac_client.get("/any-auth").status_code == 401
        assert (
            rbac_client.get(
                "/student-only",
                headers={"Authorization": f"Bearer {escalated_claim_for_student}"},
            ).status_code
            == 200
        )
        assert (
            rbac_client.get(
                "/coord-only",
                headers={"Authorization": f"Bearer {escalated_claim_for_student}"},
            ).status_code
            == 403
        )
        assert (
            rbac_client.get(
                "/admin-only",
                headers={"Authorization": f"Bearer {escalated_claim_for_student}"},
            ).status_code
            == 403
        )
        assert (
            rbac_client.get(
                "/staff-only",
                headers={"Authorization": f"Bearer {coord_token}"},
            ).status_code
            == 200
        )
        assert (
            rbac_client.get(
                "/admin-only",
                headers={"Authorization": f"Bearer {coord_token}"},
            ).status_code
            == 403
        )
        assert (
            rbac_client.get(
                "/admin-only",
                headers={"Authorization": f"Bearer {admin_token}"},
            ).status_code
            == 200
        )


def test_shared_db_rate_limiter_across_separate_sessions_and_hashed_keys(
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, _ = auth_env
    session_factory = session.info["session_factory"]

    worker_one_db = session_factory()
    worker_two_db = session_factory()
    try:
        # First request on worker 1 succeeds (even for nonexistent account)
        AuthService.resend_verification(worker_one_db, email="Ghost@KLETECH.AC.IN")

        # Second request on worker 2 sees shared DB rate-limit bucket and hits cooldown
        with pytest.raises(VerificationRateLimitError):
            AuthService.resend_verification(worker_two_db, email="ghost@kletech.ac.in")

        buckets = list(worker_two_db.scalars(select(AuthRateLimit)))
        assert len(buckets) == 1
        assert buckets[0].identifier_hash == hash_rate_limit_identifier(
            "resend_verification",
            "ghost@kletech.ac.in",
        )
        assert "ghost" not in buckets[0].identifier_hash
        assert "kletech.ac.in" not in buckets[0].identifier_hash
    finally:
        worker_one_db.close()
        worker_two_db.close()


def test_rate_limiter_cleanup_and_window_reset(
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, _ = auth_env
    repo = AuthRateLimitRepository(session)
    now = utc_now()

    expired = AuthRateLimit(
        identifier_hash="a" * 64,
        window_started_at=now - timedelta(hours=3),
        attempt_count=5,
        last_attempt_at=now - timedelta(hours=2),
        expires_at=now - timedelta(minutes=1),
    )
    active = AuthRateLimit(
        identifier_hash="b" * 64,
        window_started_at=now - timedelta(minutes=5),
        attempt_count=2,
        last_attempt_at=now - timedelta(minutes=2),
        expires_at=now + timedelta(minutes=55),
    )
    session.add_all([expired, active])
    session.commit()

    deleted = repo.cleanup_expired(now=now, batch_size=50)
    session.commit()

    assert deleted == 1
    remaining = list(session.scalars(select(AuthRateLimit)))
    assert [b.identifier_hash for b in remaining] == ["b" * 64]


def test_resend_verification_locks_user_and_bucket_for_update(
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _ = auth_env
    AuthService.register_student(
        session,
        full_name="Lock Test",
        email="lock@kletech.ac.in",
        password="CampusPlay2026",
    )

    user_for_update_calls: list[bool] = []
    bucket_for_update_calls: list[bool] = []
    orig_get_by_email = UserRepository.get_by_email
    orig_get_or_create = AuthRateLimitRepository.get_or_create_for_update

    def spy_get_by_email(self: UserRepository, email: str, *, for_update: bool = False) -> User | None:
        user_for_update_calls.append(for_update)
        return orig_get_by_email(self, email, for_update=for_update)

    def spy_get_or_create(
        self: AuthRateLimitRepository,
        *,
        identifier_hash: str,
        now: object,
        expires_at: object,
    ) -> tuple[AuthRateLimit, bool]:
        bucket_for_update_calls.append(True)
        return orig_get_or_create(self, identifier_hash=identifier_hash, now=now, expires_at=expires_at)  # type: ignore[arg-type]

    monkeypatch.setattr(UserRepository, "get_by_email", spy_get_by_email)
    monkeypatch.setattr(AuthRateLimitRepository, "get_or_create_for_update", spy_get_or_create)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)

    AuthService.resend_verification(session, email="lock@kletech.ac.in")
    assert user_for_update_calls == [True]
    assert bucket_for_update_calls == [True]


def test_failed_smtp_resend_preserves_previous_valid_token_and_allows_retry_without_cooldown(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, sent_emails = auth_env
    first_token = _register_and_get_token(client, sent_emails, email="preserve@kletech.ac.in")

    # Let cooldown pass by clearing latest_token created_at back 2 minutes
    first_row = session.scalar(select(EmailVerificationToken))
    assert first_row is not None
    first_row.created_at = utc_now() - timedelta(minutes=2)
    session.commit()

    def fail_smtp(**_kw: object) -> None:
        raise EmailDeliveryError("SMTP timeout")

    monkeypatch.setattr(EmailService, "send_verification_email", staticmethod(fail_smtp))

    failed_resend = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "preserve@kletech.ac.in"},
    )
    assert failed_resend.status_code == 503

    # Previous valid token was NOT revoked; undelivered token was marked FAILED & revoked
    tokens = list(
        session.scalars(select(EmailVerificationToken).order_by(EmailVerificationToken.created_at))
    )
    assert len(tokens) == 2
    assert tokens[0].revoked_at is None
    assert tokens[0].delivery_status == "SENT"
    assert tokens[1].delivery_status == "FAILED"
    assert tokens[1].revoked_at is not None

    # Even with cooldown=60s active, student can retry immediately once SMTP recovers
    recovered: list[str] = []
    monkeypatch.setattr(
        EmailService,
        "send_verification_email",
        staticmethod(lambda **kw: recovered.append(str(kw["verification_token"]))),
    )
    retry_resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "preserve@kletech.ac.in"},
    )
    assert retry_resp.status_code == 200
    assert len(recovered) == 1

    # Previous token was revoked once the new send succeeded, and the recovered token verifies
    assert client.post("/api/v1/auth/verify-email", json={"token": first_token}).status_code == 400
    assert client.post("/api/v1/auth/verify-email", json={"token": recovered[0]}).status_code == 200


@pytest.mark.parametrize("bad_password", ["", "   ", "Short1", "NoDigitsHere", "123456789"])
def test_direct_register_student_enforces_password_strength(
    auth_env: tuple[Session, list[dict[str, str]]],
    bad_password: str,
) -> None:
    session, _ = auth_env
    with pytest.raises(ValueError):
        AuthService.register_student(
            session,
            full_name="Direct Caller",
            email="direct@kletech.ac.in",
            password=bad_password,
        )
    assert session.scalar(select(User)) is None


def test_authenticate_user_checks_inactive_before_unverified(
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, _ = auth_env
    inactive_unverified = User(
        full_name="Suspended Student",
        email="suspended@kletech.ac.in",
        password_hash=hash_password("CampusPlay2026"),
        role=UserRole.STUDENT,
        is_email_verified=False,
        is_active=False,
    )
    session.add(inactive_unverified)
    session.commit()

    with pytest.raises(InactiveAccountError, match="inactive"):
        AuthService.authenticate_user(
            session,
            email="suspended@kletech.ac.in",
            password="CampusPlay2026",
        )


def test_auth_me_and_login_edge_cases_and_verify_concurrency_fallback(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, sent_emails = auth_env
    raw_token = _register_and_get_token(client, sent_emails, email="edge@kletech.ac.in")
    user = session.scalar(select(User).where(User.email == "edge@kletech.ac.in"))
    assert user is not None

    # Valid JWT presented by an unverified user is rejected with 403
    unverified_jwt, _ = create_access_token(subject=user.id, role=user.role)
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {unverified_jwt}"}).status_code
        == 403
    )

    # Non-Bearer auth scheme rejected with 401
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": "Basic dXNlcjpwYXNz"}).status_code
        == 401
    )

    # Missing JWT_SECRET_KEY returns 503 on both /auth/me and /auth/login
    assert client.post("/api/v1/auth/verify-email", json={"token": raw_token}).status_code == 200
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "")
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {unverified_jwt}"}).status_code
        == 503
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "edge@kletech.ac.in", "password": "CampusPlay2026"},
        ).status_code
        == 503
    )

    # verify_email handles concurrent consume_if_valid losing race safely
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", TEST_JWT_SECRET)
    token2_raw = _register_and_get_token(client, sent_emails, email="raceverify@kletech.ac.in")
    monkeypatch.setattr(EmailVerificationRepository, "consume_if_valid", lambda *_a, **_kw: False)
    with pytest.raises(InvalidVerificationTokenError, match="already been used"):
        AuthService.verify_email(session, token=token2_raw)


def test_overlapping_pending_tokens_blocked_when_cooldown_zero_or_shorter_than_smtp(
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, sent_emails = auth_env
    session_factory = session.info["session_factory"]

    AuthService.register_student(
        session,
        full_name="Pending Test",
        email="pending@kletech.ac.in",
        password="CampusPlay2026",
    )
    first_sent_token = sent_emails[-1]["verification_token"]

    # Case 1: cooldown == 0 while an active PENDING delivery is still in progress
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "SMTP_TIMEOUT_SECONDS", 10)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS", 15)

    overlap_seen: list[bool] = []
    other_session = session_factory()

    def slow_smtp_checking_concurrent_resend(
        *,
        recipient_email: str,
        full_name: str,
        verification_token: str,
        expires_in_minutes: int,
    ) -> None:
        sent_emails.append(
            {
                "recipient_email": recipient_email,
                "full_name": full_name,
                "verification_token": verification_token,
                "expires_in_minutes": str(expires_in_minutes),
            }
        )
        # While Worker 1 is in SMTP I/O with cooldown=0, Worker 2 tries to resend
        with pytest.raises(VerificationRateLimitError, match="already being sent"):
            AuthService.resend_verification(other_session, email="pending@kletech.ac.in")
        overlap_seen.append(True)

    monkeypatch.setattr(
        EmailService,
        "send_verification_email",
        staticmethod(slow_smtp_checking_concurrent_resend),
    )

    try:
        AuthService.resend_verification(session, email="pending@kletech.ac.in")
    finally:
        other_session.close()

    assert overlap_seen == [True]
    # Only the delivered resend token exists as SENT; original token was cleanly revoked
    active_tokens = list(
        session.scalars(
            select(EmailVerificationToken).where(
                EmailVerificationToken.revoked_at.is_(None),
                EmailVerificationToken.used_at.is_(None),
            )
        )
    )
    assert len(active_tokens) == 1
    assert active_tokens[0].delivery_status == "SENT"
    assert active_tokens[0].token_hash == hash_verification_token(
        sent_emails[-1]["verification_token"]
    )
    assert active_tokens[0].token_hash != hash_verification_token(first_sent_token)


def test_overlapping_pending_tokens_blocked_when_smtp_latency_exceeds_cooldown(
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _ = auth_env
    user = User(
        full_name="Slow SMTP",
        email="slowsmtp@kletech.ac.in",
        password_hash=hash_password("CampusPlay2026"),
        role=UserRole.STUDENT,
        is_email_verified=False,
        is_active=True,
    )
    session.add(user)
    session.flush()

    now = utc_now()
    # Active PENDING token started 5s ago (within 25s lease), while cooldown is only 1s
    in_flight = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_verification_token(generate_verification_token()),
        delivery_status="PENDING",
        expires_at=now + timedelta(minutes=60),
        created_at=now - timedelta(seconds=5),
    )
    session.add(in_flight)
    session.commit()

    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 1)
    monkeypatch.setattr(settings, "SMTP_TIMEOUT_SECONDS", 10)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS", 15)

    with pytest.raises(VerificationRateLimitError, match="already being sent"):
        AuthService.resend_verification(session, email="slowsmtp@kletech.ac.in")


def test_stale_pending_token_recovered_after_lease_expires(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, sent_emails = auth_env
    AuthService.register_student(
        session,
        full_name="Stale Pending",
        email="stalepending@kletech.ac.in",
        password="CampusPlay2026",
    )
    user = session.scalar(select(User).where(User.email == "stalepending@kletech.ac.in"))
    assert user is not None

    # Simulate a crashed process leaving a stale PENDING token older than the lease
    stale_raw = generate_verification_token()
    stale_token = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_verification_token(stale_raw),
        delivery_status="PENDING",
        expires_at=utc_now() + timedelta(minutes=60),
        created_at=utc_now() - timedelta(seconds=60),
    )
    session.add(stale_token)
    session.commit()

    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "SMTP_TIMEOUT_SECONDS", 10)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS", 15)

    resp = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "stalepending@kletech.ac.in"},
    )
    assert resp.status_code == 200

    session.refresh(stale_token)
    assert stale_token.delivery_status == "FAILED"
    assert stale_token.revoked_at is not None

    latest_raw = sent_emails[-1]["verification_token"]
    assert client.post("/api/v1/auth/verify-email", json={"token": stale_raw}).status_code == 400
    assert client.post("/api/v1/auth/verify-email", json={"token": latest_raw}).status_code == 200


def test_failed_token_with_revoked_at_none_cannot_be_verified_or_consumed(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, _ = auth_env
    user = User(
        full_name="Failed Token User",
        email="failedtok@kletech.ac.in",
        password_hash=hash_password("CampusPlay2026"),
        role=UserRole.STUDENT,
        is_email_verified=False,
        is_active=True,
    )
    session.add(user)
    session.flush()

    raw_failed = generate_verification_token()
    failed_token = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_verification_token(raw_failed),
        delivery_status="FAILED",
        expires_at=utc_now() + timedelta(minutes=60),
        used_at=None,
        revoked_at=None,
    )
    session.add(failed_token)
    session.commit()

    # Service & API reject FAILED token even when revoked_at is None
    resp = client.post("/api/v1/auth/verify-email", json={"token": raw_failed})
    assert resp.status_code == 400
    session.refresh(user)
    assert user.is_email_verified is False

    # Direct repository consume_if_valid also rejects FAILED token
    repo = EmailVerificationRepository(session)
    assert repo.consume_if_valid(failed_token.id, used_at=utc_now()) is False

    # Normal SENT token succeeds cleanly
    raw_sent = generate_verification_token()
    sent_token = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_verification_token(raw_sent),
        delivery_status="SENT",
        expires_at=utc_now() + timedelta(minutes=60),
    )
    session.add(sent_token)
    session.commit()

    ok_resp = client.post("/api/v1/auth/verify-email", json={"token": raw_sent})
    assert ok_resp.status_code == 200
    assert ok_resp.json()["user"]["is_email_verified"] is True


def test_retry_quota_distinguishes_failed_smtp_from_successful_quota(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, sent_emails = auth_env
    _register_and_get_token(client, sent_emails, email="retryquota@kletech.ac.in")

    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW", 2)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_MAX_FAILED_ATTEMPTS_PER_WINDOW", 2)

    def fail_smtp(**_kw: object) -> None:
        raise EmailDeliveryError("transient failure")

    monkeypatch.setattr(EmailService, "send_verification_email", staticmethod(fail_smtp))

    # 1 transient SMTP failure returns 503 and does not consume successful resend quota
    assert (
        client.post(
            "/api/v1/auth/resend-verification",
            json={"email": "retryquota@kletech.ac.in"},
        ).status_code
        == 503
    )

    # Once SMTP recovers, student can still complete their successful resend (1 reg + 1 resend == 2)
    recovered: list[str] = []
    monkeypatch.setattr(
        EmailService,
        "send_verification_email",
        staticmethod(lambda **kw: recovered.append(str(kw["verification_token"]))),
    )
    ok_resend = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "retryquota@kletech.ac.in"},
    )
    assert ok_resend.status_code == 200
    assert len(recovered) == 1
    assert client.post("/api/v1/auth/verify-email", json={"token": recovered[0]}).status_code == 200

    # Separate account hitting repeated SMTP failures is bounded at max_failed_attempts (2)
    monkeypatch.setattr(
        EmailService,
        "send_verification_email",
        staticmethod(lambda **_kw: None),
    )
    _register_and_get_token(client, sent_emails, email="abusecap@kletech.ac.in")
    monkeypatch.setattr(EmailService, "send_verification_email", staticmethod(fail_smtp))

    assert (
        client.post(
            "/api/v1/auth/resend-verification",
            json={"email": "abusecap@kletech.ac.in"},
        ).status_code
        == 503
    )
    assert (
        client.post(
            "/api/v1/auth/resend-verification",
            json={"email": "abusecap@kletech.ac.in"},
        ).status_code
        == 503
    )
    assert (
        client.post(
            "/api/v1/auth/resend-verification",
            json={"email": "abusecap@kletech.ac.in"},
        ).status_code
        == 429
    )


def test_rate_limit_cleanup_batches_window_reset_ip_limit_and_capacity_behavior(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, sent_emails = auth_env
    repo = AuthRateLimitRepository(session)
    now = utc_now()

    # Multi-batch cleanup drains >1 batch
    for i in range(25):
        session.add(
            AuthRateLimit(
                identifier_hash=f"{i:064x}",
                window_started_at=now - timedelta(hours=2),
                attempt_count=1,
                last_attempt_at=now - timedelta(hours=2),
                expires_at=now - timedelta(seconds=10),
            )
        )
    session.commit()
    assert repo.cleanup_expired(now=now, batch_size=10, max_batches=5) == 25
    session.commit()

    # Window reset after expiry allows fresh resend
    email_hash = hash_rate_limit_identifier("resend_verification", "resetwin@kletech.ac.in")
    session.add(
        AuthRateLimit(
            identifier_hash=email_hash,
            window_started_at=now - timedelta(hours=2),
            attempt_count=99,
            last_attempt_at=now,
            expires_at=now - timedelta(seconds=1),
        )
    )
    session.commit()
    AuthService.resend_verification(session, email="resetwin@kletech.ac.in")
    refreshed_bucket = repo.get_by_hash(email_hash)
    assert refreshed_bucket is not None and refreshed_bucket.attempt_count == 1

    # IP limit stops distinct-email floods before polluting email buckets
    monkeypatch.setattr(settings, "RESEND_IP_RATE_LIMIT_MAX_REQUESTS", 2)
    assert (
        client.post("/api/v1/auth/resend-verification", json={"email": "fake1@kletech.ac.in"}).status_code
        == 200
    )
    assert (
        client.post("/api/v1/auth/resend-verification", json={"email": "fake2@kletech.ac.in"}).status_code
        == 200
    )
    assert (
        client.post("/api/v1/auth/resend-verification", json={"email": "fake3@kletech.ac.in"}).status_code
        == 429
    )

    # When rate-limit table is at capacity, unknown emails get 429 while registered unverified students still work
    _register_and_get_token(client, sent_emails, email="legit@kletech.ac.in")
    monkeypatch.setattr(settings, "RESEND_IP_RATE_LIMIT_MAX_REQUESTS", 100)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_MAX_ACTIVE_RECORDS", repo.count_active(now=utc_now()))

    with pytest.raises(VerificationRateLimitError):
        AuthService.resend_verification(session, email="unknowncap@kletech.ac.in")

    # Legitimate registered student can still resend under per-user DB token limits
    AuthService.resend_verification(session, email="legit@kletech.ac.in")


def test_rate_limit_get_or_create_recovers_from_integrity_error_and_jwt_rejects_wrong_type(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, sent_emails = auth_env
    repo = AuthRateLimitRepository(session)
    now = utc_now()
    identifier = "c" * 64

    # Pre-insert row in another session, then force get_by_hash's first probe to return None
    other_session = session.info["session_factory"]()
    try:
        other_session.add(
            AuthRateLimit(
                identifier_hash=identifier,
                window_started_at=now,
                attempt_count=3,
                last_attempt_at=now,
                expires_at=now + timedelta(minutes=30),
            )
        )
        other_session.commit()
    finally:
        other_session.close()

    orig_get_by_hash = repo.get_by_hash
    calls = {"n": 0}

    def miss_first_then_hit(ident: str, *, for_update: bool = False) -> AuthRateLimit | None:
        calls["n"] += 1
        if calls["n"] == 1:
            return None
        return orig_get_by_hash(ident, for_update=for_update)

    monkeypatch.setattr(repo, "get_by_hash", miss_first_then_hit)
    bucket, created = repo.get_or_create_for_update(
        identifier_hash=identifier,
        now=now,
        expires_at=now + timedelta(minutes=30),
    )
    assert created is False
    assert bucket.attempt_count == 3

    # /auth/me rejects JWT whose "type" claim is not "access"
    raw = _register_and_get_token(client, sent_emails, email="typecheck@kletech.ac.in")
    assert client.post("/api/v1/auth/verify-email", json={"token": raw}).status_code == 200
    user = session.scalar(select(User).where(User.email == "typecheck@kletech.ac.in"))
    assert user is not None

    wrong_type_jwt = jwt.encode(
        {
            "sub": user.id,
            "role": "STUDENT",
            "type": "refresh",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
            "jti": "jti-123",
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {wrong_type_jwt}"}).status_code
        == 401
    )


def test_mark_delivery_transitions_require_unrevoked_pending_ownership(
    auth_env: tuple[Session, list[dict[str, str]]],
) -> None:
    session, _ = auth_env
    user = User(
        full_name="Ownership Repo",
        email="ownerrepo@kletech.ac.in",
        password_hash=hash_password("CampusPlay2026"),
        role=UserRole.STUDENT,
        is_email_verified=False,
        is_active=True,
    )
    session.add(user)
    session.flush()

    now = utc_now()
    tok = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_verification_token(generate_verification_token()),
        delivery_status="PENDING",
        expires_at=now + timedelta(minutes=60),
        created_at=now,
    )
    session.add(tok)
    session.commit()

    repo = EmailVerificationRepository(session)
    assert repo.mark_delivery_sent(tok.id) is True
    session.commit()
    # Once SENT, neither mark_delivery_sent nor mark_delivery_failed owns it anymore
    assert repo.mark_delivery_sent(tok.id) is False
    assert repo.mark_delivery_failed(tok.id, failed_at=utc_now()) is False

    revoked_pending = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_verification_token(generate_verification_token()),
        delivery_status="PENDING",
        revoked_at=now,
        expires_at=now + timedelta(minutes=60),
        created_at=now,
    )
    session.add(revoked_pending)
    session.commit()
    assert repo.mark_delivery_sent(revoked_pending.id) is False
    assert repo.mark_delivery_failed(revoked_pending.id, failed_at=utc_now()) is False


def test_late_smtp_completion_after_lease_expiry_does_not_corrupt_recovered_or_newer_token(
    client: TestClient,
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, sent_emails = auth_env
    session_factory = session.info["session_factory"]

    AuthService.register_student(
        session,
        full_name="Late Success",
        email="latesuccess@kletech.ac.in",
        password="CampusPlay2026",
    )
    user = session.scalar(select(User).where(User.email == "latesuccess@kletech.ac.in"))
    assert user is not None

    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)
    monkeypatch.setattr(settings, "SMTP_TIMEOUT_SECONDS", 10)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS", 15)

    second_request_ran = {"done": False}
    captured_tokens: list[str] = []

    def smtp_with_lease_expiry_overlap(
        *,
        recipient_email: str,
        full_name: str,
        verification_token: str,
        expires_in_minutes: int,
    ) -> None:
        captured_tokens.append(verification_token)
        if not second_request_ran["done"]:
            second_request_ran["done"] = True
            # Simulate Request 1's SMTP hanging past the 25s lease, allowing Request 2 to recover & send
            other_session = session_factory()
            try:
                tok1 = other_session.scalar(
                    select(EmailVerificationToken).where(
                        EmailVerificationToken.token_hash
                        == hash_verification_token(verification_token)
                    )
                )
                assert tok1 is not None
                tok1.created_at = utc_now() - timedelta(seconds=60)
                other_session.commit()

                AuthService.resend_verification(
                    other_session,
                    email="latesuccess@kletech.ac.in",
                )
            finally:
                other_session.close()
        # Request 1 then finishes SMTP "successfully" late

    monkeypatch.setattr(
        EmailService,
        "send_verification_email",
        staticmethod(smtp_with_lease_expiry_overlap),
    )

    AuthService.resend_verification(session, email="latesuccess@kletech.ac.in")
    assert second_request_ran["done"] is True
    assert len(captured_tokens) == 2
    req1_token, req2_token = captured_tokens[0], captured_tokens[1]

    tok1_row = session.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == hash_verification_token(req1_token)
        )
    )
    tok2_row = session.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == hash_verification_token(req2_token)
        )
    )
    assert tok1_row is not None and tok2_row is not None
    # Request 1 must NOT flip recovered tok1 back to SENT and must NOT revoke tok2
    assert tok1_row.delivery_status == "FAILED"
    assert tok1_row.revoked_at is not None
    assert tok2_row.delivery_status == "SENT"
    assert tok2_row.revoked_at is None

    assert client.post("/api/v1/auth/verify-email", json={"token": req1_token}).status_code == 400
    assert client.post("/api/v1/auth/verify-email", json={"token": req2_token}).status_code == 200


def test_late_smtp_failure_after_lease_expiry_preserves_newer_attempt_cooldown_and_quota(
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _ = auth_env
    session_factory = session.info["session_factory"]

    AuthService.register_student(
        session,
        full_name="Late Failure",
        email="latefail@kletech.ac.in",
        password="CampusPlay2026",
    )
    reg_token = session.scalar(select(EmailVerificationToken))
    assert reg_token is not None
    reg_token.created_at = utc_now() - timedelta(minutes=5)
    session.commit()

    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 60)
    monkeypatch.setattr(settings, "SMTP_TIMEOUT_SECONDS", 10)
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS", 15)

    second_request_ran = {"done": False}
    captured_tokens: list[str] = []
    email_hash = hash_rate_limit_identifier("resend_verification", "latefail@kletech.ac.in")

    def smtp_req1_fails_after_req2_succeeds(
        *,
        recipient_email: str,
        full_name: str,
        verification_token: str,
        expires_in_minutes: int,
    ) -> None:
        captured_tokens.append(verification_token)
        if not second_request_ran["done"]:
            second_request_ran["done"] = True
            other_session = session_factory()
            try:
                elapsed_ts = utc_now() - timedelta(seconds=65)
                tok1 = other_session.scalar(
                    select(EmailVerificationToken).where(
                        EmailVerificationToken.token_hash
                        == hash_verification_token(verification_token)
                    )
                )
                assert tok1 is not None
                tok1.created_at = elapsed_ts
                other_bucket = AuthRateLimitRepository(other_session).get_by_hash(email_hash)
                assert other_bucket is not None
                other_bucket.last_attempt_at = elapsed_ts
                other_session.commit()

                AuthService.resend_verification(
                    other_session,
                    email="latefail@kletech.ac.in",
                )
            finally:
                other_session.close()
            raise EmailDeliveryError("Late Request 1 SMTP timeout")

    monkeypatch.setattr(
        EmailService,
        "send_verification_email",
        staticmethod(smtp_req1_fails_after_req2_succeeds),
    )

    with pytest.raises(EmailDeliveryError):
        AuthService.resend_verification(session, email="latefail@kletech.ac.in")

    assert len(captured_tokens) == 2
    req1_token, req2_token = captured_tokens[0], captured_tokens[1]

    tok1_row = session.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == hash_verification_token(req1_token)
        )
    )
    tok2_row = session.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == hash_verification_token(req2_token)
        )
    )
    assert tok1_row is not None and tok2_row is not None
    assert tok1_row.delivery_status == "FAILED"
    assert tok1_row.revoked_at is not None
    assert tok2_row.delivery_status == "SENT"
    assert tok2_row.revoked_at is None

    # Request 2's email bucket attempt_count (2) and cooldown timestamp must NOT be wiped by late Request 1
    bucket = AuthRateLimitRepository(session).get_by_hash(email_hash)
    assert bucket is not None
    assert bucket.attempt_count == 2
    assert bucket.last_attempt_at is not None

    # Immediate Request 3 is still blocked by Request 2's active cooldown
    with pytest.raises(VerificationRateLimitError, match="wait"):
        AuthService.resend_verification(session, email="latefail@kletech.ac.in")


def test_owned_smtp_failure_restores_previous_last_attempt_timestamp_and_soft_capacity_probe(
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _ = auth_env
    AuthService.register_student(
        session,
        full_name="Restore Timestamp",
        email="restorets@kletech.ac.in",
        password="CampusPlay2026",
    )
    reg_token = session.scalar(select(EmailVerificationToken))
    assert reg_token is not None
    reg_token.created_at = utc_now() - timedelta(minutes=5)
    # Seed an earlier successful attempt timestamp past cooldown (2 minutes ago)
    prior_ts = utc_now() - timedelta(minutes=2)
    email_hash = hash_rate_limit_identifier("resend_verification", "restorets@kletech.ac.in")
    session.add(
        AuthRateLimit(
            identifier_hash=email_hash,
            window_started_at=prior_ts,
            attempt_count=1,
            last_attempt_at=prior_ts,
            expires_at=utc_now() + timedelta(minutes=58),
        )
    )
    session.commit()

    monkeypatch.setattr(
        EmailService,
        "send_verification_email",
        staticmethod(lambda **_kw: (_ for _ in ()).throw(EmailDeliveryError("down"))),
    )
    with pytest.raises(EmailDeliveryError):
        AuthService.resend_verification(session, email="restorets@kletech.ac.in")

    repo = AuthRateLimitRepository(session)
    bucket = repo.get_by_hash(email_hash)
    assert bucket is not None
    assert bucket.attempt_count == 1
    # Restored to prior_ts rather than blindly cleared to None
    assert bucket.last_attempt_at is not None
    assert abs((bucket.last_attempt_at.replace(tzinfo=None) - prior_ts.replace(tzinfo=None)).total_seconds()) < 1

    # Soft capacity probe respects max_active_records and ignores expired entries
    now = utc_now()
    session.add(
        AuthRateLimit(
            identifier_hash="e" * 64,
            window_started_at=now - timedelta(hours=2),
            attempt_count=1,
            last_attempt_at=now - timedelta(hours=2),
            expires_at=now - timedelta(minutes=1),
        )
    )
    session.commit()
    assert repo.is_soft_capacity_reached(now=now, max_active_records=2) is False
    assert repo.is_soft_capacity_reached(now=now, max_active_records=1) is True


def test_resend_phase3_acquires_rate_limit_lock_before_marking_token_failed(
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _ = auth_env
    AuthService.register_student(
        session,
        full_name="Lock Order",
        email="lockorder@kletech.ac.in",
        password="CampusPlay2026",
    )
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)

    call_order: list[str] = []
    in_phase3 = {"active": False}
    orig_get_by_hash = AuthRateLimitRepository.get_by_hash
    orig_mark_failed = EmailVerificationRepository.mark_delivery_failed

    def spy_get_by_hash(
        self: AuthRateLimitRepository,
        identifier_hash: str,
        *,
        for_update: bool = False,
    ) -> AuthRateLimit | None:
        if in_phase3["active"]:
            call_order.append(f"rate_limit_lock:{for_update}")
        return orig_get_by_hash(self, identifier_hash, for_update=for_update)

    def spy_mark_failed(
        self: EmailVerificationRepository,
        token_id: str,
        *,
        failed_at: datetime,
    ) -> bool:
        if in_phase3["active"]:
            call_order.append("mark_delivery_failed")
        return orig_mark_failed(self, token_id, failed_at=failed_at)

    def fail_smtp(**_kw: object) -> None:
        in_phase3["active"] = True
        raise EmailDeliveryError("SMTP down")

    monkeypatch.setattr(AuthRateLimitRepository, "get_by_hash", spy_get_by_hash)
    monkeypatch.setattr(EmailVerificationRepository, "mark_delivery_failed", spy_mark_failed)
    monkeypatch.setattr(EmailService, "send_verification_email", staticmethod(fail_smtp))

    with pytest.raises(EmailDeliveryError):
        AuthService.resend_verification(session, email="lockorder@kletech.ac.in")

    assert call_order == ["rate_limit_lock:True", "mark_delivery_failed"]


def test_whole_second_timestamp_normalization_and_same_second_revocation(
    auth_env: tuple[Session, list[dict[str, str]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _ = auth_env
    import app.services.auth_service as auth_service_module

    # Simulated clock with high microseconds (>= 500_000, which MySQL DATETIME(0) rounds up)
    fractional_now = datetime(2026, 12, 12, 6, 30, 0, 800_000, tzinfo=timezone.utc)
    monkeypatch.setattr(auth_service_module, "utc_now", lambda: fractional_now)

    AuthService.register_student(
        session,
        full_name="Whole Seconds",
        email="wholesecond@kletech.ac.in",
        password="CampusPlay2026",
    )
    reg_token = session.scalar(select(EmailVerificationToken))
    assert reg_token is not None
    # Stored token timestamps are truncated to whole-second precision
    assert reg_token.created_at.microsecond == 0
    assert reg_token.expires_at.microsecond == 0
    assert reg_token.created_at.replace(tzinfo=None) == datetime(2026, 12, 12, 6, 30, 0)

    # Same whole-second resend (cooldown=0) revokes prior token via created_at_or_before
    monkeypatch.setattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS", 0)
    AuthService.resend_verification(session, email="wholesecond@kletech.ac.in")

    tokens = list(
        session.scalars(
            select(EmailVerificationToken).order_by(EmailVerificationToken.id)
        )
    )
    assert len(tokens) == 2
    revoked_reg = next(t for t in tokens if t.id == reg_token.id)
    latest_tok = next(t for t in tokens if t.id != reg_token.id)
    assert revoked_reg.revoked_at is not None
    assert latest_tok.revoked_at is None
    assert latest_tok.delivery_status == "SENT"
    assert latest_tok.created_at.microsecond == 0

    email_hash = hash_rate_limit_identifier("resend_verification", "wholesecond@kletech.ac.in")
    bucket = AuthRateLimitRepository(session).get_by_hash(email_hash)
    assert bucket is not None
    assert bucket.last_attempt_at is not None
    assert bucket.last_attempt_at.microsecond == 0
    assert bucket.expires_at.microsecond == 0

    # Verify owned SMTP failure still restores prior whole-second cooldown when fractional_now has .8s
    prior_ts = bucket.last_attempt_at
    prior_count = bucket.attempt_count
    monkeypatch.setattr(
        EmailService,
        "send_verification_email",
        staticmethod(lambda **_kw: (_ for _ in ()).throw(EmailDeliveryError("SMTP down"))),
    )
    with pytest.raises(EmailDeliveryError):
        AuthService.resend_verification(session, email="wholesecond@kletech.ac.in")

    session.refresh(bucket)
    assert bucket.attempt_count == prior_count
    assert bucket.last_attempt_at == prior_ts

import logging
from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.db.session import get_db
from app.main import app, create_app


class _HealthySession:
    def execute(self, statement: object) -> int:
        return 1


class _FailingSession:
    def execute(self, statement: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("db_secret_token_should_not_leak"))


def test_app_import_and_configuration() -> None:
    assert app.title == settings.APP_NAME
    assert settings.API_V1_PREFIX == "/api/v1"


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "message": "Welcome to UniSport AI!",
        "status": "running",
    }


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": settings.APP_NAME,
        "environment": settings.APP_ENV,
    }


def test_health_db_connected(client: TestClient) -> None:
    def override_get_db() -> Generator[_HealthySession, None, None]:
        yield _HealthySession()

    app.dependency_overrides[get_db] = override_get_db
    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "connected",
    }


def test_health_db_disconnected_returns_503_and_logs(
    client: TestClient,
    caplog: object,
) -> None:
    def override_get_db() -> Generator[_FailingSession, None, None]:
        yield _FailingSession()

    app.dependency_overrides[get_db] = override_get_db
    with caplog.at_level(logging.ERROR, logger="app.api.health"):
        response = client.get("/health/db")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unhealthy",
        "database": "disconnected",
    }
    assert "db_secret_token_should_not_leak" not in response.text
    assert "Database health check failed (OperationalError)." in caplog.text


def test_cors_preflight_allows_default_origin(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_unhandled_exception_returns_500_without_details(caplog: object) -> None:
    isolated_app = create_app()

    @isolated_app.get("/_test-error")
    def raise_error() -> None:
        raise RuntimeError("sensitive_internal_failure")

    with caplog.at_level(logging.ERROR, logger="app.main"):
        with TestClient(isolated_app, raise_server_exceptions=False) as test_client:
            response = test_client.get("/_test-error")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "sensitive_internal_failure" not in response.text
    assert "RuntimeError" in caplog.text


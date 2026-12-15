import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine

from app.core.config import settings
from app.db.timezone import configure_mysql_utc_session
from app.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient for API tests."""
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def test_db_engine() -> Generator[Engine, None, None]:
    """Provide an engine only for explicitly configured disposable MySQL test DB access.

    Test connection settings never fall back to application credentials or host.
    """
    test_db_name = os.getenv("TEST_DB_NAME", "").strip()
    if not test_db_name:
        pytest.skip("Set TEST_DB_* variables for a separate disposable MySQL test database.")

    if test_db_name.casefold() in {settings.DB_NAME.casefold(), "unisport_ai"}:
        pytest.fail(
            f"Refusing to run integration tests against development database '{test_db_name}'."
        )

    normalized_db_name = test_db_name.casefold()
    if not (normalized_db_name.startswith("test_") or normalized_db_name.endswith("_test")):
        pytest.fail(
            "Refusing integration tests unless TEST_DB_NAME starts with 'test_' "
            "or ends with '_test'."
        )

    test_db_host = os.getenv("TEST_DB_HOST", "").strip()
    test_db_port = os.getenv("TEST_DB_PORT", "").strip()
    test_db_user = os.getenv("TEST_DB_USER", "").strip()
    test_db_password = os.getenv("TEST_DB_PASSWORD", "")
    if not all((test_db_host, test_db_port, test_db_user, test_db_password)):
        pytest.skip(
            "Set TEST_DB_HOST, TEST_DB_PORT, TEST_DB_USER, and TEST_DB_PASSWORD; "
            "application database settings are never used as fallbacks."
        )

    try:
        parsed_test_db_port = int(test_db_port)
    except ValueError:
        pytest.fail("TEST_DB_PORT must be an integer.")

    test_db_url = URL.create(
        drivername="mysql+pymysql",
        username=test_db_user,
        password=test_db_password,
        host=test_db_host,
        port=parsed_test_db_port,
        database=test_db_name,
    )
    engine = create_engine(test_db_url, pool_pre_ping=True)
    configure_mysql_utc_session(engine)
    try:
        # Verify the actual current schema, not only a revision label. This is
        # SELECT/reflection-only and never applies or repairs migrations.
        from tests.acceptance_schema import verify_test_schema
        with engine.connect() as connection:
            verify_test_schema(connection)
        yield engine
    finally:
        engine.dispose()


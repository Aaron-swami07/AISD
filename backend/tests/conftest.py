import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine

from app.core.config import settings
from app.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient for API tests."""
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def test_db_engine() -> Generator[Engine, None, None]:
    """Provide an engine ONLY for an explicitly configured separate MySQL test DB.

    Never falls back to the development database (`settings.DB_NAME`).
    """
    test_db_name = os.getenv("TEST_DB_NAME", "").strip()
    if not test_db_name:
        pytest.skip("Set TEST_DB_NAME to a separate MySQL test database to run integration tests.")

    if test_db_name == settings.DB_NAME or test_db_name == "unisport_ai":
        pytest.fail(
            f"Refusing to run integration tests against development database '{test_db_name}'."
        )

    test_db_url = URL.create(
        drivername="mysql+pymysql",
        username=os.getenv("TEST_DB_USER", settings.DB_USER),
        password=os.getenv("TEST_DB_PASSWORD", settings.DB_PASSWORD),
        host=os.getenv("TEST_DB_HOST", settings.DB_HOST),
        port=int(os.getenv("TEST_DB_PORT", str(settings.DB_PORT))),
        database=test_db_name,
    )
    engine = create_engine(test_db_url, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


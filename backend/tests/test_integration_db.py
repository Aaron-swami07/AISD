import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine


@pytest.mark.integration
def test_mysql_integration_select_one(test_db_engine: Engine) -> None:
    with test_db_engine.connect() as connection:
        result = connection.execute(text("SELECT 1")).scalar()
    assert result == 1


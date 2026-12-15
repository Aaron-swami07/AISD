"""Read-only schema prerequisite shared by final-schema test fixtures."""
from sqlalchemy import inspect, text
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

FINAL_TEST_REVISION = 'f80801000001'


def verify_test_schema(connection):
    from app.db.base import Base
    import app.models
    assert connection.scalar(text('SELECT DATABASE()')) == 'unisport_ai_test'
    assert connection.scalar(text('SELECT version_num FROM alembic_version')) == FINAL_TEST_REVISION, 'Final test schema required; tests never migrate'
    assert len(inspect(connection).get_table_names()) == 31
    assert not compare_metadata(MigrationContext.configure(connection, opts={'compare_type': True}), Base.metadata), 'Actual schema/model mismatch'

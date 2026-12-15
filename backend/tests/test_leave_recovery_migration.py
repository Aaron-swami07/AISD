"""Offline migration validation only: no database connections or DDL execution."""
from io import StringIO
from pathlib import Path
import runpy

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.util import CommandError

PATH = Path(__file__).resolve().parents[1] / "alembic/versions/f26c4a01b903_add_leave_recovery_attempts.py"


def test_upgrade_compiles_for_mysql_without_rewriting_history():
    migration=runpy.run_path(str(PATH))
    output=StringIO()
    context=MigrationContext.configure(dialect_name="mysql",opts={"as_sql":True,"output_buffer":output})
    with Operations.context(context):
        migration["upgrade"]()
    sql=output.getvalue()
    assert "CREATE TABLE leave_recovery_attempts" in sql
    assert "fk_recovery_leave_scope" in sql
    assert "uq_recovery_actor_request" in sql
    assert "UNDO_LEFT" in sql
    for forbidden in ("DROP TABLE", "UPDATE games", "DELETE FROM", "INSERT INTO"):
        assert forbidden not in sql


def test_downgrade_refuses_unverifiable_offline_history():
    migration=runpy.run_path(str(PATH))
    context=MigrationContext.configure(dialect_name="mysql",opts={"as_sql":True,"output_buffer":StringIO()})
    with Operations.context(context), pytest.raises(CommandError,match="Offline downgrade refused"):
        migration["downgrade"]()


def test_downgrade_refuses_existing_history(monkeypatch):
    migration=runpy.run_path(str(PATH))
    class Context:
        as_sql=False
    class Connection:
        def scalar(self, statement):
            return True
    monkeypatch.setattr(migration["op"],"get_context",lambda:Context())
    monkeypatch.setattr(migration["op"],"get_bind",lambda:Connection())
    with pytest.raises(CommandError,match="preserve recovery"):
        migration["downgrade"]()

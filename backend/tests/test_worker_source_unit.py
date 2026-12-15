"""Offline source checks. No engines, connections, database fixtures or sends."""
import ast
from io import StringIO
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.util import CommandError
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateTable

ROOT=Path(__file__).resolve().parents[1]
MIGRATION=ROOT/"alembic/versions/d60601000001_add_worker_notifications.py"


class WorkerSourceTests(unittest.TestCase):
    def test_migration_mysql_sql_is_additive_without_backfill(self):
        migration=runpy.run_path(str(MIGRATION));output=StringIO()
        context=MigrationContext.configure(dialect_name="mysql",opts={"as_sql":True,"output_buffer":output})
        with Operations.context(context):migration["upgrade"]()
        sql=output.getvalue()
        self.assertEqual(sql.count("CREATE TABLE"),2)
        self.assertIn("readiness_player_count",sql)
        for value in ("DELETE FROM","UPDATE games","INSERT INTO","DROP TABLE"):
            self.assertNotIn(value,sql)

    def test_offline_downgrade_refuses_unverifiable_history(self):
        migration=runpy.run_path(str(MIGRATION))
        context=MigrationContext.configure(dialect_name="mysql",opts={"as_sql":True,"output_buffer":StringIO()})
        with Operations.context(context),self.assertRaises(CommandError):migration["downgrade"]()

    def test_online_downgrade_refuses_history_without_executing_ddl(self):
        migration=runpy.run_path(str(MIGRATION))
        class Context:as_sql=False
        class Connection:
            def scalar(self,_statement):return True
        with patch.object(migration["op"],"get_context",return_value=Context()),patch.object(migration["op"],"get_bind",return_value=Connection()),self.assertRaises(CommandError):
            migration["downgrade"]()

    def test_models_compile_expected_mysql_constraints(self):
        from app.models.notifications import Notification,NotificationDelivery
        sql=str(CreateTable(Notification.__table__).compile(dialect=mysql.dialect()))
        delivery=str(CreateTable(NotificationDelivery.__table__).compile(dialect=mysql.dialect()))
        self.assertIn("uq_notification_source_user",sql)
        for value in ("uq_delivery_notification_channel","ck_delivery_attempts","ck_delivery_lease"):
            self.assertIn(value,delivery)

    def test_worker_module_import_has_no_database_side_effect(self):
        # Database imports and runtime configuration are inside main after CLI parsing.
        import app.worker
        self.assertTrue(callable(app.worker.main))
        from unittest.mock import MagicMock
        from app.db.base import Base
        import app.models
        connection = MagicMock()
        connection.execute.return_value.scalars.return_value = ['d60601000001']
        with self.assertRaisesRegex(RuntimeError, 'final schema revision'):
            app.worker.verify_worker_schema(connection)
        connection.execute.return_value.scalars.return_value = ['f80801000001']
        with patch('sqlalchemy.inspect') as reflection, patch('alembic.autogenerate.compare_metadata') as differences, patch('alembic.migration.MigrationContext.configure'):
            reflection.return_value.get_table_names.return_value = [*Base.metadata.tables, 'alembic_version']
            differences.return_value = []
            app.worker.verify_worker_schema(connection)
            differences.return_value = [('type mismatch',)]
            with self.assertRaisesRegex(RuntimeError, 'model definitions'):
                app.worker.verify_worker_schema(connection)
            reflection.return_value.get_table_names.return_value = ['notifications']
            with self.assertRaisesRegex(RuntimeError, 'schema tables'):
                app.worker.verify_worker_schema(connection)
        connection.commit.assert_not_called()

    def test_production_activation_source_still_raises(self):
        source=ast.parse((ROOT/"app/services/restrictions.py").read_text())
        gate=next(node for node in ast.walk(source) if isinstance(node,ast.FunctionDef) and node.name=="require_activation")
        self.assertTrue(any(isinstance(node,ast.Raise) for node in ast.walk(gate)))


if __name__=="__main__":unittest.main()

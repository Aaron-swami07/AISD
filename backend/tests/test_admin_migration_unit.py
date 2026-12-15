"""Compile/inspect the prepared migration without connecting to a database."""
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.util import CommandError
from sqlalchemy.dialects import mysql

from app.db.base import Base
import app.models


def migration():
    path = Path(__file__).parents[1] / 'alembic/versions/f80801000001_add_administrator_audit_settings.py'
    spec = importlib.util.spec_from_file_location('admin_migration', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_offline_mysql_ddl_is_additive():
    output = io.StringIO()
    context = MigrationContext.configure(dialect_name='mysql', opts={'as_sql': True, 'output_buffer': output})
    module = migration()
    with Operations.context(context):
        module.upgrade()
    sql = output.getvalue()
    assert sql.count('CREATE TABLE ') == 2
    assert 'DATETIME(6)' in sql
    assert 'DROP ' not in sql and 'ALTER TABLE games' not in sql and 'INSERT INTO' not in sql
    assert module.down_revision == 'e70701000001'


def test_prepared_migration_matches_model_definitions(monkeypatch):
    module = migration()
    metadata = sa.MetaData()
    for name, table in Base.metadata.tables.items():
        if name not in module.TABLES:
            table.to_metadata(metadata)
    def create_table(name, *columns, **options):
        return sa.Table(name, metadata, *columns, **options)
    def create_index(name, table, columns):
        sa.Index(name, *[metadata.tables[table].c[column] for column in columns])
    monkeypatch.setattr(module, 'op', SimpleNamespace(create_table=create_table, create_index=create_index))
    module.upgrade()
    def signature(table):
        return {
            'columns': {(c.name, c.type.compile(dialect=mysql.dialect()), c.nullable, c.primary_key) for c in table.columns},
            'unique': {tuple(c.name for c in k.columns) for k in table.constraints if isinstance(k, sa.UniqueConstraint)},
            'foreign': {(tuple(e.parent.name for e in k.elements), tuple(e.target_fullname for e in k.elements), k.ondelete) for k in table.foreign_key_constraints},
            'checks': {str(k.sqltext) for k in table.constraints if isinstance(k, sa.CheckConstraint)},
            'indexes': {(i.name, tuple(c.name for c in i.columns)) for i in table.indexes},
        }
    for name in module.TABLES:
        assert signature(metadata.tables[name]) == signature(Base.metadata.tables[name]), name


@pytest.mark.parametrize('offline,approved,populated,allowed', [(True, True, False, False), (False, False, False, False), (False, True, True, False), (False, True, False, True)])
def test_downgrade_requires_approval_and_refuses_history(monkeypatch, offline, approved, populated, allowed):
    module = migration()
    dropped = []
    monkeypatch.setattr(module, 'context', SimpleNamespace(is_offline_mode=lambda: offline, get_x_argument=lambda **kw: {'allow_empty_admin_downgrade': 'true'} if approved else {}))
    monkeypatch.setattr(module, 'op', SimpleNamespace(get_bind=lambda: SimpleNamespace(scalar=lambda query: 1 if populated else 0), drop_table=dropped.append))
    if allowed:
        module.downgrade()
        assert dropped == list(reversed(module.TABLES))
    else:
        with pytest.raises(CommandError):
            module.downgrade()
        assert not dropped

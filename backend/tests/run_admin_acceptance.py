"""Owner-approved f808 test-only migration and 18-case acceptance harness.

Never invoke without explicit migration/fixture-write approval and exclusivity.
No application DB fallback; no settings or secret values are printed.
"""
import os
from pathlib import Path
import subprocess
import sys

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

ROOT = Path(__file__).resolve().parents[1]
GUARD = """
import smtplib
from sqlalchemy import event
from sqlalchemy.engine import Engine
def forbid_email(*args, **kwargs): raise RuntimeError('External email blocked')
smtplib.SMTP = smtplib.SMTP_SSL = forbid_email
@event.listens_for(Engine, 'do_connect')
def test_database_only(dialect, connection_record, args, kwargs):
    if dialect.name != 'mysql' or (kwargs.get('database') or kwargs.get('db')) != 'unisport_ai_test':
        raise RuntimeError('Only the approved MySQL test database is allowed')
"""


def main():
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    load_dotenv(ROOT / '.env', override=False)
    assert os.environ.get('TEST_DB_NAME') == 'unisport_ai_test'
    config = {key: os.environ['TEST_DB_' + key] for key in ('HOST', 'PORT', 'NAME', 'USER', 'PASSWORD')}
    assert all(config.values())
    engine = create_engine(URL.create('mysql+pymysql', host=config['HOST'], port=int(config['PORT']),
        database=config['NAME'], username=config['USER'], password=config['PASSWORD']),
        echo=False, connect_args={'connect_timeout': 5})
    import app.models
    from app.db.base import Base
    from sqlalchemy import MetaData
    baseline_models = MetaData()
    additions = {'university_settings', 'administrative_audit_events'}
    for name, table in Base.metadata.tables.items():
        if name not in additions:
            table.to_metadata(baseline_models)
    def snapshot():
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT DATABASE()')) == 'unisport_ai_test'
            tables = inspect(connection).get_table_names()
            revision = connection.scalar(text('SELECT version_num FROM alembic_version'))
            schema = {name: connection.execute(text('SHOW CREATE TABLE `'+name+'`')).first()[1] for name in tables}
            counts = {name: connection.scalar(text('SELECT COUNT(*) FROM `'+name+'`')) for name in tables}
            return revision, schema, counts
    revision, old_schema, old_counts = snapshot()
    assert revision in ('e70701000001', 'f80801000001'), 'Unexpected revision; no migration attempted'
    assert all(n == 0 for name,n in old_counts.items() if name != 'alembic_version'), 'Empty exclusive baseline required'
    with engine.connect() as connection:
        diffs = compare_metadata(MigrationContext.configure(connection, opts={'compare_type': True}),
                                 baseline_models if revision == 'e70701000001' else Base.metadata)
        assert not diffs, 'Schema/model inconsistencies; migration refused'
    print('Read-only preflight passed: test target, revision '+revision+', '+str(len(old_schema))+' tables, zero data rows.', flush=True)
    child_env = os.environ.copy()
    child_env['DEBUG'] = 'false'
    if revision == 'e70701000001':
        migration_env = child_env.copy()
        for key,value in config.items():
            migration_env['DB_'+key] = value
        code = GUARD + "\nfrom alembic.config import Config\nfrom alembic import command\ncommand.upgrade(Config('alembic.ini'), 'f80801000001')\n"
        subprocess.run([sys.executable, '-B', '-c', code], env=migration_env, check=True)
    revision, baseline_schema, baseline_counts = snapshot()
    assert revision == 'f80801000001'
    assert len(baseline_schema) == 31
    assert all(baseline_schema[name] == ddl for name,ddl in old_schema.items()), 'Existing schema unexpectedly changed'
    assert all(n == 0 for name,n in baseline_counts.items() if name != 'alembic_version')
    with engine.connect() as connection:
        assert not compare_metadata(MigrationContext.configure(connection, opts={'compare_type': True}), Base.metadata)
    print('Post-migration verified: f80801000001, 31 tables; existing definitions preserved; no seed rows.', flush=True)
    child_env['ADMIN_MYSQL_WRITE_APPROVED'] = '1'
    code = GUARD + "\nimport pytest\nraise SystemExit(pytest.main(['tests/test_administration_mysql.py','-q','--tb=short','-p','no:cacheprovider']))\n"
    result = subprocess.run([sys.executable, '-B', '-c', code], env=child_env)
    final_revision, final_schema, final_counts = snapshot()
    assert (final_revision, final_schema, final_counts) == (revision, baseline_schema, baseline_counts), 'Final baseline mismatch'
    print('Final verification passed: all 31 table definitions/counts restored; zero data rows; revision unchanged.', flush=True)
    engine.dispose()
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())

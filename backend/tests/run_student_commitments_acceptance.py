"""Prepared test-only HTTP/MySQL runner; explicit fixture-write approval required.

Fresh read-only preflight, scoped fixtures/cleanup, no schema or email operations.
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


def main():
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    from tests.run_admin_acceptance import GUARD
    load_dotenv(ROOT/'.env', override=False)
    assert os.environ.get('TEST_DB_NAME') == 'unisport_ai_test'
    config = {key: os.environ['TEST_DB_'+key] for key in ('HOST', 'PORT', 'NAME', 'USER', 'PASSWORD')}
    assert all(config.values())
    engine = create_engine(URL.create('mysql+pymysql', host=config['HOST'], port=int(config['PORT']),
        database=config['NAME'], username=config['USER'], password=config['PASSWORD']), echo=False, connect_args={'connect_timeout': 5})
    from app.db.base import Base
    import app.models
    def snapshot():
        with engine.connect() as db:
            assert db.scalar(text('SELECT DATABASE()')) == 'unisport_ai_test'
            revision = db.scalar(text('SELECT version_num FROM alembic_version'))
            assert revision == 'f80801000001', 'Unexpected revision; no migration is permitted'
            names = inspect(db).get_table_names()
            assert len(names) == 31
            return revision, {name: db.execute(text('SHOW CREATE TABLE `'+name+'`')).first()[1] for name in names}, {
                name: db.scalar(text('SELECT COUNT(*) FROM `'+name+'`')) for name in names}
    try:
        baseline = snapshot()
        assert all(count == 0 for name, count in baseline[2].items() if name != 'alembic_version'), 'Exclusive empty test baseline required'
        with engine.connect() as db:
            assert not compare_metadata(MigrationContext.configure(db, opts={'compare_type': True}), Base.metadata)
        print('Read-only preflight passed: unisport_ai_test, f80801000001, 31 tables; empty matching schema.', flush=True)
        child_env = os.environ.copy()
        child_env.update(DEBUG='false', ADMIN_MYSQL_WRITE_APPROVED='1', STUDENT_COMMITMENTS_WRITE_APPROVED='1')
        code = GUARD + "\nimport pytest\nraise SystemExit(pytest.main(['tests/test_student_commitments_mysql.py','-q','-s','--tb=short','--show-capture=no','-p','no:cacheprovider']))\n"
        result = subprocess.run([sys.executable, '-B', '-c', code], env=child_env)
        assert snapshot() == baseline, 'Final schema/data baseline mismatch after scoped cleanup'
        print('Final baseline restored: all 31 schemas/counts; revision unchanged; zero data rows.', flush=True)
        return result.returncode
    finally:
        engine.dispose()


if __name__ == '__main__':
    raise SystemExit(main())

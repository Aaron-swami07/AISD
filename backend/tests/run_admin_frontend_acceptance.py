"""Owner-approved administrator frontend HTTP/MySQL test runner; no migrations.

Requires explicit approval and exclusively available unisport_ai_test. Credentials
remain local; subprocess arguments contain no tokens or database configuration.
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
    sys.path.insert(0,str(ROOT))
    from tests.run_admin_acceptance import GUARD
    load_dotenv(ROOT/'.env',override=False)
    assert os.environ.get('TEST_DB_NAME') == 'unisport_ai_test'
    config = {key:os.environ['TEST_DB_'+key] for key in ('HOST','PORT','NAME','USER','PASSWORD')}
    assert all(config.values())
    engine = create_engine(URL.create('mysql+pymysql',host=config['HOST'],port=int(config['PORT']),
        database=config['NAME'],username=config['USER'],password=config['PASSWORD']),
        echo=False,connect_args={'connect_timeout':5})
    from app.db.base import Base
    import app.models
    def snapshot():
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT DATABASE()')) == 'unisport_ai_test'
            revision = connection.scalar(text('SELECT version_num FROM alembic_version'))
            assert revision == 'f80801000001', 'Unexpected revision; migrations are forbidden in this runner'
            tables = inspect(connection).get_table_names()
            schema = {name:connection.execute(text('SHOW CREATE TABLE `'+name+'`')).first()[1] for name in tables}
            counts = {name:connection.scalar(text('SELECT COUNT(*) FROM `'+name+'`')) for name in tables}
            return revision,schema,counts
    try:
        baseline = snapshot()
        assert len(baseline[1]) == 31
        assert all(count==0 for name,count in baseline[2].items() if name!='alembic_version'), 'Empty exclusive test DB required'
        with engine.connect() as connection:
            assert not compare_metadata(MigrationContext.configure(connection,opts={'compare_type':True}),Base.metadata)
        print('Read-only preflight passed: unisport_ai_test at f80801000001; 31 tables; zero data rows; schema matches models.',flush=True)
        child_env = os.environ.copy()
        child_env.update(DEBUG='false',ADMIN_MYSQL_WRITE_APPROVED='1',FRONTEND_ADMIN_WRITE_APPROVED='1')
        code = GUARD + "\nimport pytest\nraise SystemExit(pytest.main(['tests/test_admin_frontend_mysql.py','-q','-s','--tb=short','-p','no:cacheprovider']))\n"
        result = subprocess.run([sys.executable,'-B','-c',code],env=child_env)
        assert snapshot() == baseline, 'Final schema/data baseline mismatch'
        print('Final verification passed: revision unchanged; all 31 table definitions/counts restored; zero data rows.',flush=True)
        return result.returncode
    finally:
        engine.dispose()


if __name__ == '__main__':
    raise SystemExit(main())

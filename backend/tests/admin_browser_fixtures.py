"""Approved temporary browser accounts only. No migrations or application access.

Run setup/cleanup only with explicit owner approval. Credentials and baseline are
short-lived in the ignored virtualenv; never print their contents or commit them.
"""
import json
import os
from pathlib import Path
import secrets
import sys
from uuid import uuid4

from dotenv import load_dotenv
from sqlalchemy import create_engine, delete, inspect, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT/'.venv/admin-browser-fixture.json'


def main():
    sys.path.insert(0,str(ROOT))
    load_dotenv(ROOT/'.env',override=False)
    assert os.environ.get('TEST_DB_NAME') == 'unisport_ai_test'
    config = {key:os.environ['TEST_DB_'+key] for key in ('HOST','PORT','NAME','USER','PASSWORD')}
    engine = create_engine(URL.create('mysql+pymysql',host=config['HOST'],port=int(config['PORT']),
        database=config['NAME'],username=config['USER'],password=config['PASSWORD']),
        echo=False,connect_args={'connect_timeout':5})
    from app.db.base import Base
    import app.models
    from app.models.user import User
    from app.models.enums import UserRole
    from app.core.security import hash_password
    def snapshot():
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT DATABASE()')) == 'unisport_ai_test'
            assert connection.scalar(text('SELECT version_num FROM alembic_version')) == 'f80801000001'
            tables = inspect(connection).get_table_names()
            assert len(tables) == 31
            return dict(schema={name:connection.execute(text('SHOW CREATE TABLE `'+name+'`')).first()[1] for name in tables},
                        counts={name:connection.scalar(text('SELECT COUNT(*) FROM `'+name+'`')) for name in tables})
    try:
        if sys.argv[1] == 'setup':
            assert not STATE.exists(), 'Previous fixture state must be reviewed first'
            baseline = snapshot()
            assert all(n==0 for name,n in baseline['counts'].items() if name!='alembic_version')
            with engine.connect() as connection:
                assert not compare_metadata(MigrationContext.configure(connection,opts={'compare_type':True}),Base.metadata)
            accounts = {key:dict(id=str(uuid4()),password=secrets.token_urlsafe(32)+'A1') for key in ('admin','student')}
            for key,account in accounts.items(): account['email']='browser-'+key+'-'+account['id']+'@kletech.ac.in'
            # Save recovery/cleanup scope before any insert, using exclusive creation.
            with STATE.open('x',encoding='utf8') as file: json.dump(dict(baseline=baseline,accounts=accounts),file)
            with Session(engine) as db:
                for key,account in accounts.items():
                    db.add(User(id=account['id'],email=account['email'],full_name='Browser acceptance '+key,
                        password_hash=hash_password(account['password']),role=UserRole.ADMINISTRATOR if key=='admin' else UserRole.STUDENT,
                        is_active=True,is_email_verified=True))
                db.commit()
            result=snapshot()
            assert result['schema']==baseline['schema']
            assert result['counts']=={**baseline['counts'],'users':2}
            print('Verified test baseline; two temporary verified accounts created. Credentials remain local and unprinted.')
        elif sys.argv[1] == 'cleanup':
            state=json.loads(STATE.read_text(encoding='utf8'))
            current=snapshot()
            assert current['schema']==state['baseline']['schema']
            assert all(n==state['baseline']['counts'][name] for name,n in current['counts'].items() if name!='users'), 'Unexpected write outside approved user fixtures'
            with Session(engine) as db:
                db.execute(delete(User).where(User.id.in_([account['id'] for account in state['accounts'].values()])))
                db.commit()
            assert snapshot()==state['baseline'], 'Final baseline mismatch'
            STATE.unlink()
            print('Scoped cleanup passed: all 31 schema definitions/counts restored; zero data rows; credential file removed.')
        else: raise ValueError('Specify setup or cleanup')
    finally: engine.dispose()


if __name__ == '__main__': main()

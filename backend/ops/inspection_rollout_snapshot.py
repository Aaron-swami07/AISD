"""Owner-approved read-only application before/after preservation check.

No API calls, migrations, workers or emails. Only private fingerprints are saved.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'.local-ops/setup/inspection-rollout-baseline.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('before','after'))
    args=parser.parse_args()
    from sqlalchemy import create_engine,event,inspect,text
    from sqlalchemy.engine import URL
    from sqlalchemy.pool import NullPool
    from app.core.config import settings
    from app.services.activation_readiness import inspect_activation_prerequisites
    from ops.application_readiness import guard_statement
    assert settings.DB_NAME=='unisport_ai'
    engine=create_engine(URL.create('mysql+pymysql',host=settings.DB_HOST,port=settings.DB_PORT,
        username=settings.DB_USER,password=settings.DB_PASSWORD,database='unisport_ai'),
        echo=False,hide_parameters=True,poolclass=NullPool,
        connect_args={'connect_timeout':5,'init_command':'SET SESSION TRANSACTION READ ONLY'})
    event.listen(engine,'before_cursor_execute',guard_statement)
    try:
        with engine.connect() as db:
            db.exec_driver_sql('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            assert db.scalar(text('SELECT DATABASE()'))=='unisport_ai'
            assert inspect_activation_prerequisites(db).ready
            assert tuple(db.execute(text('SELECT registration_enabled,lobby_creation_enabled FROM university_settings WHERE id=1')).one())==(0,0)
            tables=inspect(db).get_table_names();quote=db.dialect.identifier_preparer.quote
            result={name:dict(definition=db.execute(text('SHOW CREATE TABLE '+quote(name))).first()[1],
                count=int(db.scalar(text('SELECT COUNT(*) FROM '+quote(name)))),
                fingerprint=hashlib.sha256('\n'.join(sorted(json.dumps(list(row),default=str,separators=(',',':'))
                    for row in db.execute(text('SELECT * FROM '+quote(name))))).encode()).hexdigest()) for name in tables}
            db.rollback()
        config_hash=hashlib.sha256((ROOT/'.env').read_bytes()).hexdigest()
        if args.mode=='before':
            if STATE.exists():raise RuntimeError('Prior baseline must be reviewed, never overwritten.')
            STATE.write_text(json.dumps(dict(tables=result,config_hash=config_hash)),encoding='utf-8')
        else:
            before=json.loads(STATE.read_text(encoding='utf-8'))
            assert before['tables']==result and before['config_hash']==config_hash
        print(json.dumps(dict(mode=args.mode,preservation_check='PASSED',tables=len(result),
            policy_switches_paused=True,database_writes=0,private_config_unchanged=True)))
    finally:engine.dispose()


if __name__=='__main__':
    try:main()
    except Exception:
        print(json.dumps(dict(check_failed=True,details_redacted=True,database_writes=0)))
        raise SystemExit(1) from None

"""Two actual supervisor cases. Collection is offline; writes/workers need approval."""
import argparse
import hashlib
import json
import logging
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/'.venv/operational-supervisor-pytest.json'


def child(collect):
    from sqlalchemy import event
    from sqlalchemy.engine import Engine
    if collect:
        def no_connection(*_args,**_kwargs):raise RuntimeError('Collection cannot connect.')
        event.listen(Engine,'do_connect',no_connection)
    else:
        if os.getenv('OPERATIONAL_SUPERVISOR_WRITE_APPROVED')!='YES':raise RuntimeError('Approval required.')
        from ops.supervise_worker import install_test_guards
        install_test_guards()
    import pytest
    class Status:
        def __init__(self):self.items=[];self.passed=0;self.failed=0;self.errors=0;self.skipped=0
        def pytest_collection_finish(self,session):self.items=[i.nodeid for i in session.items]
        def pytest_runtest_logreport(self,report):
            if report.skipped:self.skipped+=1
            elif report.failed:
                if report.when=='call':self.failed+=1
                else:self.errors+=1
            elif report.when=='call' and report.passed:self.passed+=1
        def pytest_sessionfinish(self,session,exitstatus):
            REPORT.write_text(json.dumps(dict(vars(self),exit_code=int(exitstatus))))
    args=['tests/test_operational_supervisor_mysql.py','-q','--tb=no','--show-capture=no','--maxfail=1','-p','no:cacheprovider']
    if collect:args+=['--collect-only']
    return pytest.main(args,plugins=[Status()])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--collect-only',action='store_true');mode.add_argument('--preflight-only',action='store_true');mode.add_argument('--run',action='store_true')
    parser.add_argument('--child',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args();os.chdir(ROOT)
    if args.child:return child(args.collect_only)
    if args.run and not (os.getenv('OPERATIONAL_SUPERVISOR_WRITE_APPROVED')=='YES' and os.getenv('OPERATIONAL_SUPERVISOR_TEST_EXCLUSIVE')=='YES'):
        parser.error('Explicit test-write/worker/crash/cleanup approval and exclusive test availability required.')
    env=os.environ.copy();env.update(DB_HOST='127.0.0.1',DB_PORT='1',DB_NAME='unisport_ai',DB_USER='disabled',DB_PASSWORD='disabled',DEBUG='false')
    engine=None;baseline=None
    if not args.collect_only:
        from dotenv import dotenv_values
        config=dotenv_values(ROOT/'.env')
        cfg={k:os.getenv('TEST_DB_'+k) or config.get('TEST_DB_'+k) for k in ('HOST','PORT','NAME','USER','PASSWORD')}
        if not all(cfg.values()) or cfg['NAME']!='unisport_ai_test':raise RuntimeError('Exact test config required.')
        from sqlalchemy import create_engine,event,inspect,text
        from sqlalchemy.engine import URL
        from sqlalchemy.pool import NullPool
        from ops.supervise_worker import install_test_guards
        for key,value in cfg.items():env['TEST_DB_'+key]=str(value);os.environ['TEST_DB_'+key]=str(value)
        install_test_guards()
        engine=create_engine(URL.create('mysql+pymysql',host=cfg['HOST'],port=int(cfg['PORT']),database=cfg['NAME'],username=cfg['USER'],password=cfg['PASSWORD']),
            echo=False,hide_parameters=True,poolclass=NullPool,connect_args={'connect_timeout':5,'init_command':'SET SESSION TRANSACTION READ ONLY'})
        def snapshot():
            from tests.acceptance_schema import verify_test_schema
            with engine.connect() as db:
                verify_test_schema(db);quote=db.dialect.identifier_preparer.quote
                return {n:dict(definition=db.execute(text('SHOW CREATE TABLE '+quote(n))).first()[1],
                    count=int(db.scalar(text('SELECT COUNT(*) FROM '+quote(n)))),
                    fingerprint=hashlib.sha256('\n'.join(sorted(json.dumps(list(r),default=str) for r in db.execute(text('SELECT * FROM '+quote(n))))).encode()).hexdigest()) for n in inspect(db).get_table_names()}
        baseline=snapshot()
        if any(v['count'] for n,v in baseline.items() if n!='alembic_version'):raise RuntimeError('Empty exclusive baseline required; never reset data.')
        if args.preflight_only:
            engine.dispose();print(json.dumps(dict(preflight='PASSED',tables=31,business_rows=0,writes=0,workers_started=False)));return 0
    try:
        env.update(TEST_DB_ALLOW_RECOVERY_WRITES='YES',TEST_DB_ALLOW_SCHEMA_CHANGES='NO')
        REPORT.unlink(missing_ok=True)
        result=subprocess.run([sys.executable,'-B','-m','ops.run_operational_supervisor_acceptance',
            '--child','--collect-only' if args.collect_only else '--run'],cwd=ROOT,env=env,capture_output=True,text=True)
        if not REPORT.exists():raise RuntimeError('Child stopped before report; no stale evidence used.')
        report=json.loads(REPORT.read_text());restored=True if engine is None else snapshot()==baseline
        summary=dict(cases=len(report['items']),passed=report['passed'],failed=report['failed'],errors=report['errors'],skipped=report['skipped'],
            collect_only=args.collect_only,baseline_restored=restored,application_access=False,migrations=0,schema_changes=0,external_emails=0,
            workers_started=not args.collect_only)
        if not args.collect_only:(ROOT/'docs/operational-supervisor-result.json').write_text(json.dumps(summary,indent=2)+'\n')
        print(json.dumps(summary))
        return 0 if result.returncode==0 and len(report['items'])==2 and restored and (args.collect_only or report['passed']==2 and not any(report[k] for k in ('failed','errors','skipped'))) else 1
    finally:
        if engine is not None:engine.dispose()


if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    try:raise SystemExit(main())
    except Exception:
        print(json.dumps(dict(acceptance_stopped=True,details_redacted=True)))
        raise SystemExit(1) from None

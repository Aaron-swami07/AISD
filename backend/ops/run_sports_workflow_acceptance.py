"""Exact operational sports workflow/worker acceptance; collection/preflight are non-writing.

--run requires explicit fixture approval and exclusive unisport_ai_test. Overlay
is process-local only. Never applies the patch to application source or starts a
network API server. Real test-only supervisors/workers run after separate approval.
No migration, schema reset, application connection or external email.
This stage exercises positive HTTP flows/races with real proposed worker receipts.
"""
import argparse
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import unittest
import traceback

ROOT=Path(__file__).resolve().parents[1]


class SafeResult(unittest.TestResult):
    def location(self,err):
        # Only allowlisted source locations; no exception text, locals or source lines.
        return [{'file':Path(frame.filename).name,'line':frame.lineno,'function':frame.name}
            for frame in traceback.extract_tb(err[2]) if Path(frame.filename).name in
            {'local_activation_cases.py','auth_service.py','local_console.py','sports_workflow_cases.py','sports_regression_cases.py','sports_mysql_cases.py','inspection_mysql_cases.py','deployment_scope.py','prospective_sports.py','worker_readiness.py'}]
    def addError(self,test,err):self.errors.append((test.id(),type(err[1]).__name__,self.location(err)));self.stop()
    def addFailure(self,test,err):self.failures.append((test.id(),type(err[1]).__name__,self.location(err),getattr(test,'safe_http_failure',None)));self.stop()


def main(*,suite_factory=None,report_name='sports-workflow-result.json',expected_count=9,approval_prefix='SPORTS_WORKFLOW',source_provider=None,overlay_provider=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--collect-only',action='store_true');mode.add_argument('--preflight-only',action='store_true');mode.add_argument('--run',action='store_true')
    args=parser.parse_args()
    from ops.prospective_sports import verified_sources,load_overlay
    if source_provider is not None:verified_sources=source_provider
    if overlay_provider is not None:load_overlay=overlay_provider
    sources=verified_sources()
    from ops import sports_workflow_cases as cases
    from ops import inspection_mysql_cases as fixtures
    suite=suite_factory() if suite_factory else unittest.defaultTestLoader.loadTestsFromTestCase(cases.SportsWorkflowCases)
    if args.collect_only:
        print(json.dumps({'prepared_cases':suite.countTestCases(),'exact_source_overlay_validated':True,'prospective_files':len(sources),'database_connections':0,'fixtures_executed':0}));return 0
    if args.run and any(os.getenv(approval_prefix+'_'+suffix)!='YES' for suffix in ('WRITE_APPROVED','TEST_EXCLUSIVE','WORKERS_APPROVED')):
        parser.error('Explicit fixture-write/worker/restart approval and exclusive test availability required.')
    from dotenv import dotenv_values
    cfg_values=dotenv_values(ROOT/'.env')
    cfg={key:os.getenv('TEST_DB_'+key) or cfg_values.get('TEST_DB_'+key) for key in ('HOST','PORT','NAME','USER','PASSWORD')}
    if not all(cfg.values()) or cfg['NAME']!='unisport_ai_test':raise RuntimeError('Exact separate test config required.')
    from sqlalchemy import create_engine,event,inspect,text
    from sqlalchemy.engine import Engine,URL
    from sqlalchemy.pool import NullPool
    def endpoint_guard(_dialect,_record,_args,params):
        if (params.get('host'),int(params.get('port',3306)),params.get('database'))!=(cfg['HOST'],int(cfg['PORT']),'unisport_ai_test'):
            raise RuntimeError('Application/non-test connection forbidden.')
    def sql_guard(_conn,_cursor,sql,_params,_context,_many):
        if re.match(r'^\s*(CREATE|ALTER|DROP|TRUNCATE|GRANT|REVOKE|USE)\b',sql,re.I):raise RuntimeError('Schema/permission changes forbidden.')
        if re.search(r'`?unisport_ai`?\s*\.',sql,re.I):raise RuntimeError('Cross-application SQL forbidden.')
        if not args.run and not re.match(r'^\s*(SELECT|SHOW|DESCRIBE|SET)\b',sql,re.I):raise RuntimeError('Preflight is read-only.')
    event.listen(Engine,'do_connect',endpoint_guard);event.listen(Engine,'before_cursor_execute',sql_guard)
    # Apply TEST_DB values only to this test process BEFORE importing Settings or
    # any prospective modules. Existing .env and both source trees stay untouched.
    for key,value in cfg.items():os.environ['DB_'+key]=str(value)
    os.environ.update(APP_ENV='test',EMAIL_DELIVERY_MODE='console',DEBUG='false')
    import smtplib
    previous=(smtplib.SMTP,smtplib.SMTP_SSL)
    def no_email(*_args,**_kwargs):raise RuntimeError('SMTP forbidden.')
    smtplib.SMTP=smtplib.SMTP_SSL=no_email
    engine=create_engine(URL.create('mysql+pymysql',host=cfg['HOST'],port=int(cfg['PORT']),database='unisport_ai_test',
        username=cfg['USER'],password=cfg['PASSWORD']),echo=False,hide_parameters=True,poolclass=NullPool,
        connect_args={'connect_timeout':5,'read_timeout':30,'write_timeout':30})
    def snapshot():
        from tests.acceptance_schema import verify_test_schema
        with engine.connect() as conn:
            conn.exec_driver_sql('SET SESSION TRANSACTION READ ONLY');verify_test_schema(conn)
            quote=conn.dialect.identifier_preparer.quote;names=inspect(conn).get_table_names()
            definitions={n:conn.execute(text('SHOW CREATE TABLE '+quote(n))).first()[1] for n in names}
            counts={n:int(conn.scalar(text('SELECT COUNT(*) FROM '+quote(n)))) for n in names}
            # Hash sorted rows in memory too: denied reads must not mutate fields
            # while leaving counts unchanged. Never emit data or hashes.
            rows={n:hashlib.sha256('\n'.join(sorted(json.dumps(list(r),default=str,separators=(',',':')) for r in conn.execute(text('SELECT * FROM '+quote(n))))).encode()).hexdigest() for n in names}
            conn.rollback();return definitions,counts,rows
    try:
        baseline=snapshot()
        if any(v for n,v in baseline[1].items() if n!='alembic_version'):raise RuntimeError('Empty exclusive baseline required; never reset existing records.')
        if args.preflight_only:
            print(json.dumps({'preflight':'passed','database':'unisport_ai_test','revision':'f80801000001','tables':31,'business_rows':0,'source_overlay_verified':True,'fixture_writes':0,'application_access':False}));return 0
        from ops.initialize_staff_catalog import protect_private_parent
        protect_private_parent()
        with load_overlay():
            fixtures.ENGINE=engine;fixtures.BASELINE=baseline;fixtures.SNAPSHOT=snapshot;fixtures.AUTHORIZED=True
            result=SafeResult();suite.run(result)
            from app.services.restrictions import waiver_diagnostics
            restored=snapshot()==baseline
            report=dict(tests_run=result.testsRun,errors=result.errors,failures=result.failures,skips=len(result.skipped),baseline_restored=restored,waiver_database_diagnostics=waiver_diagnostics(),
                prospective_source_sha256=hashlib.sha256(json.dumps(sources,sort_keys=True).encode()).hexdigest(),
                exact_patch_sha256=hashlib.sha256((ROOT/'ops/sports-activation.review.patch').read_bytes()).hexdigest(),
                normalized_patch_sha256=hashlib.sha256((ROOT/'ops/sports-activation.review.patch').read_text(encoding='utf-8').encode()).hexdigest(),
                application_access=False,source_patch_applied=False,migrations=0,schema_changes=0,workers_started=True,external_emails=0,
                application_activation=False,transport='IN_PROCESS_HTTP_ACTUAL_PROSPECTIVE_APP')
            (ROOT/'docs'/report_name).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
            print(json.dumps(report,indent=2))
            return 0 if result.wasSuccessful() and result.testsRun==expected_count and not result.skipped and restored else 1
    finally:
        fixtures.AUTHORIZED=False;engine.dispose()
        event.remove(Engine,'do_connect',endpoint_guard);event.remove(Engine,'before_cursor_execute',sql_guard)
        smtplib.SMTP,smtplib.SMTP_SSL=previous


if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    try:raise SystemExit(main())
    except Exception:
        print(json.dumps({'acceptance_stopped':True,'details_redacted':True,'automatic_retry_permitted':False}))
        raise SystemExit(1) from None

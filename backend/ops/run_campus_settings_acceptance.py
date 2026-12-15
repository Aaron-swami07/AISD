"""Collect offline, preflight read-only, or run eight owner-approved campus-settings MySQL cases.

--run requires CAMPUS_SETTINGS_MYSQL_WRITE_APPROVED=YES and
CAMPUS_SETTINGS_TEST_DB_EXCLUSIVE=YES after explicit approval. No DDL or app DB access.
"""
import argparse
import json
import os
from pathlib import Path
import re
import unittest

ROOT=Path(__file__).resolve().parents[1]


class SafeResult(unittest.TestResult):
    def addError(self,test,err):
        self.errors.append((test.id(),type(err[1]).__name__));self.stop()
    def addFailure(self,test,err):
        self.failures.append((test.id(),type(err[1]).__name__));self.stop()
    def addSubTest(self,test,subtest,err):
        if err is not None:self.addFailure(test,err)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--collect-only',action='store_true')
    mode.add_argument('--preflight-only',action='store_true')
    mode.add_argument('--run',action='store_true')
    args=parser.parse_args()
    from ops import campus_settings_mysql_cases as cases
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(cases.CampusSettingsMySQLCases)
    if args.collect_only:
        print(json.dumps({'prepared_mysql_cases':suite.countTestCases(),'database_connections':0,'tests_executed':0}));return 0
    if args.run and (os.getenv('CAMPUS_SETTINGS_MYSQL_WRITE_APPROVED')!='YES' or os.getenv('CAMPUS_SETTINGS_TEST_DB_EXCLUSIVE')!='YES'):
        parser.error('Explicit owner write approval and exclusive test availability are required.')
    from dotenv import dotenv_values
    from sqlalchemy import create_engine,event,inspect,text
    from sqlalchemy.engine import Engine,URL
    from sqlalchemy.pool import NullPool
    from tests.acceptance_schema import verify_test_schema
    values=dotenv_values(ROOT/'.env')
    config={key:os.getenv('TEST_DB_'+key) or values.get('TEST_DB_'+key) for key in ('HOST','PORT','NAME','USER','PASSWORD')}
    if not all(config.values()) or config['NAME']!='unisport_ai_test':raise RuntimeError('Exact separate test configuration required.')
    def endpoint_guard(_dialect,_record,_args,params):
        if (params.get('host'),int(params.get('port',3306)),params.get('database'))!=(config['HOST'],int(config['PORT']),'unisport_ai_test'):
            raise RuntimeError('Non-test database connection rejected before connect.')
    def statement_guard(_conn,_cursor,statement,_params,_context,_many):
        sql=statement.strip()
        if re.match(r'^(CREATE|ALTER|DROP|TRUNCATE|USE|GRANT|REVOKE)\b',sql,re.I):raise RuntimeError('DDL or database switching forbidden.')
        if re.search(r'`?unisport_ai`?\s*\.',sql,re.I):raise RuntimeError('Cross-database SQL forbidden.')
        if not args.run and not re.match(r'^(SELECT|SHOW|DESCRIBE|SET)\b',sql,re.I):raise RuntimeError('Read-only preflight mutation forbidden.')
    event.listen(Engine,'do_connect',endpoint_guard)
    event.listen(Engine,'before_cursor_execute',statement_guard)
    engine=create_engine(URL.create('mysql+pymysql',host=config['HOST'],port=int(config['PORT']),database='unisport_ai_test',
        username=config['USER'],password=config['PASSWORD']),echo=False,hide_parameters=True,poolclass=NullPool,
        connect_args={'connect_timeout':5,'read_timeout':30,'write_timeout':30})
    import smtplib
    previous_smtp=(smtplib.SMTP,smtplib.SMTP_SSL)
    def no_email(*_args,**_kwargs):raise RuntimeError('SMTP prohibited during acceptance.')
    smtplib.SMTP=smtplib.SMTP_SSL=no_email
    def snapshot():
        with engine.connect() as connection:
            connection.exec_driver_sql('SET SESSION TRANSACTION READ ONLY')
            verify_test_schema(connection)
            names=inspect(connection).get_table_names()
            quote=connection.dialect.identifier_preparer.quote
            definitions={name:connection.execute(text('SHOW CREATE TABLE '+quote(name))).first()[1] for name in names}
            counts={name:int(connection.scalar(text('SELECT COUNT(*) FROM '+quote(name)))) for name in names}
            connection.rollback()
            return definitions,counts
    try:
        baseline=snapshot()
        if any(count for table,count in baseline[1].items() if table!='alembic_version'):
            raise RuntimeError('Empty exclusive test baseline required; no records will be reset.')
        if args.preflight_only:
            print(json.dumps({'read_only_preflight':'passed','database':'unisport_ai_test','revision':'f80801000001',
                'tables':31,'non_version_rows':0,'schema_matches_models':True,'tests_executed':0,'database_writes':0}));return 0
        from ops.initialize_staff_catalog import protect_private_parent
        protect_private_parent()
        cases.ENGINE=engine;cases.BASELINE=baseline;cases.SNAPSHOT=snapshot;cases.AUTHORIZED=True
        result=SafeResult();suite.run(result)
        restored=snapshot()==baseline
        report=dict(tests_run=result.testsRun,errors=result.errors,failures=result.failures,skips=len(result.skipped),
            baseline_restored=restored,application_database_access=False,migrations=0,schema_changes=0,emails=0,activation=False)
        (ROOT/'docs/campus-settings-mysql-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,indent=2))
        return 0 if result.wasSuccessful() and result.testsRun==8 and not result.skipped and restored else 1
    finally:
        cases.AUTHORIZED=False
        engine.dispose()
        event.remove(Engine,'do_connect',endpoint_guard)
        event.remove(Engine,'before_cursor_execute',statement_guard)
        smtplib.SMTP,smtplib.SMTP_SSL=previous_smtp


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({'acceptance_failed':True,'error_category':type(exc).__name__,'details_redacted':True}))
        raise SystemExit(1) from None

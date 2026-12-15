"""Apply only the three explicitly approved application revisions in maintenance.

Requires --apply with owner approval. Never initializes records, starts workers,
activates APIs, sends emails, downgrades or touches the test database. Stop on any
backup/schema/data mismatch. No automatic retries after partially applied DDL.
"""
import argparse
import ast
from datetime import datetime,timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
REVISIONS=('d60601000001','e70701000001','f80801000001')
NEW_TABLES={'notifications','notification_deliveries','attendance_checkins','no_show_reports',
            'no_show_statements','no_show_responses','no_show_decisions',
            'university_settings','administrative_audit_events'}
STAGE='arguments'


def guard_sql(_conn,_cursor,statement,_params,_context,_many):
    sql=statement.strip()
    if re.match(r'^(SELECT|SHOW|DESCRIBE|SET)\b',sql,re.I):return
    if re.match(r'^UPDATE\s+`?alembic_version`?\s+SET\b',sql,re.I):return
    match=re.match(r'^CREATE TABLE\s+`?(\w+)`?\s*\(',sql,re.I)
    if match and match.group(1) in NEW_TABLES:return
    if re.match(r'^ALTER TABLE\s+`?games`?\s+ADD\b',sql,re.I):return
    if re.match(r'^CREATE INDEX\s+\w+\s+ON\s+`?(\w+)`?\s*\(',sql,re.I):
        table=re.match(r'^CREATE INDEX\s+\w+\s+ON\s+`?(\w+)`?',sql,re.I).group(1)
        if table in NEW_TABLES|{'games'}:return
    raise RuntimeError('Unapproved application SQL mutation rejected.')


def main():
    global STAGE
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true',help='Requires explicit approval for unisport_ai migrations')
    args=parser.parse_args()
    if not args.apply:parser.error('No database accessed. Explicit --apply and owner approval required.')
    from app.core.config import settings
    from ops.backup_application import DUMP,option_value
    from ops.rehearse_recovery import snapshot
    from sqlalchemy import create_engine,event,text
    from sqlalchemy.engine import Engine,URL
    from sqlalchemy.pool import NullPool
    from alembic import command
    from alembic.config import Config
    from ops.application_readiness import audit
    if settings.DB_NAME!='unisport_ai':raise RuntimeError('Exact application database required.')
    STAGE='backup_and_rehearsal'
    recovery=json.loads((ROOT/'docs/recovery-rehearsal-result.json').read_text(encoding='utf-8'))
    assert recovery['status']=='passed' and recovery['clean_shutdown']
    manifests=list((ROOT/'.local-ops/backups').glob('*.manifest.json'))
    assert len(manifests)==1
    manifest=json.loads(manifests[0].read_text(encoding='utf-8'))
    backup=manifests[0].parent/manifest['file']
    assert backup.parent==manifests[0].parent and not backup.is_symlink()
    original_dump=backup.read_bytes()
    assert hashlib.sha256(original_dump).hexdigest()==manifest['sha256']==recovery['backup_sha256']
    baseline=json.loads((ROOT/'docs/application-readiness-audit.json').read_text(encoding='utf-8'))
    STAGE='source_preview_comparison'
    config=Config()
    config.set_main_option('script_location',str(ROOT/'alembic'))
    preview=io.StringIO()
    config.output_buffer=preview
    command.upgrade(config,'cf0501000001:f80801000001',sql=True)
    reviewed=(ROOT/'ops/migration-preview-cf0501000001-f80801000001.sql').read_text(encoding='utf-8')
    assert preview.getvalue().strip()==reviewed[reviewed.index('-- Running upgrade'):].strip()
    config.output_buffer=None
    # Reject connections to a different endpoint or database, including the test DB.
    def guard_connect(_dialect,_record,_args,params):
        if (params.get('host'),int(params.get('port',3306)),params.get('database')) != (settings.DB_HOST,settings.DB_PORT,'unisport_ai'):
            raise RuntimeError('Non-application endpoint forbidden in this operation.')
    event.listen(Engine,'do_connect',guard_connect)
    event.listen(Engine,'before_cursor_execute',guard_sql)
    import smtplib
    def no_email(*_args,**_kwargs):raise RuntimeError('Email is forbidden during migration.')
    smtplib.SMTP=smtplib.SMTP_SSL=no_email
    url=URL.create('mysql+pymysql',host=settings.DB_HOST,port=settings.DB_PORT,
                   username=settings.DB_USER,password=settings.DB_PASSWORD,database='unisport_ai')
    engine=create_engine(url,echo=False,hide_parameters=True,poolclass=NullPool,
                         connect_args={'connect_timeout':5,'read_timeout':30,'write_timeout':30})
    lock_connection=None
    credential=ROOT/'.local-ops/backups'/('migration-preflight-'+uuid4().hex+'.cnf')
    applied=[]
    try:
        STAGE='maintenance_connections'
        lock_connection=engine.connect()
        assert lock_connection.scalar(text('SELECT DATABASE()'))=='unisport_ai'
        assert lock_connection.scalar(text("SELECT GET_LOCK('unisport_ai:approved-schema-migration',0)"))==1
        others=lock_connection.scalar(text("SELECT COUNT(*) FROM information_schema.PROCESSLIST WHERE DB='unisport_ai' AND ID<>CONNECTION_ID()"))
        assert others==0,'Application connections remain; stop for maintenance.'
        STAGE='read_only_preflight'
        with engine.connect() as connection:
            connection.exec_driver_sql('SET SESSION TRANSACTION READ ONLY')
            current=audit(connection)
            connection.rollback()
        assert current['schema_fingerprint']==baseline['schema_fingerprint']
        assert current['row_counts']==baseline['row_counts']
        assert current['applied_revisions']==['cf0501000001']
        assert current['pending_revisions']==list(REVISIONS)
        STAGE='private_file_acl'
        ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0'
        env=os.environ.copy();env['PSModulePath']=str(ps/'Modules')
        result=subprocess.run([str(ps/'powershell.exe'),'-NoProfile','-NonInteractive','-File',str(ROOT/'ops/protect_backup_directory.ps1')],
                              env=env,capture_output=True,timeout=30)
        assert result.returncode==0 and result.stdout.strip()==b'PRIVATE_BACKUP_ACL_VERIFIED'
        STAGE='exact_backup_data_comparison'
        with credential.open('x',encoding='utf-8') as stream:
            stream.write('[client]\n')
            for key,value in dict(host=settings.DB_HOST,port=settings.DB_PORT,user=settings.DB_USER,password=settings.DB_PASSWORD).items():
                stream.write(key+'='+option_value(value)+'\n')
        for key in ('MYSQL_PWD','MYSQL_HOST','MYSQL_TCP_PORT','MYSQL_UNIX_PORT','MYSQL_HOME','MYSQL_TEST_LOGIN_FILE'):env.pop(key,None)
        env['MYSQL_TEST_LOGIN_FILE']=str(credential.parent/('absent-'+uuid4().hex))
        exported=subprocess.run([str(DUMP),'--defaults-file='+str(credential),'--single-transaction','--quick','--skip-lock-tables',
            '--no-tablespaces','--set-gtid-purged=OFF','--default-character-set=utf8mb4','--hex-blob',
            '--no-create-info','--skip-triggers','--databases','unisport_ai'],env=env,capture_output=True,timeout=60)
        credential.unlink()
        assert exported.returncode==0
        def inserts(data):return sorted(line for line in data.splitlines() if line.startswith(b'INSERT INTO '))
        assert inserts(original_dump)==inserts(exported.stdout),'Current record contents differ from backup; stop.'
        key=secrets.token_bytes(32)
        with engine.connect() as connection:
            columns,before,counts=snapshot(connection,key=key)
        STAGE='approved_application_migrations'
        for revision in REVISIONS:
            command.upgrade(config,revision)
            applied.append(revision)
            with engine.connect() as connection:
                assert connection.scalar(text('SELECT version_num FROM alembic_version'))==revision
                _,after,after_counts=snapshot(connection,columns,key)
                assert before==after and counts==after_counts,'Original business records changed; stop.'
        STAGE='post_migration_read_only_verification'
        from app.worker import verify_worker_schema
        with engine.connect() as connection:
            connection.exec_driver_sql('SET SESSION TRANSACTION READ ONLY')
            post=audit(connection)
            verify_worker_schema(connection)
            connection.rollback()
        assert post['table_count']==31 and not post['model_difference_counts']
        assert sum(post['foreign_key_orphan_counts'].values())==0
        assert not post['unenforced_check_constraints']
        assert all(post['row_counts'][name]==0 for name in NEW_TABLES)
        for name in ('restrictions','attendance','administration'):
            tree=ast.parse((ROOT/'app/services'/f'{name}.py').read_text(encoding='utf-8-sig'))
            gate=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='require_activation')
            assert any(isinstance(n,ast.Raise) for n in gate.body)
        report=dict(status='passed',database='unisport_ai',starting_revision='cf0501000001',
            applied_revisions=applied,final_revision='f80801000001',tables=31,
            preserved_business_rows=sum(counts.values()),backup_contents_matched_before_apply=True,
            per_revision_record_fingerprints_match=True,model_schema_parity=True,foreign_key_orphans=0,
            test_database_access=False,initialization_performed=False,api_activation=False,
            worker_started=False,emails_sent=0,utc_completed=datetime.now(timezone.utc).isoformat())
        (ROOT/'docs/application-migration-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        # The auditor's immutable read-only boundaries describe verification only;
        # this separate result records the three approved migrations.
        (ROOT/'docs/application-post-migration-audit.json').write_text(json.dumps(post,indent=2,sort_keys=True,default=str)+'\n',encoding='utf-8')
        print(json.dumps(report,indent=2))
    finally:
        credential.unlink(missing_ok=True)
        if lock_connection is not None:
            lock_connection.execute(text("SELECT RELEASE_LOCK('unisport_ai:approved-schema-migration')"))
            lock_connection.close()
        engine.dispose()


if __name__=='__main__':
    try:main()
    except Exception as exc:
        print(json.dumps({'migration_failed':True,'stage':STAGE,'error_category':type(exc).__name__,
                          'sql_scope_rejection':str(exc)=='Unapproved application SQL mutation rejected.',
                          'details_redacted':True,'automatic_retry_permitted':False}))
        raise SystemExit(1) from None

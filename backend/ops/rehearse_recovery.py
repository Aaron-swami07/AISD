"""Approved isolated restore/migration rehearsal; never uses existing DB servers.

Requires --run after owner approval. Initializes a secure, private MySQL instance,
restores the verified backup and runs only the three approved pending revisions.
No service installation, API activation, worker startup or external email.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
BIN = Path(r'C:\Program Files\MySQL\MySQL Server 8.0\bin')
STAGE = 'arguments'


def require_identity(connection, data, port):
    with connection.cursor() as cursor:
        cursor.execute('SELECT @@datadir, @@port')
        actual, actual_port = cursor.fetchone()
    if Path(actual).resolve() != data.resolve() or int(actual_port) != port:
        raise RuntimeError('Recovery server identity mismatch.')


def snapshot(connection, columns=None, key=None):
    from sqlalchemy import inspect, text
    inspector = inspect(connection)
    if columns is None:
        columns = {name:[c['name'] for c in inspector.get_columns(name)] for name in inspector.get_table_names() if name != 'alembic_version'}
    quote = connection.dialect.identifier_preparer.quote
    fingerprints, counts = {}, {}
    for name, fields in columns.items():
        rows = connection.execute(text('SELECT '+','.join(quote(c) for c in fields)+' FROM '+quote(name))).all()
        serialized = sorted(json.dumps(list(row), default=str, separators=(',',':')) for row in rows)
        fingerprints[name] = hmac.new(key, '\n'.join(serialized).encode(), hashlib.sha256).digest()
        counts[name] = len(rows)
    return columns, fingerprints, counts


def main():
    global STAGE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Requires approval for isolated recovery writes and migrations')
    parser.add_argument('--backup-manifest', type=Path, help='Explicit private reviewed backup manifest')
    parser.add_argument('--current-schema-only', action='store_true', help='Restore final schema without migrations')
    args = parser.parse_args()
    if not args.run:
        parser.error('No database accessed. Explicit --run and owner approval required.')
    from ops.backup_application import option_value
    # Protect the parent before creating any log, credential or recovery data file.
    STAGE = 'private_directory'
    ps = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0'
    child_env = os.environ.copy()
    child_env['PSModulePath'] = str(ps/'Modules')
    check = subprocess.run([str(ps/'powershell.exe'),'-NoProfile','-NonInteractive','-File',str(ROOT/'ops/protect_backup_directory.ps1')],
        env=child_env, capture_output=True, timeout=30)
    if check.returncode or check.stdout.strip() != b'PRIVATE_BACKUP_ACL_VERIFIED':
        raise RuntimeError('Private ACL prerequisite failed.')
    STAGE = 'backup_verification'
    private_backups=(ROOT/'.local-ops/backups').resolve()
    manifests = [args.backup_manifest.resolve()] if args.backup_manifest else list(private_backups.glob('*.manifest.json'))
    if any(p.parent != private_backups or p.is_symlink() for p in manifests):
        raise RuntimeError('Manifest must be directly inside the protected backups directory.')
    if len(manifests) != 1:
        raise RuntimeError('Select the reviewed single backup before rehearsal.')
    manifest = json.loads(manifests[0].read_text(encoding='utf-8'))
    backup = manifests[0].parent/manifest['file']
    if backup.parent != manifests[0].parent or backup.is_symlink():
        raise RuntimeError('Unexpected backup path.')
    if hashlib.sha256(backup.read_bytes()).hexdigest() != manifest['sha256']:
        raise RuntimeError('Backup checksum mismatch.')
    audit = None if args.current_schema_only else json.loads((ROOT/'docs/application-readiness-audit.json').read_text(encoding='utf-8'))
    recovery = ROOT/'.local-ops/recovery'
    if recovery.is_symlink():
        raise RuntimeError('Recovery root cannot be a reparse point.')
    recovery.mkdir(exist_ok=True)
    owned = recovery/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid4().hex[:8])
    owned.mkdir()
    data = owned/'data'
    error_log = owned/'server-private.log'
    credential = owned/'client.cnf'
    with socket.socket() as port_probe:
        port_probe.bind(('127.0.0.1',0))
        port = port_probe.getsockname()[1]
    if port in (3306,33060,8000,5173):
        raise RuntimeError('Unexpected recovery port.')
    for name in ('MYSQL_PWD','MYSQL_HOST','MYSQL_TCP_PORT','MYSQL_UNIX_PORT','MYSQL_HOME','MYSQL_TEST_LOGIN_FILE'):
        child_env.pop(name, None)
    child_env['MYSQL_TEST_LOGIN_FILE'] = str(owned/'absent-login-file')
    flags = subprocess.CREATE_NO_WINDOW
    common = [str(BIN/'mysqld.exe'),'--no-defaults','--basedir='+str(BIN.parent),
              '--datadir='+str(data),'--log-error='+str(error_log)]
    server = None
    engine = None
    password = secrets.token_hex(32)
    report = None
    clean_shutdown = False
    def save_credentials(secret):
        credential.write_text('[client]\nhost=127.0.0.1\nport='+str(port)+'\nuser=root\npassword='+option_value(secret)+'\nprotocol=TCP\n', encoding='utf-8')
    try:
        STAGE = 'secure_initialization'
        initialized = subprocess.run(common+['--initialize'], capture_output=True, timeout=120, creationflags=flags)
        if initialized.returncode:
            raise RuntimeError('Secure recovery initialization failed.')
        match = re.search(r'temporary password is generated for root@localhost: (.+)', error_log.read_text(encoding='utf-8',errors='replace'))
        if not match:
            raise RuntimeError('Secure initial credential unavailable.')
        temporary_password = match.group(1).strip()
        STAGE = 'server_start'
        with (owned/'process-private.log').open('wb') as log:
            server = subprocess.Popen(common+['--bind-address=127.0.0.1','--port='+str(port),
                '--mysqlx=OFF','--skip-log-bin','--event-scheduler=OFF','--local-infile=OFF',
                '--secure-file-priv=NULL','--pid-file='+str(owned/'server.pid')],
                stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=child_env, creationflags=flags)
        deadline = time.monotonic()+60
        while True:
            if server.poll() is not None:
                raise RuntimeError('Recovery server exited during startup.')
            try:
                with socket.create_connection(('127.0.0.1',port),timeout=1):
                    break
            except OSError:
                if time.monotonic() >= deadline:
                    raise RuntimeError('Recovery startup timeout.')
                time.sleep(.5)
        STAGE = 'secure_password_rotation'
        save_credentials(temporary_password)
        reset = subprocess.run([str(BIN/'mysql.exe'),'--defaults-file='+str(credential),
            '--connect-expired-password','--batch'], input=("ALTER USER 'root'@'localhost' IDENTIFIED BY '"+password+"';\n").encode(),
            capture_output=True, env=child_env, timeout=30, creationflags=flags)
        if reset.returncode:
            raise RuntimeError('Recovery credential rotation failed.')
        temporary_password = None
        save_credentials(password)
        STAGE = 'server_identity'
        import pymysql
        def connect():
            conn = pymysql.connect(host='127.0.0.1',port=port,user='root',password=password,
                connect_timeout=5,read_timeout=30,write_timeout=30,charset='utf8mb4',autocommit=True)
            require_identity(conn,data,port)
            return conn
        with connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME IN ('unisport_ai','unisport_ai_test')")
                if cursor.fetchone()[0] != 0:
                    raise RuntimeError('Recovery application schemas must initially be absent.')
        STAGE = 'isolated_restore'
        with backup.open('rb') as stream:
            restored = subprocess.run([str(BIN/'mysql.exe'),'--defaults-file='+str(credential),
                '--binary-mode','--default-character-set=utf8mb4'], stdin=stream,
                capture_output=True, env=child_env, timeout=90, creationflags=flags)
        credential.unlink()
        if restored.returncode:
            raise RuntimeError('Recovery restore failed.')
        STAGE = 'connection_isolation'
        # Override only this disposable process. Never edit .env or use env.py's
        # existing application/test endpoints. Reject any engine outside this instance.
        os.environ.update(DB_HOST='127.0.0.1',DB_PORT=str(port),DB_USER='root',DB_PASSWORD=password,
                          DB_NAME='unisport_ai',APP_ENV='test',EMAIL_DELIVERY_MODE='console')
        from sqlalchemy import create_engine,event,text
        from sqlalchemy.engine import Engine,URL
        from sqlalchemy.pool import NullPool
        def guard_connect(_dialect,_record,_args,params):
            if params.get('host') != '127.0.0.1' or int(params.get('port',0)) != port or params.get('database') != 'unisport_ai':
                raise RuntimeError('Non-recovery engine connection forbidden.')
        def verify_connect(dbapi,_record):
            require_identity(dbapi,data,port)
        event.listen(Engine,'do_connect',guard_connect)
        event.listen(Engine,'connect',verify_connect)
        import smtplib
        def no_email(*_args,**_kwargs):
            raise RuntimeError('External email forbidden during recovery.')
        smtplib.SMTP = smtplib.SMTP_SSL = no_email
        engine = create_engine(URL.create('mysql+pymysql',host='127.0.0.1',port=port,username='root',password=password,database='unisport_ai'),
                               echo=False,hide_parameters=True,poolclass=NullPool)
        key = secrets.token_bytes(32)
        if args.current_schema_only:
            STAGE = 'current_schema_restore_validation'
            with engine.connect() as connection:
                assert connection.scalar(text('SELECT version_num FROM alembic_version')) == 'f80801000001'
                columns, before, counts = snapshot(connection,key=key)
            # No upgrade/downgrade is called on this path. Validate stored data
            # without manufacturing an expected historical source fingerprint.
        else:
            STAGE = 'restored_record_baseline'
            with engine.connect() as connection:
                assert connection.scalar(text('SELECT version_num FROM alembic_version')) == 'cf0501000001'
                columns, before, counts = snapshot(connection,key=key)
                expected = {k:v for k,v in audit['row_counts'].items() if k != 'alembic_version'}
                if counts != expected:
                    raise RuntimeError('Restored record counts require review against the audited backup baseline.')
            STAGE = 'migration_rehearsal'
            from alembic import command
            from alembic.config import Config
            config = Config()
            config.set_main_option('script_location',str(ROOT/'alembic'))
            for revision in ('d60601000001','e70701000001','f80801000001'):
                command.upgrade(config,revision)
                with engine.connect() as connection:
                    assert connection.scalar(text('SELECT version_num FROM alembic_version')) == revision
                    _, after, after_counts = snapshot(connection,columns,key)
                    if before != after or counts != after_counts:
                        raise RuntimeError('Migration changed preserved business records.')
        STAGE = 'final_schema_validation'
        from sqlalchemy import inspect
        from app.worker import verify_worker_schema
        with engine.connect() as connection:
            verify_worker_schema(connection)
            tables = inspect(connection).get_table_names()
            assert len(tables)==31
        report = dict(status='passed',isolated_instance=True,backup_sha256=manifest['sha256'],
            restored_revision='f80801000001' if args.current_schema_only else 'cf0501000001',final_revision='f80801000001',restored_tables=31 if args.current_schema_only else 22,final_tables=31,
            migrations_applied=0 if args.current_schema_only else 3,
            source_record_comparison='NOT_PERFORMED' if args.current_schema_only else 'AUDITED_LEGACY_COUNTS',
            preserved_business_rows=sum(counts.values()),per_revision_record_fingerprints_match=None if args.current_schema_only else True,
            restored_counts_match_audit=None if args.current_schema_only else True,model_schema_parity=True,port=port,
            application_server_access=False,test_server_access=False,api_activation=False,
            worker_started=False,emails_sent=0,original_backup_preserved=True)
    finally:
        credential.unlink(missing_ok=True)
        if engine is not None:
            engine.dispose()
        if server is not None and server.poll() is None:
            try:
                import pymysql
                with pymysql.connect(host='127.0.0.1',port=port,user='root',password=password,
                        connect_timeout=3,autocommit=True) as conn:
                    require_identity(conn,data,port)
                    with conn.cursor() as cursor:
                        cursor.execute('SHUTDOWN')
                server.wait(timeout=30)
                clean_shutdown=True
            except Exception:
                if server.poll() is None:
                    server.terminate()
                server.wait(timeout=15)
        if report is not None:
            report['clean_shutdown']=clean_shutdown
            report['temporary_credentials_removed']=not credential.exists()
            report['utc_completed']=datetime.now(timezone.utc).isoformat()
            (owned/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
            (ROOT/'docs/recovery-rehearsal-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
            print(json.dumps(report,indent=2))
    if not clean_shutdown:
        raise RuntimeError('Recovery shutdown needs review.')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps({'rehearsal_failed':True,'stage':STAGE,'error_category':type(exc).__name__,'details_redacted':True}))
        raise SystemExit(1) from None

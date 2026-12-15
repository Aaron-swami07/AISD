"""Private application backup export only. Never restores, migrates or starts workers.

Default/help never connects. --export requires explicit owner approval for copying
real records locally. No credentials or database record contents are printed.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
DUMP = Path(r'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe')


def option_value(value):
    value = str(value)
    if '\0' in value:
        raise ValueError('Invalid option value.')
    for old, new in (('\\', '\\\\'), ('"', '\\"'), ('\n', '\\n'), ('\r', '\\r'), ('\t', '\\t')):
        value = value.replace(old, new)
    return '"' + value + '"'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', action='store_true', help='Requires owner approval; private local export only')
    args = parser.parse_args()
    if not args.export:
        parser.error('No export performed. Explicit --export and owner approval required.')
    if os.name != 'nt' or not DUMP.is_file():
        raise RuntimeError('Expected local Windows MySQL backup tool is unavailable.')
    from app.core.config import settings
    if settings.DB_NAME != 'unisport_ai':
        raise RuntimeError('Application backup target must be unisport_ai.')
    # PowerShell 7's inherited module path can prevent Windows PowerShell 5.1
    # from loading its Security module in a Python subprocess.
    acl_env = os.environ.copy()
    windows_ps = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0'
    acl_env['PSModulePath'] = str(windows_ps/'Modules')
    protected = subprocess.run([str(windows_ps/'powershell.exe'), '-NoProfile', '-NonInteractive', '-File',
        str(ROOT/'ops/protect_backup_directory.ps1')], env=acl_env, capture_output=True, text=True, timeout=30)
    if protected.returncode or protected.stdout.strip() != 'PRIVATE_BACKUP_ACL_VERIFIED':
        raise RuntimeError('Private backup ACL setup/verification failed.')
    destination = ROOT/'.local-ops/backups'
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:8]
    option_file = destination / (stamp + '.cnf')
    partial = destination / ('unisport_ai-' + stamp + '.sql.partial')
    completed = partial.with_suffix('')
    manifest = completed.with_suffix('.manifest.json')
    ignore = subprocess.run(['git', 'check-ignore', str(partial)], cwd=ROOT,
                            capture_output=True, text=True, timeout=10)
    if ignore.returncode != 0:
        raise RuntimeError('Backup destination must be ignored by Git.')
    # No inherited login-path/default option files or MYSQL_PWD are trusted.
    child_env = {k:v for k,v in os.environ.items() if k not in ('MYSQL_PWD','MYSQL_HOST','MYSQL_TCP_PORT','MYSQL_UNIX_PORT','MYSQL_HOME','MYSQL_TEST_LOGIN_FILE')}
    child_env['MYSQL_TEST_LOGIN_FILE'] = str(destination / ('absent-login-' + uuid4().hex))
    try:
        with option_file.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write('[client]\n')
            for key, value in dict(host=settings.DB_HOST, port=settings.DB_PORT,
                                   user=settings.DB_USER, password=settings.DB_PASSWORD).items():
                stream.write(key + '=' + option_value(value) + '\n')
        command = [str(DUMP), '--defaults-file='+str(option_file), '--single-transaction',
            '--quick', '--skip-lock-tables', '--no-tablespaces', '--set-gtid-purged=OFF',
            '--default-character-set=utf8mb4', '--hex-blob', '--routines', '--events',
            '--triggers', '--databases', 'unisport_ai', '--result-file='+str(partial)]
        result = subprocess.run(command, env=child_env, capture_output=True, timeout=120)
        if result.returncode:
            # Raw stderr may contain account/endpoint or SQL details; never emit it.
            codes = sorted(set(re.findall(rb'\b(?:Error|error):?\s*(\d{3,5})\b', result.stderr)))
            print(json.dumps({'export_failed':True, 'exit_code':result.returncode,
                              'mysql_error_codes':[c.decode('ascii') for c in codes]}))
            return 1
        data = partial.read_bytes()
        # This verifies export structure/completion, not a successful restore.
        if not data or b'-- Dump completed on ' not in data:
            raise RuntimeError('Backup completion marker is absent.')
        tables = re.findall(rb'^CREATE TABLE `([^`]+)`', data, re.M)
        if b'users' not in tables or b'alembic_version' not in tables:
            raise RuntimeError('Backup required table definitions are absent.')
        record = dict(database='unisport_ai', utc_export=stamp, file=completed.name,
            bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), tables=len(tables),
            private_acl_verified=True, export_exit_code=0, restore_tested=False,
            migrations_applied=0, test_database_access=False, emails_sent=0)
        partial.rename(completed)
        with manifest.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(record, indent=2)+'\n')
        if hashlib.sha256(completed.read_bytes()).hexdigest() != record['sha256']:
            raise RuntimeError('Stored backup checksum mismatch.')
        print(json.dumps(record, indent=2))
        return 0
    finally:
        option_file.unlink(missing_ok=True)
        partial.unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({'export_failed':True,'error_category':type(exc).__name__,'details_redacted':True}))
        raise SystemExit(1) from None

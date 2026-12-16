"""Dormant application worker supervisor. Default only prints a plan.

No service installation. --run requires explicit application-write/start approval.
Delivery is always disabled; both SMTP and simulated SENT delivery are omitted.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / '.local-ops/setup'
STATUS = CONTROL / 'worker-supervisor-status.json'
STOP = CONTROL / 'worker-supervisor.stop'
CHILD_STOP = CONTROL / 'worker-child.stop'
LOG = CONTROL / 'worker-private.log'


def worker_command(since, *, test_database=False):
    cutoff = datetime.fromisoformat(since)
    if cutoff.tzinfo is None: raise ValueError('Timezone-aware bridge cutoff required.')
    # Use the actual interpreter PID on Windows, preserving this virtualenv path.
    executable = getattr(sys, '_base_executable', sys.executable) if os.name == 'nt' else sys.executable
    bootstrap = f'import runpy,sys;sys.path[:]={sys.path!r};'
    if test_database:
        bootstrap += "from ops.supervise_worker import install_test_guards;install_test_guards();"
    bootstrap += "sys.argv=['app.worker']+sys.argv[1:];runpy.run_module('app.worker',run_name='__main__')"
    return [executable, '-u', '-B', '-c', bootstrap, '--allow-writes',
            '--test-database' if test_database else '--allow-application-database', '--since', since,
            '--stop-file', str(CHILD_STOP), '--interval', '5', '--batch-size', '50']


def inspect_status():
    if not STATUS.exists(): return dict(state='NOT_INSTALLED_OR_STARTED')
    value = json.loads(STATUS.read_text(encoding='utf-8'))
    updated = datetime.fromisoformat(value['updated_at'])
    value['status_age_seconds'] = max(0, (datetime.now(timezone.utc) - updated).total_seconds())
    age = value.get('heartbeat_age_seconds')
    value['monitor_alert'] = value['state'] != 'RUNNING' or value['status_age_seconds'] > 30 or age is None or age > 60
    return value


def install_test_guards():
    """Installed in the worker child before app imports; never uses app settings."""
    import smtplib
    from sqlalchemy import event
    from sqlalchemy.engine import Engine
    config={key:os.environ.get('TEST_DB_'+key) for key in ('HOST','PORT','NAME','USER','PASSWORD')}
    if not all(config.values()) or config['NAME']!='unisport_ai_test':
        raise RuntimeError('Exact dedicated test configuration required.')
    def connection_guard(_dialect,_record,_args,params):
        if (params.get('host'),int(params.get('port',3306)),params.get('database') or params.get('db')) != (config['HOST'],int(config['PORT']),'unisport_ai_test'):
            raise RuntimeError('Non-test database connection prohibited.')
    def sql_guard(_conn,_cursor,statement,_params,_context,_many):
        import re
        if re.match(r'^\s*(CREATE|ALTER|DROP|TRUNCATE|RENAME|GRANT|REVOKE|USE)\b',statement,re.I) or re.search(r'`?unisport_ai`?\s*\.',statement,re.I):
            raise RuntimeError('Schema/cross-application SQL prohibited.')
    def no_email(*_args,**_kwargs):raise RuntimeError('External email prohibited.')
    smtplib.SMTP=smtplib.SMTP_SSL=no_email
    event.listen(Engine,'do_connect',connection_guard)
    event.listen(Engine,'before_cursor_execute',sql_guard)


def select_test_control(path):
    global CONTROL,STATUS,STOP,CHILD_STOP,LOG
    base=(ROOT/'.local-ops/setup').resolve();target=Path(path).resolve()
    if target.parent!=base or not target.name.startswith('worker-test-') or target.is_symlink():
        raise RuntimeError('Use a private worker-test-* child directory only.')
    if target.exists() and hasattr(target,'is_junction') and target.is_junction():
        raise RuntimeError('Test control directory cannot be a junction.')
    CONTROL=target;STATUS=target/'status.json';STOP=target/'supervisor.stop'
    CHILD_STOP=target/'worker.stop';LOG=target/'worker-private.log'


def run(since, *, test_database=False):
    flag='WORKER_TEST_START_APPROVED' if test_database else 'WORKER_APPLICATION_START_APPROVED'
    if os.getenv(flag) != 'YES':
        raise RuntimeError('Explicit worker startup and application-write approval required.')
    if test_database:
        install_test_guards()
        if CONTROL.parent.resolve()!=(ROOT/'.local-ops/setup').resolve() or not CONTROL.name.startswith('worker-test-'):
            raise RuntimeError('Isolated private test control directory required.')
    command = worker_command(since,test_database=test_database)
    from ops.initialize_staff_catalog import protect_private_parent
    protect_private_parent()
    CONTROL.mkdir(exist_ok=True)
    # Exclusive local instance lock, held by the open handle; crash releases it.
    import msvcrt
    lock = (CONTROL / 'worker-supervisor.lock').open('a+b')
    lock.seek(0); lock.write(b'0'); lock.flush(); lock.seek(0)
    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    child = None; restarts = 0; forced = False; stop_requested = False
    def request_stop(*_):
        nonlocal stop_requested
        stop_requested = True
    for name in (signal.SIGINT, signal.SIGTERM): signal.signal(name, request_stop)
    heartbeat_seen = None; offset = 0; tail = b''
    from sqlalchemy.engine import URL
    from app.services.worker_readiness import receipt_path,endpoint_key
    if test_database:
        config={k:os.environ['TEST_DB_'+k] for k in ('HOST','PORT','NAME','USER')}
    else:
        from app.core.config import settings
        config=dict(HOST=settings.DB_HOST,PORT=settings.DB_PORT,NAME=settings.DB_NAME,USER=settings.DB_USER)
    target=URL.create('mysql+pymysql',host=config['HOST'],port=int(config['PORT']),database=config['NAME'],username=config['USER'])
    readiness=receipt_path(target);readiness.parent.mkdir(exist_ok=True)
    target_lock=readiness.with_suffix('.lock').open('a+b')
    target_lock.seek(0);target_lock.write(b'0');target_lock.flush();target_lock.seek(0)
    msvcrt.locking(target_lock.fileno(),msvcrt.LK_NBLCK,1)
    last_success_at=None
    def replace_status(pending,target):
        # Windows readers can briefly hold a file without delete-sharing.
        # Retry only transient access denial; permanent publication failure
        # still stops supervision and the API's age/PID checks fail closed.
        for attempt in range(12):
            try:pending.replace(target);return
            except PermissionError:
                if attempt==11:raise
                time.sleep(.025)
    def publish(state):
        value = dict(state=state, supervisor_pid=os.getpid(), worker_pid=child.pid if child else None,
            restarts=restarts, forced_shutdown=forced, transport='disabled',
            heartbeat_age_seconds=None if heartbeat_seen is None else round(time.monotonic()-heartbeat_seen, 1),
            updated_at=datetime.now(timezone.utc).isoformat())
        temp = STATUS.with_suffix('.pending.json')
        temp.write_text(json.dumps(value), encoding='utf-8'); replace_status(temp,STATUS)
        evidence=dict(value,endpoint_key=endpoint_key(target),last_success_at=last_success_at)
        pending=readiness.with_suffix('.pending.json')
        pending.write_text(json.dumps(evidence),encoding='utf-8');replace_status(pending,readiness)
    try:
        if STOP.exists() or CHILD_STOP.exists():
            raise RuntimeError('Existing stop markers require explicit operator review; not removed automatically.')
        # Append private logs, never copy their content to chat or public endpoints.
        with LOG.open('ab', buffering=0) as output:
            while not stop_requested and not STOP.exists():
                if child is None or child.poll() is not None:
                    if child is not None:
                        restarts += 1
                        if restarts > 5:
                            publish('RESTART_LIMIT'); return 1
                        publish('BACKOFF')
                        for _ in range(min(60, 2 ** restarts)):
                            if stop_requested or STOP.exists(): break
                            time.sleep(1)
                        if stop_requested or STOP.exists(): break
                    heartbeat_seen = None;last_success_at=None; offset = LOG.stat().st_size; tail = b''
                    child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                        stdout=output, stderr=subprocess.STDOUT,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                with LOG.open('rb') as source:
                    source.seek(offset); chunk = source.read(65536); offset = source.tell()
                text = tail + chunk
                lines = text.split(b'\n'); tail = lines.pop()[-1024:]
                if any(b'Worker heartbeat games=' in line for line in lines):
                    heartbeat_seen = time.monotonic();last_success_at=datetime.now(timezone.utc).isoformat()
                publish('RUNNING' if heartbeat_seen is not None else 'STARTING')
                time.sleep(1)
        return 0
    finally:
        if child is not None and child.poll() is None:
            CHILD_STOP.touch()
            try: child.wait(timeout=45)
            except subprocess.TimeoutExpired:
                forced = True; child.kill(); child.wait(timeout=10)
        publish('STOPPED')
        target_lock.close()
        lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--run', action='store_true'); mode.add_argument('--status', action='store_true')
    parser.add_argument('--since')
    parser.add_argument('--test-database',action='store_true')
    parser.add_argument('--test-control',type=Path)
    args = parser.parse_args()
    if args.status:
        print(json.dumps(inspect_status())); return 0
    if args.run:
        if not args.since: parser.error('Approved explicit --since cutoff required.')
        if args.test_database:
            if not args.test_control:parser.error('Test control directory required.')
            select_test_control(args.test_control)
        elif args.test_control:parser.error('Test control requires --test-database.')
        return run(args.since,test_database=args.test_database)
    print(json.dumps(dict(status='PREPARED_NOT_STARTED', delivery='disabled', restart_limit=5,
        heartbeat_alert_seconds=60, status_alert_seconds=30, installed=False, database_connections=0)))
    return 0


if __name__ == '__main__':
    try: raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(supervisor_stopped=True, category=type(exc).__name__, details_redacted=True)))
        raise SystemExit(1) from None

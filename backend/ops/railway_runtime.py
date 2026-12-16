"""Linux single-container API/worker candidate. Default: offline plan only.

--run is an activation operation requiring explicit owner approval. No migrations.
Existing schema, capability, policy and worker-readiness gates remain authoritative.
"""
import argparse
from contextlib import ExitStack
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


def validate_activation(since, environ):
    if environ.get('RAILWAY_RUNTIME_START_APPROVED') != 'YES':
        raise ValueError('Explicit container API/worker activation approval required.')
    cutoff = datetime.fromisoformat(since or '')
    if cutoff.utcoffset() is None:
        raise ValueError('An approved timezone-aware bridge cutoff is required.')
    port = int(environ.get('PORT', '8000'))
    if not 1 <= port <= 65535:
        raise ValueError('Invalid service port.')
    return port


def worker_command(since):
    # Neither SMTP nor simulated SENT delivery is enabled here.
    return [sys.executable, '-u', '-B', '-m', 'app.worker', '--allow-writes',
            '--allow-application-database', '--since', since,
            '--interval', '5', '--batch-size', '50']


def api_command(port):
    return [sys.executable, '-B', '-m', 'uvicorn', 'app.main:app',
            '--host', '0.0.0.0', '--port', str(port), '--workers', '1',
            '--no-proxy-headers', '--no-access-log']


def publish(path, endpoint, child, state, success):
    value = dict(endpoint_key=endpoint, state=state, supervisor_pid=os.getpid(),
                 worker_pid=child.pid if child else None,
                 updated_at=datetime.now(timezone.utc).isoformat(),
                 last_success_at=success, transport='disabled')
    pending = path.with_suffix('.pending.json')
    pending.write_text(json.dumps(value), encoding='utf-8')
    pending.replace(path)


def stop_child(child, grace=45):
    if child is None:
        return
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=10)
    else:
        child.wait()


class Heartbeats:
    """Bounded, nonblocking worker-output scan; contents never reach public logs."""
    def __init__(self, stream):
        self.stream = stream
        self.tail = b''
        os.set_blocking(stream.fileno(), False)

    def poll(self):
        seen = False
        for _ in range(16):
            try:
                chunk = os.read(self.stream.fileno(), 65536)
            except BlockingIOError:
                break
            if not chunk:
                break
            lines = (self.tail + chunk).split(b'\n')
            self.tail = lines.pop()[-1024:]
            seen = seen or any(b'Worker heartbeat games=' in line for line in lines)
        return seen


def run(since):
    with ExitStack() as resources:
        return _run(since, resources)


def _run(since, resources):
    port = validate_activation(since, os.environ)
    if sys.platform != 'linux':
        raise RuntimeError('This candidate requires Linux; local launchers are unchanged.')
    # Private container-local state, never an imported Windows receipt or shared volume.
    os.umask(0o077)
    for path in (ROOT / '.local-ops', CONTROL):
        if path.is_symlink():
            raise RuntimeError('Private state cannot be a symlink.')
        path.mkdir(mode=0o700, exist_ok=True)
        path.chmod(0o700)
    import fcntl
    lock = resources.enter_context((CONTROL / 'railway-runtime.lock').open('a+b'))
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    from app.core.config import settings
    if settings.APP_ENV.lower() not in ('production', 'prod') or settings.DEBUG:
        raise RuntimeError('Production settings with debug disabled are required.')
    from sqlalchemy.engine import URL
    from app.services.worker_readiness import receipt_path, endpoint_key
    target = URL.create('mysql+pymysql', host=settings.DB_HOST, port=settings.DB_PORT,
                        database=settings.DB_NAME, username=settings.DB_USER)
    receipt = receipt_path(target)
    if receipt.parent.is_symlink() or receipt.is_symlink():
        raise RuntimeError('Readiness paths cannot be symlinks.')
    receipt.parent.mkdir(mode=0o700, exist_ok=True)
    target_lock = resources.enter_context(receipt.with_suffix('.lock').open('a+b'))
    fcntl.flock(target_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    stopped = False
    def stop(*_):
        nonlocal stopped
        stopped = True
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    child = api = None
    restarts = 0
    success = None
    endpoint = endpoint_key(target)
    try:
        publish(receipt, endpoint, None, 'STARTING', None)
        while not stopped:
            child = subprocess.Popen(worker_command(since), cwd=ROOT,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            scanner = Heartbeats(child.stdout)
            began = time.monotonic()
            heartbeat = None
            success = None
            publish(receipt, endpoint, child, 'STARTING', None)
            while not stopped:
                if scanner.poll():
                    heartbeat = time.monotonic()
                    success = datetime.now(timezone.utc).isoformat()
                if child.poll() is not None:
                    break
                if api is not None and api.poll() is not None:
                    raise RuntimeError('API exited; container restart required.')
                age = time.monotonic() - (heartbeat if heartbeat is not None else began)
                if age > (60 if heartbeat is not None else 120):
                    break
                publish(receipt, endpoint, child, 'RUNNING' if heartbeat else 'STARTING', success)
                if heartbeat is not None and api is None:
                    api = subprocess.Popen(api_command(port), cwd=ROOT, stdin=subprocess.DEVNULL)
                time.sleep(1)
            publish(receipt, endpoint, child, 'STOPPING' if stopped else 'BACKOFF', None)
            stop_child(child)
            child.stdout.close()
            child = None
            if stopped:
                break
            restarts += 1
            if restarts > 5:
                raise RuntimeError('Worker restart limit reached.')
            for _ in range(min(60, 2 ** restarts)):
                if stopped:
                    break
                if api is not None and api.poll() is not None:
                    raise RuntimeError('API exited during recovery.')
                time.sleep(1)
        return 0
    finally:
        # Revoke before stopping children, preventing fresh commitments at shutdown.
        try:
            publish(receipt, endpoint, child, 'STOPPED', None)
        finally:
            try:
                stop_child(api)
            finally:
                stop_child(child)
                if child is not None and child.stdout is not None:
                    child.stdout.close()
                target_lock.close()
                lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--since', help='Owner-approved timezone-aware bridge cutoff')
    args = parser.parse_args()
    if not args.run:
        print(json.dumps(dict(status='PREPARED_NOT_STARTED', database_connections=0,
                              topology='single-container', delivery='disabled')))
        return 0
    try:
        return run(args.since)
    except Exception as exc:
        print(json.dumps(dict(runtime_stopped=True, category=type(exc).__name__,
                              details_redacted=True)), flush=True)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

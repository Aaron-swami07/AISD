"""Review-only template: endpoint-bound, fresh operational worker evidence.

No connection, process launch, SQL or activation authority. Local status alone
cannot grant capabilities; this only narrows already approved commitments.
"""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def endpoint_key(url):
    return hashlib.sha256(json.dumps([url.host,url.port or 3306,url.database,url.username],separators=(',',':')).encode()).hexdigest()


def receipt_path(url):
    return ROOT/'.local-ops/setup/worker-readiness'/(endpoint_key(url)+'.json')


def process_alive(pid):
    if not isinstance(pid,int) or isinstance(pid,bool) or pid<=0:return False
    if os.name=='nt':
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
        kernel.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
        kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        handle=kernel.OpenProcess(0x1000,False,pid)
        if not handle:return False
        try:
            code=wintypes.DWORD()
            return bool(kernel.GetExitCodeProcess(handle,ctypes.byref(code))) and code.value==259
        finally:kernel.CloseHandle(handle)
    try:os.kill(pid,0);return True
    except (ProcessLookupError,PermissionError):return False


def require_worker(bind):
    from app.services.deployment_scope import DeploymentUnavailable
    engine=getattr(bind,'engine',bind)
    try:
        path=receipt_path(engine.url)
        if path.is_symlink() or path.parent.is_symlink():raise ValueError()
        value=json.loads(path.read_text(encoding='utf-8'))
        if value['endpoint_key']!=endpoint_key(engine.url) or value['state']!='RUNNING':raise ValueError()
        now=datetime.now(timezone.utc)
        updated=datetime.fromisoformat(value['updated_at'])
        heartbeat=datetime.fromisoformat(value['last_success_at'])
        if updated.tzinfo is None or heartbeat.tzinfo is None:raise ValueError()
        if not 0<=(now-updated).total_seconds()<=30 or not 0<=(now-heartbeat).total_seconds()<=60:raise ValueError()
        if not process_alive(value['supervisor_pid']) or not process_alive(value['worker_pid']):raise ValueError()
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:
        raise DeploymentUnavailable('New commitments await a healthy sports worker.') from exc

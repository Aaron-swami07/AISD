"""Supervised local API/frontend/lifecycle worker; no external email or migrations."""
import argparse,json,os,signal,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
CONTROL=ROOT/'.local-ops/setup'
STOP=CONTROL/'local-stack.stop'


def command(module,*args):
    executable=getattr(sys,'_base_executable',sys.executable) if os.name=='nt' else sys.executable
    bootstrap=f'import sys,runpy;sys.path[:]={sys.path!r};sys.argv=[{module!r}]+sys.argv[1:];runpy.run_module({module!r},run_name="__main__")'
    return [executable,'-u','-B','-c',bootstrap,*args]


def verify_sources():
    import hashlib
    manifest=json.loads((ROOT/'ops/local-activation.manifest.json').read_text())
    for name,value in manifest['changes'].items():
        if hashlib.sha256((ROOT/name).read_text(encoding='utf-8').encode()).hexdigest()!=value['after']:
            raise RuntimeError('Activated source differs from accepted local bundle.')
    for name,digest in manifest.get('runtime_files',{}).items():
        if hashlib.sha256((ROOT/name).read_text(encoding='utf-8').encode()).hexdigest()!=digest:
            raise RuntimeError('Local runtime helper differs from reviewed bundle.')


def healthy_status():
    verify_sources()
    from app.db.session import engine
    from app.services.worker_readiness import require_worker,process_alive
    value=json.loads((CONTROL/'local-stack-status.json').read_text())
    if value.get('status')!='RUNNING' or not all(process_alive(p) for p in value['pids'].values()):
        raise RuntimeError('Local stack processes are not running.')
    require_worker(engine)
    for url in ('http://127.0.0.1:8000/health','http://127.0.0.1:5173/'):
        with urllib.request.urlopen(url,timeout=3) as response:
            if response.status!=200:raise RuntimeError('Local service is unhealthy.')
    return {'status':'RUNNING','frontend':'http://127.0.0.1:5173/','worker_supervised':True}


def run():
    verify_sources()
    from app.core.config import settings
    if settings.DB_NAME!='unisport_ai' or settings.EMAIL_DELIVERY_MODE!='console' or settings.APP_ENV.lower() not in ('local','dev','development'):
        raise RuntimeError('Exact application database and local console environment required.')
    from ops.initialize_staff_catalog import protect_private_parent
    protect_private_parent()
    import msvcrt
    lock=(CONTROL/'local-stack.lock').open('a+b');lock.write(b'0');lock.flush();lock.seek(0)
    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    if STOP.exists():raise RuntimeError('Prior stack stop marker needs review.')
    request=CONTROL/'local-stack-request.json'
    if request.exists():since=json.loads(request.read_text())['since']
    else:
        since=datetime.now(timezone.utc).isoformat();request.write_text(json.dumps({'since':since}))
    children={};logs=[];stopped=False
    def stop(*_):
        nonlocal stopped
        stopped=True;STOP.touch()
    for name in (signal.SIGINT,signal.SIGTERM):signal.signal(name,stop)
    def start(name,args,cwd=ROOT,env=None):
        output=(CONTROL/('local-stack-'+name+'.log')).open('ab',buffering=0);logs.append(output)
        children[name]=subprocess.Popen(args,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    try:
        env=os.environ.copy();env['WORKER_APPLICATION_START_APPROVED']='YES'
        start('worker',command('ops.supervise_worker','--run','--since',since),env=env)
        start('api',command('ops.serve_local_api'))
        import shutil
        node=shutil.which('node')
        if node is None:raise RuntimeError('Node is required.')
        frontend_env=os.environ.copy()
        frontend_env.update(UNISPORT_API_PROXY_TARGET='http://127.0.0.1:8000',VITE_API_BASE_URL='/api/v1')
        start('frontend',[node,str(ROOT.parent/'node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port','5173','--strictPort'],ROOT.parent,env=frontend_env)
        deadline=time.monotonic()+65;ready=False
        while not stopped and time.monotonic()<deadline:
            if any(p.poll() is not None for p in children.values()):raise RuntimeError('Local service exited during startup.')
            try:
                with urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=2) as response:
                    healthy=json.load(response).get('status')=='healthy'
                with urllib.request.urlopen('http://127.0.0.1:5173/',timeout=2) as response:front=response.status==200
                from app.services.worker_readiness import require_worker
                from app.db.session import engine
                require_worker(engine)
                if healthy and front:ready=True;break
            except Exception:time.sleep(.5)
        if not ready:raise RuntimeError('Local stack did not become healthy.')
        report=dict(status='RUNNING',pids={k:p.pid for k,p in children.items()},frontend='http://127.0.0.1:5173/',
            api='http://127.0.0.1:8000',worker_supervised=True,emails='disabled',since=since)
        (CONTROL/'local-stack-status.json').write_text(json.dumps(report,indent=2))
        print(json.dumps(report),flush=True)
        while not stopped and not STOP.exists():
            if any(p.poll() is not None for p in children.values()):raise RuntimeError('Local service stopped; shutting down stack.')
            time.sleep(1)
    finally:
        STOP.touch();(CONTROL/'worker-supervisor.stop').touch()
        for name,p in children.items():
            try:
                if name=='frontend' and p.poll() is None:p.terminate()
                p.wait(timeout=55)
            except subprocess.TimeoutExpired:p.kill();p.wait(timeout=10)
        for output in logs:output.close()
        (CONTROL/'local-stack-status.json').write_text(json.dumps({'status':'STOPPED'}))
        for path in (STOP,CONTROL/'worker-supervisor.stop',CONTROL/'worker-child.stop'):path.unlink(missing_ok=True)
        lock.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--run',action='store_true');mode.add_argument('--status',action='store_true');args=parser.parse_args()
    if args.status:
        try:print(json.dumps(healthy_status()))
        except Exception:
            print(json.dumps({'status':'NOT_RUNNING_OR_NOT_READY'}));raise SystemExit(1) from None
    elif not args.run:print(json.dumps({'status':'PLAN_ONLY','database_connections':0}))
    else:
        try:run()
        except Exception as exc:
            print(json.dumps({'stack_stopped':True,'error_type':type(exc).__name__,'details_redacted':True}),flush=True)
            raise SystemExit(1) from None

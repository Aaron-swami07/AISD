"""Generate an exact review-only operational patch. Never applies or connects."""
import ast
import difflib
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def replace(source,old,new):
    if source.count(old)!=1:raise RuntimeError('Source drift; review required: '+old[:60])
    return source.replace(old,new,1)


def proposed_sources():
    # Bind this proposal to the exact accepted inspection baseline.
    accepted=json.loads((ROOT/'ops/inspection-activation.manifest.json').read_text())
    for path,value in accepted['changes'].items():
        if hashlib.sha256((ROOT/path).read_text(encoding='utf-8').encode()).hexdigest()!=value['proposed_sha256']:
            raise RuntimeError('Applied inspection baseline changed.')
    result={}
    def read(path):return (ROOT/path).read_text(encoding='utf-8')
    policy=read('ops/sports_activation_policy.py')
    result['app/services/sports_route_policy.py']=policy.replace('Review-only sports route policy. Never imported by the running API.','Explicit reviewed operational route policy.')
    result['app/services/worker_readiness.py']=read('ops/sports_worker_readiness.py').replace('Review-only template:','Operational')
    path='app/services/deployment_scope.py';source=read(path)
    source=replace(source,'KNOWN_CAPABILITIES=frozenset((POLICY,ADMIN_READ,SAFE_READ,AUTH_READ))',
        "AUTH_WRITE='auth.write'\nADMIN_WRITE='admin.write'\nSPORTS_READ='sports.read'\nSPORTS_WRITE='sports.write'\nATTENDANCE_READ='attendance.read'\nATTENDANCE_WRITE='attendance.write'\nINBOX_WRITE='inbox.write'\nINSPECTION_CAPABILITIES=frozenset((POLICY,ADMIN_READ,SAFE_READ,AUTH_READ))\nKNOWN_CAPABILITIES=INSPECTION_CAPABILITIES|{AUTH_WRITE,ADMIN_WRITE,SPORTS_READ,SPORTS_WRITE,ATTENDANCE_READ,ATTENDANCE_WRITE,INBOX_WRITE}")
    source=replace(source,'PROPOSED_INSPECTION_CAPABILITIES=KNOWN_CAPABILITIES','PROPOSED_INSPECTION_CAPABILITIES=INSPECTION_CAPABILITIES')
    source=replace(source,'SOURCE_APPROVED_CAPABILITIES=PROPOSED_INSPECTION_CAPABILITIES',
        "SOURCE_APPROVED_CAPABILITIES=frozenset(KNOWN_CAPABILITIES)\nREAD_CAPABILITIES=INSPECTION_CAPABILITIES|{SPORTS_READ,ATTENDANCE_READ}")
    source=replace(source,"if tuple(paused)!=(0,0):raise DeploymentUnavailable('Inspection rollout requires both policy switches paused.')",
        "if any(v not in (0,1) for v in paused):raise DeploymentUnavailable('Invalid university policy switches.')")
    source=replace(source,'def inspection_lifespan(engine):','def inspection_lifespan(engine,read_engine):')
    source=replace(source,'with startup_evidence(engine,capabilities=SOURCE_APPROVED_CAPABILITIES):yield',
        'with startup_evidence(engine,capabilities=SOURCE_APPROVED_CAPABILITIES), startup_evidence(read_engine,capabilities=READ_CAPABILITIES):yield')
    start=source.index('def inspect_http_scope(')
    source=source[:start]+'''def inspect_http_scope(bind,*,method,route_template,api_prefix):
    from app.services.sports_route_policy import rules
    from app.services.worker_readiness import require_worker
    require_capability(bind,POLICY)
    route=route_template[len(api_prefix):] if route_template.startswith(api_prefix+'/') else ''
    rule=rules().get((method,route))
    if rule is None:raise DeploymentUnavailable('Operation is outside the approved sports scope.')
    require_capability(bind,rule.capability)
    # Worker loss stops new commitments; never block exits or case responses.
    if (method,route) in {('POST','/games'),('POST','/games/{game_id}/participants'),
        ('POST','/games/{game_id}/participants/me/undo-leave'),('POST','/games/{game_id}/waitlist'),
        ('POST','/games/{game_id}/waitlist/claim'),('POST','/games/{game_id}/ownership/claim')}:
        require_worker(bind)
    # Authoritative policy is checked with existing transactional shared locks in
    # registration/create handlers. This guard never opens a transaction.
'''
    result[path]=source
    path='app/db/session.py';source=read(path)
    source=replace(source,'from app.core.config import settings','from app.core.config import settings\nfrom fastapi import Request\nfrom app.services.sports_route_policy import rules\nfrom app.services.deployment_scope import normalized_route_template')
    source=replace(source,'    connect_args={"init_command": "SET SESSION TRANSACTION READ ONLY"},','    connect_args={"init_command": "SET SESSION TRANSACTION READ WRITE"},')
    source=replace(source,'configure_mysql_utc_session(engine)',
        'configure_mysql_utc_session(engine)\nread_engine=create_engine(DATABASE_URL,pool_pre_ping=True,echo=False,hide_parameters=True,connect_args={"init_command":"SET SESSION TRANSACTION READ ONLY"})\nconfigure_mysql_utc_session(read_engine)')
    source=replace(source,'def get_db() -> Generator[Session, None, None]:','def get_db(request: Request) -> Generator[Session, None, None]:')
    source=replace(source,'    db = SessionLocal()', '''    # Outside the versioned router (e.g. health/db), always read-only.
    selected=read_engine
    if request.url.path.startswith(settings.API_V1_PREFIX+'/'):
        template=normalized_route_template(getattr(request.scope.get('route'),'path',''),request.url.path,settings.API_V1_PREFIX)
        rule=rules().get((request.method,template[len(settings.API_V1_PREFIX):]))
        if rule is not None and rule.mutates:selected=engine
    db = Session(bind=selected,autoflush=False)''')
    result[path]=source
    path='app/main.py';source=read(path)
    source=replace(source,'from app.db.session import engine','from app.db.session import engine,read_engine')
    result[path]=replace(source,'lifespan=inspection_lifespan(engine),','lifespan=inspection_lifespan(engine,read_engine),')
    path='app/api/deployment.py';source=read(path)
    source=replace(source,'from app.db.session import engine','from app.db.session import engine,read_engine\nfrom app.services.sports_route_policy import rules')
    result[path]=replace(source,'        inspect_http_scope(engine,method=request.method,route_template=template,api_prefix=settings.API_V1_PREFIX)',
        "        rule=rules().get((request.method,template[len(settings.API_V1_PREFIX):]))\n        selected=engine if rule is not None and rule.mutates else read_engine\n        inspect_http_scope(selected,method=request.method,route_template=template,api_prefix=settings.API_V1_PREFIX)")
    path='app/services/restrictions.py';source=read(path)
    source=replace(source,'        raise RestrictionUnavailable("MySQL restriction integration acceptance is pending.")',
        "        from app.services.deployment_scope import require_capability,SPORTS_WRITE,DeploymentUnavailable\n        try:require_capability(self.db.get_bind(),SPORTS_WRITE)\n        except DeploymentUnavailable as exc:raise RestrictionUnavailable('Sports mutations are unavailable.') from exc")
    for name in ('request_waiver','review_waiver'):
        marker='    def '+name+'('
        pos=source.index('\n',source.index(marker))
        source=source[:pos+1]+'        self.require_activation()\n'+source[pos+1:]
    from ops.waiver_transaction_patch import corrected_source
    source=corrected_source(source)
    result[path]=source
    path='app/services/attendance.py';source=read(path)
    source=replace(source,'    def require_activation(self):','    def require_activation(self,*,write=False):')
    source=replace(source,'        raise AttendanceUnavailable("Attendance migration and MySQL acceptance are pending activation.")',
        "        from app.services.deployment_scope import require_capability,ATTENDANCE_READ,ATTENDANCE_WRITE,DeploymentUnavailable\n        try:require_capability(self.db.get_bind(),ATTENDANCE_WRITE if write else ATTENDANCE_READ)\n        except DeploymentUnavailable as exc:raise AttendanceUnavailable('Attendance operation is unavailable.') from exc")
    source=replace(source,'    def execute(self, *, action, actor_id, command, game_id=None, report_id=None):\n        self.require_activation()',
        '    def execute(self, *, action, actor_id, command, game_id=None, report_id=None):\n        self.require_activation(write=True)')
    result[path]=source
    path='app/services/administration.py';source=read(path)
    result[path]=replace(source,"        raise AdminUnavailable('Administrator mutations remain disabled for inspection rollout.')",
        "        from app.services.deployment_scope import require_capability,ADMIN_WRITE,DeploymentUnavailable\n        try:require_capability(self.db.get_bind(),ADMIN_WRITE)\n        except DeploymentUnavailable as exc:raise AdminUnavailable('Administrator mutations are unavailable.') from exc")
    path='app/api/v1/admin.py';source=read(path)
    source=replace(source,'    response.headers[\'Cache-Control\'] = \'no-store\'\n    return dict(user_directory=True',
        "    from app.db.session import engine\n    from app.services.deployment_scope import ADMIN_WRITE\n    writable=False\n    try:\n        require_capability(engine,ADMIN_WRITE);writable=True\n    except DeploymentUnavailable:pass\n    response.headers['Cache-Control'] = 'no-store'\n    return dict(user_directory=True")
    result[path]=replace(source,'user_management=False,\n                configuration=False, administrative_audit=False,',
        'user_management=writable,\n                configuration=writable, administrative_audit=readable,')
    path='ops/supervise_worker.py';source=read(path)
    source=replace(source,'    heartbeat_seen = None; offset = 0; tail = b\'\'',
        '''    heartbeat_seen = None; offset = 0; tail = b''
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
    last_success_at=None''')
    source=replace(source,"        temp.write_text(json.dumps(value), encoding='utf-8'); temp.replace(STATUS)",
        "        temp.write_text(json.dumps(value), encoding='utf-8'); temp.replace(STATUS)\n        evidence=dict(value,endpoint_key=endpoint_key(target),last_success_at=last_success_at)\n        pending=readiness.with_suffix('.pending.json')\n        pending.write_text(json.dumps(evidence),encoding='utf-8');pending.replace(readiness)")
    source=replace(source,"                    heartbeat_seen = None; offset = LOG.stat().st_size; tail = b''",
        "                    heartbeat_seen = None;last_success_at=None; offset = LOG.stat().st_size; tail = b''")
    source=replace(source,"                if any(b'Worker heartbeat games=' in line for line in lines): heartbeat_seen = time.monotonic()",
        "                if any(b'Worker heartbeat games=' in line for line in lines):\n                    heartbeat_seen = time.monotonic();last_success_at=datetime.now(timezone.utc).isoformat()")
    source=replace(source,'    def publish(state):', '''    def replace_status(pending,target):
        # Windows readers can briefly hold a file without delete-sharing.
        # Retry only transient access denial; permanent publication failure
        # still stops supervision and the API's age/PID checks fail closed.
        for attempt in range(12):
            try:pending.replace(target);return
            except PermissionError:
                if attempt==11:raise
                time.sleep(.025)
    def publish(state):''')
    source=replace(source,'temp.replace(STATUS)','replace_status(temp,STATUS)')
    source=replace(source,'pending.replace(readiness)','replace_status(pending,readiness)')
    result[path]=replace(source,"        lock.close()","        target_lock.close()\n        lock.close()")
    for value in result.values():ast.parse(value)
    return result


def main():
    from ops.prepare_sports_activation import source_routes
    from ops.sports_activation_policy import rules
    if set(rules())!=source_routes():raise RuntimeError('Route inventory drift.')
    patch=[];changes={}
    for name,after in proposed_sources().items():
        path=ROOT/name;before=path.read_text(encoding='utf-8') if path.exists() else ''
        patch.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/backend/'+name if path.exists() else '/dev/null',tofile='b/backend/'+name))
        changes[name]=dict(current_sha256=hashlib.sha256(before.encode()).hexdigest() if path.exists() else None,proposed_sha256=hashlib.sha256(after.encode()).hexdigest())
    value=''.join(patch)
    (ROOT/'ops/sports-activation.review.patch').write_text(value,encoding='utf-8')
    (ROOT/'ops/sports-activation.manifest.json').write_text(json.dumps(dict(status='REVIEW_ONLY_NOT_APPLIED',changes=changes,patch_sha256=hashlib.sha256(value.encode()).hexdigest(),database_connections=0,activation=False),indent=2)+'\n')
    print(json.dumps(dict(proposed_files=len(changes),patch_applied=False,database_connections=0)))


if __name__=='__main__':main()

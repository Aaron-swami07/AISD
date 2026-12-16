"""Dormant per-engine startup evidence and inspection-only scope.

Nothing imports this module in the current API. Importing it never connects or
approves capabilities. A separate source patch/owner approval is required to wire
startup and gates. No environment flag, HTTP payload or DB setting activates it.
"""
from contextlib import contextmanager,asynccontextmanager
from dataclasses import dataclass
import os
from threading import RLock
from weakref import WeakKeyDictionary

POLICY='policy'
ADMIN_READ='admin.read'
SAFE_READ='safe.read'
AUTH_READ='auth.read'
AUTH_WRITE='auth.write'
ADMIN_WRITE='admin.write'
SPORTS_READ='sports.read'
SPORTS_WRITE='sports.write'
ATTENDANCE_READ='attendance.read'
ATTENDANCE_WRITE='attendance.write'
INBOX_WRITE='inbox.write'
INSPECTION_CAPABILITIES=frozenset((POLICY,ADMIN_READ,SAFE_READ,AUTH_READ))
KNOWN_CAPABILITIES=INSPECTION_CAPABILITIES|{AUTH_WRITE,ADMIN_WRITE,SPORTS_READ,SPORTS_WRITE,ATTENDANCE_READ,ATTENDANCE_WRITE,INBOX_WRITE}
# Proposed values are not approved; both current defaults and integrations closed.
PROPOSED_INSPECTION_CAPABILITIES=INSPECTION_CAPABILITIES
SOURCE_APPROVED_CAPABILITIES=frozenset(KNOWN_CAPABILITIES)
READ_CAPABILITIES=INSPECTION_CAPABILITIES|{SPORTS_READ,ATTENDANCE_READ}


class DeploymentUnavailable(Exception):pass


@dataclass(frozen=True)
class _Evidence:
    pid:int
    owner:object
    capabilities:frozenset


_registry=WeakKeyDictionary()
_lock=RLock()


def _engine(bind):
    engine=getattr(bind,'engine',bind)
    if getattr(getattr(engine,'dialect',None),'name',None)!='mysql':
        raise DeploymentUnavailable('Exact MySQL engine readiness required.')
    return engine


def require_capability(bind,capability):
    """No SQL, session access or transaction change. Current policy stays dynamic."""
    engine=_engine(bind)
    with _lock:evidence=_registry.get(engine)
    if (evidence is None or evidence.pid!=os.getpid() or capability not in KNOWN_CAPABILITIES
        or capability not in evidence.capabilities):
        raise DeploymentUnavailable('Requested deployment capability is unavailable.')


def _guard_startup_reads(_conn,_cursor,statement,_params,_context,_many):
    import re
    sql=statement.strip()
    if sql=='START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY':return
    if not re.match(r'^(SELECT|SHOW|DESCRIBE)\b',sql,re.I) or re.search(r';|\b(FOR\s+UPDATE|LOCK\s+IN\s+SHARE\s+MODE|INTO\s+(OUTFILE|DUMPFILE)|GET_LOCK|RELEASE_LOCK|SLEEP|LOAD_FILE|BENCHMARK)\b',sql,re.I):
        raise DeploymentUnavailable('Startup inspection attempted a non-read query.')


def _inspect_database(engine):
    """Dedicated read-only physical connection, never the request engine pool."""
    from sqlalchemy import create_engine,event,text
    from sqlalchemy.pool import NullPool
    from app.services.activation_readiness import inspect_activation_prerequisites
    read_engine=create_engine(engine.url,echo=False,hide_parameters=True,poolclass=NullPool,
        connect_args={'connect_timeout':5,'read_timeout':30,'init_command':'SET SESSION TRANSACTION READ ONLY'})
    event.listen(read_engine,'before_cursor_execute',_guard_startup_reads)
    try:
        with read_engine.connect() as conn:
            conn.exec_driver_sql('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            if conn.scalar(text('SELECT DATABASE()'))!=engine.url.database:
                raise DeploymentUnavailable('Readiness database identity mismatch.')
            readiness=inspect_activation_prerequisites(conn)
            if not readiness.ready:raise DeploymentUnavailable('Startup prerequisites are incomplete.')
            paused=conn.execute(text('SELECT registration_enabled,lobby_creation_enabled FROM university_settings WHERE id=1')).one()
            if any(v not in (0,1) for v in paused):raise DeploymentUnavailable('Invalid university policy switches.')
            conn.rollback()
    finally:read_engine.dispose()


@contextmanager
def startup_evidence(bind,*,capabilities=SOURCE_APPROVED_CAPABILITIES):
    """Internal lifespan hook; reserve, inspect, install, revoke. Never called now.

    Capabilities are supplied by reviewed source only, never user/environment data.
    Duplicate lifespans on one engine reject rather than revoke an earlier owner.
    """
    engine=_engine(bind)
    capabilities=frozenset(capabilities)
    if not capabilities or not capabilities<=KNOWN_CAPABILITIES:
        raise DeploymentUnavailable('No valid source-approved capability scope.')
    owner=object();pid=os.getpid();reserved=False
    try:
        with _lock:
            existing=_registry.get(engine)
            if existing is not None and existing.pid==pid:
                raise DeploymentUnavailable('This engine already has an active startup owner.')
            _registry[engine]=_Evidence(pid,owner,frozenset());reserved=True
        # No requests can use this pending reservation. Failures must never set ready.
        _inspect_database(engine)
        with _lock:
            if _registry.get(engine)!=_Evidence(pid,owner,frozenset()):
                raise DeploymentUnavailable('Startup ownership changed.')
            _registry[engine]=_Evidence(pid,owner,capabilities)
        yield
    finally:
        if reserved:
            with _lock:
                current=_registry.get(engine)
                if current is not None and current.owner is owner:_registry.pop(engine,None)


def inspection_lifespan(engine,read_engine):
    """Future reviewed integration only; current source-approved set is empty."""
    @asynccontextmanager
    async def lifespan(_app):
        with startup_evidence(engine,capabilities=SOURCE_APPROVED_CAPABILITIES), startup_evidence(read_engine,capabilities=READ_CAPABILITIES):yield
    return lifespan


# Exact routed templates, not broad URL prefix/GET allowances. Slots and
# restrictions/me are intentionally absent because their GETs can mutate state.
SAFE_GET_ROUTES=frozenset(('/auth/me','/admin/capabilities','/admin/users','/admin/analytics','/admin/settings','/admin/audit',
    '/sports','/sports/{sport_id}/formats','/games','/games/{game_id}',
    '/students/me/schedule','/students/me/waitlist','/notifications'))


def normalized_route_template(template,request_path,api_prefix):
    """FastAPI nested routers may expose templates without their outer prefix.

    Validate the full actual request path against the prefixed routed template;
    never accept a shortened prefix or use arbitrary URL text as an allowlist key.
    """
    from starlette.routing import compile_path
    prefix=api_prefix.rstrip('/')
    if not template.startswith('/') or not request_path.startswith(prefix+'/'):
        raise DeploymentUnavailable('Invalid inspection route context.')
    full=template if template.startswith(prefix+'/') else prefix+template
    if compile_path(full)[0].fullmatch(request_path) is None:
        raise DeploymentUnavailable('Inspection route template does not match request.')
    return full


def inspect_http_scope(bind,*,method,route_template,api_prefix):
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

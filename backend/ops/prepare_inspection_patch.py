"""Generate review-only scoped startup diff; never applies it or contacts a DB."""
import ast
import difflib
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def replace_once(source,old,new):
    if source.count(old)!=1:raise RuntimeError('Source drift; regenerate after manual review.')
    return source.replace(old,new,1)


def proposed_sources():
    result={}
    path='app/main.py';source=(ROOT/path).read_text(encoding='utf-8')
    source=replace_once(source,'from app.core.config import settings',
        'from app.core.config import settings\nfrom app.db.session import engine\nfrom app.services.deployment_scope import inspection_lifespan')
    source=replace_once(source,'        version="1.0.0",','        version="1.0.0",\n        lifespan=inspection_lifespan(engine),')
    result[path]=source
    path='app/services/deployment_scope.py';source=(ROOT/path).read_text(encoding='utf-8')
    result[path]=replace_once(source,'SOURCE_APPROVED_CAPABILITIES=frozenset()',
        'SOURCE_APPROVED_CAPABILITIES=PROPOSED_INSPECTION_CAPABILITIES')
    path='app/db/session.py';source=(ROOT/path).read_text(encoding='utf-8')
    result[path]=replace_once(source,'    echo=settings.DEBUG,',
        '    echo=False,\n    hide_parameters=True,\n    connect_args={"init_command": "SET SESSION TRANSACTION READ ONLY"},')
    path='app/api/v1/router.py';source=(ROOT/path).read_text(encoding='utf-8')
    source=replace_once(source,'from fastapi import APIRouter','from fastapi import APIRouter, Depends\nfrom app.api.deployment import require_inspection_scope')
    result[path]=replace_once(source,'api_router = APIRouter()',
        'api_router = APIRouter(dependencies=[Depends(require_inspection_scope)])')
    result['app/api/deployment.py']='''"""Inspection rollout route admission before endpoint auth/session dependencies."""
from fastapi import Request,HTTPException
from app.core.config import settings
from app.db.session import engine
from app.services.deployment_scope import inspect_http_scope,normalized_route_template,DeploymentUnavailable


def require_inspection_scope(request:Request):
    route=request.scope.get('route')
    try:
        template=normalized_route_template(getattr(route,'path',''),request.scope.get('path',''),settings.API_V1_PREFIX)
        inspect_http_scope(engine,method=request.method,route_template=template,api_prefix=settings.API_V1_PREFIX)
    except DeploymentUnavailable as exc:
        raise HTTPException(503,str(exc)) from exc
'''
    path='app/services/administration.py';source=(ROOT/path).read_text(encoding='utf-8')
    source=replace_once(source,"        raise AdminActivationPending('Administrator management awaits migration and MySQL acceptance approval.')",
        "        from app.services.deployment_scope import require_capability,ADMIN_READ,DeploymentUnavailable\n"
        "        try: require_capability(self.db.get_bind(),ADMIN_READ)\n"
        "        except DeploymentUnavailable as exc: raise AdminUnavailable('Administrator inspection is unavailable.') from exc\n\n"
        "    def require_management_activation(self):\n"
        "        raise AdminUnavailable('Administrator mutations remain disabled for inspection rollout.')")
    result[path]=replace_once(source,'        self.require_activation()  # Must precede SQL or session changes.',
        '        self.require_management_activation()  # Must precede SQL or session changes.')
    path='app/services/university_policy.py';source=(ROOT/path).read_text(encoding='utf-8')
    source=replace_once(source,'from app.services.administration import AdministrationService, AdminActivationPending, AdminUnavailable',
        'from app.services.deployment_scope import require_capability,POLICY,DeploymentUnavailable')
    start=source.index('        try:\n            AdministrationService(self.db).require_activation()')
    end=source.index('        try:\n            # Administrator updates',start)
    source=source[:start]+'''        try:
            require_capability(self.db.get_bind(),POLICY)
        except DeploymentUnavailable as exc:
            raise UniversityPolicyUnavailable('University policy is currently unavailable.') from exc
'''+source[end:]
    source=replace_once(source,'Before activation, preserve existing behavior without querying unapplied tables.\nAfter activation, missing settings/storage fail closed.',
        'Inspection rollout requires engine-bound startup evidence.\nMissing evidence or settings/storage fail closed; no pre-rollout fallback.')
    result[path]=source
    path='app/api/v1/admin.py';source=(ROOT/path).read_text(encoding='utf-8')
    source=replace_once(source,'def capabilities(response: Response):',
        'def capabilities(response: Response, db: Session = Depends(get_db)):\n'
        '    from app.services.deployment_scope import require_capability, ADMIN_READ, DeploymentUnavailable\n'
        '    readable = False\n'
        '    try:\n'
        '        require_capability(db.get_bind(), ADMIN_READ)\n'
        '        readable = True\n'
        '    except DeploymentUnavailable:\n'
        '        pass  # Fail closed; never grants mutation authority.\n')
    result[path]=replace_once(source,'configuration=False, administrative_audit=False)',
        'configuration=False, administrative_audit=False, settings_read=readable, audit_read=readable)')
    for source in result.values():ast.parse(source)
    return result


def main():
    patch=[];manifest={}
    for path,after in proposed_sources().items():
        original=ROOT/path;before=original.read_text(encoding='utf-8') if original.exists() else ''
        label='backend/'+path
        if before:patch.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/'+label,tofile='b/'+label))
        else:patch.extend(difflib.unified_diff([],after.splitlines(True),fromfile='/dev/null',tofile='b/'+label))
        manifest[path]={'current_sha256':hashlib.sha256(before.encode()).hexdigest() if original.exists() else None,
                        'proposed_sha256':hashlib.sha256(after.encode()).hexdigest()}
    patch_text=''.join(patch)
    (ROOT/'ops/inspection-activation.review.patch').write_text(patch_text,encoding='utf-8')
    (ROOT/'ops/inspection-activation.manifest.json').write_text(json.dumps({'status':'REVIEW_ONLY_NOT_APPLIED','changes':manifest,
        'patch_sha256':hashlib.sha256(patch_text.encode()).hexdigest(),
        'database_writes':0,'activation_performed':False,'worker_started':False,'external_emails':0},indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'review_patch_generated':True,'proposed_files':len(manifest),'patch_applied':False,'database_connections':0}))


if __name__=='__main__':main()

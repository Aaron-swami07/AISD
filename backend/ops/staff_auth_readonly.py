"""Local hidden-input staff auth acceptance using actual login/profile routes.

Uses an in-process HTTP client, not the deployed server. Every database session
is server-enforced read-only. Never persists passwords, JWTs, profiles or hashes.
"""
import argparse
from datetime import datetime,timedelta,timezone
import getpass
import json
import logging
from pathlib import Path
import secrets
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
STAGE='START'
RESULTS=[]
RUN_ID=uuid4().hex


def save(status,code='NONE'):
    value=dict(run_id=RUN_ID,status=status,stage=STAGE,error_code=code,roles=list(RESULTS),
        transport='IN_PROCESS_ACTUAL_AUTH_ROUTES',database='unisport_ai',
        database_writes=0,passwords_saved=False,jwts_saved=False,profiles_saved=False,
        external_emails=0,worker_started=False,settings_actions=False,activation=False,
        utc=datetime.now(timezone.utc).isoformat(),automatic_retry_permitted=False)
    folder=ROOT/'.local-ops/setup'
    path=folder/('staff-auth-'+RUN_ID+'.json')
    pending=path.with_suffix('.pending')
    with pending.open('x',encoding='utf-8') as output:output.write(json.dumps(value,indent=2)+'\n')
    pending.replace(path)
    (folder/'staff-auth-latest.json').write_text(json.dumps({'result_file':path.name})+'\n',encoding='utf-8')
    return value


def set_stage(stage):
    global STAGE
    allowed={'CONFIGURATION','SCHEMA_PREFLIGHT','COMPLETED'}|{role+'_'+phase
        for role in ('ADMINISTRATOR','SPORTS_COORDINATOR') for phase in ('PASSWORD_ENTRY','LOGIN','JWT','PROFILE','NEGATIVE_CHECKS')}
    if stage not in allowed:raise RuntimeError('Unknown stage.')
    STAGE=stage;save('RUNNING')


def tamper(token):
    parts=token.split('.')
    if len(parts)!=3 or not parts[2]:raise RuntimeError('Invalid issued token.')
    parts[2]=('A' if parts[2][0]!='A' else 'B')+parts[2][1:]
    return '.'.join(parts)


def check_role(client,spec,ident,password):
    """Only local response objects see credentials/JWT/profile. Return booleans."""
    from app.core.security import decode_access_token,create_access_token
    from app.models.enums import UserRole
    from app.api.deps import require_admin,require_coordinator
    from fastapi import HTTPException
    token=expired=None;response=profile=None
    try:
        set_stage(spec.role+'_LOGIN')
        response=client.post('/api/v1/auth/login',json={'email':spec.email,'password':password})
        if response.status_code!=200:
            return {'role':spec.role,'passed':False,'code':{401:'INVALID_CREDENTIALS',403:'ACCOUNT_NOT_ELIGIBLE',422:'LOGIN_PAYLOAD_REJECTED',503:'AUTH_CONFIGURATION_UNAVAILABLE'}.get(response.status_code,'UNEXPECTED_LOGIN_STATUS'),'login_http_status':response.status_code}
        body=response.json();token=body['access_token'];user=body['user']
        assert body['token_type']=='bearer' and body['expires_in']>0
        assert user['id']==ident and user['role']==spec.role and user['email']==spec.email
        assert user['is_active'] and user['is_email_verified']
        assert not {'password','password_hash','token_hash','verification_token'}&set(user)
        set_stage(spec.role+'_JWT')
        claims=decode_access_token(token)
        assert claims['sub']==ident and claims['role']==spec.role and claims['type']=='access'
        assert claims['exp']>claims['iat'] and isinstance(claims['jti'],str) and claims['jti']
        set_stage(spec.role+'_PROFILE')
        profile=client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+token})
        assert profile.status_code==200 and profile.json()==user
        set_stage(spec.role+'_NEGATIVE_CHECKS')
        assert client.get('/api/v1/auth/me').status_code==401
        assert client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+tamper(token)}).status_code==401
        expired,_=create_access_token(subject=ident,role=UserRole(spec.role),expires_delta=timedelta(minutes=-5))
        assert client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+expired}).status_code==401
        wrong=client.post('/api/v1/auth/login',json={'email':spec.email,'password':secrets.token_urlsafe(24)})
        assert wrong.status_code==401
        # These real role dependencies use current DB authority, not token claims.
        # Profile equality above confirms the authoritative user returned by them.
        from types import SimpleNamespace
        authority=SimpleNamespace(role=UserRole(user['role']))
        allowed=require_admin if spec.role=='ADMINISTRATOR' else require_coordinator
        denied=require_coordinator if spec.role=='ADMINISTRATOR' else require_admin
        assert allowed(authority) is authority
        try:denied(authority)
        except HTTPException as error:assert error.status_code==403
        else:raise AssertionError('Cross-role dependency allowed.')
        return dict(role=spec.role,passed=True,login_http_status=200,profile_http_status=200,
            jwt_signature_and_claims_valid=True,profile_matches_account=True,
            missing_tampered_expired_tokens_rejected=True,wrong_password_rejected=True,
            role_dependencies_checked=True)
    finally:
        token=expired=response=profile=password=None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preflight-only',action='store_true')
    parser.add_argument('--run',action='store_true',help='Read-only; hidden local staff passwords required')
    args=parser.parse_args()
    if args.preflight_only==args.run:parser.error('Choose --preflight-only or --run.')
    set_stage('CONFIGURATION')
    from sqlalchemy import create_engine,event,text
    from sqlalchemy.engine import Engine,URL
    from sqlalchemy.pool import NullPool
    from sqlalchemy.orm import Session
    from app.core.config import settings
    from app.worker import verify_worker_schema
    from app.core.security import create_access_token,decode_access_token
    from app.models.enums import UserRole
    from ops.setup_plan import SetupProposal
    from ops.initialize_staff_catalog import validate_batch
    from ops.application_readiness import guard_statement
    folder=ROOT/'.local-ops/setup'
    plan=SetupProposal.model_validate_json((folder/'proposal.json').read_text(encoding='utf-8'))
    batch=json.loads((folder/'staff-catalog.application.batch.json').read_text(encoding='utf-8'))
    validate_batch(plan,batch,'application')
    assert settings.DB_NAME=='unisport_ai'
    def endpoint_guard(_dialect,_record,_args,params):
        if (params.get('host'),int(params.get('port',3306)),params.get('database'))!=(settings.DB_HOST,settings.DB_PORT,'unisport_ai'):
            raise RuntimeError('Non-application connection forbidden.')
        if params.get('init_command')!='SET SESSION TRANSACTION READ ONLY':raise RuntimeError('Writable connection forbidden.')
    event.listen(Engine,'do_connect',endpoint_guard)
    engine=create_engine(URL.create('mysql+pymysql',host=settings.DB_HOST,port=settings.DB_PORT,
        username=settings.DB_USER,password=settings.DB_PASSWORD,database='unisport_ai'),echo=False,hide_parameters=True,
        poolclass=NullPool,connect_args={'connect_timeout':5,'init_command':'SET SESSION TRANSACTION READ ONLY'})
    event.listen(engine,'before_cursor_execute',guard_statement)
    import smtplib
    previous=(smtplib.SMTP,smtplib.SMTP_SSL)
    def forbidden(*_args,**_kwargs):raise RuntimeError('External transport forbidden.')
    smtplib.SMTP=smtplib.SMTP_SSL=forbidden
    try:
        set_stage('SCHEMA_PREFLIGHT')
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT DATABASE()'))=='unisport_ai'
            assert connection.scalar(text('SELECT @@session.transaction_read_only'))==1
            verify_worker_schema(connection)
            for spec,ident in zip(plan.staff,batch['staff_ids']):
                row=connection.execute(text('SELECT email,role,is_active,is_email_verified FROM users WHERE id=:id'),{'id':ident}).one()
                assert tuple(row)==(spec.email,spec.role,1,1)
            connection.rollback()
        synthetic,_=create_access_token(subject='offline-signature-check',role=UserRole.ADMINISTRATOR)
        assert decode_access_token(synthetic)['sub']=='offline-signature-check'
        synthetic=None
        if args.preflight_only:
            print(json.dumps(save('PREFLIGHT_PASSED')));return 0
        if not sys.stdin.isatty():raise RuntimeError('Local interactive password input required.')
        from fastapi import FastAPI,Request
        from fastapi.responses import JSONResponse
        from fastapi.testclient import TestClient
        from app.api.v1.auth import router
        from app.db.session import get_db
        # Use the actual router/dependencies; do not load app.main/start workers
        # or expose network ports. Reject every other auth operation explicitly.
        app=FastAPI()
        @app.middleware('http')
        async def scope(request:Request,call_next):
            if (request.method,request.url.path) not in {('POST','/api/v1/auth/login'),('GET','/api/v1/auth/me')}:
                return JSONResponse({'detail':'Outside read-only auth acceptance scope.'},status_code=405)
            return await call_next(request)
        def read_session():
            with Session(engine,autoflush=False) as db:
                try:yield db
                finally:db.rollback()
        app.dependency_overrides[get_db]=read_session
        app.include_router(router,prefix='/api/v1')
        with TestClient(app,raise_server_exceptions=False) as client:
            for spec,ident in zip(plan.staff,batch['staff_ids']):
                set_stage(spec.role+'_PASSWORD_ENTRY')
                password=None
                try:
                    password=getpass.getpass(spec.role+' existing password (hidden): ')
                    result=check_role(client,spec,ident,password)
                finally:password=None
                RESULTS.append(result)
                if not result['passed']:
                    print(json.dumps(save('FAILED',result['code'])));return 1
        set_stage('COMPLETED')
        report=save('PASSED')
        (ROOT/'docs/staff-auth-readonly-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report));return 0
    finally:
        engine.dispose();event.remove(Engine,'do_connect',endpoint_guard)
        smtplib.SMTP,smtplib.SMTP_SSL=previous


if __name__=='__main__':
    # Avoid request bodies/JWT responses in third-party debug logs.
    logging.disable(logging.CRITICAL)
    try:raise SystemExit(main())
    except BaseException as exc:
        if isinstance(exc,SystemExit):raise
        code='INPUT_CANCELLED' if isinstance(exc,(KeyboardInterrupt,EOFError)) else 'AUTH_CHECK_STOPPED'
        try:print(json.dumps(save('FAILED',code)))
        except Exception:print(json.dumps({'status':'FAILED','error_code':code,'details_redacted':True,'database_writes':0}))
        raise SystemExit(1) from None

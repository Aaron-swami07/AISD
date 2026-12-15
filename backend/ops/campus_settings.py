"""Prepared one-time campus settings initialization. Default is offline preview.

No gate override, schema change, worker, email or implicit defaults. --apply needs
separate owner approval, a stable private request and hidden Administrator login.
"""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
from uuid import UUID,uuid4

ROOT=Path(__file__).resolve().parents[1]
REASON='Owner-approved initial campus settings with registration and lobby creation paused.'


class InitializationConflict(Exception):pass


def command_for(plan,request_id):
    from app.schemas.administration import SettingsCommand
    if plan.campus.registration_enabled or plan.campus.lobby_creation_enabled:
        raise InitializationConflict('Initial policy switches must remain false.')
    return SettingsCommand(request_id=UUID(str(request_id)),reason=REASON,expected_version=0,
                           **plan.campus.model_dump(mode='json'))


def fingerprint(command):
    return hashlib.sha256(json.dumps(dict(action='SETTINGS_INITIALIZED',target_id=None,
        payload=command.model_dump(mode='json')),sort_keys=True,separators=(',',':')).encode()).hexdigest()


def initialize_transaction(db,*,actor_id,command):
    """Own fresh session, caller holds initializer advisory lock on same connection.

    One singleton insert plus one immutable audit insert; no commit before both.
    The source API gates are never invoked, disabled, patched or made successful.
    """
    from sqlalchemy import select
    from app.models.administration import UniversitySettings,AdministrativeAuditEvent
    from app.services.administration import AdministrationService,SETTINGS_FIELDS
    from app.models.user import User
    if command.expected_version!=0 or command.registration_enabled or command.lobby_creation_enabled:
        raise InitializationConflict('Only initial paused settings are supported.')
    if db.in_transaction():raise InitializationConflict('Fresh session required before settings transaction.')
    digest=fingerprint(command)
    with db.begin():
        # Same settings -> user lock order used by AdministrationService.
        settings=db.scalar(select(UniversitySettings).where(UniversitySettings.id==1)
            .with_for_update().execution_options(populate_existing=True))
        db.scalar(select(User).where(User.id==str(actor_id)).with_for_update().execution_options(populate_existing=True))
        service=AdministrationService(db)
        service.actor(actor_id)  # Current verified Administrator required, even on retry.
        prior=db.scalar(select(AdministrativeAuditEvent).where(AdministrativeAuditEvent.actor_user_id==str(actor_id),
            AdministrativeAuditEvent.request_id==str(command.request_id)).with_for_update())
        after={'version':1,**{field:getattr(command,field) for field in SETTINGS_FIELDS}}
        if prior is not None:
            if (prior.payload_hash!=digest or prior.action!='SETTINGS_INITIALIZED' or prior.settings_id!=1 or
                prior.target_user_id is not None or prior.before_state!={} or prior.after_state!=after or
                prior.reason!=command.reason or settings is None or service.settings_public(settings)!=after or
                settings.updated_by_user_id!=str(actor_id)):
                raise InitializationConflict('Existing request/settings differ; no overwrite allowed.')
            return dict(status='ALREADY_INITIALIZED',settings_version=1,new_rows=0)
        if settings is not None:raise InitializationConflict('Settings already exist; no replacement or update allowed.')
        now=service.now()
        settings=UniversitySettings(id=1,version=1,**{field:getattr(command,field) for field in SETTINGS_FIELDS},
            updated_by_user_id=str(actor_id),updated_at=now)
        db.add(settings);db.flush()
        db.add(AdministrativeAuditEvent(actor_user_id=str(actor_id),target_user_id=None,settings_id=1,
            action='SETTINGS_INITIALIZED',reason=command.reason,before_state={},after_state=after,
            request_id=str(command.request_id),payload_hash=digest,occurred_at=now))
        db.flush()
    return dict(status='INITIALIZED',settings_version=1,new_rows=2)


def load_request(plan,*,target,prepare=False):
    from ops.initialize_staff_catalog import private_path
    name=ROOT/'.local-ops/setup'/('campus-settings.'+target+'.request.json')
    private_path(name)
    if name.exists():value=json.loads(name.read_text(encoding='utf-8'))
    elif prepare:
        value={'version':1,'target':target,'request_id':str(uuid4()),'proposal_sha256':plan.review_summary()['proposal_sha256']}
        with name.open('x',encoding='utf-8') as output:output.write(json.dumps(value,indent=2)+'\n')
    else:raise InitializationConflict('A reviewed private request file is required.')
    if set(value)!={'version','target','request_id','proposal_sha256'} or value['version']!=1 or value['target']!=target or value['proposal_sha256']!=plan.review_summary()['proposal_sha256']:
        raise InitializationConflict('Request/proposal target mismatch.')
    command_for(plan,value['request_id'])
    return value


def apply(plan,request,*,target):
    import getpass
    import sys
    import os
    import smtplib
    from dotenv import dotenv_values
    from sqlalchemy import create_engine,event,text
    from sqlalchemy.engine import Engine,URL
    from sqlalchemy.pool import NullPool
    from sqlalchemy.orm import Session
    from app.core.config import settings
    from app.services.auth_service import AuthService
    from app.core.security import decode_access_token
    from app.worker import verify_worker_schema
    from ops.initialize_staff_catalog import validate_batch
    from app.db.timezone import configure_mysql_utc_session
    if not sys.stdin.isatty():raise InitializationConflict('Local interactive Administrator login required.')
    values=dotenv_values(ROOT/'.env');prefix='DB_' if target=='application' else 'TEST_DB_'
    cfg={k:os.getenv(prefix+k) or values.get(prefix+k) for k in ('HOST','PORT','NAME','USER','PASSWORD')}
    expected='unisport_ai' if target=='application' else 'unisport_ai_test'
    if not all(cfg.values()) or cfg['NAME']!=expected:raise InitializationConflict('Exact explicit target required.')
    batch=json.loads((ROOT/'.local-ops/setup'/('staff-catalog.'+target+'.batch.json')).read_text(encoding='utf-8'))
    validate_batch(plan,batch,target)
    administrators=[(spec,ident) for spec,ident in zip(plan.staff,batch['staff_ids']) if spec.role=='ADMINISTRATOR']
    if len(administrators)!=1:raise InitializationConflict('Exactly one planned bootstrap Administrator required.')
    spec,actor_id=administrators[0];command=command_for(plan,request['request_id'])
    def endpoint_guard(_dialect,_record,_args,params):
        if (params.get('host'),int(params.get('port',3306)),params.get('database'))!=(cfg['HOST'],int(cfg['PORT']),expected):
            raise InitializationConflict('Non-target connection rejected.')
    event.listen(Engine,'do_connect',endpoint_guard)
    def engine(readonly):
        opts={'connect_timeout':5,'read_timeout':30,'write_timeout':30}
        if readonly:opts['init_command']='SET SESSION TRANSACTION READ ONLY'
        instance=create_engine(URL.create('mysql+pymysql',host=cfg['HOST'],port=int(cfg['PORT']),database=expected,
            username=cfg['USER'],password=cfg['PASSWORD']),echo=False,hide_parameters=True,poolclass=NullPool,connect_args=opts)
        configure_mysql_utc_session(instance)
        return instance
    read_engine=engine(True);write_engine=None
    from ops.application_readiness import guard_statement
    event.listen(read_engine,'before_cursor_execute',guard_statement)
    previous=(smtplib.SMTP,smtplib.SMTP_SSL)
    def no_email(*_args,**_kwargs):raise InitializationConflict('External email forbidden.')
    smtplib.SMTP=smtplib.SMTP_SSL=no_email
    secret=jwt=None
    try:
        with read_engine.connect() as conn:verify_worker_schema(conn);conn.rollback()
        secret=getpass.getpass('Existing Administrator password (hidden; settings initialization only): ')
        with Session(read_engine,autoflush=False) as db:
            user,jwt,_=AuthService.authenticate_user(db,email=spec.email,password=secret)
            if user.id!=actor_id or user.role.value!='ADMINISTRATOR' or decode_access_token(jwt)['sub']!=actor_id:
                raise InitializationConflict('Unexpected authenticated authority.')
            db.rollback()
        secret=jwt=None
        write_engine=engine(False)
        def sql_scope(_conn,_cursor,statement,_params,_context,_many):
            import re
            sql=statement.strip()
            if re.match(r'^(SELECT|SHOW|DESCRIBE|SET)\b',sql,re.I):return
            if re.match(r'^INSERT INTO\s+`?(university_settings|administrative_audit_events)`?\s*\(',sql,re.I):return
            raise InitializationConflict('Out-of-scope settings mutation rejected.')
        event.listen(write_engine,'before_cursor_execute',sql_scope)
        with write_engine.connect() as conn:
            acquired=False
            try:
                if conn.scalar(text('SELECT DATABASE()'))!=expected:raise InitializationConflict('Wrong database.')
                acquired=conn.scalar(text("SELECT GET_LOCK('unisport:campus-initialization',0)"))==1
                if not acquired:raise InitializationConflict('Another initializer is active.')
                verify_worker_schema(conn);conn.rollback()
                with Session(bind=conn,autoflush=False) as db:
                    result=initialize_transaction(db,actor_id=actor_id,command=command)
            finally:
                if acquired:conn.execute(text("SELECT RELEASE_LOCK('unisport:campus-initialization')"))
                conn.rollback()
        report=dict(result,database=expected,campus_name=command.campus_name,announcement=command.announcement,
            registration_enabled=False,lobby_creation_enabled=False,audit_action='SETTINGS_INITIALIZED',
            activation=False,worker_started=False,external_emails=0,utc=datetime.now(timezone.utc).isoformat())
        (ROOT/'.local-ops/setup'/('campus-settings.'+target+'.result.json')).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,indent=2));return 0
    finally:
        secret=jwt=None;read_engine.dispose()
        if write_engine is not None:write_engine.dispose()
        event.remove(Engine,'do_connect',endpoint_guard)
        smtplib.SMTP,smtplib.SMTP_SSL=previous


def main():
    import argparse
    from ops.setup_plan import SetupProposal
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--prepare-request',action='store_true')
    mode.add_argument('--apply',action='store_true')
    parser.add_argument('--target',choices=('application','test'))
    parser.add_argument('--approved-proposal-sha256')
    args=parser.parse_args()
    plan=SetupProposal.model_validate_json(args.plan.read_text(encoding='utf-8'))
    command_for(plan,uuid4())
    if not args.prepare_request and not args.apply:
        print(json.dumps(dict(mode='OFFLINE_PREVIEW',**plan.campus.model_dump(),
            planned_inserts={'university_settings':1,'administrative_audit_events':1},
            verified_administrator_login_required=True,proposal_sha256=plan.review_summary()['proposal_sha256'],
            database_connections=0,database_writes=0,activation=False),indent=2));return 0
    if not args.target:parser.error('Explicit target required.')
    from ops.initialize_staff_catalog import private_path,protect_private_parent
    private_path(args.plan)
    if args.prepare_request:
        protect_private_parent();load_request(plan,target=args.target,prepare=True)
        print(json.dumps({'private_request_prepared':True,'database_connections':0,'database_writes':0}));return 0
    if args.approved_proposal_sha256!=plan.review_summary()['proposal_sha256']:
        raise InitializationConflict('Exact approved proposal digest required before writes.')
    return apply(plan,load_request(plan,target=args.target),target=args.target)


if __name__=='__main__':
    import logging
    logging.disable(logging.CRITICAL)
    try:raise SystemExit(main())
    except BaseException as exc:
        if isinstance(exc,SystemExit):raise
        print(json.dumps({'initialization_stopped':True,'details_redacted':True,
            'automatic_retry_permitted':False,'read_only_inspection_required_before_retry':True}))
        raise SystemExit(1) from None

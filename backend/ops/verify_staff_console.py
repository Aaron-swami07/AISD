"""Prepared console-mode staff verification. No writes without --verify approval.

Uses existing resend/consume services; suppresses console token propagation and
keeps raw tokens in memory only. No SMTP, login, settings, worker or activation.
The approved expired authentication-bucket cleanup count must match preflight.
"""
from contextlib import contextmanager
import hashlib
import json
import logging
from pathlib import Path
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
VERIFICATION_STAGE='PREPARED'
VERIFIED_ROLES=[]


def progress(stage):
    global VERIFICATION_STAGE
    allowed={'CONFIGURATION','READ_ONLY_PREFLIGHT','CONSOLE_CAPTURE','FINAL_READBACK','COMPLETED'}|{
        role+'_'+phase for role in ('ADMINISTRATOR','SPORTS_COORDINATOR') for phase in ('TOKEN_ISSUE','TOKEN_MATCH','TOKEN_CONSUME')}
    if stage not in allowed:raise VerificationStopped('Unknown verification stage.')
    VERIFICATION_STAGE=stage
    report={'status':'RUNNING' if stage!='COMPLETED' else 'SUCCEEDED','stage':stage,
            'completed_roles':list(VERIFIED_ROLES),'raw_tokens_saved':False,
            'automatic_retry_permitted':False,'utc':datetime.now(timezone.utc).isoformat()}
    (ROOT/'.local-ops/setup/staff-console-verification-progress.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')


class VerificationStopped(Exception):pass


class ConsoleTokenCapture(logging.Handler):
    def __init__(self,recipients):
        super().__init__(logging.INFO);self.recipients=set(recipients);self.tokens={}

    def emit(self,record):
        # Never format record/message, retain URLs or forward any record.
        if record.name!='app.services.email_service' or record.levelno!=logging.INFO:return
        if not isinstance(record.args,tuple) or len(record.args)!=4:return
        recipient,token,_url,_expiry=record.args
        if recipient not in self.recipients or not isinstance(token,str) or not token:return
        if recipient in self.tokens:raise VerificationStopped('Unexpected duplicate console token.')
        self.tokens[recipient]=token


@contextmanager
def capture_console_tokens(recipients):
    logger=logging.getLogger('app.services.email_service')
    saved=(logger.handlers[:],logger.filters[:],logger.level,logger.propagate,logger.disabled)
    capture=ConsoleTokenCapture(recipients)
    logger.handlers=[capture];logger.filters=[];logger.setLevel(logging.INFO)
    logger.propagate=False;logger.disabled=False
    try:
        if not logger.isEnabledFor(logging.INFO):raise VerificationStopped('Console capture is disabled.')
        yield capture
    finally:
        capture.tokens.clear();capture.close()
        logger.handlers,logger.filters,level,logger.propagate,logger.disabled=saved
        logger.setLevel(level)


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true',help='Requires explicit owner approval for staff token/flag/bucket writes')
    parser.add_argument('--approved-expired-bucket-cleanup',type=int,help='Owner-approved exact expired auth-bucket count')
    args=parser.parse_args()
    if not args.verify:
        print(json.dumps({'mode':'PREPARED_NOT_EXECUTED','database_connections':0,'database_writes':0}));return 0
    if args.approved_expired_bucket_cleanup is None or args.approved_expired_bucket_cleanup<0:
        parser.error('An exact approved expired-bucket cleanup count is required.')
    progress('CONFIGURATION')
    from sqlalchemy import create_engine,event,text,bindparam
    from sqlalchemy.engine import Engine,URL
    from sqlalchemy.pool import NullPool
    from sqlalchemy.orm import Session
    from app.core.config import settings,ALLOWED_CONSOLE_EMAIL_ENVS
    from app.core.security import hash_rate_limit_identifier,hash_verification_token
    from app.worker import verify_worker_schema
    from app.services.auth_service import AuthService
    from ops.setup_plan import SetupProposal
    from ops.initialize_staff_catalog import validate_batch
    folder=ROOT/'.local-ops/setup'
    plan=SetupProposal.model_validate_json((folder/'proposal.json').read_text(encoding='utf-8'))
    batch=json.loads((folder/'staff-catalog.application.batch.json').read_text(encoding='utf-8'))
    validate_batch(plan,batch,'application')
    if settings.DB_NAME!='unisport_ai' or settings.EMAIL_DELIVERY_MODE!='console' or settings.APP_ENV.strip().lower() not in ALLOWED_CONSOLE_EMAIL_ENVS:
        raise VerificationStopped('Exact application target and allowed console configuration required.')
    allowed_users=set(batch['staff_ids'])
    allowed_buckets={hash_rate_limit_identifier('resend_verification',s.email) for s in plan.staff}
    allowed_tokens=set();expired=set();created_users=set()
    def endpoint_guard(_dialect,_record,_args,params):
        if (params.get('host'),int(params.get('port',3306)),params.get('database'))!=(settings.DB_HOST,settings.DB_PORT,'unisport_ai'):
            raise VerificationStopped('Other database endpoints are forbidden.')
    def statement_guard(_conn,_cursor,statement,params,_context,_many):
        import re
        sql=statement.strip()
        if re.match(r'^(SELECT|SHOW|DESCRIBE|SET|SAVEPOINT|RELEASE SAVEPOINT|ROLLBACK TO SAVEPOINT)\b',sql,re.I):return
        values=set(v for v in (params.values() if isinstance(params,dict) else params) if isinstance(v,str))
        if re.match(r'^INSERT INTO\s+`?email_verification_tokens`?\s*\(',sql,re.I):
            if not isinstance(params,dict) or params.get('user_id') not in allowed_users:raise VerificationStopped('Token owner out of scope.')
            if params['user_id'] in created_users:raise VerificationStopped('Only one new token per staff account is allowed.')
            created_users.add(params['user_id']);allowed_tokens.add(params['id']);return
        if re.match(r'^INSERT INTO\s+`?auth_rate_limits`?\s*\(',sql,re.I) and values&allowed_buckets:return
        if re.match(r'^UPDATE\s+`?users`?\s+SET\b',sql,re.I) and values&allowed_users:return
        if re.match(r'^UPDATE\s+`?email_verification_tokens`?\s+SET\b',sql,re.I) and values&(allowed_users|allowed_tokens):return
        if re.match(r'^UPDATE\s+`?auth_rate_limits`?\s+SET\b',sql,re.I) and values&allowed_buckets:return
        if re.match(r'^DELETE FROM\s+`?auth_rate_limits`?\s+WHERE\b',sql,re.I) and values and values<=expired:return
        raise VerificationStopped('Database mutation outside verification scope.')
    event.listen(Engine,'do_connect',endpoint_guard)
    engine=create_engine(URL.create('mysql+pymysql',host=settings.DB_HOST,port=settings.DB_PORT,username=settings.DB_USER,
        password=settings.DB_PASSWORD,database='unisport_ai'),echo=False,hide_parameters=True,poolclass=NullPool,
        connect_args={'connect_timeout':5,'read_timeout':30,'write_timeout':30})
    event.listen(engine,'before_cursor_execute',statement_guard)
    from app.db.timezone import configure_mysql_utc_session
    configure_mysql_utc_session(engine)
    import smtplib
    previous=(smtplib.SMTP,smtplib.SMTP_SSL)
    def no_email(*_args,**_kwargs):raise VerificationStopped('External email is forbidden.')
    smtplib.SMTP=smtplib.SMTP_SSL=no_email
    verified_roles=[]
    protected_users={};original_tokens=[];original_user=None
    try:
        progress('READ_ONLY_PREFLIGHT')
        with engine.connect() as connection:
            connection.exec_driver_sql('SET SESSION TRANSACTION READ ONLY')
            verify_worker_schema(connection)
            expired.update(connection.scalars(text('SELECT identifier_hash FROM auth_rate_limits WHERE expires_at<=UTC_TIMESTAMP()')))
            if len(expired)!=args.approved_expired_bucket_cleanup:raise VerificationStopped('Expired cleanup scope changed; stop before writes.')
            for spec,ident in zip(plan.staff,batch['staff_ids']):
                row=connection.execute(text('SELECT email,role,is_active,is_email_verified FROM users WHERE id=:id'),{'id':ident}).one()
                if tuple(row)!=(spec.email,spec.role,1,0):raise VerificationStopped('Staff identity/state changed.')
                if connection.scalar(text('SELECT COUNT(*) FROM email_verification_tokens WHERE user_id=:id'),{'id':ident}):raise VerificationStopped('Existing staff token requires review.')
                protected_users[ident]=tuple(connection.execute(text('SELECT full_name,email,role,is_active,password_hash,created_at FROM users WHERE id=:id'),{'id':ident}).one())
            original_user=[tuple(r) for r in connection.execute(text('SELECT * FROM users WHERE id NOT IN :ids').bindparams(bindparam('ids',expanding=True)),{'ids':list(allowed_users)})]
            original_tokens=[tuple(r) for r in connection.execute(text('SELECT * FROM email_verification_tokens WHERE user_id NOT IN :ids').bindparams(bindparam('ids',expanding=True)),{'ids':list(allowed_users)})]
            connection.rollback()
        progress('CONSOLE_CAPTURE')
        with capture_console_tokens([s.email for s in plan.staff]) as capture:
            for spec,ident in zip(plan.staff,batch['staff_ids']):
                progress(spec.role+'_TOKEN_ISSUE')
                with Session(engine,autoflush=False) as db:
                    AuthService.resend_verification(db,email=spec.email,client_ip=None)
                raw=capture.tokens.pop(spec.email,None)
                if raw is None:raise VerificationStopped('No local console token captured; stop without retry.')
                try:
                    progress(spec.role+'_TOKEN_MATCH')
                    with Session(engine,autoflush=False) as db:
                        token_row=db.execute(text('SELECT user_id,delivery_status,used_at,revoked_at FROM email_verification_tokens WHERE token_hash=:hash'),{'hash':hash_verification_token(raw)}).one()
                        if token_row[0]!=ident or token_row[1]!='SENT' or token_row[2] is not None or token_row[3] is not None:
                            raise VerificationStopped('Captured token does not match a valid staff token.')
                        db.rollback()
                        progress(spec.role+'_TOKEN_CONSUME')
                        user=AuthService.verify_email(db,token=raw)
                        if user.id!=ident or not user.is_email_verified:raise VerificationStopped('Unexpected verification result.')
                        verified_roles.append(spec.role)
                        VERIFIED_ROLES.append(spec.role)
                finally:raw=None
        progress('FINAL_READBACK')
        with engine.connect() as connection:
            connection.exec_driver_sql('SET SESSION TRANSACTION READ ONLY')
            verify_worker_schema(connection)
            for ident in allowed_users:
                unchanged=tuple(connection.execute(text('SELECT full_name,email,role,is_active,password_hash,created_at FROM users WHERE id=:id'),{'id':ident}).one())
                if unchanged!=protected_users[ident]:raise VerificationStopped('Protected staff fields changed.')
                if connection.scalar(text('SELECT is_email_verified FROM users WHERE id=:id'),{'id':ident})!=1:raise VerificationStopped('Verification flag not confirmed.')
                consumed=connection.scalar(text("SELECT COUNT(*) FROM email_verification_tokens WHERE user_id=:id AND delivery_status='SENT' AND used_at IS NOT NULL AND revoked_at IS NULL"),{'id':ident})
                if consumed!=1:raise VerificationStopped('Single consumed staff token not confirmed.')
            remaining_original_user=[tuple(r) for r in connection.execute(text('SELECT * FROM users WHERE id NOT IN :ids').bindparams(bindparam('ids',expanding=True)),{'ids':list(allowed_users)})]
            remaining_original_tokens=[tuple(r) for r in connection.execute(text('SELECT * FROM email_verification_tokens WHERE user_id NOT IN :ids').bindparams(bindparam('ids',expanding=True)),{'ids':list(allowed_users)})]
            if remaining_original_user!=original_user or remaining_original_tokens!=original_tokens:raise VerificationStopped('Unrelated account/token records changed.')
            if expired and connection.scalar(text('SELECT COUNT(*) FROM auth_rate_limits WHERE identifier_hash IN :ids').bindparams(bindparam('ids',expanding=True)),{'ids':list(expired)}):raise VerificationStopped('Approved expired cleanup is incomplete.')
            connection.rollback()
        report=dict(status='passed',verified_roles=verified_roles,tokens_created=len(allowed_tokens),
            raw_tokens_exposed=False,raw_tokens_saved=False,expired_rate_buckets_approved=len(expired),
            expired_rate_buckets_removed=len(expired),original_account_and_tokens_preserved=True,
            external_emails=0,test_database_access=False,settings_initialized=False,worker_started=False,activation=False)
        (ROOT/'docs/staff-console-verification-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        progress('COMPLETED')
        print(json.dumps(report,indent=2));return 0
    finally:
        engine.dispose();event.remove(Engine,'do_connect',endpoint_guard)
        smtplib.SMTP,smtplib.SMTP_SSL=previous


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({'verification_stopped':True,'details_redacted':True,'automatic_retry_permitted':False,
                          'stage':VERIFICATION_STAGE,'completed_roles':list(VERIFIED_ROLES),
                          'read_only_reinspection_required':True}))
        raise SystemExit(1) from None

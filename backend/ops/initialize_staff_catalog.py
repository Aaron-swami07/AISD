"""Staff/catalog initializer prepared for review. Default is offline preview.

--prepare-batch writes a private local ID manifest only. --apply requires separate
owner authorization, an exact proposal digest and an explicit database target.
No verification, settings, migrations, activation, workers or email operations.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
from uuid import UUID,uuid4

from ops.setup_plan import SetupProposal
from ops.initializer_diagnostics import CURRENT,CODES,Diagnostics,mark,commit,error_code

ROOT=Path(__file__).resolve().parents[1]
TARGETS={'application':'unisport_ai','test':'unisport_ai_test'}
MIN_STAFF_PASSWORD_LENGTH=9


class SetupConflict(Exception):
    def __init__(self,message,*,code='SETUP_CONFLICT'):
        super().__init__(message)
        self.safe_code=code if isinstance(code,str) and code in CODES else 'SETUP_CONFLICT'


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def validate_proposal(plan):
    if plan.campus.registration_enabled or plan.campus.lobby_creation_enabled:
        raise SetupConflict('Initial registration and creation must remain paused.',code='POLICY_NOT_PAUSED')
    approval=json.loads((ROOT/'ops/starter-catalog.approval.json').read_text(encoding='utf-8'))
    if approval['catalog_status']!='OWNER_APPROVED' or digest(plan.model_dump(mode='json')['sports'])!=approval['catalog_sha256']:
        raise SetupConflict('Catalog differs from the owner-approved configuration.',code='CATALOG_NOT_APPROVED')


def new_batch(plan,target):
    return dict(version=1,batch_id=str(uuid4()),target=TARGETS[target],
        proposal_sha256=plan.review_summary()['proposal_sha256'],
        staff_ids=[str(uuid4()) for _ in plan.staff],
        sports=[dict(id=str(uuid4()),format_ids=[str(uuid4()) for _ in sport.formats]) for sport in plan.sports])


def validate_batch(plan,batch,target):
    required={'version','batch_id','target','proposal_sha256','staff_ids','sports'}
    if set(batch)!=required or batch['version']!=1 or batch['target']!=TARGETS[target]:
        raise SetupConflict('Batch target/shape mismatch.',code='BATCH_TARGET_MISMATCH')
    if batch['proposal_sha256']!=plan.review_summary()['proposal_sha256']:
        raise SetupConflict('Batch does not match the proposal.',code='BATCH_DIGEST_MISMATCH')
    if len(batch['staff_ids'])!=len(plan.staff) or len(batch['sports'])!=len(plan.sports):
        raise SetupConflict('Batch record counts mismatch.',code='BATCH_INVALID')
    ids=[batch['batch_id'],*batch['staff_ids']]
    for spec,allocated in zip(plan.sports,batch['sports']):
        if set(allocated)!={'id','format_ids'} or len(allocated['format_ids'])!=len(spec.formats):
            raise SetupConflict('Batch format allocation mismatch.',code='BATCH_INVALID')
        ids.extend([allocated['id'],*allocated['format_ids']])
    try:
        if any(str(UUID(value))!=value or UUID(value).version!=4 for value in ids):raise ValueError()
    except (ValueError,TypeError,AttributeError):
        raise SetupConflict('Batch UUIDs are invalid.',code='BATCH_INVALID') from None
    if len(ids)!=len(set(ids)):raise SetupConflict('Batch IDs must be distinct.',code='BATCH_INVALID')


def owned_entities(db,plan,batch):
    """Return complete matching ownership or None; never adopt colliding records."""
    from app.models.user import User
    from app.models.sport import Sport,GameFormat
    expected=[]
    for staff,ident in zip(plan.staff,batch['staff_ids']):
        expected.append((User,ident,dict(full_name=staff.full_name,email=staff.email,role=staff.role,is_active=True)))
    for sport,allocated in zip(plan.sports,batch['sports']):
        expected.append((Sport,allocated['id'],dict(name=sport.name,category=sport.category,is_active=True,venue_description='')))
        for fmt,ident in zip(sport.formats,allocated['format_ids']):
            expected.append((GameFormat,ident,dict(sport_id=allocated['id'],name=fmt.name,min_players=fmt.min_players,max_players=fmt.max_players,is_active=True)))
    present=0
    for model,ident,fields in expected:
        row=db.get(model,ident)
        if row is None:continue
        present+=1
        if any(getattr(row,key)!=value for key,value in fields.items()):
            raise SetupConflict('An allocated record was changed or belongs to another setup.',code='OWNED_RECORD_CHANGED')
    if present not in (0,len(expected)):
        raise SetupConflict('Partial allocated state requires review; no automatic repair.',code='PARTIAL_BATCH')
    return present==len(expected)


def require_no_collisions(db,plan):
    from sqlalchemy import select
    from app.models.user import User
    from app.models.sport import Sport,GameFormat
    if db.scalar(select(User.id).where(User.email.in_([s.email for s in plan.staff])).limit(1)):
        raise SetupConflict('A staff email already exists; do not overwrite or promote it.',code='EMAIL_COLLISION')
    # This is first catalog initialization, not a catalog editor/import merge.
    if db.scalar(select(Sport.id).limit(1)) or db.scalar(select(GameFormat.id).limit(1)):
        raise SetupConflict('Existing catalog requires explicit reconciliation, not replacement.',code='CATALOG_COLLISION')


def add_records(db,plan,batch,password_hashes):
    """Insert only batch-owned records. Caller owns transaction and all guards."""
    from app.models.user import User
    from app.models.sport import Sport,GameFormat
    from app.models.enums import UserRole,SportCategory
    if set(password_hashes)!=set(batch['staff_ids']):raise SetupConflict('Missing staff password hashes.',code='HASHES_MISSING')
    if any(not value.startswith('$argon2id$') for value in password_hashes.values()):
        raise SetupConflict('Existing Argon2id password hashing is required.',code='HASH_FORMAT_INVALID')
    for staff,ident in zip(plan.staff,batch['staff_ids']):
        db.add(User(id=ident,full_name=staff.full_name,email=staff.email,role=UserRole(staff.role),
                    password_hash=password_hashes[ident],is_active=True,is_email_verified=False))
    for sport,allocated in zip(plan.sports,batch['sports']):
        db.add(Sport(id=allocated['id'],name=sport.name,category=SportCategory(sport.category),venue_description='',is_active=True))
    mark('PARENT_INSERTS')
    db.flush()  # Persist sport parents before format FKs, within the same transaction.
    for sport,allocated in zip(plan.sports,batch['sports']):
        for fmt,ident in zip(sport.formats,allocated['format_ids']):
            db.add(GameFormat(id=ident,sport_id=allocated['id'],name=fmt.name,
                             min_players=fmt.min_players,max_players=fmt.max_players,is_active=True))
    mark('FORMAT_INSERTS')
    db.flush()


def validate_secret(secret):
    from app.core.security import validate_password_strength
    validate_password_strength(secret)
    if len(secret)<MIN_STAFF_PASSWORD_LENGTH:
        raise SetupConflict('Staff passwords require more than 8 characters.',code='STAFF_PASSWORD_TOO_SHORT')
    return secret


def collect_staff_hashes(plan,batch):
    import getpass
    import sys
    from app.core.security import hash_password
    mark('INTERACTIVE_INPUT_CHECK')
    if not sys.stdin.isatty():
        raise SetupConflict('A local interactive terminal is required for hidden password input.',code='INTERACTIVE_INPUT_REQUIRED')
    hashes={}
    for staff,ident in zip(plan.staff,batch['staff_ids']):
        secret=confirmation=None
        try:
            mark(staff.role+'_PASSWORD_ENTRY')
            secret=getpass.getpass('New '+staff.role+' password (local hidden input): ')
            mark(staff.role+'_PASSWORD_CONFIRMATION')
            confirmation=getpass.getpass('Confirm password: ')
            if secret!=confirmation:
                raise SetupConflict('Password confirmation mismatch.',code='PASSWORD_CONFIRMATION_MISMATCH')
            mark(staff.role+'_PASSWORD_VALIDATION')
            validate_secret(secret)
            mark(staff.role+'_PASSWORD_HASHING')
            hashes[ident]=hash_password(secret)
        finally:
            secret=confirmation=None
    return hashes


def private_path(path):
    path=path.absolute()
    private=ROOT/'.local-ops/setup'
    if path.parent!=private or path.suffix!='.json':raise SetupConflict('Use a JSON file directly in the private setup directory.',code='PRIVATE_PATH_REJECTED')
    for component in (ROOT/'.local-ops',private,path):
        if component.is_symlink() or (hasattr(component,'is_junction') and component.is_junction()):
            raise SetupConflict('Private setup paths cannot use reparse points.',code='PRIVATE_PATH_REJECTED')
    return path


def protect_private_parent():
    ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0'
    env=os.environ.copy();env['PSModulePath']=str(ps/'Modules')
    result=subprocess.run([str(ps/'powershell.exe'),'-NoProfile','-NonInteractive','-File',str(ROOT/'ops/protect_backup_directory.ps1')],
                          env=env,capture_output=True,timeout=30)
    if result.returncode or result.stdout.strip()!=b'PRIVATE_BACKUP_ACL_VERIFIED':
        raise SetupConflict('Private directory protection failed.',code='DIRECTORY_PROTECTION_FAILED')
    (ROOT/'.local-ops/setup').mkdir(exist_ok=True)


def apply(plan,batch,target,batch_path):
    """Prepared execution path: call only after explicit DB-write approval."""
    mark('CONFIGURATION')
    import smtplib
    from dotenv import dotenv_values
    from sqlalchemy import create_engine,text,event
    from sqlalchemy.engine import URL
    from sqlalchemy.pool import NullPool
    from sqlalchemy.orm import Session
    from app.core.config import settings
    from app.worker import verify_worker_schema
    from app.db.timezone import configure_mysql_utc_session
    from app.models.user import User
    from app.models.administration import UniversitySettings
    validate_proposal(plan)
    validate_batch(plan,batch,target)
    if settings.EMAIL_DELIVERY_MODE!='console':raise SetupConflict('This setup requires console verification mode.',code='CONSOLE_MODE_REQUIRED')
    values=dotenv_values(ROOT/'.env')
    prefix='DB_' if target=='application' else 'TEST_DB_'
    config={key:os.getenv(prefix+key) or values.get(prefix+key) for key in ('HOST','PORT','NAME','USER','PASSWORD')}
    if not all(config.values()) or config['NAME']!=TARGETS[target]:raise SetupConflict('Explicit exact database configuration required.',code='CONFIGURATION_INVALID')
    for staff in plan.staff:
        if staff.email.rsplit('@',1)[1] not in settings.UNIVERSITY_EMAIL_DOMAINS:
            raise SetupConflict('Staff email does not satisfy the configured university-domain policy.',code='STAFF_DOMAIN_REJECTED')
    def no_email(*_args,**_kwargs):raise SetupConflict('No email transport is permitted.')
    smtplib.SMTP=smtplib.SMTP_SSL=no_email
    mark('ENGINE_CONFIGURATION')
    engine=create_engine(URL.create('mysql+pymysql',host=config['HOST'],port=int(config['PORT']),database=config['NAME'],
        username=config['USER'],password=config['PASSWORD']),echo=False,hide_parameters=True,poolclass=NullPool,
        connect_args={'connect_timeout':5,'read_timeout':30,'write_timeout':30})
    configure_mysql_utc_session(engine)
    # Enforce INSERT-only scope: ORM updates, deletes and out-of-scope writes fail.
    def sql_scope(_conn,_cursor,statement,_params,_context,_many):
        import re
        sql=statement.strip()
        if re.match(r'^(SELECT|SHOW|DESCRIBE|SET)\b',sql,re.I):return
        if re.match(r'^INSERT INTO\s+`?(users|sports|game_formats)`?\s*\(',sql,re.I):return
        raise SetupConflict('Initializer attempted an out-of-scope SQL mutation.',code='SQL_SCOPE_REJECTED')
    event.listen(engine,'before_cursor_execute',sql_scope)
    held=None
    try:
        mark('DATABASE_CONNECT')
        held=engine.connect()
        mark('DATABASE_TARGET_CHECK')
        if held.scalar(text('SELECT DATABASE()'))!=TARGETS[target]:raise SetupConflict('Database target mismatch.',code='DATABASE_TARGET_MISMATCH')
        mark('INITIALIZER_LOCK')
        if held.scalar(text("SELECT GET_LOCK('unisport:staff-catalog-initializer',0)"))!=1:
            raise SetupConflict('Another initializer is running.',code='INITIALIZER_BUSY')
        mark('SCHEMA_CHECK')
        verify_worker_schema(held)
        held.rollback()  # Advisory lock is connection-scoped, not transactional.
        mark('EXISTING_RECORD_CHECK')
        with Session(engine,autoflush=False) as db:
            if owned_entities(db,plan,batch):
                commit('EXISTING_BATCH_MATCHED')
                return {'status':'ALREADY_APPLIED','inserted_rows':0}
            require_no_collisions(db,plan)
            if db.get(UniversitySettings,1) is not None:raise SetupConflict('Initial settings already exist; review setup order.',code='SETTINGS_ALREADY_EXIST')
        # No database transaction/row locks are held while prompting/hashing.
        hashes=collect_staff_hashes(plan,batch)
        mark('TRANSACTION')
        with Session(engine,autoflush=False) as db:
            with db.begin():
                commit('UNKNOWN_CHECK_READ_ONLY')
                mark('TRANSACTION_RECHECK')
                # Fresh, current reads and duplicate checks after local input.
                if owned_entities(db,plan,batch):raise SetupConflict('Batch changed during password entry; retry without overwriting.',code='BATCH_CHANGED_DURING_INPUT')
                require_no_collisions(db,plan)
                if db.get(UniversitySettings,1) is not None:raise SetupConflict('Settings changed during setup.',code='SETTINGS_ALREADY_EXIST')
                add_records(db,plan,batch,hashes)
                mark('COMMIT')
        commit('COMMITTED')
        mark('RECEIPT_PUBLICATION')
        receipt=dict(status='APPLIED',batch_id=batch['batch_id'],target=TARGETS[target],
            proposal_sha256=batch['proposal_sha256'],inserted_staff=len(plan.staff),
            inserted_sports=len(plan.sports),inserted_formats=sum(len(s.formats) for s in plan.sports),
            staff_verified=False,settings_initialized=False,activation=False,emails_sent=0,
            utc_committed=datetime.now(timezone.utc).isoformat())
        # If receipt publication fails after commit, the immutable batch IDs allow
        # the next invocation to identify all records without inserting duplicates.
        receipt_path=batch_path.with_name(batch_path.stem+'.receipt.json')
        temporary=receipt_path.with_suffix('.pending')
        temporary.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
        temporary.replace(receipt_path)
        return receipt
    finally:
        import sys
        primary=sys.exc_info()[1]
        failure=None
        actions=[]
        if held is not None:
            actions.extend([('LOCK_RELEASE','LOCK_RELEASE_FAILED',lambda:held.execute(text("SELECT RELEASE_LOCK('unisport:staff-catalog-initializer')"))),
                            ('CONNECTION_CLOSE','CONNECTION_CLOSE_FAILED',held.close)])
        actions.append(('ENGINE_CLOSE','ENGINE_CLOSE_FAILED',engine.dispose))
        for stage,code,operation in actions:
            diagnostic=CURRENT.get()
            if diagnostic is not None and primary is None and failure is None:
                diagnostic.mark(stage,persist=False)
            try:operation()
            except BaseException as cleanup_error:
                if diagnostic is not None:diagnostic.cleanup_issues.append(code)
                if primary is None and failure is None:failure=cleanup_error
        if failure is not None:raise failure


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self,_message):
        raise SetupConflict('Invalid command arguments; values are not logged.',code='ARGUMENTS_INVALID')


def main():
    mark('ARGUMENTS')
    parser=SafeArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--prepare-batch',action='store_true',help='Private local IDs only; no DB')
    mode.add_argument('--apply',action='store_true',help='Requires explicit owner DB-write approval; not activation')
    parser.add_argument('--target',choices=TARGETS)
    parser.add_argument('--batch',type=Path)
    parser.add_argument('--approved-proposal-sha256')
    parser.add_argument('--diagnostics-file',type=Path,help='Private initializer-diagnostic-*.json snapshot; never captures input/output streams')
    args=parser.parse_args()
    diagnostic=CURRENT.get()
    if diagnostic is not None:
        diagnostic.operation='APPLY' if args.apply else ('PREPARE_BATCH' if args.prepare_batch else 'PREVIEW')
    if args.diagnostics_file:
        destination=private_path(args.diagnostics_file)
        if not destination.name.startswith('initializer-diagnostic-') or not destination.parent.is_dir():
            raise SetupConflict('Invalid diagnostic destination.',code='PRIVATE_PATH_REJECTED')
        diagnostic=CURRENT.get()
        if diagnostic is not None:diagnostic.path=destination
    mark('PROPOSAL_LOAD')
    plan=SetupProposal.model_validate_json(args.plan.read_text(encoding='utf-8'))
    mark('PROPOSAL_VALIDATION')
    validate_proposal(plan)
    summary=plan.review_summary()
    if not args.prepare_batch and not args.apply:
        print(json.dumps(dict(summary,mode='OFFLINE_PREVIEW',settings_writes=0,
            planned_insert_rows=len(plan.staff)+len(plan.sports)+sum(len(s.formats) for s in plan.sports),
            staff_will_be_unverified=True),indent=2));return
    if not args.target or not args.batch:parser.error('Explicit --target and private --batch path required.')
    mark('PRIVATE_PATHS')
    path=private_path(args.batch)
    mark('DIRECTORY_PROTECTION')
    protect_private_parent()
    if args.prepare_batch:
        mark('BATCH_PREPARATION')
        if path.exists():
            batch=json.loads(path.read_text(encoding='utf-8'));validate_batch(plan,batch,args.target)
        else:
            batch=new_batch(plan,args.target)
            with path.open('x',encoding='utf-8') as output:output.write(json.dumps(batch,indent=2)+'\n')
        print(json.dumps(dict(status='PRIVATE_BATCH_PREPARED',proposal_sha256=summary['proposal_sha256'],database_connections=0,database_writes=0)));return
    if args.approved_proposal_sha256!=summary['proposal_sha256']:
        parser.error('Owner-approved proposal SHA-256 must match exactly before apply.')
    private_path(args.plan)
    mark('BATCH_VALIDATION')
    batch=json.loads(path.read_text(encoding='utf-8'));validate_batch(plan,batch,args.target)
    print(json.dumps(apply(plan,batch,args.target,path),indent=2))


def run_cli():
    diagnostic=Diagnostics()
    token=CURRENT.set(diagnostic)
    try:
        main()
        mark('COMPLETED')
        payload=diagnostic.finish('SUCCEEDED')
        print(json.dumps(payload))
        return 0
    except SystemExit as exc:
        if exc.code in (0,None):return 0
        payload=diagnostic.finish('FAILED','ARGUMENTS_INVALID')
        print(json.dumps(dict(payload,initializer_failed=True)));return 2
    except BaseException as exc:
        payload=diagnostic.finish('FAILED',error_code(exc,diagnostic),type(exc).__name__)
        print(json.dumps(dict(payload,initializer_failed=True)));return 1
    finally:CURRENT.reset(token)


if __name__=='__main__':raise SystemExit(run_cli())

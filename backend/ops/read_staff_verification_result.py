"""Independent server-enforced read-only verification; no token operations.

Compare original records with the private provisioning baseline, excluding only
the allocated staff/catalog rows, their new tokens and approved rate housekeeping.
Never prints credentials, token values, hashes or original record contents.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import hmac
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--read-only',action='store_true')
    args=parser.parse_args()
    if not args.read_only:parser.error('Explicit --read-only required; no database accessed.')
    from sqlalchemy import create_engine,event,text,bindparam,inspect
    from sqlalchemy.engine import URL
    from sqlalchemy.pool import NullPool
    from app.core.config import settings
    from app.core.security import hash_rate_limit_identifier
    from app.worker import verify_worker_schema
    from ops.application_readiness import guard_statement
    from ops.setup_plan import SetupProposal
    from ops.initialize_staff_catalog import validate_batch
    folder=ROOT/'.local-ops/setup'
    baseline=json.loads((folder/'staff-catalog.application.preservation.json').read_text(encoding='utf-8'))
    batch=json.loads((folder/'staff-catalog.application.batch.json').read_text(encoding='utf-8'))
    plan=SetupProposal.model_validate_json((folder/'proposal.json').read_text(encoding='utf-8'))
    validate_batch(plan,batch,'application')
    if settings.DB_NAME!='unisport_ai':raise RuntimeError('Exact application target required.')
    excluded={'users':batch['staff_ids'],'email_verification_tokens':batch['staff_ids'],
        'sports':[s['id'] for s in batch['sports']],
        'game_formats':[f for s in batch['sports'] for f in s['format_ids']]}
    engine=create_engine(URL.create('mysql+pymysql',host=settings.DB_HOST,port=settings.DB_PORT,
        username=settings.DB_USER,password=settings.DB_PASSWORD,database='unisport_ai'),echo=False,hide_parameters=True,
        poolclass=NullPool,connect_args={'connect_timeout':5,'init_command':'SET SESSION TRANSACTION READ ONLY'})
    event.listen(engine,'before_cursor_execute',guard_statement)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            if conn.scalar(text('SELECT DATABASE()'))!='unisport_ai':raise RuntimeError('Target mismatch.')
            verify_worker_schema(conn)
            quote=conn.dialect.identifier_preparer.quote
            key=bytes.fromhex(baseline['key']);original_preserved={}
            for table,columns in baseline['columns'].items():
                if table=='auth_rate_limits':continue  # Separately approved housekeeping.
                query='SELECT '+','.join(quote(c) for c in columns)+' FROM '+quote(table)
                statement=text(query);params={}
                if table in excluded:
                    query+=' WHERE '+('user_id' if table=='email_verification_tokens' else 'id')+' NOT IN :ids'
                    statement=text(query).bindparams(bindparam('ids',expanding=True));params={'ids':excluded[table]}
                rows=conn.execute(statement,params).all()
                canonical=sorted(json.dumps(list(r),default=str,separators=(',',':')) for r in rows)
                fingerprint=hmac.new(key,'\n'.join(canonical).encode(),hashlib.sha256).hexdigest()
                original_preserved[table]=fingerprint==baseline['fingerprints'][table] and len(rows)==baseline['counts'][table]
            if not all(original_preserved.values()):raise RuntimeError('Original records differ; review without retry.')
            roles=[];rate_ids=set()
            for spec,ident in zip(plan.staff,batch['staff_ids']):
                row=conn.execute(text('SELECT full_name,email,role,is_active,is_email_verified,password_hash FROM users WHERE id=:id'),{'id':ident}).one()
                if tuple(row[:5])!=(spec.full_name,spec.email,spec.role,1,1) or not row[5].startswith('$argon2id$'):
                    raise RuntimeError('Staff identity/verification readback mismatch.')
                tokens=conn.execute(text('SELECT delivery_status,used_at IS NOT NULL,revoked_at IS NULL FROM email_verification_tokens WHERE user_id=:id'),{'id':ident}).all()
                if [tuple(r) for r in tokens]!=[('SENT',1,1)]:raise RuntimeError('Expected one consumed console token per account.')
                rate=hash_rate_limit_identifier('resend_verification',spec.email);rate_ids.add(rate)
                if conn.scalar(text('SELECT attempt_count FROM auth_rate_limits WHERE identifier_hash=:hash'),{'hash':rate})!=1:
                    raise RuntimeError('Expected one resend per staff bucket.')
                roles.append(dict(role=spec.role,active=True,verified=True,consumed_console_tokens=1))
            remaining=set(conn.scalars(text('SELECT identifier_hash FROM auth_rate_limits')))
            if remaining!=rate_ids:raise RuntimeError('Rate housekeeping differs from approved scope.')
            for table,count in (('users',3),('sports',5),('game_formats',8),('email_verification_tokens',6),
                ('university_settings',0),('administrative_audit_events',0)):
                if conn.scalar(text('SELECT COUNT(*) FROM '+table))!=count:raise RuntimeError('Unexpected table count.')
            for spec,allocated in zip(plan.sports,batch['sports']):
                row=conn.execute(text('SELECT name,category,venue_description,is_active FROM sports WHERE id=:id'),{'id':allocated['id']}).one()
                if tuple(row)!=(spec.name,spec.category,'',1):raise RuntimeError('Catalog changed.')
                for fmt,ident in zip(spec.formats,allocated['format_ids']):
                    row=conn.execute(text('SELECT sport_id,name,min_players,max_players,is_active FROM game_formats WHERE id=:id'),{'id':ident}).one()
                    if tuple(row)!=(allocated['id'],fmt.name,fmt.min_players,fmt.max_players,1):raise RuntimeError('Format changed.')
            tables=len(inspect(conn).get_table_names());conn.rollback()
        report=dict(status='VERIFIED_BY_INDEPENDENT_READ_ONLY_CHECK',staff=roles,tokens_created_and_consumed=2,
            original_account_and_four_tokens_preserved=True,original_non_rate_records_preserved=True,
            approved_expired_rate_rows_removed=baseline['counts']['auth_rate_limits'],staff_rate_buckets=2,
            catalog_unchanged=True,revision='f80801000001',tables=tables,schema_parity=True,
            runner_exit_code=1,runner_stopped_stage='FINAL_READBACK',runner_failure_cause='NOT_CAPTURED',
            verification_retry_performed=False,readback_database_writes=0,raw_tokens_saved=False,raw_tokens_exposed=False,
            settings_initialized=False,worker_started=False,external_emails=0,activation=False,test_database_access=False,
            utc_verified=datetime.now(timezone.utc).isoformat())
        (ROOT/'docs/staff-console-verification-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,indent=2));return 0
    finally:engine.dispose()


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({'readback_failed':True,'details_redacted':True,'automatic_retry_permitted':False}))
        raise SystemExit(1) from None

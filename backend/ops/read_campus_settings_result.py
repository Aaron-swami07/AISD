"""Independent read-only validation of initial settings, audit and preservation."""
import argparse
from datetime import datetime,timezone
import hmac
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--read-only',action='store_true')
    args=parser.parse_args()
    if not args.read_only:parser.error('Explicit --read-only required; no connection made.')
    from sqlalchemy import create_engine,event,text,inspect
    from sqlalchemy.engine import URL
    from sqlalchemy.pool import NullPool
    from app.core.config import settings
    from app.worker import verify_worker_schema
    from ops.application_readiness import guard_statement
    from ops.setup_plan import SetupProposal
    from ops.campus_settings import load_request,command_for,fingerprint
    folder=ROOT/'.local-ops/setup'
    plan=SetupProposal.model_validate_json((folder/'proposal.json').read_text(encoding='utf-8'))
    request=load_request(plan,target='application');command=command_for(plan,request['request_id'])
    baseline=json.loads((folder/'campus-settings.application.preservation.json').read_text(encoding='utf-8'))
    batch=json.loads((folder/'staff-catalog.application.batch.json').read_text(encoding='utf-8'))
    actor=[ident for spec,ident in zip(plan.staff,batch['staff_ids']) if spec.role=='ADMINISTRATOR']
    assert len(actor)==1 and baseline['request_id']==request['request_id']
    assert settings.DB_NAME=='unisport_ai'
    engine=create_engine(URL.create('mysql+pymysql',host=settings.DB_HOST,port=settings.DB_PORT,
        username=settings.DB_USER,password=settings.DB_PASSWORD,database='unisport_ai'),echo=False,hide_parameters=True,
        poolclass=NullPool,connect_args={'connect_timeout':5,'init_command':'SET SESSION TRANSACTION READ ONLY'})
    event.listen(engine,'before_cursor_execute',guard_statement)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            assert conn.scalar(text('SELECT DATABASE()'))=='unisport_ai'
            verify_worker_schema(conn)
            key=bytes.fromhex(baseline['key']);quote=conn.dialect.identifier_preparer.quote
            for table,columns in baseline['columns'].items():
                if table in ('university_settings','administrative_audit_events'):continue
                rows=conn.execute(text('SELECT '+','.join(quote(c) for c in columns)+' FROM '+quote(table))).all()
                canonical=sorted(json.dumps(list(r),default=str,separators=(',',':')) for r in rows)
                actual=hmac.new(key,'\n'.join(canonical).encode(),hashlib.sha256).hexdigest()
                assert actual==baseline['fingerprints'][table] and len(rows)==baseline['counts'][table]
            row=conn.execute(text('SELECT id,version,campus_name,announcement,registration_enabled,lobby_creation_enabled,updated_by_user_id,updated_at FROM university_settings')).one()
            assert tuple(row[:7])==(1,1,command.campus_name,command.announcement,0,0,actor[0])
            audit=conn.execute(text('SELECT actor_user_id,target_user_id,settings_id,action,reason,before_state,after_state,request_id,payload_hash,occurred_at FROM administrative_audit_events')).one()
            expected_after={'version':1,**plan.campus.model_dump(mode='json')}
            assert tuple(audit[:5])==(actor[0],None,1,'SETTINGS_INITIALIZED',command.reason)
            assert json.loads(audit[5])=={} and json.loads(audit[6])==expected_after
            assert audit[7]==str(command.request_id) and audit[8]==fingerprint(command) and audit[9]==row[7]
            authority=conn.execute(text('SELECT role,is_active,is_email_verified FROM users WHERE id=:id'),{'id':actor[0]}).one()
            assert tuple(authority)==('ADMINISTRATOR',1,1)
            assert conn.scalar(text('SELECT COUNT(*) FROM university_settings'))==1
            assert conn.scalar(text('SELECT COUNT(*) FROM administrative_audit_events'))==1
            tables=len(inspect(conn).get_table_names());conn.rollback()
        report=dict(status='PASSED_INDEPENDENT_READ_ONLY_VERIFICATION',database='unisport_ai',
            campus_name=command.campus_name,announcement=command.announcement,settings_id=1,settings_version=1,
            registration_enabled=False,lobby_creation_enabled=False,settings_rows=1,audit_rows=1,
            audit_action='SETTINGS_INITIALIZED',audit_actor_matches_verified_administrator=True,
            audit_payload_request_timestamp_match=True,all_preexisting_records_preserved=True,
            revision='f80801000001',tables=tables,schema_parity=True,
            verification_database_writes=0,test_database_access=False,activation=False,worker_started=False,
            external_emails=0,passwords_saved=False,jwts_saved=False,utc_verified=datetime.now(timezone.utc).isoformat())
        (ROOT/'docs/campus-settings-application-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,indent=2));return 0
    finally:engine.dispose()


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception:
        print(json.dumps({'read_only_verification_failed':True,'details_redacted':True,'automatic_retry_permitted':False}))
        raise SystemExit(1) from None

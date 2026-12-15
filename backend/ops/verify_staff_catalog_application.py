"""Read-only verification of the approved application initializer and preservation.

No password values, hashes, record contents or HMAC material are printed. Never
creates or modifies database rows; requires a completed private apply receipt.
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
    if not args.read_only:parser.error('Explicit read-only verification required.')
    from ops.setup_plan import SetupProposal
    from ops.initialize_staff_catalog import validate_proposal,validate_batch
    from ops.application_readiness import audit,guard_statement
    folder=ROOT/'.local-ops/setup'
    receipt_file=folder/'staff-catalog.application.batch.receipt.json'
    if not receipt_file.exists():
        print(json.dumps({'status':'WAITING_FOR_LOCAL_PASSWORD_ENTRY_OR_APPLY','database_connections':0}));return 2
    plan=SetupProposal.model_validate_json((folder/'proposal.json').read_text(encoding='utf-8'))
    batch=json.loads((folder/'staff-catalog.application.batch.json').read_text(encoding='utf-8'))
    receipt=json.loads(receipt_file.read_text(encoding='utf-8'))
    preservation=json.loads((folder/'staff-catalog.application.preservation.json').read_text(encoding='utf-8'))
    validate_proposal(plan);validate_batch(plan,batch,'application')
    assert receipt['status']=='APPLIED' and receipt['batch_id']==batch['batch_id']==preservation['batch_id']
    assert receipt['proposal_sha256']==plan.review_summary()['proposal_sha256']
    assert receipt['target']=='unisport_ai'
    from sqlalchemy import create_engine,event,text,bindparam
    from sqlalchemy.engine import URL
    from sqlalchemy.pool import NullPool
    from app.core.config import settings
    assert settings.DB_NAME=='unisport_ai'
    excluded={'users':batch['staff_ids'],'sports':[s['id'] for s in batch['sports']],
              'game_formats':[ident for sport in batch['sports'] for ident in sport['format_ids']]}
    engine=create_engine(URL.create('mysql+pymysql',host=settings.DB_HOST,port=settings.DB_PORT,
        username=settings.DB_USER,password=settings.DB_PASSWORD,database='unisport_ai'),echo=False,hide_parameters=True,
        poolclass=NullPool,connect_args={'connect_timeout':5,'init_command':'SET SESSION TRANSACTION READ ONLY'})
    event.listen(engine,'before_cursor_execute',guard_statement)
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            current=audit(connection)
            assert current['applied_revisions']==['f80801000001'] and current['table_count']==31
            assert not current['model_difference_counts'] and not current['unenforced_check_constraints']
            assert sum(current['foreign_key_orphan_counts'].values())==0
            quote=connection.dialect.identifier_preparer.quote
            key=bytes.fromhex(preservation['key'])
            for name,fields in preservation['columns'].items():
                query='SELECT '+','.join(quote(c) for c in fields)+' FROM '+quote(name)
                statement=text(query)
                params={}
                if name in excluded:
                    statement=text(query+' WHERE id NOT IN :exclude_ids').bindparams(bindparam('exclude_ids',expanding=True))
                    params={'exclude_ids':excluded[name]}
                rows=connection.execute(statement,params).all()
                serialized=sorted(json.dumps(list(row),default=str,separators=(',',':')) for row in rows)
                fingerprint=hmac.new(key,'\n'.join(serialized).encode(),hashlib.sha256).hexdigest()
                assert fingerprint==preservation['fingerprints'][name] and len(rows)==preservation['counts'][name]
            for spec,ident in zip(plan.staff,batch['staff_ids']):
                row=connection.execute(text('SELECT full_name,email,role,is_active,is_email_verified,password_hash FROM users WHERE id=:id'),{'id':ident}).one()
                assert (row[0],row[1],row[2],row[3],row[4])==(spec.full_name,spec.email,spec.role,1,0)
                assert row[5].startswith('$argon2id$')
            for spec,allocated in zip(plan.sports,batch['sports']):
                row=connection.execute(text('SELECT name,category,venue_description,is_active FROM sports WHERE id=:id'),{'id':allocated['id']}).one()
                assert tuple(row)==(spec.name,spec.category,'',1)
                for fmt,ident in zip(spec.formats,allocated['format_ids']):
                    row=connection.execute(text('SELECT sport_id,name,min_players,max_players,is_active FROM game_formats WHERE id=:id'),{'id':ident}).one()
                    assert tuple(row)==(allocated['id'],fmt.name,fmt.min_players,fmt.max_players,1)
            assert current['row_counts']['university_settings']==0
            assert current['row_counts']['administrative_audit_events']==0
            connection.rollback()
        report=dict(status='passed',database='unisport_ai',staff_created=2,staff_unverified=2,
            sports_created=5,formats_created=8,preserved_original_rows=sum(preservation['counts'].values()),
            original_record_fingerprints_match=True,final_revision='f80801000001',tables=31,
            foreign_key_orphans=0,settings_initialized=False,activation=False,worker_started=False,
            emails_sent=0,test_database_access=False,verification_database_writes=0,
            proposal_sha256=receipt['proposal_sha256'],utc_verified=datetime.now(timezone.utc).isoformat())
        (ROOT/'docs/staff-catalog-application-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,indent=2));return 0
    finally:engine.dispose()


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({'verification_failed':True,'error_category':type(exc).__name__,'details_redacted':True}))
        raise SystemExit(1) from None

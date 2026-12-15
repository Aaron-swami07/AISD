"""Read-only feature activation evidence. Never sets activation state or writes DB.

Requires --application-read-only for live inspection; no ordinary API endpoints,
worker entry point, timetable generation, maintenance or migrations are invoked.
"""
import argparse
import ast
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def source_gate_evidence():
    gates={}
    for name in ('restrictions','attendance','administration'):
        path=ROOT/'app/services'/f'{name}.py'
        source=path.read_bytes()
        tree=ast.parse(source.decode('utf-8-sig'))
        methods=[node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='require_activation']
        if len(methods)!=1 or len(methods[0].body)!=1 or not isinstance(methods[0].body[0],ast.Raise):
            raise RuntimeError('Unexpected gate source; review rather than infer activation.')
        gates[name]={'state':'CLOSED_UNCONDITIONAL_RAISE','source_sha256':hashlib.sha256(source).hexdigest()}
    return gates


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--application-read-only',action='store_true')
    args=parser.parse_args()
    gates=source_gate_evidence()
    if not args.application_read_only:
        print(json.dumps({'mode':'SOURCE_ONLY','gates':gates,'database_connections':0,'activation':False},indent=2));return 0
    from sqlalchemy import create_engine,event,text
    from sqlalchemy.engine import URL
    from sqlalchemy.pool import NullPool
    from app.core.config import settings,ALLOWED_CONSOLE_EMAIL_ENVS
    from app.services.activation_readiness import inspect_activation_prerequisites
    from ops.application_readiness import guard_statement
    if settings.DB_NAME!='unisport_ai':raise RuntimeError('Exact application target required.')
    engine=create_engine(URL.create('mysql+pymysql',host=settings.DB_HOST,port=settings.DB_PORT,
        username=settings.DB_USER,password=settings.DB_PASSWORD,database='unisport_ai'),echo=False,hide_parameters=True,
        poolclass=NullPool,connect_args={'connect_timeout':5,'init_command':'SET SESSION TRANSACTION READ ONLY'})
    event.listen(engine,'before_cursor_execute',guard_statement)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            if conn.scalar(text('SELECT DATABASE()'))!='unisport_ai':raise RuntimeError('Target mismatch.')
            prerequisites=inspect_activation_prerequisites(conn)
            row=conn.execute(text('SELECT campus_name,version,registration_enabled,lobby_creation_enabled FROM university_settings WHERE id=1')).one()
            audit_count=int(conn.scalar(text("SELECT COUNT(*) FROM administrative_audit_events WHERE settings_id=1 AND action='SETTINGS_INITIALIZED'")))
            counts={table:int(conn.scalar(text('SELECT COUNT(*) FROM '+table))) for table in
                ('users','sports','game_formats','games','game_participants','game_participation_events',
                 'game_penalty_ledger','restriction_states','notifications','notification_deliveries','college_time_slots')}
            report={'database':'unisport_ai','review_utc':datetime.now(timezone.utc).isoformat(),
                'database_prerequisites_pass':prerequisites.ready,'database_blocker_codes':list(prerequisites.blockers),
                'gates':gates,'campus_name':row[0],'settings_version':row[1],
                'registration_enabled':bool(row[2]),'lobby_creation_enabled':bool(row[3]),
                'both_policy_switches_paused':not row[2] and not row[3],
                'initialization_audit_count':audit_count,'counts':counts,
                'console_mode_valid_for_local_demo':settings.EMAIL_DELIVERY_MODE=='console' and settings.APP_ENV.strip().lower() in ALLOWED_CONSOLE_EMAIL_ENVS,
                'source_startup_integrates_readiness': 'activation_readiness' in (ROOT/'app/main.py').read_text(encoding='utf-8'),
                'full_feature_activation_approved':False,'worker_operated':False,'external_emails':0,
                'database_writes':0,'test_database_access':False,'activation_performed':False,
                'conclusion':'DATABASE_PREREQUISITES_ONLY_PASS_SOURCE_AND_OPERATIONAL_ACCEPTANCE_PENDING' if prerequisites.ready else 'DATABASE_PREREQUISITES_BLOCKED'}
            conn.rollback()
        (ROOT/'docs/feature-activation-readiness.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,indent=2));return 0
    finally:engine.dispose()


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception:
        print(json.dumps({'review_failed':True,'details_redacted':True,'database_writes':0,'activation_performed':False}))
        raise SystemExit(1) from None

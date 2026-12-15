"""Prepared exact-sports localhost browser acceptance. Default --plan never connects.

--serve and --cleanup require new fixture-write approval and exclusive test use.
The exact review patch is loaded only in this process; never applied to source.
No app database, migration, background worker, external email or live activation.
"""
import argparse
from collections import Counter
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import secrets
import smtplib
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / '.local-ops/setup/sports-browser.json'
STOP = ROOT / '.local-ops/setup/sports-browser.stop'
RESULT = ROOT / 'docs/sports-browser-session-result.json'
USER_COUNT = 28  # Administrator, Coordinator, 26 Students; >25 for pagination.
TABLES = frozenset(('users', 'sports', 'game_formats', 'university_settings',
                    'administrative_audit_events', 'notifications', 'restriction_states',
                    'restriction_events', 'notification_deliveries'))


def approved():
    return (os.getenv('SPORTS_BROWSER_WRITE_APPROVED') == 'YES'
            and os.getenv('SPORTS_BROWSER_TEST_EXCLUSIVE') == 'YES')


async def allowed_request(request,*,accounts=None):
    path=request.url.path
    prefix='/api/v1'
    if not path.startswith(prefix+'/'):return False
    route=path[len(prefix):]
    # Every permitted GET is still subject to real role and exact route guards.
    if request.method=='GET':
        return route not in ('/games/slots',) # This GET generates timetable rows.
    if request.method=='POST' and route=='/auth/login':return True
    if request.method=='PATCH' and re.fullmatch(r'/notifications/[0-9a-fA-F-]{36}/read',route):return True
    if request.method=='PATCH' and re.fullmatch(r'/admin/users/[0-9a-fA-F-]{36}/access',route):
        # Never change the bootstrap staff or promote another Administrator in
        # this browser checkpoint. Only two allocated students may change access.
        targets={row['id'] for key,row in (accounts or {}).items() if key in ('student_01','student_02')}
        if route.split('/')[3] not in targets:return False
        try:body=await request.json()
        except (ValueError,TypeError):return False
        return (isinstance(body,dict) and body.get('role') in ('STUDENT','SPORTS_COORDINATOR')
                and type(body.get('is_active')) is bool)
    if request.method=='PUT' and route=='/admin/settings':
        try:body=await request.json()
        except (ValueError,TypeError):return False
        return (isinstance(body,dict) and body.get('registration_enabled') is False
                and body.get('lobby_creation_enabled') is False)
    return False


def browser_plan():
    from ops.prospective_sports import verified_sources
    verified_sources()
    return dict(status='PREPARED_NOT_RUN', database='unisport_ai_test',
                users=USER_COUNT, sports=1, formats=1, settings=1, audits=1,
                registration_enabled=False, lobby_creation_enabled=False,
                api='http://127.0.0.1:8001', frontend='http://127.0.0.1:5181',
                prospective_patch='PROCESS_LOCAL_ONLY', workers_started=False, notifications=3,
                action_scope='PAUSED_ADMIN_INBOX_ONLY', database_connections=0,
                fixture_writes=0, source_patch_applied=False)


def worker_guard(name, args):
    if name == 'subprocess.Popen':
        command = args[1]
        parts = command if isinstance(command, (list, tuple)) else [command]
        value = ' '.join(map(str, parts)).lower().replace('\\', '/')
        if any(key in value for key in ('app.worker', 'app/worker',
                'supervised_worker_harness', 'app.supervisor', 'app/supervisor')):
            raise RuntimeError('Workers are prohibited.')


def sql_scope(_conn, _cursor, statement, _params, _context, _many):
    sql = statement.strip()
    if re.match(r'^(CREATE|ALTER|DROP|TRUNCATE|RENAME|GRANT|REVOKE|USE)\b', sql, re.I):
        raise RuntimeError('Schema/permission changes are prohibited.')
    if re.search(r'`?unisport_ai`?\s*\.|\b(OUTFILE|DUMPFILE|LOAD_FILE)\b', sql, re.I):
        raise RuntimeError('Cross-application/file SQL is prohibited.')
    mutation = re.match(r'^(?:INSERT\s+INTO|DELETE\s+FROM|UPDATE)\s+`?(\w+)`?\b', sql, re.I)
    if re.match(r'^DELETE\s+FROM\s+`?penalty_waivers`?\b',sql,re.I):return # Shared scoped cleanup only.
    if mutation and mutation[1].lower() in TABLES:
        if sql.upper().startswith('UPDATE') and mutation[1].lower() not in {'users','university_settings','notifications','restriction_states'}:
            raise RuntimeError('Update outside approved browser action scope.')
        return
    if not re.match(r'^(SELECT|SHOW|DESCRIBE|SET|START\s+TRANSACTION)\b', sql, re.I):
        raise RuntimeError('SQL operation outside browser acceptance scope.')



def snapshot(engine):
    from sqlalchemy import inspect, text
    from tests.acceptance_schema import verify_test_schema
    with engine.connect() as db:
        db.exec_driver_sql('SET SESSION TRANSACTION READ ONLY')
        verify_test_schema(db)
        names = inspect(db).get_table_names()
        quote = db.dialect.identifier_preparer.quote
        definitions = {n: db.execute(text('SHOW CREATE TABLE ' + quote(n))).first()[1] for n in names}
        counts = {n: int(db.scalar(text('SELECT COUNT(*) FROM ' + quote(n)))) for n in names}
        fingerprints = {n: hashlib.sha256('\n'.join(sorted(
            json.dumps(list(r), default=str, separators=(',', ':'))
            for r in db.execute(text('SELECT * FROM ' + quote(n))))).encode()).hexdigest() for n in names}
        return dict(definitions=definitions, counts=counts, fingerprints=fingerprints)


def insert_fixtures(engine, state):
    from sqlalchemy.orm import Session
    from app.core.security import hash_password
    from app.models.user import User
    from app.models.sport import Sport, GameFormat
    from app.schemas.administration import SettingsCommand
    from ops.campus_settings import initialize_transaction
    hashed = hash_password(state['password'])
    with Session(engine) as db, db.begin():
        for key, account in state['accounts'].items():
            role = 'ADMINISTRATOR' if key == 'admin' else 'SPORTS_COORDINATOR' if key == 'coordinator' else 'STUDENT'
            db.add(User(id=account['id'], email=account['email'],
                full_name='Browser acceptance ' + key, password_hash=hashed, role=role,
                is_active=key != 'student_25', is_email_verified=key != 'student_26'))
        db.add(Sport(id=state['sport'], name='Browser acceptance sport', category='INDOOR',
                     venue_description='', is_active=True))
        db.flush()
        db.add(GameFormat(id=state['format'], sport_id=state['sport'], name='Browser acceptance format',
                          min_players=2, max_players=2, is_active=True))
    from app.models.notifications import Notification
    from app.utils.datetime import utc_now
    with Session(engine) as db, db.begin():
        for key in ('admin','coordinator','student_01'):
            ident=state['accounts'][key]['id']
            db.add(Notification(id=str(uuid4()),user_id=ident,game_id=None,
                source_key='sports-browser:'+ident,kind='FIXTURE',title='Browser fixture',
                body='Synthetic acceptance notification',created_at=utc_now(),read_at=None))
    command = SettingsCommand(request_id=state['request_id'], expected_version=0,
        reason='Temporary browser acceptance fixtures; test-owned cleanup required.',
        campus_name='Browser acceptance campus', announcement='',
        registration_enabled=False, lobby_creation_enabled=False)
    with Session(engine) as db:
        initialize_transaction(db, actor_id=state['accounts']['admin']['id'], command=command)


def cleanup(engine, state):
    from sqlalchemy import delete
    from sqlalchemy.orm import Session
    from app.models.user import User
    from app.models.sport import Sport, GameFormat
    from app.models.administration import UniversitySettings, AdministrativeAuditEvent
    admin = state['accounts']['admin']['id']
    ids = [a['id'] for a in state['accounts'].values()]
    # Every DELETE has an allocated ID/request scope; never reset a table.
    with Session(engine) as db, db.begin():
        from tests.mysql_fixture_cleanup import cleanup_user_children
        cleanup_user_children(db, ids)
        db.execute(delete(AdministrativeAuditEvent).where(
            AdministrativeAuditEvent.actor_user_id.in_(ids)))
        db.execute(delete(UniversitySettings).where(UniversitySettings.id == 1,
                    UniversitySettings.updated_by_user_id.in_(ids)))
        db.execute(delete(GameFormat).where(GameFormat.id == state['format']))
        db.execute(delete(Sport).where(Sport.id == state['sport']))
        db.execute(delete(User).where(User.id.in_([a['id'] for a in state['accounts'].values()])))


def write_state(state):
    # Path and parent are ACL-protected before any fixture or credential write.
    from ops.initialize_staff_catalog import private_path
    private_path(STATE)
    temporary = STATE.with_name('sports-browser.pending.json')
    private_path(temporary)
    with temporary.open('x', encoding='utf-8') as output:
        json.dump(state, output)
    temporary.replace(STATE)


def serve(engine, state, counts):
    # The caller holds the exact overlay across fixture initialization as well:
    # initialize_transaction imports AdministrationService and must not cache the
    # current module before installing the prospective loader.
    from app.main import create_app
    from fastapi.responses import JSONResponse
    import uvicorn
    import asyncio
    from ops.sports_browser_faults import take_fault,apply_fault
    application = create_app()

    @application.middleware('http')
    async def record_status(request, call_next):
        # No body, query, header, credentials or tokens are logged.
        if not await allowed_request(request,accounts=state['accounts']):
            response = JSONResponse(status_code=503, content={'detail': 'Outside paused browser acceptance scope.'})
        else:
            fault=take_fault(request.method,request.url.path)
            if fault:counts['FAULT '+fault]+=1
            response = await apply_fault(fault,request,call_next,sleep=asyncio.sleep)
        path = re.sub(r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', '{id}', request.url.path)
        known = {'/api/v1/auth/login', '/api/v1/auth/me', '/api/v1/admin/capabilities',
            '/api/v1/admin/users', '/api/v1/admin/analytics', '/api/v1/admin/settings', '/api/v1/admin/audit'}
        key = request.method + ' ' + (path if path in known else 'OTHER') + ' ' + str(response.status_code)
        counts[key] += 1
        return response

    class BrowserServer(uvicorn.Server):
        async def on_tick(self, counter):
            if STOP.exists():
                self.should_exit = True
            return await super().on_tick(counter)

    print(json.dumps(dict(status='BROWSER_FIXTURES_READY', users=USER_COUNT,
        api='http://127.0.0.1:8001', credentials='PRIVATE_LOCAL_FILE_ONLY',
        database='unisport_ai_test', request_database_mode='EXACT_PROSPECTIVE_ROUTE_POOLS')), flush=True)
    BrowserServer(uvicorn.Config(application, host='127.0.0.1', port=8001,
        access_log=False, log_config=None, log_level='critical', workers=1)).run()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--plan', action='store_true')
    mode.add_argument('--serve', action='store_true')
    mode.add_argument('--cleanup', action='store_true')
    args = parser.parse_args()
    if not args.serve and not args.cleanup:
        print(json.dumps(browser_plan())); return 0
    if not approved():
        parser.error('Explicit browser fixture-write approval and exclusive test availability required.')
    from dotenv import dotenv_values
    values = dotenv_values(ROOT / '.env')
    cfg = {k: os.getenv('TEST_DB_' + k) or values.get('TEST_DB_' + k)
           for k in ('HOST', 'PORT', 'NAME', 'USER', 'PASSWORD')}
    if not all(cfg.values()) or cfg['NAME'] != 'unisport_ai_test':
        raise RuntimeError('Exact separate test configuration required.')
    from sqlalchemy import create_engine, event
    from sqlalchemy.engine import Engine, URL
    from sqlalchemy.pool import NullPool
    def endpoint_guard(_dialect, _record, _args, params):
        if (params.get('host'), int(params.get('port', 3306)), params.get('database')) != (cfg['HOST'], int(cfg['PORT']), cfg['NAME']):
            raise RuntimeError('Application/non-test database connection prohibited.')
    event.listen(Engine, 'do_connect', endpoint_guard)
    event.listen(Engine, 'before_cursor_execute', sql_scope)
    sys.addaudithook(worker_guard)
    def no_email(*_args, **_kwargs): raise RuntimeError('External email prohibited.')
    smtplib.SMTP = smtplib.SMTP_SSL = no_email
    for key, value in cfg.items(): os.environ['DB_' + key] = str(value)
    os.environ.update(APP_ENV='test', DEBUG='false', EMAIL_DELIVERY_MODE='console')
    from ops.prospective_sports import verified_sources
    verified_sources()
    url = URL.create('mysql+pymysql', host=cfg['HOST'], port=int(cfg['PORT']),
                     database=cfg['NAME'], username=cfg['USER'], password=cfg['PASSWORD'])
    engine = create_engine(url, echo=False, hide_parameters=True, poolclass=NullPool,
        connect_args={'connect_timeout': 5, 'read_timeout': 30, 'write_timeout': 30})
    from app.db.timezone import configure_mysql_utc_session
    configure_mysql_utc_session(engine)
    from ops.initialize_staff_catalog import protect_private_parent, private_path
    protect_private_parent(); private_path(STATE)
    from ops.prospective_sports import load_overlay
    with load_overlay():
        return run_session(engine, args)


def run_session(engine, args):
    counts = Counter(); state = None; restored = False; fixture_unchanged = None
    try:
        if args.cleanup:
            state = json.loads(STATE.read_text(encoding='utf-8'))
        else:
            if STATE.exists() or STOP.exists(): raise RuntimeError('Review prior browser state/stop marker before setup.')
            baseline = snapshot(engine)
            if any(n for name, n in baseline['counts'].items() if name != 'alembic_version'):
                raise RuntimeError('Empty exclusive baseline required; existing rows are never reset.')
            accounts = {}
            for key in ['admin', 'coordinator', *('student_%02d' % n for n in range(1, 27))]:
                ident = str(uuid4()); accounts[key] = dict(id=ident, email='browser-' + ident + '@kletech.ac.in')
            state = dict(target='unisport_ai_test', accounts=accounts, password=secrets.token_urlsafe(32) + 'A9',
                sport=str(uuid4()), format=str(uuid4()), request_id=str(uuid4()), baseline=baseline)
            write_state(state)  # Durable cleanup IDs before the first INSERT.
            insert_fixtures(engine, state)
            state['fixture_snapshot'] = snapshot(engine); write_state(state)
            expected = {**baseline['counts'], 'users': USER_COUNT, 'sports': 1,
                        'game_formats': 1, 'university_settings': 1, 'administrative_audit_events': 1, 'notifications': 3}
            if state['fixture_snapshot']['counts'] != expected:
                raise RuntimeError('Unexpected fixture row counts; stop and clean only allocated records.')
            serve(engine, state, counts)
    finally:
        try:
            if state is not None:
                if state.get('target') != 'unisport_ai_test': raise RuntimeError('Private fixture target mismatch.')
                if state.get('fixture_snapshot'):
                    fixture_unchanged = snapshot(engine) == state['fixture_snapshot']
                cleanup(engine, state)
                restored = snapshot(engine) == state['baseline']
                report = dict(status='CLEANED' if restored else 'CLEANUP_REVIEW_REQUIRED',
                    normalized_patch_sha256=json.loads((ROOT/'ops/sports-activation.manifest.json').read_text())['patch_sha256'],
                    baseline_restored=restored, fixture_snapshot_unchanged=fixture_unchanged, intentional_actions_allowed=True,
                    http_status_counts=dict(counts), browser_checks_require_separate_observation=True,
                    application_access=False, source_patch_applied=False, migrations=0,
                    mysql_schema_changes=0, workers_started=False, external_emails=0)
                RESULT.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
                if restored:
                    STATE.unlink(missing_ok=True); STOP.unlink(missing_ok=True)
                    from ops.sports_browser_faults import CONTROL,CONSUMED
                    for marker in (CONTROL,CONSUMED):
                        if marker.is_symlink():raise RuntimeError('Unsafe fault marker during cleanup.')
                        marker.unlink(missing_ok=True)
                print(json.dumps(report), flush=True)
        finally:
            engine.dispose()
    return 0 if restored else 1


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    try:
        raise SystemExit(main())
    except Exception:
        print(json.dumps(dict(status='BROWSER_RUN_STOPPED', details_redacted=True,
                             retry_requires_review=True)), flush=True)
        raise SystemExit(1) from None

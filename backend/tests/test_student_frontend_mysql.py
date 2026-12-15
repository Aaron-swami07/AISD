"""Populated student frontend acceptance. Requires explicit test-write approval.

Real JS clients -> isolated HTTP FastAPI -> unisport_ai_test. No external
email, migrations, timetable generation, gate overrides or application DB access.
"""
import json
import secrets
import shutil
import socket
import subprocess
import threading
import time
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
import uvicorn
from sqlalchemy import delete, event, inspect, select, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import engine as application_engine, get_db
from app.main import create_app
from app.models.enums import GameStatus, ParticipantStatus, SportCategory, UserRole
from app.models.game import Game, GameParticipant
from app.models.sport import GameFormat, Sport
from app.models.user import User
from app.services.email_service import EmailService
from app.services.restrictions import RestrictionService, RestrictionUnavailable
from app.utils.datetime import utc_now

pytestmark = pytest.mark.integration

NODE_FLOW = r"""
import {readFileSync} from 'node:fs';
const c=JSON.parse(readFileSync(0,'utf8'));
const {createAuthClient}=await import(c.authModule);
const {createGamesClient,appendGames,selectGames,isUpcoming,openSeats,campusDay}=await import(c.gamesModule);
const checks=[];
const check=(ok,label)=>{if(!ok)throw new Error(label);checks.push(label);};
async function rejected(operation,status,label){try{await operation();}catch(e){check(e.status===status,label);return;}throw new Error(label);}
try{
 const storageRows=new Map();
 const storage={getItem:k=>storageRows.get(k),setItem:(k,v)=>storageRows.set(k,v),removeItem:k=>storageRows.delete(k)};
 const auth=createAuthClient({base:c.base,storage});
 const user=await auth.login(c);check(user.id===c.actor,'login and protected profile');
 const api=createGamesClient(auth);
 const sports=await api.sports();
 check(sports.some(s=>s.id===c.sports[0]&&s.game_formats.some(f=>f.id===c.formats[0])),'catalog includes fixture sport/format');
 let page=await api.list({sport:c.sports[0],status:'COMPLETED'});
 check(page.items.length===50&&!!page.next_cursor,'first page uses real 50-item cursor boundary');
 const next=await api.list({sport:c.sports[0],status:'COMPLETED',cursor:page.next_cursor});
 const history=appendGames(page.items,next.items);
 check(next.items.length===1&&next.next_cursor===null&&history.length===51,'second page no omissions or duplicates');
 check(history.every(g=>g.status==='COMPLETED'&&g.sport.id===c.sports[0]),'server sport and status filters');
 const confirmed=await api.list();
 check(confirmed.items.length===2&&confirmed.items.every(g=>g.status==='CONFIRMED'),'default confirmed discovery');
 const active=await api.list({status:''});
 check(active.items.length===3&&active.items.every(g=>['CONFIRMED','IN_PROGRESS'].includes(g.status)),'default backend active statuses');
 check(active.items.filter(g=>g.is_owner).length===2,'hosting uses server ownership');
 const transferred=active.items.find(g=>g.id===c.transferred);
 check(transferred.is_owner&&!transferred.is_creator,'current owner distinct from original creator');
 const own=confirmed.items.find(g=>g.id===c.owned),full=confirmed.items.find(g=>g.id===c.full);
 check(own.is_owner&&own.is_creator&&own.confirmed_player_count===1,'legacy owner and confirmed count');
 check(!full.is_owner&&full.confirmed_player_count===2&&openSeats(full)===0,'other owner and full lobby');
 const open=selectGames(confirmed.items,{availability:'open'},c.now);
 check(open.length===1&&open[0].id===c.owned,'upcoming open-seat discovery filter');
 check(selectGames(confirmed.items,{availability:'full'},c.now)[0].id===c.full,'full-lobby filter');
 check(selectGames(confirmed.items,{query:c.sportName.toUpperCase()},c.now).length===1,'case-insensitive sport search');
 check(selectGames(confirmed.items,{query:'NO_MATCH_'+c.actor},c.now).length===0,'empty search results');
 check(selectGames(confirmed.items,{date:campusDay(own.scheduled_start_at)},c.now).some(g=>g.id===own.id),'campus date filter');
 check(selectGames(confirmed.items,{sort:'spots'},c.now)[0].id===own.id,'seat-count sorting');
 const detail=await api.detail(c.owned);
 check(detail.id===own.id&&detail.actual_end_at===null&&detail.starting_slot_id===null,'legacy detail retains missing schedule fields');
 check(!('creator_id' in detail)&&!('participants' in detail)&&!('password_hash' in detail),'public detail excludes private identities');
 check(!history.some(g=>isUpcoming(g,c.now)),'completed games excluded from upcoming dashboard');
 check((await api.list({sport:c.sports[1]})).items.every(g=>g.sport.id===c.sports[1]),'second sport server filter');
 check((await api.list({status:'CANCELLED'})).items.length===1,'cancelled games separate from active discovery');
 await rejected(()=>api.detail(c.missing),404,'missing lobby 404');
 await rejected(()=>api.list({cursor:'invalid-test-cursor'}),422,'invalid cursor 422');
 const anonymous=createGamesClient(createAuthClient({base:c.base}));
 await rejected(()=>anonymous.list(),401,'missing JWT 401');
 auth.logout();check(storageRows.size===0,'logout clears tab session');
 console.log('PASS '+checks.length+' populated frontend checks: '+checks.join('; '));
}catch(error){console.error('Acceptance failed at check: '+error.message);process.exitCode=1;}
"""


def snapshot(engine):
    with engine.connect() as db:
        assert db.scalar(text('SELECT DATABASE()')) == 'unisport_ai_test'
        from tests.acceptance_schema import verify_test_schema
        verify_test_schema(db)
        inspector = inspect(db)
        names = inspector.get_table_names()
        for name, table in Base.metadata.tables.items():
            assert name in names
            assert {c['name'] for c in inspector.get_columns(name)} == set(table.columns.keys())
        counts = {name: db.scalar(text(f'SELECT COUNT(*) FROM `{name}`')) for name in names}
        schema = {name: {kind: getattr(inspector, 'get_' + kind)(name) for kind in
                       ('columns', 'pk_constraint', 'foreign_keys', 'indexes', 'unique_constraints', 'check_constraints')}
                  for name in names}
        return counts, json.dumps(schema, default=str, sort_keys=True)


def test_populated_student_frontend_http(test_db_engine, monkeypatch):
    engine = test_db_engine
    assert engine.url.database == 'unisport_ai_test'
    baseline = snapshot(engine)
    assert all(n == 0 for table, n in baseline[0].items() if table != 'alembic_version'), 'Expected empty isolated test DB; no fixtures were written.'
    print('PASS read-only preflight: dedicated test DB, revision f80801000001, empty data tables, full schema inspected')
    node = shutil.which('node')
    assert node
    password = secrets.token_urlsafe(28) + 'A7'
    marker = uuid4().hex
    users = [str(uuid4()) for _ in range(2)]
    sports = [str(uuid4()) for _ in range(2)]
    formats = [str(uuid4()) for _ in range(2)]
    game_ids = [str(uuid4()) for _ in range(55)]
    email = f'student-read-{marker}@kletech.ac.in'
    now = utc_now()
    factory = sessionmaker(bind=engine, autoflush=False)
    email_attempts = []

    def forbid_email(*args, **kwargs):
        email_attempts.append(True)
        raise RuntimeError('Email is forbidden in student acceptance')

    def forbid_application_db(*args, **kwargs):
        raise RuntimeError('Application DB access is forbidden in student acceptance')

    def read_only_sql(connection, cursor, statement, parameters, context, executemany):
        if not statement.lstrip().upper().startswith(('SELECT ', 'SHOW ', 'DESCRIBE ', 'EXPLAIN ')):
            raise RuntimeError('HTTP reads attempted a database write')

    monkeypatch.setattr(EmailService, 'send_verification_email', staticmethod(forbid_email))
    monkeypatch.setattr('smtplib.SMTP', forbid_email)
    monkeypatch.setattr('smtplib.SMTP_SSL', forbid_email)
    event.listen(application_engine, 'do_connect', forbid_application_db)
    application = create_app()

    def test_db():
        with factory() as db:
            db.info['session_factory'] = factory
            try:
                yield db
            except Exception:
                db.rollback()
                raise

    application.dependency_overrides[get_db] = test_db
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    server = uvicorn.Server(uvicorn.Config(application, log_level='critical', access_log=False, lifespan='off'))
    thread = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
    reads_guarded = False
    try:
        with factory() as db:
            # Clearly test-owned verified accounts; no registration or email workflow.
            for index, user_id in enumerate(users):
                db.add(User(id=user_id, full_name='Student Read Acceptance', email=email if index == 0 else f'other-read-{marker}@kletech.ac.in',
                            password_hash=hash_password(password), role=UserRole.STUDENT, is_active=True, is_email_verified=True))
            for index, sport_id in enumerate(sports):
                db.add(Sport(id=sport_id, name=f'Read fixture {marker} {index}', category=SportCategory.OUTDOOR,
                             venue_description='Test-only catalog field', is_active=True))
            db.flush()
            for index, format_id in enumerate(formats):
                db.add(GameFormat(id=format_id, sport_id=sports[index], name='Fixture doubles', min_players=2, max_players=2, is_active=True))
            db.flush()
            # 51 historical games cross the real frontend's 50-row page size;
            # equal timestamps also exercise the UUID cursor tiebreaker.
            for index, game_id in enumerate(game_ids):
                status = GameStatus.COMPLETED if index < 51 else [GameStatus.CONFIRMED, GameStatus.CONFIRMED, GameStatus.IN_PROGRESS, GameStatus.CANCELLED][index - 51]
                creator = users[0] if index == 51 else users[1]
                db.add(Game(id=game_id, creator_id=creator, current_owner_id=users[0] if index == 53 else None,
                            game_format_id=formats[1] if index == 52 else formats[0],
                            scheduled_start_at=now - timedelta(days=1) if index < 51 else now + timedelta(days=1, hours=index - 51),
                            status=status, target_player_count=2, minimum_player_count=2))
            db.flush()
            for game_index, participant_users in ((51, [users[0]]), (52, users), (53, [users[0]])):
                for user_id in participant_users:
                    db.add(GameParticipant(game_id=game_ids[game_index], user_id=user_id, status=ParticipantStatus.CONFIRMED))
            db.commit()
        print('PASS test-owned fixtures: 2 students, 2 sports/formats, 55 games, 4 participation rows; no slots generated')
        event.listen(engine, 'before_cursor_execute', read_only_sql)
        reads_guarded = True
        thread.start()
        deadline = time.monotonic() + 10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(.05)
        assert server.started
        root = Path(__file__).resolve().parents[2]
        config = {'authModule': (root / 'src/auth-api.mjs').as_uri(), 'gamesModule': (root / 'src/games-api.mjs').as_uri(),
                  'base': f'http://127.0.0.1:{listener.getsockname()[1]}/api/v1', 'email': email, 'password': password,
                  'actor': users[0], 'sports': sports, 'formats': formats, 'owned': game_ids[51], 'full': game_ids[52],
                  'transferred': game_ids[53], 'missing': str(uuid4()), 'now': int(now.timestamp() * 1000), 'sportName': f'Read fixture {marker} 0'}
        result = subprocess.run([node, '--input-type=module', '-e', NODE_FLOW], input=json.dumps(config), text=True,
                                capture_output=True, timeout=60)
        if result.returncode:
            # Node prints checkpoint labels only; never API bodies, passwords or JWTs.
            print(result.stdout.strip())
            print(result.stderr.strip())
            raise RuntimeError('Populated frontend acceptance failed')
        print(result.stdout.strip())
        with factory() as db:
            with pytest.raises(RestrictionUnavailable):
                RestrictionService(db).require_activation()
        assert not email_attempts
        print('PASS real restriction gate still closed; all HTTP reads protected against SQL writes; zero email attempts')
    finally:
        server.should_exit = True
        if thread.ident is not None:
            thread.join(timeout=10)
        listener.close()
        try:
            assert not thread.is_alive(), 'Isolated server failed to stop'
            if reads_guarded:
                event.remove(engine, 'before_cursor_execute', read_only_sql)
            with factory() as db:
                db.execute(delete(GameParticipant).where(GameParticipant.game_id.in_(game_ids)))
                db.execute(delete(Game).where(Game.id.in_(game_ids)))
                db.execute(delete(GameFormat).where(GameFormat.id.in_(formats)))
                db.execute(delete(Sport).where(Sport.id.in_(sports)))
                db.execute(delete(User).where(User.id.in_(users)))
                db.commit()
            assert snapshot(engine) == baseline, 'Post-cleanup row counts or schema differ from baseline'
            print('PASS UUID-scoped cleanup: all 24 table counts and schema/constraints/indexes match baseline')
        finally:
            application.dependency_overrides.clear()
            event.remove(application_engine, 'do_connect', forbid_application_db)

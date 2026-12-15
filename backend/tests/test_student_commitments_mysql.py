"""Prepared real-client HTTP/MySQL scenario. Requires separate write approval.

No gate overrides, schema changes, migrations, emails or application connections.
Only setup/cleanup writes; all SQL during HTTP checks is guarded read-only.
"""
import json
import os
from datetime import timedelta
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import threading
import time
from uuid import uuid4

import pytest
import uvicorn
from sqlalchemy import delete, event, select
from sqlalchemy.orm import Session

from tests.test_administration_mysql import admin_env
from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.main import create_app
from app.models.enums import GameStatus, ParticipantStatus, SportCategory, UserRole
from app.models.game import Game, GameParticipant
from app.models.sport import Sport, GameFormat
from app.models.user import User
from app.models.waitlist import WaitlistEntry, WaitlistOffer
from app.services.student_commitments import StudentCommitmentsService

pytestmark = pytest.mark.integration

FLOW = r"""
import {readFileSync} from 'node:fs';
const c=JSON.parse(readFileSync(0,'utf8'));
const {createAuthClient}=await import(c.authModule);
const {createStudentClient,appendPersonal,personalOfferSeconds}=await import(c.studentModule);
const {createLobbyClient,lobbyGate}=await import(c.lobbyModule);
const {createAdminClient}=await import(c.adminModule);
const checks=[],calls=[];
function check(ok,label){if(!ok)throw Error(label);checks.push(label);}
async function rejected(operation,status,label){try{await operation();}catch(e){if(e.status!==status)throw Error(label+': '+e.status);checks.push(label);return;}throw Error(label+': unexpectedly succeeded');}
const auth=createAuthClient({base:c.base,fetcher:async(url,options)=>{
 calls.push({path:new URL(url).pathname,method:options.method});
 const response=await fetch(url,options);
 if(url.includes('/students/me/')&&response.ok&&response.headers.get('cache-control')!=='private, no-store')throw Error('Private caching header missing');
 return response;
}}),api=createStudentClient(auth);
const other=token=>createStudentClient(createAuthClient({base:c.base,storage:{getItem:()=>token,removeItem:()=>{}}}));
try{
 const user=await auth.login({email:c.email,password:c.password});
 check(user.id===c.actor&&user.role==='STUDENT','real login and protected profile');
 const first=await api.schedule();
 check(first.total===11&&first.items.length===10&&!!first.next_cursor,'joined total independent of loaded campus games');
 const tail=await api.schedule({cursor:first.next_cursor}),joined=appendPersonal(first.items,tail.items);
 check(tail.total===11&&tail.next_cursor===null&&joined.length===11,'joined keyset pages have no omissions or duplicates');
 check(joined.map(g=>g.id).join('|')===c.schedule.join('|'),'stable scheduled-time and UUID order, including equal times');
 check(joined.filter(g=>g.is_owner).length===1,'current ownership distinct from creator and membership');
 check(joined.every(g=>g.actual_end_at===null),'legacy end times are never invented');
 check(joined.some(g=>g.status==='IN_PROGRESS'),'in-progress joined game remains visible');
 check(!c.excluded.some(id=>joined.some(g=>g.id===id)),'left, completed, cancelled and owner-only games excluded');
 check(!JSON.stringify(first).includes(c.other)&&!JSON.stringify(first).includes('password_hash')&&!JSON.stringify(first).includes('owner_id')&&!JSON.stringify(first).includes('venue_description'),'private response excludes other identities and credentials');
 const wait=await api.waitlist(),rest=await api.waitlist({cursor:wait.next_cursor}),waiting=appendPersonal(wait.items,rest.items);
 check(wait.total===12&&wait.items.length===10&&!!wait.next_cursor&&rest.next_cursor===null&&waiting.length===12,'waitlist totals and pagination are independent');
 check(waiting.every(e=>c.waiting.includes(e.game.id)),'only actor upcoming WAITING records included');
 check(waiting.filter(e=>e.offer_state==='OPEN').length===1,'only current game-bound open offer exposed');
 const open=waiting.find(e=>e.offer_state==='OPEN'),expired=waiting.find(e=>e.offer_state==='EXPIRED');
 check(open.offer.id===c.offer&&Date.parse(open.offer.expires_at)===Date.parse(c.expires),'stored offer deadline retained');
 check(personalOfferSeconds(open,rest.server_time)>0&&personalOfferSeconds(open,rest.server_time)<=600,'countdown uses server time and at most ten minutes');
 check(personalOfferSeconds(open,rest.server_time,600000)===0,'elapsed countdown expires without restarting or extending');
 check(expired&&!expired.offer&&waiting.some(e=>e.offer_state==='UNAVAILABLE'&&!e.offer),'expired and cross-game offers do not grant claims');
 await rejected(()=>api.waitlist({cursor:first.next_cursor}),422,'cross-feed cursor rejected');
 await rejected(()=>api.schedule({cursor:'invalid'}),422,'malformed cursor rejected');
 const empty=await other(c.tokens.empty).schedule();
 check(empty.total===0&&empty.items.length===0&&empty.next_cursor===null,'another student has a genuine empty schedule');
 await rejected(()=>other(c.tokens.admin).schedule(),403,'administrator cannot read student-only personal endpoint');
 await rejected(()=>other(c.tokens.coordinator).waitlist(),403,'coordinator cannot read student-only personal endpoint');
 await rejected(()=>createStudentClient(createAuthClient({base:c.base})).schedule(),401,'missing JWT rejected');
 const capabilities=await createAdminClient(createAuthClient({base:c.base,storage:{getItem:()=>c.tokens.admin}})).capabilities();
 check(!capabilities.user_management&&!capabilities.configuration&&!capabilities.administrative_audit&&Object.values(lobbyGate).every(v=>v===false),'deployment capabilities and frontend gates remain closed');
 await rejected(()=>createLobbyClient(auth).join(c.schedule[0]),503,'join remains publicly deployment-gated');
 check(calls.filter(call=>call.path.includes('/students/me/')).every(call=>call.method==='GET'),'personal clients issue no mutations');
 console.log(JSON.stringify({checks:checks.length}));
}catch(error){console.error('Personal commitments checkpoint failed: '+error.message);process.exitCode=1;}
"""


@pytest.fixture
def commitments_env(request):
    if os.getenv('STUDENT_COMMITMENTS_WRITE_APPROVED') != '1':
        pytest.skip('Separate populated student-commitments fixture-write approval required.')
    return request.getfixturevalue('admin_env')


def test_personal_schedule_waitlist_frontend_over_http(commitments_env, monkeypatch):
    env = commitments_env
    monkeypatch.setattr(settings, 'JWT_SECRET_KEY', 'student-commitments-local-acceptance-signing-secret')
    monkeypatch.setattr(settings, 'JWT_ALGORITHM', 'HS256')
    ids = {key: str(uuid4()) for key in ('other', 'empty', 'coordinator', 'sport', 'format')}
    password = secrets.token_urlsafe(28)+'A7'
    password_hash = hash_password(password)
    game_ids, schedule_ids, waiting_ids, excluded = [], [], [], []
    listener = None
    thread = None
    server = None
    read_guard_installed = False
    def read_only(connection, cursor, statement, parameters, context, executemany):
        if not statement.lstrip().upper().startswith(('SELECT ', 'SHOW ')):
            raise RuntimeError('HTTP personal acceptance may not write any database records')
    try:
        with Session(env.engine) as db:
            now = StudentCommitmentsService(db).now()
            actor = db.get(User, env.ids['student'])
            actor.password_hash = password_hash
            email = actor.email
            for key in ('other', 'empty', 'coordinator'):
                db.add(User(id=ids[key], full_name='Personal fixture '+key, email=ids[key]+'@kletech.ac.in',
                    password_hash=password_hash, role=UserRole.SPORTS_COORDINATOR if key == 'coordinator' else UserRole.STUDENT,
                    is_active=True, is_email_verified=True))
            db.add(Sport(id=ids['sport'], name='Personal fixture '+ids['sport'], category=SportCategory.INDOOR,
                venue_description='Existing legacy field; not returned by personal reads', is_active=True))
            db.flush()
            db.add(GameFormat(id=ids['format'], sport_id=ids['sport'], name='Personal fixture format', min_players=2, max_players=4, is_active=True))
            db.flush()
            def game(status=GameStatus.CONFIRMED, start=None, creator=None, owner=None):
                ident = str(uuid4())
                game_ids.append(ident)
                db.add(Game(id=ident, creator_id=creator or ids['other'], current_owner_id=owner,
                    game_format_id=ids['format'], scheduled_start_at=start or now+timedelta(days=3),
                    target_player_count=2, minimum_player_count=2, status=status))
                db.flush()
                return ident
            def member(ident, user, status=ParticipantStatus.CONFIRMED):
                db.add(GameParticipant(game_id=ident, user_id=user, status=status))
            # More than a public discovery page of unrelated games comes first.
            for _ in range(55):
                member(game(start=now+timedelta(days=1)), ids['other'])
            for i in range(11):
                ident = game(status=GameStatus.IN_PROGRESS if i == 0 else GameStatus.CONFIRMED,
                    start=now-timedelta(minutes=20) if i == 0 else now+timedelta(days=3),
                    owner=env.ids['student'] if i == 1 else ids['other'])
                schedule_ids.append(ident)
                member(ident, env.ids['student'])
            for status, participation in ((GameStatus.CONFIRMED, ParticipantStatus.LEFT),
                (GameStatus.COMPLETED, ParticipantStatus.CONFIRMED), (GameStatus.CANCELLED, ParticipantStatus.CONFIRMED)):
                ident = game(status=status)
                excluded.append(ident)
                member(ident, env.ids['student'], participation)
            excluded.append(game(creator=env.ids['student']))  # Ownership alone is not membership.
            for i in range(12):
                ident = game()
                waiting_ids.append(ident)
                member(ident, ids['other'])
                offer_id = None
                if i < 3:
                    offer_id = str(uuid4())
                    opened = now-timedelta(minutes=12) if i == 1 else now
                    expires = opened+timedelta(minutes=10)
                    db.add(WaitlistOffer(id=offer_id, game_id=game_ids[0] if i == 2 else ident,
                        opened_at=opened, expires_at=expires, status='OPEN'))
                    db.flush()
                    if i == 0:
                        open_offer, open_expires = offer_id, expires
                db.add(WaitlistEntry(game_id=ident, user_id=env.ids['student'], status='WAITING',
                    joined_at=now-timedelta(minutes=30), offer_id=offer_id))
            for status in ('REMOVED', 'EXPIRED', 'CLAIMED'):
                db.add(WaitlistEntry(game_id=game(), user_id=env.ids['student'], status=status, joined_at=now))
            for status in (GameStatus.CANCELLED, GameStatus.IN_PROGRESS, GameStatus.CONFIRMED):
                db.add(WaitlistEntry(game_id=game(status=status,start=now-timedelta(minutes=5)),
                    user_id=env.ids['student'], status='WAITING', joined_at=now-timedelta(hours=1)))
            db.add(WaitlistEntry(game_id=game(), user_id=ids['other'], status='WAITING', joined_at=now))
            db.commit()
            # The in-progress row sorts first; all others intentionally tie.
            schedule_ids = [schedule_ids[0], *sorted(schedule_ids[1:])]
        application = create_app()
        def database():
            with Session(env.engine, autoflush=False) as db:
                yield db
        application.dependency_overrides[get_db] = database
        tokens = {key: create_access_token(subject=ident, role=role)[0] for key, ident, role in (
            ('admin', env.ids['first'], UserRole.ADMINISTRATOR), ('coordinator', ids['coordinator'], UserRole.SPORTS_COORDINATOR),
            ('empty', ids['empty'], UserRole.STUDENT))}
        node = shutil.which('node')
        assert node
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        server = uvicorn.Server(uvicorn.Config(application, log_level='critical', access_log=False, lifespan='off'))
        thread = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
        event.listen(env.engine, 'before_cursor_execute', read_only)
        read_guard_installed = True
        thread.start()
        deadline = time.monotonic()+10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(.05)
        assert server.started
        root = Path(__file__).resolve().parents[2]
        config = dict(base=f'http://127.0.0.1:{listener.getsockname()[1]}/api/v1',
            authModule=(root/'src/auth-api.mjs').as_uri(), studentModule=(root/'src/student-api.mjs').as_uri(),
            lobbyModule=(root/'src/lobby-api.mjs').as_uri(), adminModule=(root/'src/admin-api.mjs').as_uri(),
            email=email, password=password, actor=env.ids['student'], other=ids['other'], tokens=tokens,
            schedule=schedule_ids, waiting=waiting_ids, excluded=excluded, offer=open_offer, expires=open_expires.isoformat())
        result = subprocess.run([node, '--input-type=module', '-e', FLOW], input=json.dumps(config),
            capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise AssertionError(result.stderr.strip())
        print('Personal schedule/waitlist: '+str(json.loads(result.stdout)['checks'])+' real-client checks passed')
        with Session(env.engine) as db:
            assert set(db.scalars(select(WaitlistOffer.status))) == {'OPEN'}, 'GET must not expire or resolve offers'
            assert db.get(Game, excluded[0]).status == GameStatus.CONFIRMED
    finally:
        if server is not None:
            server.should_exit = True
        if thread is not None and thread.ident is not None:
            thread.join(timeout=10)
            assert not thread.is_alive()
        if listener is not None:
            listener.close()
        if read_guard_installed:
            event.remove(env.engine, 'before_cursor_execute', read_only)
        with Session(env.engine) as db:
            db.execute(delete(WaitlistEntry).where(WaitlistEntry.game_id.in_(game_ids)))
            db.execute(delete(WaitlistOffer).where(WaitlistOffer.game_id.in_(game_ids)))
            db.execute(delete(GameParticipant).where(GameParticipant.game_id.in_(game_ids)))
            db.execute(delete(Game).where(Game.id.in_(game_ids)))
            db.execute(delete(GameFormat).where(GameFormat.id == ids['format']))
            db.execute(delete(Sport).where(Sport.id == ids['sport']))
            db.execute(delete(User).where(User.id.in_([ids[key] for key in ('other', 'empty', 'coordinator')])))
            db.commit()

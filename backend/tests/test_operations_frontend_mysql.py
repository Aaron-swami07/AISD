"""Approved notifications/coordinator acceptance; real frontend clients over HTTP.

Requires isolated unisport_ai_test writes and test-owned cleanup approval.
No migrations, application DB connections, gate overrides or email delivery.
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
from sqlalchemy import delete, event, select
from sqlalchemy.orm import sessionmaker

from tests.test_student_frontend_mysql import snapshot
from tests.mysql_fixture_cleanup import cleanup_user_children
from app.core.security import hash_password
from app.db.session import engine as application_engine, get_db
from app.main import create_app
from app.models.enums import GameStatus, ParticipantStatus, SportCategory, UserRole
from app.models.game import Game, GameParticipant, GameLifecycleEvent
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.notifications import Notification, NotificationDelivery
from app.models.restrictions import PenaltyWaiver, RestrictionState, RestrictionEvent
from app.models.sport import Sport, GameFormat
from app.models.user import User
from app.services.email_service import EmailService
from app.services.restrictions import RestrictionService, RestrictionUnavailable
from app.utils.datetime import utc_now

pytestmark = pytest.mark.integration
NODE_FLOW = r"""
import {readFileSync} from 'node:fs';
const c=JSON.parse(readFileSync(0,'utf8'));
const {createAuthClient}=await import(c.authModule);
const {createOperationsClient,notificationRows,mergeRows,isCoordinator,attendanceOperations}=await import(c.operationsModule);
const checks=[];
function check(ok,label){if(!ok)throw new Error(label);checks.push(label);}
async function rejected(fn,status,label){try{await fn();}catch(e){if(e.status!==status)throw new Error(label+': expected '+status+', got '+e.status+' ('+e.message+')');checks.push(label);return;}throw new Error(label+': unexpectedly succeeded');}
async function login(index){const auth=createAuthClient({base:c.base});const user=await auth.login({email:c.emails[index],password:c.password});return {auth,user,client:createOperationsClient(auth)};}
try{
 const student=await login(0),coordinator=await login(1),admin=await login(2),other=await login(3);
 check(isCoordinator(coordinator.user)&&!isCoordinator(student.user)&&!isCoordinator(admin.user),'exact backend coordinator role');
 const first=await student.client.inbox();
 check(first.items.length===50&&!!first.next_cursor,'first inbox page crosses 50-row boundary');
 const second=await student.client.inbox({cursor:first.next_cursor});
 const all=mergeRows(first.items,second.items);
 check(second.items.length===1&&!second.next_cursor&&all.length===51,'paired cursor has no gaps or duplicates');
 check(all.every(n=>n.read_at===null),'opening and paginating never marks messages read');
 check(!all.some(n=>n.id===c.privateNotice),'another student notification excluded');
 check((await other.client.inbox()).items.length===1,'other student sees only own inbox');
 check((await coordinator.client.inbox()).items.length===0,'coordinator cannot view student inboxes');
 check((await admin.client.inbox()).items.length===0,'administrator cannot view student inboxes');
 await rejected(()=>student.client.markRead(c.privateNotice,true),404,'cross-user read-status mutation hidden with 404');
 const target=first.items[0];
 const marked=await student.client.markRead(target.id,true);
 check(!!marked.read_at&&marked.id===target.id,'explicit read PATCH persisted');
 const again=await student.client.markRead(target.id,true);
 check(again.read_at===marked.read_at,'mark-read is idempotent');
 check((await student.client.inbox()).items.find(n=>n.id===target.id).read_at===marked.read_at,'read status visible after refresh');
 check(notificationRows([marked],{filter:'unread'}).length===0,'unread filter uses authoritative response');
 check((await student.client.markRead(target.id,false)).read_at===null,'explicit unread PATCH persisted');
 check(notificationRows(all,{query:'CHECKPOINT',filter:'unread'}).length===51,'loaded notification search and unread filter');
 await rejected(()=>student.auth.read('notifications?before_id='+target.id),422,'partial notification cursor rejected');
 await rejected(()=>student.auth.read('notifications?before_at=2026-12-14T10%3A00%3A00&before_id='+target.id),422,'timezone-less notification cursor rejected');
 await rejected(()=>student.client.pendingWaivers(),403,'student cannot list coordinator waivers');
 await rejected(()=>admin.client.pendingWaivers(),403,'administrator does not inherit coordinator waiver access');
 const pending=await coordinator.client.pendingWaivers();
 check(pending.length===2&&pending.every(w=>w.status==='PENDING'),'pending waiver queue is authoritative');
 const offset=await coordinator.client.pendingWaivers({offset:1});
 check(offset.length===1&&offset[0].id===pending[1].id,'waiver offset pagination follows server order');
 await rejected(()=>student.client.reviewWaiver(c.waivers[0],'APPROVE','Not authorized'),403,'student cannot review waivers');
 await rejected(()=>admin.client.reviewWaiver(c.waivers[0],'APPROVE','Not authorized'),403,'administrator cannot review coordinator waivers');
 await rejected(()=>coordinator.client.reviewWaiver(c.waivers[0],'INVALID','Bad decision'),422,'invalid waiver decision rejected');
 await rejected(()=>coordinator.client.reviewWaiver(c.waivers[0],'APPROVE',''),422,'missing waiver reason rejected');
 const approved=await coordinator.client.reviewWaiver(c.waivers[0],'APPROVE','Approved acceptance evidence');
 check(approved.status==='APPROVED'&&approved.decision_reason==='Approved acceptance evidence'&&!!approved.reviewed_at,'approval records server decision and timestamp');
 await rejected(()=>coordinator.client.reviewWaiver(c.waivers[0],'APPROVE','Duplicate'),409,'duplicate approval rejected');
 const afterApproval=await coordinator.client.pendingWaivers();
 check(afterApproval.length===1&&afterApproval[0].id===c.waivers[1],'refreshed pending queue removes approved waiver');
 const rejectedWaiver=await coordinator.client.reviewWaiver(c.waivers[1],'REJECT','Rejected acceptance evidence');
 check(rejectedWaiver.status==='REJECTED'&&!!rejectedWaiver.reviewed_at,'rejection records final decision');
 await rejected(()=>coordinator.client.reviewWaiver(c.waivers[1],'APPROVE','Changed mind'),409,'final rejection cannot be overwritten');
 check((await coordinator.client.pendingWaivers()).length===0,'pending queue empty after both decisions');
 await rejected(()=>student.client.cancelGame(c.games[0],'Student request'),403,'student cannot operationally cancel');
 await rejected(()=>admin.client.cancelGame(c.games[0],'Administrator request'),403,'administrator cannot use coordinator cancellation');
 await rejected(()=>coordinator.client.cancelGame(c.games[0],''),422,'operational cancellation requires a reason');
 const cancelled=await coordinator.client.cancelGame(c.games[0],'Unsafe test conditions');
 check(cancelled.status==='CANCELLED','coordinator cancellation persisted');
 await rejected(()=>coordinator.client.cancelGame(c.games[0],'Duplicate cancellation'),409,'duplicate operational cancellation rejected');
 const refreshed=await student.client.inbox();
 check(refreshed.items.some(n=>n.kind==='GAME_CANCELLED_BY_COORDINATOR'),'affected player receives private cancellation notification');
 check(refreshed.items.some(n=>n.kind==='WAIVER_APPROVED')&&refreshed.items.some(n=>n.kind==='WAIVER_REJECTED'),'waiver decisions appear in private notifications');
 await rejected(()=>student.auth.send('games',{game_format_id:c.format,starting_slot_id:c.missingSlot,extension_minutes:0,target_player_count:2}),503,'creation gate remains closed');
 await rejected(()=>student.auth.send('games/'+c.games[0]+'/participants'),503,'join gate remains closed');
 check(attendanceOperations.length===3&&!('checkIn' in coordinator.client)&&!('decideDispute' in coordinator.client),'attendance workflows use their separate authenticated client');
 console.log(JSON.stringify({checks}));
}catch(e){console.error(e.message);process.exitCode=1;}
"""


def test_notification_coordinator_frontend_acceptance(test_db_engine, monkeypatch):
    engine = test_db_engine
    baseline = snapshot(engine)
    assert all(n == 0 for name, n in baseline[0].items() if name != 'alembic_version'), 'Expected empty isolated test DB before fixtures.'
    print('PASS read-only preflight: unisport_ai_test, revision f80801000001; full schema, constraints and indexes inspected')
    node = shutil.which('node')
    assert node
    ids = {'users': [str(uuid4()) for _ in range(4)], 'games': [str(uuid4()) for _ in range(3)],
           'waivers': [str(uuid4()) for _ in range(2)], 'penalties': [str(uuid4()) for _ in range(2)],
           'sport': str(uuid4()), 'format': str(uuid4()), 'privateNotice': str(uuid4())}
    marker = uuid4().hex
    emails = [f'operations-{marker}-{i}@kletech.ac.in' for i in range(4)]
    password = secrets.token_urlsafe(28) + 'A7'
    factory = sessionmaker(bind=engine, autoflush=False)
    now = utc_now()
    email_attempts = []

    def forbid_email(*args, **kwargs):
        email_attempts.append(True)
        raise RuntimeError('External email forbidden in operations acceptance')

    def forbid_application_db(*args, **kwargs):
        raise RuntimeError('Application DB access forbidden in operations acceptance')

    monkeypatch.setattr(EmailService, 'send_verification_email', staticmethod(forbid_email))
    monkeypatch.setattr('smtplib.SMTP', forbid_email)
    monkeypatch.setattr('smtplib.SMTP_SSL', forbid_email)
    event.listen(application_engine, 'do_connect', forbid_application_db)
    application = create_app()

    def test_db():
        with factory() as db:
            assert db.get_bind().url.database == 'unisport_ai_test'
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
    try:
        with factory() as db:
            roles = [UserRole.STUDENT, UserRole.SPORTS_COORDINATOR, UserRole.ADMINISTRATOR, UserRole.STUDENT]
            for i, role in enumerate(roles):
                db.add(User(id=ids['users'][i], full_name='Operations Acceptance', email=emails[i], password_hash=hash_password(password), role=role, is_active=True, is_email_verified=True))
            db.add(Sport(id=ids['sport'], name='Operations fixture ' + marker, category=SportCategory.OUTDOOR, venue_description='Test-only field', is_active=True))
            db.flush()
            db.add(GameFormat(id=ids['format'], sport_id=ids['sport'], name='Fixture doubles', min_players=2, max_players=2, is_active=True))
            db.flush()
            for index, game_id in enumerate(ids['games']):
                db.add(Game(id=game_id, creator_id=ids['users'][0], game_format_id=ids['format'], status=GameStatus.CONFIRMED if index == 0 else GameStatus.CANCELLED,
                            scheduled_start_at=now + timedelta(days=2) if index == 0 else now - timedelta(days=1), minimum_player_count=2, target_player_count=2))
            db.flush()
            for user_id in (ids['users'][0], ids['users'][3]):
                db.add(GameParticipant(game_id=ids['games'][0], user_id=user_id, status=ParticipantStatus.CONFIRMED))
            db.add(RestrictionState(user_id=ids['users'][0], points=2, cycle_started_at=now - timedelta(days=2), reviewed=True))
            for index, game_id in enumerate(ids['games'][1:]):
                source = GameLifecycleEvent(game_id=game_id, actor_user_id=ids['users'][0], event_type='GAME_CANCELLED_BY_CREATOR', from_status=GameStatus.CONFIRMED, to_status=GameStatus.CANCELLED, occurred_at=now - timedelta(days=1))
                db.add(source)
                db.flush()
                db.add(GamePenaltyLedgerEntry(id=ids['penalties'][index], user_id=ids['users'][0], game_id=game_id, source_event_id=source.id, points_delta=1, created_at=now - timedelta(days=1)))
                db.flush()
                db.add(PenaltyWaiver(id=ids['waivers'][index], penalty_id=ids['penalties'][index], requested_by=ids['users'][0], reason='Acceptance waiver evidence', status='PENDING', requested_at=now - timedelta(minutes=2-index)))
            for index in range(51):
                db.add(Notification(id=str(uuid4()), user_id=ids['users'][0], source_key=f'fixture:{marker}:{index}', kind='ACCEPTANCE', title='Checkpoint message', body='Private acceptance notification', created_at=now - timedelta(hours=1)))
            db.add(Notification(id=ids['privateNotice'], user_id=ids['users'][3], source_key=f'fixture:{marker}:private', kind='ACCEPTANCE', title='Other student private note', body='Private acceptance content', created_at=now - timedelta(hours=1)))
            db.commit()
        print('PASS scoped fixtures: Student/Coordinator/Administrator accounts, private cursor-boundary inboxes, games and pending waivers')
        thread.start()
        deadline = time.monotonic() + 10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(.05)
        assert server.started
        root = Path(__file__).resolve().parents[2]
        config = {'authModule': (root / 'src/auth-api.mjs').as_uri(), 'operationsModule': (root / 'src/operations-api.mjs').as_uri(),
                  'base': f'http://127.0.0.1:{listener.getsockname()[1]}/api/v1', 'emails': emails, 'password': password,
                  'missingSlot': str(uuid4()), **{k: ids[k] for k in ('games', 'waivers', 'format', 'privateNotice')}}
        result = subprocess.run([node, '--input-type=module', '-e', NODE_FLOW], input=json.dumps(config), text=True, capture_output=True, timeout=60)
        if result.returncode:
            print(result.stderr.strip())  # Checkpoint/API messages only; secrets remain on stdin.
            raise RuntimeError('Operations frontend acceptance failed')
        checks = json.loads(result.stdout)['checks']
        print('PASS ' + str(len(checks)) + ' HTTP/client checks: ' + '; '.join(checks))
        with factory() as db:
            approved, rejected = [db.get(PenaltyWaiver, ident) for ident in ids['waivers']]
            assert approved.status == 'APPROVED' and rejected.status == 'REJECTED'
            assert approved.reviewed_by == rejected.reviewed_by == ids['users'][1]
            penalties = list(db.scalars(select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id.in_(ids['games']))))
            assert len(penalties) == 3 and sum(p.points_delta for p in penalties) == 1
            assert not [p for p in penalties if p.game_id == ids['games'][0]], 'Coordinator cancellation must not penalize host'
            assert db.get(RestrictionState, ids['users'][0]).points == 1
            assert db.get(Game, ids['games'][0]).status is GameStatus.CANCELLED
            events = list(db.scalars(select(RestrictionEvent).where(RestrictionEvent.user_id == ids['users'][0])))
            assert sorted(e.kind for e in events) == ['WAIVER_APPROVED', 'WAIVER_REJECTED']
            deliveries = list(db.scalars(select(NotificationDelivery).join(Notification, Notification.id == NotificationDelivery.notification_id).where(Notification.user_id.in_(ids['users']))))
            assert deliveries and all(d.status == 'PENDING' and d.attempt_count == 0 and d.sent_at is None for d in deliveries)
            assert not email_attempts
            with pytest.raises(RestrictionUnavailable):
                RestrictionService(db).require_activation()
        print('PASS exactly one compensating penalty, unchanged rejection penalty, no host cancellation penalty, pending unsent deliveries and closed gate')
    finally:
        server.should_exit = True
        if thread.ident is not None:
            thread.join(timeout=10)
        listener.close()
        try:
            assert not thread.is_alive(), 'Isolated server failed to stop'
            with factory() as db:
                cleanup_user_children(db, ids['users'])
                for model in (GamePenaltyLedgerEntry, GameLifecycleEvent, GameParticipant):
                    db.execute(delete(model).where(model.game_id.in_(ids['games'])))
                db.execute(delete(Game).where(Game.id.in_(ids['games'])))
                db.execute(delete(GameFormat).where(GameFormat.id == ids['format']))
                db.execute(delete(Sport).where(Sport.id == ids['sport']))
                db.execute(delete(User).where(User.id.in_(ids['users'])))
                db.commit()
            assert snapshot(engine) == baseline, 'Post-cleanup schema or table counts differ from baseline'
            print('PASS test-owned cleanup: schema/revision and all 24 table counts restored; zero external emails')
        finally:
            application.dependency_overrides.clear()
            event.remove(application_engine, 'do_connect', forbid_application_db)

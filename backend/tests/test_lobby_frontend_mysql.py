"""Explicitly approved lobby writes; real JS clients/HTTP/MySQL, gates intact."""
import json
import secrets
import shutil
import socket
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
import uvicorn
from sqlalchemy import delete, event, select
from sqlalchemy.orm import sessionmaker

from tests.test_student_frontend_mysql import snapshot
from tests.mysql_fixture_cleanup import cleanup_user_children
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import engine as application_engine, get_db
from app.main import create_app
from app.models.enums import CollegeTimeSlotStatus, GameStatus, ParticipantStatus, SportCategory, UserRole
from app.models.game import Game, GameParticipant, GameParticipationEvent, GameLifecycleEvent
from app.models.game_slot import CollegeTimeSlot, GameSlotReservation
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.leave_recovery import LeaveRecoveryAttempt
from app.models.notifications import Notification, NotificationDelivery
from app.models.ownership import OwnershipOffer, OwnershipNotice
from app.models.waitlist import WaitlistEntry, WaitlistOffer, WaitlistNotice
from app.models.sport import Sport, GameFormat
from app.models.user import User
from app.services.email_service import EmailService
from app.services.restrictions import RestrictionService, RestrictionUnavailable
from app.services.slot_service import campus_today
from app.utils.datetime import utc_now

pytestmark = pytest.mark.integration
NODE_FLOW = r"""
import {readFileSync} from 'node:fs';
const c=JSON.parse(readFileSync(0,'utf8'));
const {createAuthClient}=await import(c.authModule);
const {createGamesClient}=await import(c.gamesModule);
const {createLobbyClient,offerRemaining,lobbyPermissions,validateDraft,lobbyGate}=await import(c.lobbyModule);
const checks=[];
function check(ok,label){if(!ok)throw new Error(label);checks.push(label);}
async function rejected(fn,status,label){try{await fn();}catch(e){if(e.status!==status)throw new Error(label+': expected '+status+', got '+e.status+' ('+e.message+')');checks.push(label);return;}throw new Error(label+': unexpectedly succeeded');}
async function login(index){const auth=createAuthClient({base:c.base});const user=await auth.login({email:c.emails[index],password:c.password});return {user,read:createGamesClient(auth),lobby:createLobbyClient(auth)};}
try{
 const owner=await login(0);
 if(c.phase==='slots'){
  const first=await owner.lobby.slots(),again=await owner.lobby.slots();
  check(first.items.length===20&&again.items.length===20,'20 timetable rows; generation idempotent');
  check(new Set(first.items.map(s=>s.id)).size===20,'timetable UUIDs unique');
  console.log(JSON.stringify({checks}));
 }else{
  const member=await login(1),waiter=await login(2);
  const [leaveGame,cancelGame,ownershipGame]=c.games;
  check(Object.values(lobbyGate).every(v=>v===false),'frontend activation controls remain closed');
  const detail=await member.read.detail(leaveGame),own=await owner.lobby.ownership(leaveGame);
  check(detail.confirmed_player_count===2&&own.is_owner,'detail and current-owner state');
  const memberState=await member.lobby.ownership(leaveGame);
  check(lobbyPermissions(detail,memberState,member.user).leave,'confirmed non-owner leave permission');
  await rejected(()=>waiter.lobby.ownership(leaveGame),403,'non-member ownership read forbidden');
  check((await waiter.lobby.waitlist(leaveGame)).status==='WAITING','personal waitlist initial state');
  const slots=(await owner.lobby.slots()).items;
  const format=(await owner.read.sports()).find(s=>s.id===c.sport).game_formats.find(f=>f.id===c.format);
  const draft={game_format_id:c.format,starting_slot_id:slots.find(s=>s.status==='AVAILABLE').id,extension_minutes:15,target_player_count:2};
  check(!Object.keys(validateDraft(draft,format,slots)).length,'creation draft validates real catalog and timetable');
  await rejected(()=>owner.lobby.create(draft),503,'creation gate returns 503');
  await rejected(()=>owner.lobby.create({...draft,extension_minutes:10}),422,'malformed extension returns 422');
  await rejected(()=>waiter.lobby.join(leaveGame),503,'join gate returns 503');
  await rejected(()=>waiter.lobby.waitlistJoin(leaveGame),503,'waitlist join gate returns 503');
  await rejected(()=>owner.lobby.leave(leaveGame),409,'owner cannot use ordinary leave');
  const left=await member.lobby.leave(leaveGame);
  check(left.confirmed_player_count===1&&!!left.leave_event_id&&Date.parse(left.undo_leave_deadline)>Date.now(),'leave persists and returns Undo Leave event/deadline');
  await rejected(()=>member.lobby.ownership(leaveGame),403,'left player loses confirmed-participant controls');
  const offered=await waiter.lobby.waitlist(leaveGame);
  check(offered.status==='WAITING'&&offered.offer&&offerRemaining(offered.offer)>0&&offerRemaining(offered.offer)<=600,'released seat exposes shared 10-minute offer');
  await rejected(()=>waiter.lobby.claimSeat(leaveGame,offered.offer.id),503,'seat claim gate returns 503');
  const request=crypto.randomUUID();
  await rejected(()=>member.lobby.undoLeave(leaveGame,left.leave_event_id,request),503,'Undo Leave gate returns 503');
  await rejected(()=>member.lobby.undoLeave(leaveGame,left.leave_event_id,request),503,'same Undo Leave request remains gated');
  check((await waiter.lobby.removeWaitlist(leaveGame)).status==='REMOVED','waitlist removal succeeds');
  check((await waiter.lobby.waitlist(leaveGame)).status==='REMOVED','waitlist removal visible on refresh');
  await rejected(()=>owner.lobby.cancel(cancelGame,'Not the owner'),403,'non-owner cancellation forbidden');
  check((await member.lobby.cancel(cancelGame,'Acceptance cancellation')).status==='CANCELLED','owner cancellation persists');
  await rejected(()=>member.lobby.cancel(cancelGame,'Repeated cancellation'),409,'duplicate cancellation rejected');
  const opened=await owner.lobby.relinquish(ownershipGame,'Acceptance shared ownership');
  check(opened.status==='OPEN'&&opened.is_owner,'opening ownership keeps current owner until claim');
  const shared=await member.lobby.ownership(ownershipGame);
  check(shared.offer.id===opened.offer_id&&offerRemaining(shared.offer)>0&&offerRemaining(shared.offer)<=600,'confirmed player receives shared ownership countdown');
  await rejected(()=>member.lobby.claimOwnership(ownershipGame,shared.offer.id),503,'ownership claim gate returns 503');
  await rejected(()=>owner.lobby.relinquish(ownershipGame,'Second window'),409,'duplicate ownership window rejected');
  await rejected(()=>member.lobby.relinquish(ownershipGame,'Not the owner'),409,'non-owner cannot open ownership window');
  check((await owner.read.detail(ownershipGame)).is_owner,'gated claim preserves ownership');
  console.log(JSON.stringify({checks}));
 }
}catch(e){console.error(e.message);process.exitCode=1;}
"""


def test_lobby_frontend_actions_with_closed_gates(test_db_engine, monkeypatch):
    engine = test_db_engine
    baseline = snapshot(engine)
    assert all(n == 0 for name, n in baseline[0].items() if name != 'alembic_version'), 'Test DB must be empty before approved fixture creation.'
    print('PASS read-only preflight: unisport_ai_test, revision f80801000001; full schema, constraints and indexes inspected')
    node = shutil.which('node')
    assert node
    ids = {'users': [str(uuid4()) for _ in range(3)], 'games': [str(uuid4()) for _ in range(3)], 'sport': str(uuid4()), 'format': str(uuid4())}
    marker = uuid4().hex
    emails = [f'lobby-{marker}-{i}@kletech.ac.in' for i in range(3)]
    password = secrets.token_urlsafe(28) + 'A7'
    factory = sessionmaker(bind=engine, autoflush=False)
    now = utc_now()
    email_attempts = []
    generated_slots = []

    def forbid_email(*args, **kwargs):
        email_attempts.append(True)
        raise RuntimeError('No emails permitted in lobby acceptance')

    def forbid_application_db(*args, **kwargs):
        raise RuntimeError('Application database access forbidden')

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
    root = Path(__file__).resolve().parents[2]

    def flow(phase):
        config = {'phase': phase, 'authModule': (root / 'src/auth-api.mjs').as_uri(), 'gamesModule': (root / 'src/games-api.mjs').as_uri(),
                  'lobbyModule': (root / 'src/lobby-api.mjs').as_uri(), 'base': f'http://127.0.0.1:{listener.getsockname()[1]}/api/v1',
                  'emails': emails, 'password': password, **{k: ids[k] for k in ('games', 'sport', 'format')}}
        result = subprocess.run([node, '--input-type=module', '-e', NODE_FLOW], input=json.dumps(config), text=True, capture_output=True, timeout=60)
        if result.returncode:
            print(result.stderr.strip())  # checkpoint/API detail only, never request credentials/JWTs
            raise RuntimeError('Lobby frontend acceptance failed')
        labels = json.loads(result.stdout)['checks']
        print('PASS ' + str(len(labels)) + ' HTTP/client checks: ' + '; '.join(labels))

    try:
        with factory() as db:
            for i, user_id in enumerate(ids['users']):
                db.add(User(id=user_id, full_name='Lobby Acceptance', email=emails[i], password_hash=hash_password(password), role=UserRole.STUDENT, is_active=True, is_email_verified=True))
            db.add(Sport(id=ids['sport'], name='Lobby fixture ' + marker, category=SportCategory.OUTDOOR, venue_description='Test-only description', is_active=True))
            db.flush()
            db.add(GameFormat(id=ids['format'], sport_id=ids['sport'], name='Fixture doubles', min_players=2, max_players=2, is_active=True))
            db.commit()
        thread.start()
        deadline = time.monotonic() + 10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(.05)
        assert server.started
        try:
            flow('slots')
        finally:
            with factory() as db:
                # Baseline verified empty: these generated IDs belong only to this test.
                generated_slots = list(db.scalars(select(CollegeTimeSlot.id)))
        with factory() as db:
            future = list(db.scalars(select(CollegeTimeSlot).where(CollegeTimeSlot.campus_date >= campus_today(now) + timedelta(days=2)).order_by(CollegeTimeSlot.campus_date, CollegeTimeSlot.start_time).limit(3)))
            assert len(future) == 3
            for game_id, slot in zip(ids['games'], future):
                start = datetime.combine(slot.campus_date, slot.start_time, ZoneInfo(settings.CAMPUS_TIMEZONE)).astimezone(timezone.utc)
                end = datetime.combine(slot.campus_date, slot.end_time, ZoneInfo(settings.CAMPUS_TIMEZONE)).astimezone(timezone.utc)
                owner = ids['users'][1] if game_id == ids['games'][1] else ids['users'][0]
                db.add(Game(id=game_id, creator_id=owner, current_owner_id=owner, game_format_id=ids['format'],
                            starting_slot_id=slot.id, scheduled_start_at=start, actual_end_at=end, extension_minutes=0, booked_slot_count=1,
                            target_player_count=2, minimum_player_count=2, status=GameStatus.CONFIRMED))
                slot.status = CollegeTimeSlotStatus.RESERVED
            db.flush()
            for game_id, slot in zip(ids['games'], future):
                db.add(GameSlotReservation(game_id=game_id, slot_id=slot.id, active_slot_id=slot.id, reserved_at=now))
                for user_id in ids['users'][:2]:
                    db.add(GameParticipant(game_id=game_id, user_id=user_id, status=ParticipantStatus.CONFIRMED))
            db.add(WaitlistEntry(game_id=ids['games'][0], user_id=ids['users'][2], joined_at=now, status='WAITING'))
            db.commit()
        flow('actions')
        with factory() as db:
            assert db.get(Game, ids['games'][1]).status is GameStatus.CANCELLED
            penalties = list(db.scalars(select(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id.in_(ids['games']))))
            assert len(penalties) == 1 and penalties[0].points_delta == 1
            assert db.get(Game, ids['games'][2]).current_owner_id == ids['users'][0]
            offers = list(db.scalars(select(OwnershipOffer).where(OwnershipOffer.game_id == ids['games'][2])))
            assert len(offers) == 1 and offers[0].status == 'OPEN'
            released = db.scalar(select(GameSlotReservation).where(GameSlotReservation.game_id == ids['games'][1]))
            assert released.released_at is not None and released.active_slot_id is None
            assert db.get(CollegeTimeSlot, released.slot_id).status is CollegeTimeSlotStatus.AVAILABLE
            assert not list(db.scalars(select(LeaveRecoveryAttempt).where(LeaveRecoveryAttempt.game_id.in_(ids['games']))))
            assert len(list(db.scalars(select(Game.id).where(Game.id.in_(ids['games']))))) == 3
            notices = list(db.scalars(select(Notification).where(Notification.user_id.in_(ids['users']))))
            assert notices, 'Expected transactional notifications from permitted actions'
            deliveries = list(db.scalars(select(NotificationDelivery).where(NotificationDelivery.notification_id.in_([n.id for n in notices]))))
            assert deliveries and all(d.status == 'PENDING' and d.attempt_count == 0 for d in deliveries)
            with pytest.raises(RestrictionUnavailable):
                RestrictionService(db).require_activation()
        assert not email_attempts
        print('PASS persisted penalty exactly once, reservation release, ownership preserved, pending unsent notifications, gate closed')
    finally:
        server.should_exit = True
        if thread.ident is not None:
            thread.join(timeout=10)
        listener.close()
        try:
            assert not thread.is_alive(), 'Isolated server failed to stop'
            with factory() as db:
                cleanup_user_children(db, ids['users'])
                for notice, offer in ((WaitlistNotice, WaitlistOffer), (OwnershipNotice, OwnershipOffer)):
                    db.execute(delete(notice).where(notice.offer_id.in_(select(offer.id).where(offer.game_id.in_(ids['games'])))))
                db.execute(delete(WaitlistEntry).where(WaitlistEntry.game_id.in_(ids['games'])))
                for model in (WaitlistOffer, OwnershipOffer, LeaveRecoveryAttempt, GamePenaltyLedgerEntry, GameParticipationEvent, GameLifecycleEvent, GameSlotReservation, GameParticipant):
                    db.execute(delete(model).where(model.game_id.in_(ids['games'])))
                db.execute(delete(Game).where(Game.id.in_(ids['games'])))
                if generated_slots:
                    db.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id.in_(generated_slots)))
                db.execute(delete(GameFormat).where(GameFormat.id == ids['format']))
                db.execute(delete(Sport).where(Sport.id == ids['sport']))
                db.execute(delete(User).where(User.id.in_(ids['users'])))
                db.commit()
            assert snapshot(engine) == baseline, 'Schema or row counts differ after test-owned cleanup'
            print('PASS test-owned cleanup: schema/revision and all 24 table counts restored; no external emails')
        finally:
            application.dependency_overrides.clear()
            event.remove(application_engine, 'do_connect', forbid_application_db)

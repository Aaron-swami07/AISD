"""Prepared only. Separate owner approval required for fixtures/facts/cleanup.

Public gates unchanged. Dedicated f80801000001 test database only; no migrations.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from pathlib import Path
import shutil
import socket
import subprocess
from threading import Barrier, Thread
import time as timer
from types import SimpleNamespace
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
import uvicorn
from fastapi import Depends
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from tests.test_administration_mysql import admin_env
from tests.mysql_fixture_cleanup import cleanup_user_children
from app.api.v1.attendance import get_attendance_service
from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.main import create_app
from app.models.attendance import AttendanceCheckin, NoShowReport, NoShowStatement, NoShowResponse, NoShowDecision
from app.models.enums import GameStatus, ParticipantStatus, SportCategory, UserRole
from app.models.game import Game, GameParticipant, GameLifecycleEvent
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.game_slot import CollegeTimeSlot
from app.models.notifications import Notification, NotificationDelivery
from app.models.sport import Sport, GameFormat
from app.models.user import User
from app.schemas.attendance import NoShowReportCommand, EvidenceCommand, NoShowDecisionCommand
from app.services.attendance import AttendanceService, AttendanceUnavailable, AttendanceConflict, AttendanceNotFound, AttendanceForbidden
from app.services.restrictions import RestrictionService, RestrictionUnavailable
from app.utils.datetime import utc_now

pytestmark = pytest.mark.integration
FACTS = (NoShowDecision, NoShowResponse, NoShowStatement, NoShowReport, AttendanceCheckin)


@pytest.fixture
def witness_env(request, monkeypatch):
    if os.getenv('WITNESS_MYSQL_WRITE_APPROVED') != '1':
        pytest.skip('Separate witness fixture/fact write approval required.')
    base = request.getfixturevalue('admin_env')
    users = {name: str(uuid4()) for name in ('owner', 'target', 'witness', 'other', 'coordinator', 'secondtarget')}
    users['outsider'], users['admin'] = base.ids['student'], base.ids['first']
    members = {name: str(uuid4()) for name in ('owner', 'target', 'witness', 'other', 'secondtarget')}
    ids = {name: str(uuid4()) for name in ('game', 'sport', 'format', 'slot')}
    local = utc_now().astimezone(ZoneInfo('Asia/Kolkata'))
    clock = [datetime.combine(local.date(), time(14, 15), ZoneInfo('Asia/Kolkata')).astimezone(ZoneInfo('UTC'))]
    class AcceptedWitness(AttendanceService):
        def require_activation(self):
            pass  # This injected test instance only; restriction gate untouched.
        def now(self):
            return clock[0]
    monkeypatch.setattr(settings, 'JWT_SECRET_KEY', 'witness-test-only-jwt-signing-secret-32chars')
    monkeypatch.setattr(settings, 'JWT_ALGORITHM', 'HS256')
    def service(db):
        return AcceptedWitness(db)
    def command(action, who, report=None, request_id=None, **values):
        schema = {'report': NoShowReportCommand, 'statement': EvidenceCommand,
            'response': EvidenceCommand, 'decision': NoShowDecisionCommand}[action]
        if action == 'report':
            values.setdefault('participant_id', members['target'])
        if action in ('report', 'statement', 'response'):
            values.setdefault('statement', 'Witness acceptance observations')
        payload = schema(request_id=request_id or uuid4(), **values)
        with Session(base.engine, autoflush=False) as db:
            return service(db).execute(action=action, actor_id=users[who], report_id=report,
                game_id=ids['game'] if report is None else None, command=payload)
    def opportunities(who='witness', **options):
        with Session(base.engine, autoflush=False) as db:
            return service(db).witness_opportunities(game_id=ids['game'], actor_id=users[who], **options)
    def eligibility(report, who='witness'):
        with Session(base.engine, autoflush=False) as db:
            return service(db).witness_eligibility(report_id=report, actor_id=users[who])
    try:
        with Session(base.engine) as db:
            for name, ident in users.items():
                if name in ('outsider', 'admin'):
                    continue
                db.add(User(id=ident, full_name='Witness fixture '+name, email=ident+'@kletech.ac.in', password_hash='unused-fixture-password',
                    role=UserRole.SPORTS_COORDINATOR if name == 'coordinator' else UserRole.STUDENT, is_active=True, is_email_verified=True))
            db.add(Sport(id=ids['sport'], name='Witness fixture '+ids['sport'], category=SportCategory.INDOOR, venue_description='Existing fixture catalog field'))
            db.flush()
            db.add(GameFormat(id=ids['format'], sport_id=ids['sport'], name='Witness fixture format', min_players=2, max_players=8))
            db.add(CollegeTimeSlot(id=ids['slot'], slot_code=local.strftime('%Y%m%d')+'_1400', campus_date=local.date(), start_time=time(14), end_time=time(15)))
            db.flush()
            db.add(Game(id=ids['game'], creator_id=users['owner'], game_format_id=ids['format'], starting_slot_id=ids['slot'],
                scheduled_start_at=clock[0]-timedelta(minutes=15), actual_end_at=clock[0]+timedelta(minutes=45), extension_minutes=0,
                booked_slot_count=1, target_player_count=8, minimum_player_count=2, status=GameStatus.IN_PROGRESS))
            db.flush()
            for name, ident in members.items():
                db.add(GameParticipant(id=ident, game_id=ids['game'], user_id=users[name], status=ParticipantStatus.CONFIRMED))
            db.commit()
        yield SimpleNamespace(engine=base.engine, users=users, members=members, ids=ids, clock=clock,
            service=service, command=command, opportunities=opportunities, eligibility=eligibility)
    finally:
        with Session(base.engine) as db:
            pending = list(db.scalars(select(NotificationDelivery)))
            assert all(row.status == 'PENDING' and row.attempt_count == 0 and row.sent_at is None for row in pending)
            cleanup_user_children(db, users.values())
            for model in FACTS:
                db.execute(delete(model).where(model.game_id == ids['game']))
            db.execute(delete(GameLifecycleEvent).where(GameLifecycleEvent.game_id == ids['game']))
            db.execute(delete(GameParticipant).where(GameParticipant.game_id == ids['game']))
            db.execute(delete(Game).where(Game.id == ids['game']))
            db.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id == ids['slot']))
            db.execute(delete(GameFormat).where(GameFormat.id == ids['format']))
            db.execute(delete(Sport).where(Sport.id == ids['sport']))
            db.execute(delete(User).where(User.id.in_([ident for name, ident in users.items() if name not in ('outsider', 'admin')])))
            db.commit()
        # Parent fixture then removes its users and verifies all 31 schemas/counts.


def race(*operations):
    barrier = Barrier(len(operations))
    def run(operation):
        barrier.wait(timeout=10)
        try:
            return operation()
        except (AttendanceConflict, AttendanceForbidden, AttendanceNotFound) as exc:
            return type(exc).__name__
    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        return [future.result(timeout=30) for future in [pool.submit(run, operation) for operation in operations]]


def test_discovery_privacy_pagination_and_role_without_membership(witness_env):
    e = witness_env
    first = e.command('report', 'owner', evidence='Private reporter evidence')
    second = e.command('report', 'owner', participant_id=e.members['secondtarget'])
    before = []
    with Session(e.engine) as db:
        before = [db.scalar(select(func.count()).select_from(model)) for model in (*FACTS, GameLifecycleEvent, Notification, NotificationDelivery)]
    page = e.opportunities(limit=1)
    assert len(page['items']) == 1 and page['next_cursor']
    tail = e.opportunities(limit=1, **page['next_cursor'])
    assert {page['items'][0]['report_id'], tail['items'][0]['report_id']} == {first['id'], second['id']}
    assert tail['next_cursor'] is None
    assert set(page['items'][0]) == {'report_id', 'game_id', 'target_name', 'reported_at', 'can_submit'}
    assert 'Private reporter evidence' not in json.dumps(page, default=str)
    for who in ('outsider', 'admin', 'coordinator'):
        with pytest.raises(AttendanceNotFound):
            e.opportunities(who)
        with pytest.raises(AttendanceNotFound):
            e.eligibility(first['id'], who)
    assert not e.opportunities('owner')['items']
    with Session(e.engine) as db:
        assert before == [db.scalar(select(func.count()).select_from(model)) for model in (*FACTS, GameLifecycleEvent, Notification, NotificationDelivery)]


def test_statement_once_replay_private_view_and_notification_scope(witness_env):
    e = witness_env
    report = e.command('report', 'owner', evidence='Reporter secret')
    e.command('response', 'target', report['id'], evidence='Target secret')
    assert e.eligibility(report['id'])['can_submit']
    request_id = uuid4()
    saved = e.command('statement', 'witness', report['id'], request_id=request_id, evidence='Own evidence')
    assert e.command('statement', 'witness', report['id'], request_id=request_id, evidence='Own evidence')['id'] == saved['id']
    with pytest.raises(AttendanceConflict):
        e.command('statement', 'witness', report['id'], request_id=request_id, statement='Changed')
    assert not e.opportunities()['items']
    with pytest.raises(AttendanceNotFound):
        e.eligibility(report['id'])
    with Session(e.engine) as db:
        view = e.service(db).case(report_id=report['id'], actor_id=e.users['witness'])
        assert 'statement' not in view and 'evidence' not in view and view['response'] is None
        assert len(view['statements']) == 1 and view['statements'][0]['evidence'] == 'Own evidence'
        assert db.scalar(select(func.count()).select_from(NoShowStatement)) == 1
        assert set(db.scalars(select(Notification.user_id))) == {e.users[key] for key in ('owner', 'target', 'witness')}
        assert db.scalar(select(func.count()).select_from(GamePenaltyLedgerEntry)) == 0


def test_departed_member_and_report_parties_cannot_submit(witness_env):
    e = witness_env
    report = e.command('report', 'owner')
    with Session(e.engine) as db:
        db.get(GameParticipant, e.members['witness']).status = ParticipantStatus.LEFT
        db.commit()
    for who in ('witness', 'owner', 'target', 'outsider', 'admin'):
        with pytest.raises(AttendanceNotFound):
            e.eligibility(report['id'], who)
        with pytest.raises(AttendanceNotFound):
            e.command('statement', who, report['id'])
    with Session(e.engine) as db:
        assert db.scalar(select(func.count()).select_from(NoShowStatement)) == 0


def test_witness_failure_rolls_back_fact_audit_and_notifications(witness_env, monkeypatch):
    e = witness_env
    report = e.command('report', 'owner')
    with Session(e.engine) as db:
        before = [db.scalar(select(func.count()).select_from(model)) for model in (NoShowStatement, GameLifecycleEvent, Notification, NotificationDelivery)]
    def failure(*args, **kwargs):
        raise RuntimeError('Injected private notification staging failure')
    monkeypatch.setattr('app.services.attendance.stage', failure)
    with pytest.raises(RuntimeError, match='Injected'):
        e.command('statement', 'witness', report['id'])
    with Session(e.engine) as db:
        assert before == [db.scalar(select(func.count()).select_from(model)) for model in (NoShowStatement, GameLifecycleEvent, Notification, NotificationDelivery)]


def test_simultaneous_duplicate_witness_commands(witness_env):
    e = witness_env
    report = e.command('report', 'owner')
    results = race(lambda: e.command('statement', 'witness', report['id']), lambda: e.command('statement', 'witness', report['id']))
    assert results.count('AttendanceConflict') == 1
    with Session(e.engine) as db:
        assert db.scalar(select(func.count()).select_from(NoShowStatement)) == 1


def test_statement_vs_review_serializes_on_game_and_case(witness_env):
    e = witness_env
    report = e.command('report', 'owner')
    e.clock[0] = report['dispute_deadline']
    statement, review = race(lambda: e.command('statement', 'witness', report['id']),
        lambda: e.command('decision', 'coordinator', report['id'], outcome='OVERTURNED', reason='Reviewed visible evidence'))
    assert isinstance(review, dict) and review['outcome'] == 'OVERTURNED'
    assert statement == 'AttendanceConflict' or isinstance(statement, dict)
    with Session(e.engine) as db:
        assert db.scalar(select(func.count()).select_from(NoShowDecision)) == 1
        assert db.scalar(select(func.count()).select_from(NoShowStatement)) == (1 if isinstance(statement, dict) else 0)
    with pytest.raises(AttendanceNotFound):
        e.eligibility(report['id'], 'other')
    with pytest.raises(AttendanceConflict):
        e.command('statement', 'other', report['id'])


def test_membership_change_after_discovery_rechecked_by_command(witness_env):
    e = witness_env
    report = e.command('report', 'owner')
    assert e.eligibility(report['id'])['can_submit']
    def leave():
        with Session(e.engine) as db:
            db.execute(select(User).where(User.id == e.users['witness']).with_for_update())
            db.execute(select(Game).where(Game.id == e.ids['game']).with_for_update())
            db.get(GameParticipant, e.members['witness']).status = ParticipantStatus.LEFT
            db.commit()
        return 'LEFT'
    result, changed = race(lambda: e.command('statement', 'witness', report['id']), leave)
    assert changed == 'LEFT'
    assert result == 'AttendanceNotFound' or isinstance(result, dict)
    with pytest.raises(AttendanceNotFound):
        e.eligibility(report['id'])


FLOW = r"""
import {readFileSync} from 'node:fs';
const c=JSON.parse(readFileSync(0,'utf8'));
const {createAuthClient}=await import(c.authModule);
const {createAttendanceClient,attendanceCommand,witnessCanSubmit}=await import(c.attendanceModule);
const api=who=>createAttendanceClient(createAuthClient({base:c.base,storage:{getItem:()=>c.tokens[who],removeItem:()=>{}}}));
const checks=[];function check(ok,label){if(!ok)throw Error(label);checks.push(label);}
async function rejected(fn,status,label){try{await fn();}catch(e){if(e.status!==status)throw Error(label+': '+e.status);checks.push(label);return;}throw Error(label+': unexpectedly succeeded');}
try{
 const witness=api('witness'),owner=api('owner'),target=api('target'),outsider=api('outsider'),staff=api('coordinator');
 if(c.phase==='public'){
  await rejected(()=>witness.witnessOpportunities(c.game),503,'public discovery gate');
  await rejected(()=>witness.witnessEligibility(c.report),503,'public eligibility gate');
  await rejected(()=>witness.statement(c.report,attendanceCommand('statement',{statement:'Gated attempt'},crypto.randomUUID())),503,'public submission gate');
 }else{
  const page=await witness.witnessOpportunities(c.game);check(page.items.length===1&&page.items[0].report_id===c.report,'minimal discovery');
  check(Object.keys(page.items[0]).sort().join('|')==='can_submit|game_id|report_id|reported_at|target_name','explicit minimal context');
  await rejected(()=>witness.case(c.report),404,'discovery does not grant private case access');
  await rejected(()=>outsider.witnessEligibility(c.report),404,'outsider cannot probe eligibility');
  await rejected(()=>outsider.witnessEligibility(c.missing),404,'missing and unrelated eligibility match');
  await rejected(()=>staff.witnessOpportunities(c.game),404,'staff role alone cannot witness');
  const context=await witness.witnessEligibility(c.report);check(witnessCanSubmit(context,c.game),'fresh server form eligibility');
  const command=attendanceCommand('statement',{statement:'Observed the player arrive',evidence:'<script>Plain supporting text</script>'},crypto.randomUUID());
  const saved=await witness.statement(c.report,command),again=await witness.statement(c.report,command);check(saved.id===again.id,'same request replay creates one statement');
  const view=await witness.case(c.report);check(view.statements.length===1&&!('evidence' in view)&&!('statement' in view)&&view.response===null,'witness sees own statement only');
  check(view.statements[0].evidence===command.evidence,'supporting text retained verbatim');
  check((await owner.case(c.report)).statements.length===1&&(await target.case(c.report)).statements.length===1,'permitted parties see new evidence');
  check((await witness.cases()).items.some(row=>row.id===c.report),'statement becomes visible in My cases');
  check(!(await witness.witnessOpportunities(c.game)).items.length,'submitted opportunity removed');
  await rejected(()=>witness.witnessEligibility(c.report),404,'cannot open duplicate form');
  await rejected(()=>witness.statement(c.report,attendanceCommand('statement',{statement:'Second statement'},crypto.randomUUID())),409,'second statement rejected');
 }
 console.log(JSON.stringify({checks:checks.length}));
}catch(error){console.error('Witness client checkpoint failed: '+error.message);process.exitCode=1;}
"""


def test_witness_frontend_real_http_public_gates_and_private_submission(witness_env):
    e = witness_env
    report = e.command('report', 'owner', evidence='Original private report')
    e.command('response', 'target', report['id'], evidence='Private student response')
    application = create_app()
    def database():
        with Session(e.engine, autoflush=False) as db:
            yield db
    def accepted(db=Depends(get_db)):
        return e.service(db)
    application.dependency_overrides[get_db] = database
    tokens = {name: create_access_token(subject=ident, role=UserRole.SPORTS_COORDINATOR if name == 'coordinator' else UserRole.ADMINISTRATOR if name == 'admin' else UserRole.STUDENT)[0] for name, ident in e.users.items()}
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    server = uvicorn.Server(uvicorn.Config(application, log_level='critical', access_log=False, lifespan='off'))
    thread = Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
    root = Path(__file__).resolve().parents[2]
    node = shutil.which('node')
    assert node
    try:
        thread.start()
        deadline = timer.monotonic()+10
        while not server.started and thread.is_alive() and timer.monotonic() < deadline:
            timer.sleep(.05)
        assert server.started
        for phase in ('public', 'accepted'):
            if phase == 'accepted':
                application.dependency_overrides[get_attendance_service] = accepted
            config = dict(phase=phase, base=f'http://127.0.0.1:{listener.getsockname()[1]}/api/v1', tokens=tokens,
                game=e.ids['game'], report=report['id'], missing=str(uuid4()), authModule=(root/'src/auth-api.mjs').as_uri(),
                attendanceModule=(root/'src/attendance-api.mjs').as_uri())
            result = subprocess.run([node, '--input-type=module', '-e', FLOW], input=json.dumps(config), capture_output=True, text=True, timeout=60)
            if result.returncode:
                raise AssertionError(result.stderr.strip())
            print(phase+': '+str(json.loads(result.stdout)['checks'])+' witness client checks passed')
        with Session(e.engine) as db:
            with pytest.raises(AttendanceUnavailable):
                AttendanceService(db).witness_opportunities(game_id=e.ids['game'], actor_id=e.users['witness'])
            with pytest.raises(RestrictionUnavailable):
                RestrictionService(db).require_activation()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        listener.close()
        assert not thread.is_alive()

"""Prepared client-over-HTTP attendance acceptance; requires new write approval.

Reuses the protected e70701000001 test-only fixture. Public gates are never
modified. Only the isolated server injects its attendance acceptance service.
"""
import json
import shutil
import socket
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest
import uvicorn
from fastapi import Depends
from sqlalchemy import func, select

from tests.test_attendance_mysql import scenario
from app.api.v1.attendance import get_attendance_service
from app.core.security import create_access_token
from app.db.session import get_db
from app.main import create_app
from app.models.attendance import AttendanceCheckin, NoShowReport, NoShowResponse, NoShowDecision
from app.models.game_penalty import GamePenaltyLedgerEntry
from app.models.user import User
from app.services.attendance import AttendanceService, AttendanceUnavailable
from app.services.restrictions import RestrictionService, RestrictionUnavailable

pytestmark = pytest.mark.integration
FLOW = r"""
import {readFileSync} from 'node:fs';
const c=JSON.parse(readFileSync(0,'utf8'));
const {createAuthClient}=await import(c.authModule);
const {createAttendanceClient,attendanceCommand,visibleCaseActions}=await import(c.attendanceModule);
const checks=[];
function check(ok,label){if(!ok)throw new Error(label);checks.push(label);}
async function rejected(operation,status,label){try{await operation();}catch(e){if(e.status!==status)throw new Error(label+': '+e.status);checks.push(label);return;}throw new Error(label+': unexpectedly succeeded');}
const auth=who=>createAuthClient({base:c.base,storage:{getItem:()=>c.tokens[who],removeItem:()=>{}}});
const owner=createAttendanceClient(auth('owner')),target=createAttendanceClient(auth('target')),staff=createAttendanceClient(auth('first'));
try{
 if(c.phase==='response'){
  check((await auth('first').current()).role==='SPORTS_COORDINATOR','profile establishes actual coordinator role');
  check((await target.mine(c.game)).can_check_in,'server authorizes check-in');
  const command=attendanceCommand('checkIn',{},crypto.randomUUID());
  const first=await target.checkIn(c.game,command),again=await target.checkIn(c.game,command);
  check(first.id===again.id,'explicit retry keeps one check-in fact');
  check(!(await target.mine(c.game)).can_check_in,'refreshed check-in capability turns off');
  const roster=await owner.roster(c.game);
  check(roster.records.find(p=>p.participant_id===c.target).can_report,'report eligibility comes from roster capability');
  const report=await owner.report(c.game,attendanceCommand('report',{participant_id:c.target,statement:'Observed attendance issue',evidence:'Evidence retained'},crypto.randomUUID()));
  const view=await target.case(report.id);
  check(visibleCaseActions(view).respond&&!visibleCaseActions(view,true).review,'target response enabled before review window');
  const response=attendanceCommand('respond',{statement:'I attended',evidence:'My check-in is evidence'},crypto.randomUUID());
  const saved=await target.respond(report.id,response),replayed=await target.respond(report.id,response);
  check(saved.id===replayed.id,'response replay uses stable request ID');
  check(!(await target.case(report.id)).can_respond,'server prevents a second response');
  check((await staff.queue()).items.length===0,'early response does not shorten 24-hour window');
  check(!visibleCaseActions(await staff.case(report.id),true).review,'review stays disabled without server capability');
  await rejected(()=>createAttendanceClient(auth('witness')).case(report.id),404,'unrelated confirmed player cannot read case evidence');
  await rejected(()=>owner.queue(),403,'student cannot open coordinator queue');
  check((await owner.cases()).items.some(row=>row.id===report.id),'personal case list includes submitted report');
  console.log(JSON.stringify({checks,report_id:report.id,deadline:report.dispute_deadline}));
 }else{
  const queue=await staff.queue();check(queue.items.some(r=>r.id===c.report),'case enters manual review queue at deadline');
  const view=await staff.case(c.report);check(visibleCaseActions(view,true).review,'review requires fresh server authorization');
  check(!visibleCaseActions(await target.case(c.report)).respond,'response closes at exact server deadline');
  const command=attendanceCommand('decide',{outcome:'OVERTURNED',reason:'Check-in and evidence reviewed'},crypto.randomUUID());
  const first=await staff.decide(c.report,command),again=await staff.decide(c.report,command);check(first.id===again.id,'review replay does not duplicate final decision');
  const final=await target.case(c.report);check(final.stage==='OVERTURNED'&&!!final.response,'final case preserves response and outcome');
  check(!visibleCaseActions(final,true).review&&!visibleCaseActions(final).respond,'resolved case controls stay disabled');
  await rejected(()=>staff.decide(c.report,attendanceCommand('decide',{outcome:'CONFIRMED',reason:'Changed later'},crypto.randomUUID())),409,'final outcome cannot be overwritten');
  check((await staff.queue()).items.length===0,'resolved case leaves pending review queue');
  console.log(JSON.stringify({checks}));
 }
}catch(error){console.error('Frontend attendance checkpoint failed: '+error.message);process.exitCode=1;}
"""


def test_frontend_attendance_response_and_review_over_http(scenario):
    s = scenario
    node = shutil.which('node')
    assert node
    application = create_app()
    def database():
        with s.factory() as db:
            try:
                yield db
            except Exception:
                db.rollback()
                raise
    def service(db=Depends(get_db)):
        return s.service(db)
    application.dependency_overrides[get_db] = database
    application.dependency_overrides[get_attendance_service] = service
    tokens = {}
    with s.factory() as db:
        for who in ('owner', 'target', 'first', 'witness'):
            user = db.get(User, s.users[who])
            tokens[who] = create_access_token(subject=user.id, role=user.role)[0]
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    server = uvicorn.Server(uvicorn.Config(application, log_level='critical', access_log=False, lifespan='off'))
    thread = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
    root = Path(__file__).resolve().parents[2]
    def run(phase, **extra):
        config = {'phase': phase, 'authModule': (root/'src/auth-api.mjs').as_uri(), 'attendanceModule': (root/'src/attendance-api.mjs').as_uri(),
                  'base': f'http://127.0.0.1:{listener.getsockname()[1]}/api/v1', 'tokens': tokens, 'game': s.ids['game'], 'target': s.participants['target'], **extra}
        # JWTs remain in stdin/memory, never process arguments or reports.
        result = subprocess.run([node, '--input-type=module', '-e', FLOW], input=json.dumps(config), text=True, capture_output=True, timeout=60)
        if result.returncode:
            print(result.stderr.strip())
            raise RuntimeError('Attendance frontend HTTP acceptance failed')
        data = json.loads(result.stdout)
        print('PASS '+str(len(data['checks']))+' frontend checks: '+'; '.join(data['checks']))
        return data
    try:
        thread.start()
        deadline = time.monotonic()+10
        while not server.started and thread.is_alive() and time.monotonic()<deadline:
            time.sleep(.05)
        assert server.started
        first = run('response')
        s.clock[0] = datetime.fromisoformat(first['deadline'])
        run('review', report=first['report_id'])
        with s.factory() as db:
            for model in (AttendanceCheckin, NoShowReport, NoShowResponse, NoShowDecision):
                assert db.scalar(select(func.count()).select_from(model)) == 1
            assert db.scalar(select(func.count()).select_from(GamePenaltyLedgerEntry)) == 0
            with pytest.raises(AttendanceUnavailable):
                AttendanceService(db).require_activation()
            with pytest.raises(RestrictionUnavailable):
                RestrictionService(db).require_activation()
    finally:
        server.should_exit = True
        if thread.ident is not None:
            thread.join(timeout=10)
        listener.close()
        application.dependency_overrides.clear()
        tokens.clear()
        assert not thread.is_alive(), 'Isolated test HTTP server did not stop'

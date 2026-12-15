"""Prepared frontend-client HTTP/MySQL scenario. Requires NEW write approval.

No migrations here. Reuses the protected f808 test fixture and scoped cleanup.
FRONTEND_ADMIN_WRITE_APPROVED=1 and ADMIN_MYSQL_WRITE_APPROVED=1 are execution
guards, not substitutes for explicit project-owner approval.
"""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import threading
import time

import pytest
import uvicorn
from sqlalchemy.orm import Session

from tests.test_administration_mysql import admin_env
from tests.test_administration_unit import AcceptedAdministration
from app.api.v1.admin import get_administration_service
from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.main import create_app
from app.models.enums import UserRole

pytestmark = pytest.mark.integration
FLOW = r"""
import {readFileSync} from 'node:fs';
const c=JSON.parse(readFileSync(0,'utf8'));
const {createAuthClient}=await import(c.authModule);
const {createAdminClient,adminCommand}=await import(c.adminModule);
const checks=[];
function check(ok,label){if(!ok)throw Error(label);checks.push(label);}
async function rejected(operation,status,label){try{await operation();}catch(e){if(e.status!==status)throw Error(label+': '+e.status);checks.push(label);return;}throw Error(label+': unexpectedly succeeded');}
const auth=who=>createAuthClient({base:c.base,storage:{getItem:()=>c.tokens[who],removeItem:()=>{}}});
const first=createAdminClient(auth('first')),second=createAdminClient(auth('second')),student=createAdminClient(auth('student'));
const values={reason:'HTTP acceptance initialization',campus_name:'HTTP acceptance campus',announcement:'',registration_enabled:false,lobby_creation_enabled:false};
try{
 const capabilities=await first.capabilities();
 check(capabilities.user_directory&&capabilities.game_analytics,'read capabilities available');
 check(!capabilities.user_management&&!capabilities.configuration&&!capabilities.administrative_audit,'public capabilities remain closed');
 check((await auth('first').current()).role==='ADMINISTRATOR','real JWT/profile establishes administrator role');
 await rejected(()=>student.users(),403,'student directory forbidden');
 if(c.phase==='public'){
  await rejected(()=>first.settings(),503,'settings public gate closed');
  await rejected(()=>first.audit(),503,'audit public gate closed');
  await rejected(()=>first.saveSettings(adminCommand('settings',values,crypto.randomUUID(),null)),503,'settings initialization gate closed');
  await rejected(()=>first.access(c.ids.student,adminCommand('access',{reason:'Gated attempt',role:'SPORTS_COORDINATOR',is_active:true},crypto.randomUUID(),{role:'STUDENT',is_active:true})),503,'role mutation public gate closed');
 }else{
  const directory=await first.users({q:c.ids.student+'@kletech.ac.in',role:'STUDENT',active:true});
  check(directory.items.length===1&&directory.items[0].id===c.ids.student,'directory server search and role/status filters');
  check(!JSON.stringify(directory).includes('password_hash'),'directory redacts credentials');
  const totals=await first.analytics({start_date:'2026-12-14',end_date:'2026-12-14'});
  check(totals.total_scheduled_games===0&&totals.timezone==='Asia/Kolkata','real analytics uses explicit campus range');
  await rejected(()=>first.settings(),409,'empty settings require explicit initialization');
  const initialize=adminCommand('settings',values,crypto.randomUUID(),null);
  const initial=await first.saveSettings(initialize),replay=await first.saveSettings(initialize);
  check(initial.id===replay.id,'settings retry keeps one audit event');
  const snapshot=await first.settings();check(snapshot.version===1&&!snapshot.registration_enabled,'explicit settings values retained');
  const update=adminCommand('settings',{...values,announcement:'<script>plain audit evidence</script>',reason:'Update announcement'},crypto.randomUUID(),snapshot);
  await first.saveSettings(update);check((await first.settings()).version===2,'settings version increments');
  await rejected(()=>first.saveSettings({...update,request_id:crypto.randomUUID()}),409,'stale settings snapshot conflicts');
  const target=directory.items[0],access=adminCommand('access',{reason:'Review role',role:'SPORTS_COORDINATOR',is_active:true},crypto.randomUUID(),target);
  const changed=await first.access(target.id,access),again=await first.access(target.id,access);
  check(changed.id===again.id,'access retry keeps one audit event');
  check((await first.users({q:target.email})).items[0].role==='SPORTS_COORDINATOR','directory refresh returns authoritative new role');
  await rejected(()=>first.access(target.id,{...access,request_id:crypto.randomUUID()}),409,'stale access state conflicts');
  const audit=await first.audit();check(audit.items.length===3,'initialization settings and role each audit once');
  check(JSON.stringify(audit).includes('<script>plain audit evidence</script>'),'audit retains text for escaped rendering');
  check(!JSON.stringify(audit).includes('payload_hash'),'audit response hides fingerprints');
  check((await first.audit({target_user_id:target.id})).items.length===1,'audit target filter uses server records');
  const last=audit.items.at(-1);check((await first.audit({cursor:{before_at:last.occurred_at,before_id:last.id}})).items.length===0,'paired audit cursor loads only older records');
  const other=(await first.users({q:c.ids.second+'@kletech.ac.in'})).items[0];
  await first.access(other.id,adminCommand('access',{reason:'Revoke administrator role',role:'STUDENT',is_active:true},crypto.randomUUID(),other));
  await rejected(()=>second.audit(),403,'existing JWT loses administrator privileges after demotion');
 }
 console.log(JSON.stringify({checks}));
}catch(error){console.error('Administrator frontend checkpoint failed: '+error.message);process.exitCode=1;}
"""


@pytest.fixture
def frontend_env(request):
    if os.getenv('FRONTEND_ADMIN_WRITE_APPROVED') != '1':
        pytest.skip('Separate frontend administrator acceptance write approval required.')
    return request.getfixturevalue('admin_env')


def test_frontend_admin_over_http(frontend_env, monkeypatch):
    env = frontend_env
    monkeypatch.setattr(settings,'JWT_SECRET_KEY','frontend-admin-test-signing-secret-32chars')
    monkeypatch.setattr(settings,'JWT_ALGORITHM','HS256')
    application = create_app()
    def database():
        with Session(env.engine,autoflush=False) as db: yield db
    def accepted():
        with Session(env.engine,autoflush=False) as db: yield AcceptedAdministration(db)
    application.dependency_overrides[get_db] = database
    tokens = {name:create_access_token(subject=ident,role=UserRole.STUDENT if name=='student' else UserRole.ADMINISTRATOR)[0] for name,ident in env.ids.items()}
    listener = socket.socket()
    listener.bind(('127.0.0.1',0))
    server = uvicorn.Server(uvicorn.Config(application,log_level='critical',access_log=False,lifespan='off'))
    thread = threading.Thread(target=server.run,kwargs={'sockets':[listener]},daemon=True)
    root = Path(__file__).resolve().parents[2]
    node = shutil.which('node')
    assert node
    def run(phase):
        config = dict(phase=phase,authModule=(root/'src/auth-api.mjs').as_uri(),adminModule=(root/'src/admin-api.mjs').as_uri(),
            base=f'http://127.0.0.1:{listener.getsockname()[1]}/api/v1',tokens=tokens,ids=env.ids)
        result = subprocess.run([node,'--input-type=module','-e',FLOW],input=json.dumps(config),capture_output=True,text=True,timeout=60)
        if result.returncode:
            print(result.stderr.strip())
            raise RuntimeError('Administrator frontend HTTP acceptance failed')
        print(phase+': '+str(len(json.loads(result.stdout)['checks']))+' client checks passed')
    try:
        thread.start()
        deadline = time.monotonic()+10
        while not server.started and thread.is_alive() and time.monotonic()<deadline:
            time.sleep(.05)
        assert server.started
        run('public')
        application.dependency_overrides[get_administration_service] = accepted
        run('accepted')
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        listener.close()
        assert not thread.is_alive()

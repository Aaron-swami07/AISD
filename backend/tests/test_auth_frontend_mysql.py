"""Approved live auth acceptance: real frontend client, HTTP, and dedicated MySQL.

No migration or external email delivery. Run only with explicit approval for
test-owned registration, verification and UUID-scoped cleanup.
"""
import json
import secrets
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
from uuid import uuid4

import pytest
import uvicorn
from sqlalchemy import delete, event, func, inspect, select, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.security import hash_verification_token
from app.db.base import Base
from app.db.session import engine as application_engine, get_db
from app.main import create_app
from app.models.email_verification_token import EmailVerificationToken
from app.models.user import User
from app.services.email_service import EmailService
from app.services.restrictions import RestrictionService, RestrictionUnavailable

pytestmark = pytest.mark.integration


NODE_FLOW = r"""
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const config=JSON.parse(readFileSync(0,'utf8'));
const {createAuthClient,homeFor}=await import(config.module);
const rows=new Map();
const storage={getItem:k=>rows.get(k),setItem:(k,v)=>rows.set(k,v),removeItem:k=>rows.delete(k)};
const client=createAuthClient({base:config.base,storage});
async function rejected(operation,status){
 try{await operation();throw new Error('Request unexpectedly succeeded');}
 catch(error){if(error.status!==status)throw new Error('Unexpected HTTP status '+error.status);}
}
try{
 if(config.phase==='register'){
  const result=await client.register({name:'Frontend Acceptance',email:config.email,password:config.password});
  assert.equal(result.user.role,'STUDENT');assert.equal(result.user.is_email_verified,false);
  assert.equal(result.verification_email_sent,true);assert.equal(rows.size,0);
  await rejected(()=>client.register({name:'Frontend Acceptance',email:config.email,password:config.password}),409);
  await rejected(()=>client.login(config),403);
  await rejected(()=>client.verify('invalid-test-owned-token'),400);
  const response=await fetch(config.base+'/auth/verify-email',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({wrong_field:'test'})});
  assert.equal(response.status,422);
  console.log('PASS registration 201, duplicate 409, unverified login 403, invalid token 400, malformed verification 422');
 }else{
  const verified=await client.verify(config.token);assert.equal(verified.user.is_email_verified,true);
  assert.equal(rows.size,0);
  await rejected(()=>client.verify(config.token),400);
  await rejected(()=>client.login({...config,password:'IncorrectTestPassword123'}),401);
  const user=await client.login(config);assert.equal(user.email,config.email);assert.equal(user.is_email_verified,true);
  assert.equal(homeFor(user),'/dashboard');assert.equal(rows.size,1);
  const restored=createAuthClient({base:config.base,storage});assert.equal((await restored.current()).id,user.id);
  const missing=await fetch(config.base+'/auth/me');assert.equal(missing.status,401);
  const jwt=[...rows.values()][0],parts=jwt.split('.');
  parts[2]=(parts[2][0]==='A'?'B':'A')+parts[2].slice(1);
  const tampered=await fetch(config.base+'/auth/me',{headers:{Authorization:'Bearer '+parts.join('.')}});assert.equal(tampered.status,401);
  const badStorage={getItem:()=>parts.join('.'),removeItem:()=>{badStorage.cleared=true;}};
  await rejected(()=>createAuthClient({base:config.base,storage:badStorage}).current(),401);assert.equal(badStorage.cleared,true);
  client.logout();assert.equal(rows.size,0);assert.equal(await client.current(),null);
  console.log('PASS verification 200, token replay 400, wrong password 401, login/JWT/profile 200, session restoration, missing/tampered JWT 401, logout');
 }
}catch(error){console.error('Auth acceptance failed: '+error.name);process.exitCode=1;}
"""


def test_frontend_auth_over_http_on_mysql(test_db_engine, monkeypatch):
    engine = test_db_engine
    # Read-only preflight happens before starting HTTP or permitting any writes.
    with engine.connect() as db:
        assert db.scalar(text('SELECT DATABASE()')) == 'unisport_ai_test'
        from tests.acceptance_schema import FINAL_TEST_REVISION, verify_test_schema
        verify_test_schema(db)
        inspector = inspect(db)
        for name, table in Base.metadata.tables.items():
            assert inspector.has_table(name), f'Missing table: {name}'
            assert set(c['name'] for c in inspector.get_columns(name)) == set(table.columns.keys())
        baseline = {name: db.scalar(text(f'SELECT COUNT(*) FROM `{name}`')) for name in inspector.get_table_names()}
        for table in (User.__table__, EmailVerificationToken.__table__):
            unique_sets = {tuple(c['column_names']) for c in inspector.get_unique_constraints(table.name)}
            assert ('email',) in unique_sets if table.name == 'users' else ('token_hash',) in unique_sets
        assert any(fk['referred_table'] == 'users' for fk in inspector.get_foreign_keys('email_verification_tokens'))
    print('PASS read-only schema preflight: unisport_ai_test, revision f80801000001, 31 tables')

    def forbid_application_database(*args, **kwargs):
        raise RuntimeError('Application database access is forbidden in auth acceptance')

    event.listen(application_engine, 'do_connect', forbid_application_database)
    sent = []
    smtp_attempts = []

    def capture_email(**payload):
        sent.append(payload)

    def forbid_smtp(*args, **kwargs):
        smtp_attempts.append(True)
        raise RuntimeError('External email is forbidden in auth acceptance')

    monkeypatch.setattr(EmailService, 'send_verification_email', staticmethod(capture_email))
    monkeypatch.setattr('smtplib.SMTP', forbid_smtp)
    monkeypatch.setattr('smtplib.SMTP_SSL', forbid_smtp)
    assert settings.UNIVERSITY_EMAIL_DOMAINS, 'University domain configuration is required'
    email = f'auth-acceptance-{uuid4().hex}@{settings.UNIVERSITY_EMAIL_DOMAINS[0]}'
    password = secrets.token_urlsafe(28) + 'A7'
    factory = sessionmaker(bind=engine, autoflush=False)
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
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(application, log_level='critical', access_log=False, lifespan='off'))
    thread = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
    root = Path(__file__).resolve().parents[2]
    node = shutil.which('node')
    assert node, 'Node.js is required for the real frontend client'

    def flow(phase, token=''):
        config = {'module': (root / 'src/auth-api.mjs').as_uri(), 'base': f'http://127.0.0.1:{port}/api/v1',
                  'phase': phase, 'email': email, 'password': password, 'token': token}
        # Secrets cross stdin only, never command arguments, disk, logs or reports.
        result = subprocess.run([node, '--input-type=module', '-e', NODE_FLOW], input=json.dumps(config),
                                text=True, capture_output=True, timeout=60)
        if result.returncode:
            raise RuntimeError('Frontend auth acceptance failed; HTTP statuses are available in test assertions (secrets withheld).')
        print(result.stdout.strip())

    try:
        thread.start()
        deadline = time.monotonic() + 10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(.05)
        assert server.started, 'Isolated HTTP server failed to start'
        flow('register')
        assert len(sent) == 1, 'Exactly one verification email should be captured'
        with factory() as db:
            owned = db.scalar(select(User).where(User.email == email))
            assert owned is not None
            token_row = db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.user_id == owned.id))
            assert token_row is not None and token_row.delivery_status == 'SENT'
            if token_row.token_hash != hash_verification_token(sent[0]['verification_token']):
                raise RuntimeError('Captured token hash mismatch (token withheld)')
        flow('verify', sent[0]['verification_token'])
        with factory() as db:
            owned = db.scalar(select(User).where(User.email == email))
            assert owned.is_email_verified is True
            token_row = db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.user_id == owned.id))
            assert token_row.used_at is not None
            with pytest.raises(RestrictionUnavailable):
                RestrictionService(db).require_activation()
        assert not smtp_attempts
        print('PASS database verification persisted, hashed single-use token, SMTP blocked, production gate closed')
    finally:
        server.should_exit = True
        if thread.ident is not None:
            thread.join(timeout=10)
        listener.close()
        assert not thread.is_alive(), 'Isolated HTTP server did not stop'
        try:
            with factory() as db:
                owned_id = db.scalar(select(User.id).where(User.email == email))
                if owned_id:
                    db.execute(delete(EmailVerificationToken).where(EmailVerificationToken.user_id == owned_id))
                    db.execute(delete(User).where(User.id == owned_id, User.email == email))
                    db.commit()
                assert db.scalar(select(func.count()).select_from(User).where(User.email == email)) == 0
                after = {name: db.scalar(text(f'SELECT COUNT(*) FROM `{name}`')) for name in baseline}
                assert after == baseline, 'Row counts changed outside test-owned cleanup'
                assert db.scalar(text('SELECT version_num FROM alembic_version')) == FINAL_TEST_REVISION
            print('PASS test-owned cleanup; all 31 table counts restored; schema revision unchanged; no external email')
        finally:
            sent.clear()
            application.dependency_overrides.clear()
            event.remove(application_engine, 'do_connect', forbid_application_database)

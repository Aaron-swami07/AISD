"""Offline auth-runner checks: synthetic credentials only, no DB fixtures."""
from datetime import timedelta
import io
import json
from pathlib import Path
import socket
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ops.staff_auth_readonly import tamper,check_role


class StaffAuthReadOnlyTests(unittest.TestCase):
    def setUp(self):
        self.block=patch.object(socket.socket,'connect',side_effect=AssertionError('No network permitted'))
        self.block.start();self.addCleanup(self.block.stop)

    def test_tampered_signature_rejected_by_real_decoder(self):
        from app.core.security import create_access_token,decode_access_token,InvalidAccessTokenError
        from app.models.enums import UserRole
        token,_=create_access_token(subject='synthetic-user',role=UserRole.ADMINISTRATOR)
        with self.assertRaises(InvalidAccessTokenError):decode_access_token(tamper(token))

    def test_expired_signature_rejected_by_real_decoder(self):
        from app.core.security import create_access_token,decode_access_token,InvalidAccessTokenError
        from app.models.enums import UserRole
        token,_=create_access_token(subject='synthetic-user',role=UserRole.SPORTS_COORDINATOR,expires_delta=timedelta(minutes=-5))
        with self.assertRaises(InvalidAccessTokenError):decode_access_token(token)

    def test_login_failure_reports_only_safe_status_not_body(self):
        class Client:
            def post(self,*args,**kwargs):return SimpleNamespace(status_code=401,text='synthetic-private-error-body')
        with patch('ops.staff_auth_readonly.set_stage'):
            result=check_role(Client(),SimpleNamespace(role='ADMINISTRATOR',email='synthetic@example.com'),'synthetic-user','synthetic-secret')
        self.assertEqual(result['code'],'INVALID_CREDENTIALS')
        self.assertNotIn('synthetic-secret',json.dumps(result));self.assertNotIn('synthetic-private-error-body',json.dumps(result))

    def test_actual_profile_route_rejects_missing_and_tampered_credentials(self):
        # Windows asyncio needs its internal loopback socketpair. No HTTP server
        # is opened; block every SQLAlchemy engine instead for this route check.
        self.block.stop()
        from sqlalchemy.engine import Engine
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.api.v1.auth import router
        from app.db.session import get_db
        app=FastAPI();app.include_router(router,prefix='/api/v1')
        def forbidden_db():
            yield SimpleNamespace()
        app.dependency_overrides[get_db]=forbidden_db
        with patch.object(Engine,'connect',side_effect=AssertionError('All DB access prohibited')),TestClient(app) as client:
            self.assertEqual(client.get('/api/v1/auth/me').status_code,401)
            self.assertEqual(client.get('/api/v1/auth/me',headers={'Authorization':'Bearer invalid'}).status_code,401)

    def test_readonly_sql_guard_rejects_login_side_effects(self):
        from ops.application_readiness import guard_statement
        for sql in ('INSERT INTO users (id) VALUES (1)','UPDATE users SET updated_at=NOW()','DELETE FROM auth_rate_limits','SELECT * FROM users FOR UPDATE'):
            with self.assertRaises(RuntimeError):guard_statement(None,None,sql,None,None,None)

    def test_result_metadata_excludes_personal_profile_and_tokens(self):
        from ops import staff_auth_readonly as runner
        with patch.object(Path,'write_text'),patch.object(Path,'open') as writer,patch.object(Path,'replace'):
            result=runner.save('RUNNING')
        for key in ('access_token','password','email','full_name','password_hash'):
            self.assertNotIn(key,result)
        self.assertFalse(result['jwts_saved']);self.assertEqual(result['database_writes'],0)


if __name__=='__main__':unittest.main()

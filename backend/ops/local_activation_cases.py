"""Actual prospective auth paths with test-owned registrations; no import effects."""
from datetime import timedelta
import unittest
from unittest.mock import patch
from uuid import uuid4
from ops import inspection_mysql_cases as fixtures
from ops.sports_workflow_cases import race


class LocalActivationCases(unittest.TestCase):
    client=fixtures.InspectionMySQLCases.client
    login=fixtures.InspectionMySQLCases.login
    mutate=fixtures.InspectionMySQLCases.mutate

    def setUp(self):
        self.emails=[]
        fixtures.InspectionMySQLCases.setUp(self)
        from app.models.administration import UniversitySettings
        self.mutate(UniversitySettings,1,registration_enabled=True)

    def cleanup(self):
        from sqlalchemy import delete,select
        from app.models.user import User
        from app.models.auth_rate_limit import AuthRateLimit
        from app.core.security import hash_rate_limit_identifier
        from tests.mysql_fixture_cleanup import cleanup_user_children
        from ops.local_console import receipt_path
        with self.factory() as db,db.begin():
            ids=list(db.scalars(select(User.id).where(User.email.in_(self.emails))))
            if ids:
                cleanup_user_children(db,ids)
                db.execute(delete(User).where(User.id.in_(ids)))
            hashes=[hash_rate_limit_identifier('resend_verification',email) for email in self.emails]
            hashes.append(hash_rate_limit_identifier('resend_verification_ip','testclient'))
            if hashes:db.execute(delete(AuthRateLimit).where(AuthRateLimit.identifier_hash.in_(hashes)))
        for email in self.emails:receipt_path(email).unlink(missing_ok=True)
        fixtures.InspectionMySQLCases.cleanup(self)

    def register(self,client,email=None,expected=201):
        if email is None:
            email=str(uuid4())+'@kletech.ac.in';self.emails.append(email)
        response=client.post('/api/v1/auth/register',json=dict(full_name='Local activation test',email=email,password=self.password))
        self.assertEqual(response.status_code,expected)
        return email,response

    def test_01_registration_is_unverified_student_and_no_secret_response(self):
        with self.client() as client:
            email,response=self.register(client)
            value=response.json();self.assertEqual(value['user']['role'],'STUDENT');self.assertFalse(value['user']['is_email_verified'])
            self.assertTrue(value['verification_email_sent']);self.assertEqual(value['delivery_mode'],'console')
            self.assertNotIn('password_hash',response.text);self.assertNotIn('token_hash',response.text)
            from ops.local_console import read_local_token
            self.assertNotIn(read_local_token(email),response.text)
            denied=client.post('/api/v1/auth/login',json={'email':email,'password':self.password})
            self.assertEqual(denied.status_code,403)

    def test_02_real_verification_login_and_protected_profile(self):
        with self.client() as client:
            email,_=self.register(client)
            from ops.local_console import read_local_token
            token=read_local_token(email)
            self.assertEqual(client.post('/api/v1/auth/verify-email',json={'token':token}).status_code,200)
            logged=client.post('/api/v1/auth/login',json={'email':email,'password':self.password});self.assertEqual(logged.status_code,200)
            profile=client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+logged.json()['access_token']})
            self.assertEqual(profile.status_code,200);self.assertTrue(profile.json()['is_email_verified'])
            self.assertEqual(client.post('/api/v1/auth/verify-email',json={'token':token}).status_code,400)
            token=None

    def test_03_simultaneous_same_email_one_created_one_conflict(self):
        with self.client() as client:
            email=str(uuid4())+'@kletech.ac.in';self.emails.append(email)
            def attempt():
                return client.post('/api/v1/auth/register',json=dict(full_name='Concurrent test',email=email,password=self.password)).status_code
            self.assertEqual(sorted(race(attempt,attempt)),[201,409])
            from sqlalchemy import select,func
            from app.models.user import User
            with self.factory() as db:self.assertEqual(db.scalar(select(func.count()).select_from(User).where(User.email==email)),1)

    def test_04_invalid_domain_and_privilege_fields_create_no_accounts(self):
        with self.client() as client:
            email=str(uuid4())+'@invalid.example';self.emails.append(email)
            self.register(client,email,400)
            valid=str(uuid4())+'@kletech.ac.in';self.emails.append(valid)
            for extra in ({'role':'ADMINISTRATOR'},{'is_email_verified':True}):
                self.assertEqual(client.post('/api/v1/auth/register',json=dict(full_name='Invalid test',email=valid,password=self.password,**extra)).status_code,422)

    def test_05_failed_local_delivery_preserves_unverified_account(self):
        with self.client() as client,patch('ops.local_console.store_verification',side_effect=OSError('Synthetic delivery failure')):
            _,response=self.register(client)
            self.assertFalse(response.json()['verification_email_sent']);self.assertFalse(response.json()['user']['is_email_verified'])

    def test_06_resend_revokes_old_token_and_enforces_quota(self):
        from app.core.config import settings
        # The real quota counts registration's first SENT token too: two allows
        # exactly one resend, after which the next resend must reject.
        with self.client() as client,patch.object(settings,'EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS',0),patch.object(settings,'EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW',2):
            email,_=self.register(client)
            from ops.local_console import read_local_token
            old=read_local_token(email)
            self.assertEqual(client.post('/api/v1/auth/resend-verification',json={'email':email}).status_code,200)
            current=read_local_token(email);self.assertNotEqual(current,old)
            self.assertEqual(client.post('/api/v1/auth/resend-verification',json={'email':email}).status_code,429)
            self.assertEqual(client.post('/api/v1/auth/verify-email',json={'token':old}).status_code,400)
            self.assertEqual(client.post('/api/v1/auth/verify-email',json={'token':current}).status_code,200)

    def test_07_simultaneous_token_consumption_is_single_use(self):
        with self.client() as client:
            email,_=self.register(client)
            from ops.local_console import read_local_token
            token=read_local_token(email)
            def consume():return client.post('/api/v1/auth/verify-email',json={'token':token}).status_code
            self.assertEqual(sorted(race(consume,consume)),[200,400])

    def test_08_policy_pause_rejects_without_issuing_token(self):
        from app.models.administration import UniversitySettings
        self.mutate(UniversitySettings,1,registration_enabled=False)
        before=fixtures.SNAPSHOT()
        with self.client() as client:self.register(client,expected=503)
        self.assertEqual(fixtures.SNAPSHOT(),before)

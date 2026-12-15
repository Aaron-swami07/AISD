"""Twelve prospective-patch MySQL/HTTP cases. No fixtures on import/collection."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import secrets
from unittest.mock import patch
import unittest
from uuid import uuid4

ENGINE=None;SNAPSHOT=None;BASELINE=None;AUTHORIZED=False


class InspectionMySQLCases(unittest.TestCase):
    def setUp(self):
        if not AUTHORIZED:raise RuntimeError('Explicit isolated write approval required.')
        from sqlalchemy.orm import Session
        from app.models.user import User
        from app.models.sport import Sport,GameFormat
        from app.models.notifications import Notification
        from app.core.security import hash_password
        from app.utils.datetime import utc_now
        from ops.campus_settings import initialize_transaction,command_for
        from ops.test_staff_catalog_initializer import plan
        self.ids={role:str(uuid4()) for role in ('ADMINISTRATOR','SPORTS_COORDINATOR','STUDENT')}
        self.sport=str(uuid4());self.fmt=str(uuid4());self.notice_ids={role:str(uuid4()) for role in self.ids}
        self.password=secrets.token_urlsafe(24)+'A9'
        self.factory=lambda:Session(ENGINE,autoflush=False)
        self.addCleanup(self.cleanup)
        with self.factory() as db:
            with db.begin():
                for role,ident in self.ids.items():
                    db.add(User(id=ident,full_name='Inspection fixture',email=ident+'@kletech.ac.in',
                        password_hash=hash_password(self.password),role=role,is_active=True,is_email_verified=True))
                db.add(Sport(id=self.sport,name='Inspection Sport',category='INDOOR',venue_description='',is_active=True));db.flush()
                db.add(GameFormat(id=self.fmt,sport_id=self.sport,name='Inspection Format',min_players=2,max_players=2,is_active=True));db.flush()
                for role,ident in self.ids.items():
                    db.add(Notification(id=self.notice_ids[role],user_id=ident,game_id=None,source_key=str(uuid4()),
                        kind='FIXTURE',title='Inspection fixture',body='Private fixture',created_at=utc_now(),read_at=None))
        with self.factory() as db:initialize_transaction(db,actor_id=self.ids['ADMINISTRATOR'],command=command_for(plan(),uuid4()))

    def cleanup(self):
        from sqlalchemy import delete
        from app.models.user import User
        from app.models.sport import Sport,GameFormat
        from app.models.notifications import Notification
        from app.models.administration import UniversitySettings,AdministrativeAuditEvent
        with self.factory() as db:
            with db.begin():
                db.execute(delete(Notification).where(Notification.id.in_(self.notice_ids.values())))
                db.execute(delete(AdministrativeAuditEvent).where(AdministrativeAuditEvent.actor_user_id.in_(self.ids.values())))
                db.execute(delete(UniversitySettings).where(UniversitySettings.id==1,UniversitySettings.updated_by_user_id.in_(self.ids.values())))
                db.execute(delete(GameFormat).where(GameFormat.id==self.fmt));db.execute(delete(Sport).where(Sport.id==self.sport))
                db.execute(delete(User).where(User.id.in_(self.ids.values())))
        self.password=None
        if SNAPSHOT()!=BASELINE:raise AssertionError('Scoped inspection cleanup failed baseline comparison.')

    def client(self):
        from fastapi.testclient import TestClient
        from app.main import create_app
        return TestClient(create_app(),raise_server_exceptions=False)

    def login(self,client,role):
        from app.api import deployment
        with patch.object(deployment,'inspect_http_scope',wraps=deployment.inspect_http_scope) as checked:
            response=client.post('/api/v1/auth/login',json={'email':self.ids[role]+'@kletech.ac.in','password':self.password})
            if response.status_code!=200:
                args=checked.call_args.kwargs if checked.call_args else {}
                known={'/api/v1/auth/login','/auth/login',''}
                self.safe_http_failure={'status':response.status_code,'role':role,'route_template':args.get('route_template') if args.get('route_template') in known else 'OTHER_TEMPLATE',
                    'scope_called':checked.called}
        self.assertEqual(response.status_code,200)
        return {'Authorization':'Bearer '+response.json()['access_token']}

    def mutate(self,model,ident,**fields):
        from sqlalchemy import update
        with self.factory() as db:
            db.execute(update(model).where(model.id==ident).values(**fields));db.commit()

    def rejects_startup(self):
        from app.services.deployment_scope import DeploymentUnavailable
        with self.assertRaises(DeploymentUnavailable):
            with self.client():pass

    def test_01_real_lifespan_login_profile_and_administrator_reads(self):
        before=SNAPSHOT()
        with self.client() as client:
            headers=self.login(client,'ADMINISTRATOR')
            for path in ('/auth/me','/admin/capabilities','/admin/users','/admin/settings','/admin/audit',
                         '/admin/analytics?start_date=2026-12-15&end_date=2026-12-15'):
                response=client.get('/api/v1'+path,headers=headers);self.assertEqual(response.status_code,200)
                self.assertNotIn('password_hash',response.text);self.assertNotIn('payload_hash',response.text)
            caps=client.get('/api/v1/admin/capabilities',headers=headers).json()
            self.assertFalse(caps['user_management']);self.assertFalse(caps['configuration'])
            self.assertFalse(caps['administrative_audit'])
            self.assertTrue(caps['settings_read']);self.assertTrue(caps['audit_read'])
            settings=client.get('/api/v1/admin/settings',headers=headers).json()
            self.assertFalse(settings['registration_enabled']);self.assertFalse(settings['lobby_creation_enabled'])
        self.assertEqual(SNAPSHOT(),before)

    def test_02_missing_settings_refuses_startup(self):
        from sqlalchemy import delete
        from app.models.administration import UniversitySettings,AdministrativeAuditEvent
        with self.factory() as db:
            db.execute(delete(AdministrativeAuditEvent).where(AdministrativeAuditEvent.actor_user_id==self.ids['ADMINISTRATOR']))
            db.execute(delete(UniversitySettings).where(UniversitySettings.id==1));db.commit()
        self.rejects_startup()

    def test_03_ineligible_staff_refuses_startup(self):
        from app.models.user import User
        for field in ('is_active','is_email_verified'):
            self.mutate(User,self.ids['SPORTS_COORDINATOR'],**{field:False})
            self.rejects_startup()
            self.mutate(User,self.ids['SPORTS_COORDINATOR'],**{field:True})

    def test_04_no_active_format_refuses_startup(self):
        from app.models.sport import GameFormat
        self.mutate(GameFormat,self.fmt,is_active=False);self.rejects_startup()

    def test_05_enabled_policy_fixture_refuses_startup(self):
        from app.models.administration import UniversitySettings
        for field in ('registration_enabled','lobby_creation_enabled'):
            self.mutate(UniversitySettings,1,**{field:True});self.rejects_startup()
            self.mutate(UniversitySettings,1,**{field:False})

    def test_06_schema_failure_never_installs_evidence(self):
        # Inject failure only, never replace successful readiness or modify DDL.
        from app.db.session import engine
        from app.services.deployment_scope import require_capability,POLICY,DeploymentUnavailable
        with patch('app.worker.verify_worker_schema',side_effect=RuntimeError('Injected schema rejection')):
            with self.assertRaises(RuntimeError):
                with self.client():pass
        with self.assertRaises(DeploymentUnavailable):require_capability(engine,POLICY)

    def test_07_write_routes_rejected_without_any_row_changes(self):
        before=SNAPSHOT()
        with self.client() as client:
            headers=self.login(client,'ADMINISTRATOR')
            for method,path in (('POST','/auth/register'),('POST','/auth/verify-email'),('POST','/auth/resend-verification'),
                ('POST','/games'),('PUT','/admin/settings'),('PATCH','/admin/users/'+self.ids['STUDENT']+'/access'),
                ('PATCH','/notifications/'+self.notice_ids['ADMINISTRATOR']+'/read'),
                ('DELETE','/games/'+str(uuid4())+'/participants/me'),('POST','/penalty-waivers')):
                response=client.request(method,'/api/v1'+path,headers=headers,json={})
                self.assertEqual(response.status_code,503)
        self.assertEqual(SNAPSHOT(),before)

    def test_08_maintenance_gets_rejected_before_state_generation(self):
        before=SNAPSHOT()
        with self.client() as client:
            headers=self.login(client,'STUDENT')
            for path in ('/games/slots','/restrictions/me','/penalty-waivers/me'):
                self.assertEqual(client.get('/api/v1'+path,headers=headers).status_code,503)
        self.assertEqual(SNAPSHOT(),before)

    def test_09_role_privacy_and_all_safe_catalog_student_reads(self):
        before=SNAPSHOT()
        with self.client() as client:
            for role in self.ids:
                headers=self.login(client,role)
                self.assertEqual(client.get('/api/v1/auth/me',headers=headers).json()['role'],role)
                inbox=client.get('/api/v1/notifications',headers=headers)
                self.assertEqual(inbox.status_code,200)
                self.assertEqual([r['id'] for r in inbox.json()['items']],[self.notice_ids[role]])
                for path in ('/sports','/sports/'+self.sport+'/formats','/games'):
                    self.assertEqual(client.get('/api/v1'+path,headers=headers).status_code,200)
                if role!='ADMINISTRATOR':self.assertEqual(client.get('/api/v1/admin/settings',headers=headers).status_code,403)
                if role=='STUDENT':
                    for path in ('/students/me/schedule','/students/me/waitlist'):
                        self.assertEqual(client.get('/api/v1'+path,headers=headers).status_code,200)
            self.assertEqual(client.get('/api/v1/auth/me').status_code,401)
        self.assertEqual(SNAPSHOT(),before)

    def test_10_database_enforces_readonly_and_guards_do_not_start_transactions(self):
        from sqlalchemy import text
        from sqlalchemy.orm import Session
        from sqlalchemy.exc import DBAPIError
        from app.db.session import engine
        from app.services.administration import AdministrationService,AdminUnavailable
        with self.client():
            with engine.connect() as conn:
                self.assertEqual(conn.scalar(text('SELECT @@session.transaction_read_only')),1)
                with self.assertRaises(DBAPIError):conn.execute(text('UPDATE users SET is_active=0 WHERE id=:id'),{'id':self.ids['STUDENT']})
                conn.rollback()
            with Session(engine) as db:
                AdministrationService(db).require_activation();self.assertFalse(db.in_transaction())
                with self.assertRaises(AdminUnavailable):AdministrationService(db).require_management_activation()
                self.assertFalse(db.in_transaction())

    def test_11_engine_ownership_duplicate_startup_shutdown_and_restart(self):
        from sqlalchemy import create_engine
        from app.db.session import engine
        from app.services.deployment_scope import require_capability,POLICY,DeploymentUnavailable
        with self.client():
            with ThreadPoolExecutor(max_workers=1) as pool:
                def second():
                    with self.assertRaises(DeploymentUnavailable):
                        with self.client():pass
                pool.submit(second).result(timeout=20)
            other=create_engine(engine.url,echo=False)
            try:
                with self.assertRaises(DeploymentUnavailable):require_capability(other,POLICY)
            finally:other.dispose()
            require_capability(engine,POLICY)
        with self.assertRaises(DeploymentUnavailable):require_capability(engine,POLICY)
        with self.client():require_capability(engine,POLICY)

    def test_12_live_user_authority_changes_override_existing_jwt(self):
        from app.models.user import User
        with self.client() as client:
            headers=self.login(client,'ADMINISTRATOR')
            self.mutate(User,self.ids['ADMINISTRATOR'],role='STUDENT')
            self.assertEqual(client.get('/api/v1/admin/users',headers=headers).status_code,403)
            self.assertEqual(client.get('/api/v1/auth/me',headers=headers).json()['role'],'STUDENT')
            self.mutate(User,self.ids['ADMINISTRATOR'],is_active=False)
            self.assertEqual(client.get('/api/v1/auth/me',headers=headers).status_code,403)

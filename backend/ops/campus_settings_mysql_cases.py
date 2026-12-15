"""Eight prepared MySQL scenarios; fixtures are forbidden without guarded approval."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch
from uuid import uuid4
import unittest

ENGINE=None;BASELINE=None;SNAPSHOT=None;AUTHORIZED=False


class CampusSettingsMySQLCases(unittest.TestCase):
    def setUp(self):
        if not AUTHORIZED:raise RuntimeError('Explicit guarded MySQL write approval required.')
        from sqlalchemy.orm import Session
        from app.models.user import User
        from ops.campus_settings import command_for
        from ops.test_staff_catalog_initializer import plan
        self.factory=lambda:Session(ENGINE,autoflush=False)
        self.actor=str(uuid4());self.coordinator=str(uuid4());self.other=str(uuid4());self.ids={self.actor,self.coordinator,self.other}
        self.command=command_for(plan(),uuid4())
        self.addCleanup(self.cleanup)
        with self.factory() as db:
            with db.begin():
                for ident,role in ((self.actor,'ADMINISTRATOR'),(self.coordinator,'SPORTS_COORDINATOR'),(self.other,'ADMINISTRATOR')):
                    db.add(User(id=ident,full_name='Campus initializer fixture',email=ident+'@kletech.ac.in',
                        password_hash='no-login-used-in-this-transaction-suite',role=role,is_active=True,is_email_verified=True))

    def cleanup(self):
        from sqlalchemy import delete
        from app.models.administration import UniversitySettings,AdministrativeAuditEvent
        from app.models.user import User
        with self.factory() as db:
            with db.begin():
                db.execute(delete(AdministrativeAuditEvent).where(AdministrativeAuditEvent.actor_user_id.in_(self.ids)))
                db.execute(delete(UniversitySettings).where(UniversitySettings.id==1,UniversitySettings.updated_by_user_id.in_(self.ids)))
                db.execute(delete(User).where(User.id.in_(self.ids)))
        if SNAPSHOT()!=BASELINE:raise AssertionError('Test-owned cleanup baseline mismatch.')

    def execute(self,command=None,actor=None,hold=None,release=None):
        from sqlalchemy import text
        from sqlalchemy.orm import Session
        from ops.campus_settings import initialize_transaction,InitializationConflict
        with ENGINE.connect() as conn:
            locked=False
            try:
                locked=conn.scalar(text("SELECT GET_LOCK('unisport:campus-initialization',0)"))==1
                if not locked:raise InitializationConflict('Concurrent initializer; retry explicitly.')
                conn.rollback()
                if hold:
                    hold.set()
                    if not release.wait(15):raise RuntimeError('Acceptance synchronization timed out.')
                with Session(bind=conn,autoflush=False) as db:
                    return initialize_transaction(db,actor_id=actor or self.actor,command=command or self.command)
            finally:
                if locked:conn.execute(text("SELECT RELEASE_LOCK('unisport:campus-initialization')"))
                conn.rollback()

    def count(self,table):
        from sqlalchemy import text
        with ENGINE.connect() as conn:return conn.scalar(text('SELECT COUNT(*) FROM '+table))

    def test_01_atomic_paused_settings_and_factual_audit(self):
        from sqlalchemy import select
        from app.models.administration import UniversitySettings,AdministrativeAuditEvent
        result=self.execute();self.assertEqual(result['new_rows'],2)
        with self.factory() as db:
            row=db.get(UniversitySettings,1);event=db.scalar(select(AdministrativeAuditEvent))
            self.assertFalse(row.registration_enabled);self.assertFalse(row.lobby_creation_enabled)
            self.assertEqual(row.version,1);self.assertEqual(event.actor_user_id,self.actor)
            self.assertEqual(event.action,'SETTINGS_INITIALIZED');self.assertEqual(event.before_state,{})
            self.assertEqual(event.after_state['version'],1);self.assertEqual(event.occurred_at,row.updated_at)

    def test_02_replay_uses_same_request_without_extra_audit(self):
        self.execute();self.assertEqual(self.execute()['status'],'ALREADY_INITIALIZED')
        self.assertEqual(self.count('administrative_audit_events'),1)

    def test_03_request_or_existing_settings_conflict(self):
        from ops.campus_settings import InitializationConflict
        self.execute()
        changed=self.command.model_copy(update={'campus_name':'Changed campus'})
        with self.assertRaises(InitializationConflict):self.execute(command=changed)
        with self.assertRaises(InitializationConflict):self.execute(command=self.command.model_copy(update={'request_id':uuid4()}))
        self.assertEqual(self.count('administrative_audit_events'),1)

    def test_04_wrong_authority_rejected(self):
        from app.services.administration import AdminForbidden
        with self.assertRaises(AdminForbidden):self.execute(actor=self.coordinator)
        self.assertEqual(self.count('university_settings'),0)

    def test_05_each_flush_failure_rolls_back(self):
        from sqlalchemy import event
        from sqlalchemy.orm import Session
        class Injected(Exception):pass
        for failure in (1,2):
            count=[0]
            def fail(_db,_context):
                count[0]+=1
                if count[0]==failure:raise Injected()
            event.listen(Session,'after_flush',fail)
            try:
                with self.assertRaises(Injected):self.execute()
            finally:event.remove(Session,'after_flush',fail)
            self.assertEqual(self.count('university_settings'),0);self.assertEqual(self.count('administrative_audit_events'),0)

    def test_06_concurrent_initializer_has_one_winner(self):
        from ops.campus_settings import InitializationConflict
        entered,release=Event(),Event()
        with ThreadPoolExecutor(max_workers=1) as pool:
            first=pool.submit(self.execute,hold=entered,release=release)
            try:
                self.assertTrue(entered.wait(15))
                with self.assertRaises(InitializationConflict):self.execute(actor=self.other)
            finally:release.set()
            self.assertEqual(first.result(timeout=20)['status'],'INITIALIZED')
        self.assertEqual(self.count('university_settings'),1);self.assertEqual(self.count('administrative_audit_events'),1)

    def test_07_current_authority_rechecked_after_lock_wait(self):
        from sqlalchemy import update
        from app.models.user import User
        from app.services.administration import AdminForbidden
        entered,release=Event(),Event()
        with ThreadPoolExecutor(max_workers=1) as pool:
            first=pool.submit(self.execute,hold=entered,release=release)
            try:
                self.assertTrue(entered.wait(15))
                with self.factory() as db:
                    db.execute(update(User).where(User.id==self.actor).values(is_email_verified=False));db.commit()
            finally:release.set()
            with self.assertRaises(AdminForbidden):first.result(timeout=20)
        self.assertEqual(self.count('university_settings'),0)

    def test_08_enabled_policy_and_stale_version_never_insert(self):
        from ops.campus_settings import InitializationConflict
        for fields in ({'registration_enabled':True},{'lobby_creation_enabled':True},{'expected_version':1}):
            with self.assertRaises(InitializationConflict):self.execute(command=self.command.model_copy(update=fields))
        self.assertEqual(self.count('university_settings'),0);self.assertEqual(self.count('administrative_audit_events'),0)

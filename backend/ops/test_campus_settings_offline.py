"""Offline validation for one-time settings initialization; no database setup."""
from contextlib import contextmanager
from datetime import datetime,timezone
import copy
import io
import json
from pathlib import Path
import socket
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

from ops.campus_settings import command_for,fingerprint,initialize_transaction,InitializationConflict,main
from ops.test_staff_catalog_initializer import plan


class FakeSession:
    def __init__(self,answers,fail_flush=None):
        self.answers=iter(answers);self.added=[];self.flushes=0;self.fail_flush=fail_flush;self.active=False;self.committed=False
    def in_transaction(self):return self.active
    @contextmanager
    def begin(self):
        self.active=True
        try:yield;self.committed=True
        except BaseException:self.added.clear();raise
        finally:self.active=False
    def scalar(self,_statement):return next(self.answers)
    def add(self,row):self.added.append(row)
    def flush(self):
        self.flushes+=1
        if self.flushes==self.fail_flush:raise RuntimeError('Synthetic flush failure')


class CampusSettingsOfflineTests(unittest.TestCase):
    def setUp(self):
        self.network=patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden'))
        self.network.start();self.addCleanup(self.network.stop)
        self.plan=plan();self.command=command_for(self.plan,uuid4());self.actor_id=str(uuid4())
        from app.models.enums import UserRole
        self.actor=SimpleNamespace(id=self.actor_id,role=UserRole.ADMINISTRATOR,is_active=True,is_email_verified=True)
        self.clock=patch('app.services.administration.AdministrationService.now',return_value=datetime(2026,12,15,tzinfo=timezone.utc))
        self.clock.start();self.addCleanup(self.clock.stop)

    def test_paused_command_has_stable_fingerprint(self):
        self.assertFalse(self.command.registration_enabled);self.assertFalse(self.command.lobby_creation_enabled)
        self.assertEqual(fingerprint(self.command),fingerprint(self.command))
        self.assertNotEqual(fingerprint(self.command),fingerprint(self.command.model_copy(update={'request_id':uuid4()})))

    def test_enabled_policies_are_rejected(self):
        for field in ('registration_enabled','lobby_creation_enabled'):
            p=copy.deepcopy(self.plan);setattr(p.campus,field,True)
            with self.assertRaises(InitializationConflict):command_for(p,uuid4())

    def test_exact_two_inserts_and_real_audit_actor(self):
        from app.models.administration import UniversitySettings,AdministrativeAuditEvent
        db=FakeSession([None,self.actor,self.actor,None])
        result=initialize_transaction(db,actor_id=self.actor_id,command=self.command)
        self.assertEqual(result['new_rows'],2);self.assertTrue(db.committed)
        settings,audit=db.added
        self.assertIsInstance(settings,UniversitySettings);self.assertIsInstance(audit,AdministrativeAuditEvent)
        self.assertEqual(settings.version,1);self.assertFalse(settings.registration_enabled);self.assertFalse(settings.lobby_creation_enabled)
        self.assertEqual(audit.actor_user_id,self.actor_id);self.assertEqual(audit.action,'SETTINGS_INITIALIZED')
        self.assertEqual(audit.before_state,{});self.assertEqual(audit.after_state['version'],1)
        self.assertEqual(audit.payload_hash,fingerprint(self.command));self.assertEqual(audit.occurred_at,settings.updated_at)

    def test_missing_inactive_unverified_or_coordinator_actor_rejected(self):
        from app.services.administration import AdminForbidden
        variants=[None,*[SimpleNamespace(**{**vars(self.actor),key:value}) for key,value in
            [('is_active',False),('is_email_verified',False),('role','SPORTS_COORDINATOR')]]]
        for actor in variants:
            db=FakeSession([None,actor,actor])
            with self.assertRaises(AdminForbidden):initialize_transaction(db,actor_id=self.actor_id,command=self.command)
            self.assertFalse(db.added)

    def test_audit_flush_failure_rolls_back_settings(self):
        for stage in (1,2):
            db=FakeSession([None,self.actor,self.actor,None],fail_flush=stage)
            with self.assertRaises(RuntimeError):initialize_transaction(db,actor_id=self.actor_id,command=self.command)
            self.assertFalse(db.added);self.assertFalse(db.committed)

    def test_existing_settings_are_never_overwritten(self):
        db=FakeSession([SimpleNamespace(id=1),self.actor,self.actor,None])
        with self.assertRaises(InitializationConflict):initialize_transaction(db,actor_id=self.actor_id,command=self.command)
        self.assertFalse(db.added)

    def test_exact_replay_does_no_inserts(self):
        after={'version':1,**self.plan.campus.model_dump()}
        settings=SimpleNamespace(**after,updated_by_user_id=self.actor_id)
        audit=SimpleNamespace(payload_hash=fingerprint(self.command),action='SETTINGS_INITIALIZED',settings_id=1,
            target_user_id=None,before_state={},after_state=after,reason=self.command.reason)
        db=FakeSession([settings,self.actor,self.actor,audit])
        self.assertEqual(initialize_transaction(db,actor_id=self.actor_id,command=self.command)['status'],'ALREADY_INITIALIZED')
        self.assertFalse(db.added)

    def test_conflicting_request_fails_without_overwrite(self):
        prior=SimpleNamespace(payload_hash='different')
        db=FakeSession([SimpleNamespace(id=1),self.actor,self.actor,prior])
        with self.assertRaises(InitializationConflict):initialize_transaction(db,actor_id=self.actor_id,command=self.command)
        self.assertFalse(db.added)

    def test_existing_transaction_is_not_reused(self):
        db=FakeSession([]);db.active=True
        with self.assertRaises(InitializationConflict):initialize_transaction(db,actor_id=self.actor_id,command=self.command)

    def test_default_preview_no_database_or_gate_change(self):
        original=Path.read_text
        with patch('sys.argv',['settings','--plan','offline.json']),patch.object(Path,'read_text',new=lambda p,**kw:self.plan.model_dump_json() if p.name=='offline.json' else original(p,**kw)),patch('sys.stdout',new_callable=io.StringIO) as out:
            self.assertEqual(main(),0)
            result=json.loads(out.getvalue())
            self.assertEqual(result['database_connections'],0);self.assertEqual(result['planned_inserts'],{'university_settings':1,'administrative_audit_events':1})

    def test_eight_mysql_cases_collect_without_fixtures(self):
        from ops.campus_settings_mysql_cases import CampusSettingsMySQLCases
        suite=unittest.defaultTestLoader.loadTestsFromTestCase(CampusSettingsMySQLCases)
        self.assertEqual(suite.countTestCases(),8)

    def test_mysql_case_setup_rejects_unapproved_execution(self):
        from ops import campus_settings_mysql_cases as cases
        with patch.object(cases,'AUTHORIZED',False):
            with self.assertRaises(RuntimeError):cases.CampusSettingsMySQLCases('test_01_atomic_paused_settings_and_factual_audit').setUp()

    def test_mysql_runner_requires_explicit_optins_before_connecting(self):
        from ops.run_campus_settings_acceptance import main as run
        with patch.dict('os.environ',{'CAMPUS_SETTINGS_MYSQL_WRITE_APPROVED':'NO','CAMPUS_SETTINGS_TEST_DB_EXCLUSIVE':'NO'}),patch('sys.argv',['acceptance','--run']),patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit) as caught:run()
            self.assertNotEqual(caught.exception.code,0)


if __name__=='__main__':unittest.main()

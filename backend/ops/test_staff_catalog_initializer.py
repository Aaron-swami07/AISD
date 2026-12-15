"""Offline initializer checks. No engine, SQLite, MySQL fixtures or network."""
import ast
import copy
from pathlib import Path
import socket
import unittest
from unittest.mock import patch

from ops.setup_plan import SetupProposal
from ops.initialize_staff_catalog import (ROOT,SetupConflict,validate_proposal,new_batch,
    validate_batch,owned_entities,require_no_collisions,add_records,private_path,validate_secret)


def plan():
    import json
    sports=json.loads((ROOT/'ops/starter-catalog.proposed.json').read_text(encoding='utf-8'))
    return SetupProposal.model_validate(dict(version=1,reason='Offline review only',
        staff=[dict(full_name='Admin',email='admin@example.com',role='ADMINISTRATOR'),
               dict(full_name='Coordinator',email='coordinator@example.com',role='SPORTS_COORDINATOR')],
        campus=dict(campus_name='Offline campus',announcement='',registration_enabled=False,lobby_creation_enabled=False),sports=sports))


class MemoryUnitOfWork:
    def __init__(self):self.rows={};self.added=[];self.responses=iter(());self.flushes=0
    def get(self,model,ident):return self.rows.get((model,ident))
    def add(self,row):self.rows[(type(row),row.id)]=row;self.added.append(row)
    def flush(self):self.flushes+=1
    def scalar(self,_query):return next(self.responses)


class InitializerTests(unittest.TestCase):
    def setUp(self):
        self.net=patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden'))
        self.net.start();self.addCleanup(self.net.stop)
        self.plan=plan();self.batch=new_batch(self.plan,'test');self.db=MemoryUnitOfWork()
        self.hashes={i:'$argon2id$offline-placeholder' for i in self.batch['staff_ids']}

    def test_approved_catalog_and_paused_plan_accepted(self):validate_proposal(self.plan)

    def test_enabled_policy_fails(self):
        for field in ('registration_enabled','lobby_creation_enabled'):
            p=copy.deepcopy(self.plan);setattr(p.campus,field,True)
            with self.assertRaises(SetupConflict):validate_proposal(p)

    def test_changed_catalog_not_silently_approved(self):
        self.plan.sports[0].formats[0].max_players=3
        with self.assertRaises(SetupConflict):validate_proposal(self.plan)

    def test_batch_pins_target_and_exact_plan(self):
        validate_batch(self.plan,self.batch,'test')
        with self.assertRaises(SetupConflict):validate_batch(self.plan,self.batch,'application')
        self.plan.campus.campus_name='Changed campus'
        with self.assertRaises(SetupConflict):validate_batch(self.plan,self.batch,'test')

    def test_duplicate_and_malformed_ids_fail(self):
        for value in (self.batch['batch_id'],'invalid-id'):
            batch=copy.deepcopy(self.batch);batch['staff_ids'][0]=value
            with self.assertRaises(SetupConflict):validate_batch(self.plan,batch,'test')

    def test_partial_batch_shape_fails(self):
        self.batch['sports'][0]['format_ids']=[]
        with self.assertRaises(SetupConflict):validate_batch(self.plan,self.batch,'test')

    def test_empty_database_is_not_claimed_as_applied(self):
        self.assertFalse(owned_entities(self.db,self.plan,self.batch));self.assertFalse(self.db.added)

    def test_exact_insert_scope_and_unverified_staff(self):
        from app.models.user import User
        from app.models.sport import Sport,GameFormat
        add_records(self.db,self.plan,self.batch,self.hashes)
        users=[r for r in self.db.added if isinstance(r,User)]
        self.assertEqual(len(users),2)
        self.assertTrue(all(r.is_active and not r.is_email_verified for r in users))
        self.assertEqual(sum(isinstance(r,Sport) for r in self.db.added),5)
        self.assertEqual(sum(isinstance(r,GameFormat) for r in self.db.added),8)
        self.assertEqual(len(self.db.added),15)
        self.assertTrue(all(r.venue_description=='' for r in self.db.added if isinstance(r,Sport)))

    def test_complete_batch_retry_identifies_owned_records(self):
        add_records(self.db,self.plan,self.batch,self.hashes)
        self.assertTrue(owned_entities(self.db,self.plan,self.batch))
        self.assertEqual(len(self.db.added),15)

    def test_later_normal_verification_does_not_trigger_duplicate_accounts(self):
        from app.models.user import User
        add_records(self.db,self.plan,self.batch,self.hashes)
        self.db.rows[(User,self.batch['staff_ids'][0])].is_email_verified=True
        self.assertTrue(owned_entities(self.db,self.plan,self.batch))

    def test_partial_committed_state_is_never_repaired(self):
        add_records(self.db,self.plan,self.batch,self.hashes)
        self.db.rows.pop(next(iter(self.db.rows)))
        with self.assertRaises(SetupConflict):owned_entities(self.db,self.plan,self.batch)

    def test_changed_ownership_is_not_overwritten(self):
        from app.models.user import User
        add_records(self.db,self.plan,self.batch,self.hashes)
        self.db.rows[(User,self.batch['staff_ids'][0])].role='STUDENT'
        with self.assertRaises(SetupConflict):owned_entities(self.db,self.plan,self.batch)

    def test_missing_hashes_or_plaintext_never_insert(self):
        for hashes in ({},{i:'plaintext' for i in self.batch['staff_ids']}):
            with self.assertRaises(SetupConflict):add_records(self.db,self.plan,self.batch,hashes)
            self.assertFalse(self.db.added)

    def test_existing_student_email_collision_fails(self):
        self.db.responses=iter(['existing-student-id'])
        with self.assertRaises(SetupConflict):require_no_collisions(self.db,self.plan)
        self.assertFalse(self.db.added)

    def test_existing_catalog_cannot_be_merged_or_replaced(self):
        for responses in ([None,'existing-sport'],[None,None,'existing-format']):
            self.db.responses=iter(responses)
            with self.assertRaises(SetupConflict):require_no_collisions(self.db,self.plan)

    def test_legacy_records_are_not_mutated(self):
        from app.models.user import User
        original=User(id='original-student',full_name='Original',email='original@example.com',role='STUDENT',password_hash='existing',is_active=True,is_email_verified=True)
        self.db.rows[(User,original.id)]=original
        add_records(self.db,self.plan,self.batch,self.hashes)
        self.assertEqual(original.password_hash,'existing');self.assertEqual(original.role,'STUDENT')
        self.assertTrue(original.is_email_verified)

    def test_batch_path_must_be_private(self):
        private_path(ROOT/'.local-ops/setup/offline.json')
        for path in (ROOT/'public.json',ROOT/'.local-ops/setup/nested/batch.json'):
            with self.assertRaises(SetupConflict):private_path(path)

    def test_staff_secret_uses_existing_validation_and_stronger_length(self):
        with patch('app.core.security.validate_password_strength',side_effect=lambda x:x) as existing:
            with self.assertRaises(SetupConflict):validate_secret('Short123')
            self.assertEqual(validate_secret('Synthetic-secret-12345'),'Synthetic-secret-12345')
            self.assertEqual(existing.call_count,2)

    def test_nine_character_staff_password_is_accepted(self):
        self.assertEqual(validate_secret('Abcdef123'),'Abcdef123')
        with self.assertRaises(SetupConflict):validate_secret('Abcde123')

    def test_default_cli_is_offline_and_gate_sources_unchanged(self):
        import io
        from ops.initialize_staff_catalog import main
        p=self.plan.model_dump_json()
        with patch('sys.argv',['initializer','--plan','offline.json']),patch.object(Path,'read_text',new=lambda path,**kw:p if path.name=='offline.json' else original_read(path,**kw)),patch('sys.stdout',new_callable=io.StringIO) as output:
            main()
            self.assertIn('OFFLINE_PREVIEW',output.getvalue())
        for name in ('restrictions','attendance','administration'):
            tree=ast.parse((ROOT/'app/services'/f'{name}.py').read_text(encoding='utf-8-sig'))
            gate=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='require_activation')
            self.assertTrue(any(isinstance(n,ast.Raise) for n in gate.body))


original_read=Path.read_text
if __name__=='__main__':unittest.main()

"""Prepared eight-case MySQL acceptance; run only through the guarded runner.

No connections or fixtures on import/collection. Test-owned rows only; no schema,
verification, settings, activation, worker or email operations.
"""
from concurrent.futures import ThreadPoolExecutor
import copy
import json
from pathlib import Path
import secrets
from threading import Event
import unittest
from unittest.mock import patch
from uuid import uuid4

ENGINE=None
BASELINE=None
SNAPSHOT=None
RUN_AUTHORIZED=False
ROOT=Path(__file__).resolve().parents[1]


class InitializerMySQLCases(unittest.TestCase):
    def setUp(self):
        if not RUN_AUTHORIZED:raise RuntimeError('Guarded runner and explicit write approval required.')
        from app.core.config import settings
        from ops.setup_plan import SetupProposal
        from ops.initialize_staff_catalog import new_batch
        from sqlalchemy.orm import Session
        self.session=lambda:Session(ENGINE,autoflush=False)
        domain=settings.UNIVERSITY_EMAIL_DOMAINS[0]
        suffix=uuid4().hex
        catalog=json.loads((ROOT/'ops/starter-catalog.proposed.json').read_text(encoding='utf-8'))
        self.plan=SetupProposal.model_validate(dict(version=1,reason='Test-owned initializer acceptance',
            staff=[dict(full_name='Temporary Admin',email=f'init-admin-{suffix}@{domain}',role='ADMINISTRATOR'),
                   dict(full_name='Temporary Coordinator',email=f'init-coord-{suffix}@{domain}',role='SPORTS_COORDINATOR')],
            campus=dict(campus_name='Temporary Acceptance Campus',announcement='',registration_enabled=False,lobby_creation_enabled=False),sports=catalog))
        self.batch=new_batch(self.plan,'test')
        self.owned_users=set(self.batch['staff_ids'])
        self.owned_sports={s['id'] for s in self.batch['sports']}
        self.owned_formats={i for s in self.batch['sports'] for i in s['format_ids']}
        self.path=ROOT/'.local-ops/setup'/('acceptance-'+suffix+'.test.batch.json')
        self.path.write_text(json.dumps(self.batch),encoding='utf-8')
        self.secret=secrets.token_urlsafe(24)+'A9'
        self.prompt_hook=None
        def password(_prompt):
            if self.prompt_hook:self.prompt_hook()
            return self.secret
        self.patches=[patch('sys.stdin.isatty',return_value=True),patch('getpass.getpass',side_effect=password)]
        for item in self.patches:item.start()
        self.addCleanup(self.cleanup)

    def cleanup(self):
        for item in self.patches:item.stop()
        from sqlalchemy import delete
        from app.models.user import User
        from app.models.sport import Sport,GameFormat
        with self.session() as db:
            with db.begin():
                db.execute(delete(GameFormat).where(GameFormat.id.in_(self.owned_formats)))
                db.execute(delete(Sport).where(Sport.id.in_(self.owned_sports)))
                db.execute(delete(User).where(User.id.in_(self.owned_users)))
        for path in (self.path,self.path.with_name(self.path.stem+'.receipt.json'),self.path.with_name(self.path.stem+'.receipt.pending')):
            path.unlink(missing_ok=True)
        if SNAPSHOT()!=BASELINE:raise AssertionError('Scoped cleanup did not restore the full schema/count baseline.')

    def invoke(self):
        from ops.initialize_staff_catalog import apply
        return apply(self.plan,self.batch,'test',self.path)

    def counts(self):
        from sqlalchemy import select,func
        from app.models.user import User
        from app.models.sport import Sport,GameFormat
        with self.session() as db:
            return tuple(db.scalar(select(func.count()).select_from(model)) for model in (User,Sport,GameFormat))

    def fixture_user(self,email=None):
        from app.models.user import User
        from app.models.enums import UserRole
        from app.core.security import hash_password
        ident=str(uuid4());self.owned_users.add(ident)
        with self.session() as db:
            with db.begin():db.add(User(id=ident,full_name='Preserved test Student',email=email or 'preserved-'+uuid4().hex+'@kletech.ac.in',
                role=UserRole.STUDENT,is_active=True,is_email_verified=False,password_hash=hash_password(self.secret)))
        return ident

    def test_01_exact_creation_hashes_and_unverified_login_denial(self):
        from app.models.user import User
        from app.core.security import verify_password
        from app.services.auth_service import AuthService,UnverifiedAccountError
        original=self.fixture_user()
        with self.session() as db:
            before=(db.get(User,original).role,db.get(User,original).password_hash,db.get(User,original).is_email_verified)
        self.assertEqual(self.invoke()['status'],'APPLIED')
        self.assertEqual(self.counts(),(3,5,8))
        with self.session() as db:
            self.assertEqual(before,(db.get(User,original).role,db.get(User,original).password_hash,db.get(User,original).is_email_verified))
            for ident,staff in zip(self.batch['staff_ids'],self.plan.staff):
                row=db.get(User,ident)
                self.assertFalse(row.is_email_verified)
                self.assertTrue(row.is_active and verify_password(self.secret,row.password_hash))
                with self.assertRaises(UnverifiedAccountError):AuthService.authenticate_user(db,email=staff.email,password=self.secret)

    def test_02_existing_email_and_catalog_conflicts(self):
        from ops.initialize_staff_catalog import SetupConflict
        from app.models.user import User
        from app.models.sport import Sport
        from sqlalchemy import delete
        original=self.fixture_user(self.plan.staff[0].email)
        with self.assertRaises(SetupConflict):self.invoke()
        self.assertEqual(self.counts(),(1,0,0))
        with self.session() as db:
            self.assertEqual(db.get(User,original).role,'STUDENT')
            db.execute(delete(User).where(User.id==original));db.commit()
        ident=str(uuid4());self.owned_sports.add(ident)
        with self.session() as db:
            with db.begin():db.add(Sport(id=ident,name='Bádminton',category='INDOOR',venue_description='',is_active=True))
        with self.assertRaises(SetupConflict):self.invoke()
        self.assertEqual(self.counts(),(0,1,0))

    def test_03_flush_failures_roll_back_the_entire_batch(self):
        from sqlalchemy import event
        from sqlalchemy.orm import Session
        class InjectedFailure(Exception):pass
        for failing_flush in (1,2):
            calls=[0]
            def injected(_session,_context):
                calls[0]+=1
                if calls[0]==failing_flush:raise InjectedFailure()
            event.listen(Session,'after_flush',injected)
            try:
                with self.assertRaises(InjectedFailure):self.invoke()
            finally:event.remove(Session,'after_flush',injected)
            self.assertEqual(self.counts(),(0,0,0))

    def test_04_receipt_publication_failure_and_no_write_retry(self):
        original_replace=Path.replace
        def fail_receipt(path,target):
            if path.name==self.path.stem+'.receipt.pending':raise OSError('Injected publication failure')
            return original_replace(path,target)
        with patch.object(Path,'replace',new=fail_receipt):
            with self.assertRaises(OSError):self.invoke()
        self.assertEqual(self.counts(),(2,5,8))
        self.prompt_hook=lambda:(_ for _ in ()).throw(AssertionError('Retry prompted for a password'))
        self.assertEqual(self.invoke(),{'status':'ALREADY_APPLIED','inserted_rows':0})
        self.assertEqual(self.counts(),(2,5,8))
        self.assertFalse(self.path.with_name(self.path.stem+'.receipt.json').exists())

    def test_05_partial_and_changed_owned_state_are_not_repaired(self):
        from ops.initialize_staff_catalog import SetupConflict
        from sqlalchemy import delete,update
        from app.models.sport import GameFormat
        from app.models.user import User
        self.invoke()
        missing=next(iter(self.owned_formats))
        with self.session() as db:
            db.execute(delete(GameFormat).where(GameFormat.id==missing));db.commit()
        with self.assertRaises(SetupConflict):self.invoke()
        self.assertEqual(self.counts(),(2,5,7))
        with self.session() as db:
            db.execute(update(User).where(User.id==self.batch['staff_ids'][0]).values(role='STUDENT'));db.commit()
        with self.assertRaises(SetupConflict):self.invoke()
        with self.session() as db:self.assertEqual(db.get(User,self.batch['staff_ids'][0]).role,'STUDENT')

    def test_06_simultaneous_initializers_have_one_winner(self):
        from ops.initialize_staff_catalog import SetupConflict
        entered,release=Event(),Event()
        def hold_password():
            if not entered.is_set():
                entered.set()
                if not release.wait(20):raise RuntimeError('Acceptance synchronization timed out')
        self.prompt_hook=hold_password
        with ThreadPoolExecutor(max_workers=1) as executor:
            winner=executor.submit(self.invoke)
            try:
                self.assertTrue(entered.wait(20))
                with self.assertRaises(SetupConflict):self.invoke()
            finally:release.set()
            self.assertEqual(winner.result(timeout=30)['status'],'APPLIED')
        self.assertEqual(self.counts(),(2,5,8))

    def test_07_competing_email_creation_is_preserved(self):
        from ops.initialize_staff_catalog import SetupConflict
        entered,release=Event(),Event()
        def hold_password():
            if not entered.is_set():
                entered.set()
                if not release.wait(20):raise RuntimeError('Acceptance synchronization timed out')
        self.prompt_hook=hold_password
        with ThreadPoolExecutor(max_workers=1) as executor:
            attempted=executor.submit(self.invoke)
            try:
                self.assertTrue(entered.wait(20))
                self.fixture_user(self.plan.staff[0].email)
            finally:release.set()
            with self.assertRaises(SetupConflict):attempted.result(timeout=30)
        self.assertEqual(self.counts(),(1,0,0))

    def test_08_target_policy_interactive_and_sql_scope_fail_closed(self):
        from ops.initialize_staff_catalog import apply,SetupConflict
        from sqlalchemy import text
        wrong=copy.deepcopy(self.batch);wrong['target']='unisport_ai'
        with self.assertRaises(SetupConflict):apply(self.plan,wrong,'test',self.path)
        changed=copy.deepcopy(self.plan);changed.campus.registration_enabled=True
        with self.assertRaises(SetupConflict):apply(changed,self.batch,'test',self.path)
        with patch('sys.stdin.isatty',return_value=False):
            with self.assertRaises(SetupConflict):self.invoke()
        def forbidden(db,*_args,**_kwargs):db.execute(text('UPDATE users SET is_active=0 WHERE id=:id'),{'id':self.batch['staff_ids'][0]})
        with patch('ops.initialize_staff_catalog.add_records',side_effect=forbidden):
            with self.assertRaises(SetupConflict):self.invoke()
        self.assertEqual(self.counts(),(0,0,0))

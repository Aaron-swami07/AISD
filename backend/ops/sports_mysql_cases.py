"""Prepared exact-source boundary cases. No fixtures on import/collection."""
from datetime import date
from uuid import uuid4
import unittest
from ops import inspection_mysql_cases as fixtures


class SportsMySQLCases(unittest.TestCase):
    setUp=fixtures.InspectionMySQLCases.setUp
    login=fixtures.InspectionMySQLCases.login
    client=fixtures.InspectionMySQLCases.client
    mutate=fixtures.InspectionMySQLCases.mutate

    def cleanup(self):
        from sqlalchemy import delete,select
        from app.models.game_slot import CollegeTimeSlot
        from sqlalchemy.orm import Session
        from tests.mysql_fixture_cleanup import cleanup_user_children
        from app.models.game import Game
        from app.models.game_slot import GameSlotReservation
        with Session(fixtures.ENGINE) as db,db.begin():
            cleanup_user_children(db,self.ids.values())
            generated=set(db.scalars(select(CollegeTimeSlot.id)))  # Approved exclusive empty baseline only.
            for ident in generated:
                if db.scalar(select(Game.id).where(Game.starting_slot_id==ident)) or db.scalar(select(GameSlotReservation.id).where(GameSlotReservation.slot_id==ident)):
                    raise AssertionError('Unexpected referenced slot; never reset unrelated data.')
            if generated:db.execute(delete(CollegeTimeSlot).where(CollegeTimeSlot.id.in_(generated)))
        fixtures.InspectionMySQLCases.cleanup(self)

    def test_01_two_real_engine_modes_and_readonly_rejection(self):
        from sqlalchemy import text
        from sqlalchemy.exc import DBAPIError
        from app.db.session import engine,read_engine
        with self.client():
            for target,expected in ((engine,0),(read_engine,1)):
                with target.connect() as db:
                    self.assertEqual(db.scalar(text('SELECT @@session.transaction_read_only')),expected)
            with read_engine.connect() as db:
                with self.assertRaises(DBAPIError):db.execute(text('UPDATE users SET is_active=0 WHERE id=:id'),{'id':self.ids['STUDENT']})
                db.rollback()

    def test_02_real_service_guards_preserve_fresh_transactions(self):
        from sqlalchemy.orm import Session
        from app.db.session import engine,read_engine
        from app.services.administration import AdministrationService,AdminUnavailable
        from app.services.attendance import AttendanceService,AttendanceUnavailable
        from app.services.restrictions import RestrictionService
        with self.client():
            with Session(engine) as db:
                RestrictionService(db).require_activation();AdministrationService(db).require_management_activation()
                AttendanceService(db).require_activation(write=True);self.assertFalse(db.in_transaction())
            with Session(read_engine) as db:
                AdministrationService(db).require_activation();AttendanceService(db).require_activation()
                with self.assertRaises(AdminUnavailable):AdministrationService(db).require_management_activation()
                with self.assertRaises(AttendanceUnavailable):AttendanceService(db).require_activation(write=True)
                self.assertFalse(db.in_transaction())

    def test_03_paused_registration_never_issues_tokens(self):
        before=fixtures.SNAPSHOT()
        with self.client() as client:
            response=client.post('/api/v1/auth/register',json={'full_name':'Temporary student','email':str(uuid4())+'@kletech.ac.in','password':self.password})
            self.assertEqual(response.status_code,503)
        self.assertEqual(fixtures.SNAPSHOT(),before)

    def test_04_missing_worker_blocks_new_commitments_without_writes(self):
        before=fixtures.SNAPSHOT()
        with self.client() as client:
            headers=self.login(client,'STUDENT')
            for path in ('/games','/games/'+str(uuid4())+'/participants','/games/'+str(uuid4())+'/waitlist/claim'):
                self.assertEqual(client.post('/api/v1'+path,headers=headers,json={}).status_code,503)
        self.assertEqual(fixtures.SNAPSHOT(),before)

    def test_05_actual_admin_command_cas_and_replay(self):
        with self.client() as client:
            headers=self.login(client,'ADMINISTRATOR')
            row=client.get('/api/v1/admin/settings',headers=headers).json()
            command={**{k:v for k,v in row.items() if k!='version'},'expected_version':row['version'],
                'request_id':str(uuid4()),'reason':'Test-owned operational acceptance','announcement':'Acceptance notice'}
            response=client.put('/api/v1/admin/settings',headers=headers,json=command);self.assertEqual(response.status_code,200)
            replay=client.put('/api/v1/admin/settings',headers=headers,json=command);self.assertEqual(replay.status_code,200)
            self.assertEqual(response.json(),replay.json())
            stale={**command,'request_id':str(uuid4()),'announcement':'Stale command'}
            self.assertEqual(client.put('/api/v1/admin/settings',headers=headers,json=stale).status_code,409)

    def test_06_live_role_changes_override_existing_jwt(self):
        from app.models.user import User
        with self.client() as client:
            headers=self.login(client,'ADMINISTRATOR')
            self.mutate(User,self.ids['ADMINISTRATOR'],role='STUDENT')
            self.assertEqual(client.get('/api/v1/admin/settings',headers=headers).status_code,403)
            self.mutate(User,self.ids['ADMINISTRATOR'],is_active=False)
            self.assertEqual(client.get('/api/v1/auth/me',headers=headers).status_code,403)

    def test_07_notifications_write_only_own_record(self):
        with self.client() as client:
            headers=self.login(client,'STUDENT')
            own='/api/v1/notifications/'+self.notice_ids['STUDENT']+'/read'
            self.assertEqual(client.patch(own,headers=headers,json={'read':True}).status_code,200)
            self.assertEqual(client.patch('/api/v1/notifications/'+self.notice_ids['ADMINISTRATOR']+'/read',headers=headers,json={'read':True}).status_code,404)
            self.assertEqual(client.patch(own,headers=headers,json={'read':False}).status_code,200)

    def test_08_restriction_maintenance_is_an_authorized_write(self):
        with self.client() as client:
            headers=self.login(client,'STUDENT')
            response=client.get('/api/v1/restrictions/me',headers=headers)
            self.assertEqual(response.status_code,200);self.assertEqual(response.json()['points'],0)

    def test_09_attendance_read_privacy_and_missing_case(self):
        with self.client() as client:
            headers=self.login(client,'STUDENT')
            self.assertEqual(client.get('/api/v1/no-show-reports/me',headers=headers).status_code,200)
            self.assertEqual(client.get('/api/v1/coordinator/no-show-reports',headers=headers).status_code,403)
            self.assertEqual(client.get('/api/v1/no-show-reports/'+str(uuid4()),headers=headers).status_code,404)

    def test_10_coordinator_slot_maintenance_uses_write_pool(self):
        with self.client() as client:
            headers=self.login(client,'SPORTS_COORDINATOR')
            response=client.get('/api/v1/games/slots',headers=headers)
            self.assertEqual(response.status_code,200);self.assertEqual(len(response.json()['items']),20)

    def test_11_waiver_missing_penalty_rejects_and_rollback(self):
        before=fixtures.SNAPSHOT()
        with self.client() as client:
            headers=self.login(client,'STUDENT')
            self.assertEqual(client.get('/api/v1/penalty-waivers/me',headers=headers).status_code,200)
            self.assertEqual(client.post('/api/v1/penalty-waivers',headers=headers,json={'penalty_id':str(uuid4()),'reason':'Test only'}).status_code,409)
        self.assertEqual(fixtures.SNAPSHOT(),before)

    def test_12_independent_engine_cannot_inherit_readiness(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session
        from app.db.session import engine
        from app.services.restrictions import RestrictionService,RestrictionUnavailable
        from app.services.administration import AdministrationService,AdminUnavailable
        other=create_engine(engine.url,echo=False,hide_parameters=True)
        try:
            with self.client(),Session(other) as db:
                with self.assertRaises(RestrictionUnavailable):RestrictionService(db).require_activation()
                with self.assertRaises(AdminUnavailable):AdministrationService(db).require_management_activation()
                self.assertFalse(db.in_transaction())
        finally:other.dispose()

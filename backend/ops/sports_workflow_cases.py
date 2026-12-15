"""Prepared healthy-worker HTTP/race cases. No side effects on import."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import signal
import subprocess
from threading import Barrier
import time
import unittest
from uuid import uuid4
from ops import inspection_mysql_cases as fixtures
from ops.sports_mysql_cases import SportsMySQLCases

ROOT=Path(__file__).resolve().parents[1]


def wait_for(check,timeout=50):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        value=check()
        if value:return value
        time.sleep(.2)
    raise AssertionError('Prospective worker state timed out; inspect private diagnostic metadata.')


def race(*operations):
    barrier=Barrier(len(operations))
    def invoke(operation):barrier.wait(timeout=15);return operation()
    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        pending=[pool.submit(invoke,operation) for operation in operations]
        return [item.result(timeout=50) for item in pending]


class SportsWorkflowCases(unittest.TestCase):
    client=fixtures.InspectionMySQLCases.client
    login=fixtures.InspectionMySQLCases.login
    mutate=fixtures.InspectionMySQLCases.mutate

    def setUp(self):
        self.worker=None;self.control=None;self.headers={}
        fixtures.InspectionMySQLCases.setUp(self)
        from sqlalchemy.orm import Session
        from app.models.user import User
        from app.models.sport import GameFormat
        from app.models.administration import UniversitySettings
        with Session(fixtures.ENGINE) as db,db.begin():
            secret_hash=db.get(User,self.ids['STUDENT']).password_hash
            for key in ('B','C','D','E'):
                ident=str(uuid4());self.ids[key]=ident
                db.add(User(id=ident,email=ident+'@kletech.ac.in',full_name='Sports fixture '+key,
                    role='STUDENT',password_hash=secret_hash,is_active=True,is_email_verified=True))
            db.get(GameFormat,self.fmt).max_players=4
            # Explicitly proposed test-only variation. Live switches are untouched.
            db.get(UniversitySettings,1).lobby_creation_enabled=True
        self.start_worker()

    def start_worker(self):
        from tests.supervised_worker_harness import module_command
        self.control=ROOT/'.local-ops/setup'/('worker-test-sports-'+uuid4().hex)
        env=os.environ.copy()
        for key in ('HOST','PORT','NAME','USER','PASSWORD'):
            env['TEST_DB_'+key]=str(getattr(fixtures.ENGINE.url,{'NAME':'database','USER':'username','PASSWORD':'password'}.get(key,key.lower())))
        env.update(WORKER_TEST_START_APPROVED='YES',SPORTS_WORKFLOW_WORKERS_APPROVED='YES',
            DB_HOST='127.0.0.1',DB_PORT='1',DB_NAME='unisport_ai',DB_USER='disabled',DB_PASSWORD='disabled',DEBUG='false')
        command=module_command('ops.sports_workflow_worker','--run','--test-database',
            '--test-control',str(self.control),'--since',datetime.now(timezone.utc).isoformat())
        self.command=command;self.worker_env=env
        self.worker=subprocess.Popen(command,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        self.wait_worker()

    def worker_state(self):
        try:return json.loads((self.control/'status.json').read_text())
        # Windows may deny a read briefly while the publisher replaces status.
        # An unreadable receipt is never healthy evidence: bounded wait_for must
        # obtain a real parsed state, and require_worker still checks the receipt.
        except (FileNotFoundError,PermissionError,json.JSONDecodeError):return {}

    def wait_worker(self,restarts=0):
        from app.services.worker_readiness import require_worker
        from app.db.session import engine
        state=wait_for(lambda:self.worker_state() if self.worker_state().get('state')=='RUNNING' and self.worker_state().get('restarts')==restarts else None)
        self.assertEqual(state['supervisor_pid'],self.worker.pid)
        require_worker(engine)  # Actual receipt/PID/time checks, no success mock.
        return state

    def stop_worker(self):
        if self.worker is None:return
        if self.control.exists():(self.control/'supervisor.stop').touch()
        try:code=self.worker.wait(timeout=55)
        except subprocess.TimeoutExpired:
            (self.control/'worker.stop').touch()
            try:code=self.worker.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.worker.kill();self.worker.wait(timeout=10);raise AssertionError('Test supervisor required forced stop.')
        self.assertEqual(code,0)
        state=wait_for(lambda:value if (value:=self.worker_state()).get('state')=='STOPPED' else None,timeout=5)
        self.assertFalse(state['forced_shutdown'])
        self.worker=None

    def cleanup(self):
        stop_error=None
        try:self.stop_worker()
        except Exception as exc:
            stop_error=exc
            from app.services.worker_readiness import process_alive
            if self.worker is not None and self.worker.poll() is None:raise
            child=self.worker_state().get('worker_pid') if self.control is not None else None
            if child is not None and process_alive(child):raise
        from sqlalchemy import select,delete
        from sqlalchemy.orm import Session
        from app.models.game import Game
        from app.models.waitlist import WaitlistOffer,WaitlistNotice
        from app.models.ownership import OwnershipOffer,OwnershipNotice
        from app.db.base import Base
        from tests.mysql_fixture_cleanup import cleanup_user_children
        with Session(fixtures.ENGINE) as db,db.begin():
            games=list(db.scalars(select(Game.id).where(Game.creator_id.in_(self.ids.values()))))
            cleanup_user_children(db,self.ids.values())
            for notice,offer in ((WaitlistNotice,WaitlistOffer),(OwnershipNotice,OwnershipOffer)):
                db.execute(delete(notice).where(notice.offer_id.in_(select(offer.id).where(offer.game_id.in_(games)))))
            # Reverse FK order; only fixture-owned game IDs, never whole tables.
            for table in reversed(Base.metadata.sorted_tables):
                if 'game_id' in table.c:db.execute(delete(table).where(table.c.game_id.in_(games)))
            if games:db.execute(delete(Game).where(Game.id.in_(games)))
        SportsMySQLCases.cleanup(self)
        if stop_error is not None:raise stop_error

    def api(self,client,method,path,role='STUDENT',payload=None,expected=(200,)):
        if role not in self.headers:self.headers[role]=self.login(client,role)
        for attempt in range(3):
            response=client.request(method,'/api/v1'+path,headers=self.headers[role],json=payload)
            if response.status_code!=503 or 503 in expected or attempt==2:break
            time.sleep(.03)
        if response.status_code not in expected:
            self.safe_http_failure={'method':method,'status':response.status_code}
        self.assertIn(response.status_code,expected)
        return response

    def make_game(self,client,index=0,role='STUDENT',target=2,expected=(201,)):
        from app.services.slot_service import campus_today
        slots=self.api(client,'GET','/games/slots',role).json()['items']
        eligible=sorted([r for r in slots if r['campus_date']>=(campus_today()+timedelta(days=2)).isoformat()],key=lambda r:(r['campus_date'],r['start_time']))
        return self.api(client,'POST','/games',role,payload=dict(game_format_id=self.fmt,
            starting_slot_id=eligible[index]['id'],target_player_count=target),expected=expected)

    def test_01_actual_receipt_endpoint_lock_and_restart(self):
        from tests.supervised_worker_harness import module_command
        first=self.wait_worker()
        other=ROOT/'.local-ops/setup'/('worker-test-sports-'+uuid4().hex)
        command=module_command('ops.sports_workflow_worker','--run','--test-database','--test-control',str(other),'--since',datetime.now(timezone.utc).isoformat())
        duplicate=subprocess.run(command,cwd=ROOT,env=self.worker_env,stdin=subprocess.DEVNULL,capture_output=True,timeout=25,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        self.assertNotEqual(duplicate.returncode,0)
        self.assertIsNone(self.worker.poll());self.assertEqual(self.worker_state()['worker_pid'],first['worker_pid'])
        os.kill(first['worker_pid'],signal.SIGTERM)
        second=self.wait_worker(restarts=1);self.assertNotEqual(second['worker_pid'],first['worker_pid'])

    def test_02_create_join_leave_undo_replay(self):
        with self.client() as client:
            ident=self.make_game(client).json()['id']
            self.api(client,'POST','/games/'+ident+'/participants','B')
            left=self.api(client,'DELETE','/games/'+ident+'/participants/me','B').json()
            command=dict(leave_event_id=left['leave_event_id'],request_id=str(uuid4()))
            path='/games/'+ident+'/participants/me/undo-leave'
            restored=self.api(client,'POST',path,'B',command).json()
            self.assertEqual(restored['outcome'],'RESTORED')
            self.assertEqual(self.api(client,'POST',path,'B',command).json(),restored)

    def test_03_simultaneous_waitlist_last_seat(self):
        with self.client() as client:
            ident=self.make_game(client).json()['id'];base='/games/'+ident
            self.api(client,'POST',base+'/participants','B')
            for role in ('C','D'):self.api(client,'POST',base+'/waitlist',role)
            self.api(client,'DELETE',base+'/participants/me','B')
            offers={r:self.api(client,'GET',base+'/waitlist/me',r).json()['offer'] for r in ('C','D')}
            self.assertEqual(offers['C']['id'],offers['D']['id'])
            expires=datetime.fromisoformat(offers['C']['expires_at'].replace('Z','+00:00'))
            self.assertTrue(540<(expires-datetime.now(timezone.utc)).total_seconds()<=601)
            results=race(*(lambda role=role:self.api(client,'POST',base+'/waitlist/claim',role,
                {'offer_id':offers[role]['id']},expected=(200,409)).status_code for role in ('C','D')))
            self.assertEqual(sorted(results),[200,409])
            self.assertEqual(self.api(client,'GET',base).json()['confirmed_player_count'],2)

    def test_04_simultaneous_shared_ownership_claims(self):
        with self.client() as client:
            ident=self.make_game(client,target=3).json()['id'];base='/games/'+ident
            for role in ('B','C'):self.api(client,'POST',base+'/participants',role)
            offer=self.api(client,'POST',base+'/ownership/relinquish',payload={'reason':'Test transfer'}).json()
            expires=datetime.fromisoformat(offer['expires_at'].replace('Z','+00:00'))
            self.assertTrue(540<(expires-datetime.now(timezone.utc)).total_seconds()<=601)
            results=race(*(lambda role=role:self.api(client,'POST',base+'/ownership/claim',role,
                {'offer_id':offer['offer_id']},expected=(200,409)).status_code for role in ('B','C')))
            self.assertEqual(sorted(results),[200,409])

    def test_05_creation_versus_claim_two_game_quota(self):
        with self.client() as client:
            ident=self.make_game(client).json()['id'];base='/games/'+ident
            self.api(client,'POST',base+'/participants','B');self.make_game(client,index=2,role='B')
            offer=self.api(client,'POST',base+'/ownership/relinquish',payload={'reason':'Test quota race'}).json()
            results=race(lambda:self.make_game(client,index=1,role='B',expected=(201,409)).status_code,
                lambda:self.api(client,'POST',base+'/ownership/claim','B',{'offer_id':offer['offer_id']},expected=(200,409)).status_code)
            self.assertEqual(sum(r in (200,201) for r in results),1)
            from sqlalchemy import select,func
            from app.models.game import Game
            with self.factory() as db:
                self.assertEqual(db.scalar(select(func.count()).select_from(Game).where(Game.current_owner_id==self.ids['B'],Game.status.in_(['CONFIRMED','IN_PROGRESS']))),2)

    def test_06_real_restriction_threshold_races_join(self):
        with self.client() as client:
            ident=self.make_game(client).json()['id'];self.headers['B']=self.login(client,'B')
            from sqlalchemy.orm import Session
            from app.db.session import engine
            from app.services.restrictions import RestrictionService
            from app.repositories.user_repository import UserRepository
            def restrict():
                with Session(engine) as db:
                    service=RestrictionService(db);service.require_activation()
                    UserRepository(db).lock_many_by_id([self.ids['B']])
                    service.apply_penalty_locked(self.ids['B'],5,service.now());db.commit()
            race(lambda:self.api(client,'POST','/games/'+ident+'/participants','B',expected=(200,409)),restrict)
            summary=self.api(client,'GET','/restrictions/me','B').json()
            self.assertEqual(summary['points'],5)
            deadline=datetime.fromisoformat(summary['restricted_until'].replace('Z','+00:00'))
            self.assertTrue(71.9<(deadline-datetime.now(timezone.utc)).total_seconds()/3600<=72.01)

    def test_07_worker_loss_blocks_join_but_preserves_exit(self):
        with self.client() as client:
            ident=self.make_game(client).json()['id'];base='/games/'+ident
            self.api(client,'POST',base+'/participants','B');self.stop_worker()
            self.api(client,'POST',base+'/participants','C',expected=(503,))
            self.api(client,'DELETE',base+'/participants/me','B')
            self.api(client,'POST',base+'/cancel',payload={'reason':'Test outage exit'})
            self.start_worker();self.wait_worker()

    def test_08_attendance_report_response_and_private_witness(self):
        with self.client() as client:
            ident=self.make_game(client,target=3).json()['id'];base='/games/'+ident
            for role in ('B','C'):self.api(client,'POST',base+'/participants',role)
            self.stop_worker()
            from sqlalchemy import select
            from app.models.game import Game,GameParticipant
            from app.services.lifecycle import database_now
            with self.factory() as db,db.begin():
                now=database_now(db);game=db.get(Game,ident)
                game.status='IN_PROGRESS';game.scheduled_start_at=now-timedelta(minutes=5);game.actual_end_at=now+timedelta(minutes=55)
                participant=db.scalar(select(GameParticipant.id).where(GameParticipant.game_id==ident,GameParticipant.user_id==self.ids['B']))
            self.api(client,'POST',base+'/attendance/check-in',payload={'request_id':str(uuid4())})
            report=self.api(client,'POST',base+'/no-show-reports',payload=dict(request_id=str(uuid4()),participant_id=participant,statement='Test observation',evidence='Test only')).json()
            path='/no-show-reports/'+report['id']
            self.api(client,'POST',path+'/response','B',dict(request_id=str(uuid4()),statement='Test response',evidence='Test only'))
            self.api(client,'POST',path+'/statements','C',dict(request_id=str(uuid4()),statement='Test supporting statement',evidence='Test only'))
            self.api(client,'GET',path,'D',expected=(404,))
            self.api(client,'POST','/coordinator'+path+'/decision','SPORTS_COORDINATOR',
                dict(request_id=str(uuid4()),outcome='OVERTURNED',reason='Too early test'),expected=(409,))

    def test_09_waiver_approval_reverses_test_penalty(self):
        with self.client() as client:
            ident=self.make_game(client,role='B').json()['id']
            from sqlalchemy.orm import Session
            from app.db.session import engine
            from app.models.game import GameLifecycleEvent
            from app.models.game_penalty import GamePenaltyLedgerEntry
            from app.repositories.user_repository import UserRepository
            from app.services.restrictions import RestrictionService
            with Session(engine) as db:
                service=RestrictionService(db);service.require_activation()
                UserRepository(db).lock_many_by_id([self.ids['B']]);now=service.now()
                event=GameLifecycleEvent(game_id=ident,actor_user_id=self.ids['B'],event_type='TEST_PENALTY_FIXTURE',occurred_at=now,reason='Synthetic test-only waiver fixture')
                db.add(event);db.flush()
                penalty=GamePenaltyLedgerEntry(user_id=self.ids['B'],game_id=ident,source_event_id=event.id,points_delta=5,created_at=now)
                db.add(penalty);db.flush();penalty_id=penalty.id
                service.apply_penalty_locked(self.ids['B'],5,now);db.commit()
            waiver=self.api(client,'POST','/penalty-waivers','B',dict(penalty_id=penalty_id,reason='Test waiver')).json()
            self.api(client,'POST','/penalty-waivers/'+waiver['id']+'/review','SPORTS_COORDINATOR',dict(decision='APPROVE',reason='Test approval'))
            state=self.api(client,'GET','/restrictions/me','B').json()
            self.assertEqual(state['points'],0);self.assertIsNone(state['restricted_until'])

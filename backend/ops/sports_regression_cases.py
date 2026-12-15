"""Additional exact-source acceptance cases; import/collection has no side effects.

Historical records below are explicitly synthetic test fixtures inserted with
their final timestamps. Submitted attendance facts are never updated or deleted
through the ORM. Real database time, eligibility and deployment guards remain in use.
"""
from datetime import timedelta
import hashlib
import unittest
from uuid import uuid4

from ops.sports_workflow_cases import SportsWorkflowCases, race


class SportsRegressionCases(unittest.TestCase):
    # Reuse only lifecycle helpers, not the nine inherited test methods.
    setUp=SportsWorkflowCases.setUp
    cleanup=SportsWorkflowCases.cleanup
    start_worker=SportsWorkflowCases.start_worker
    stop_worker=SportsWorkflowCases.stop_worker
    wait_worker=SportsWorkflowCases.wait_worker
    worker_state=SportsWorkflowCases.worker_state
    client=SportsWorkflowCases.client
    login=SportsWorkflowCases.login
    mutate=SportsWorkflowCases.mutate
    api=SportsWorkflowCases.api
    make_game=SportsWorkflowCases.make_game

    def historical_report(self,client):
        from sqlalchemy import select
        from app.models.attendance import NoShowReport
        from app.models.game import Game,GameParticipant,GameLifecycleEvent
        from app.services.lifecycle import database_now
        ident=self.make_game(client).json()['id']
        self.api(client,'POST','/games/'+ident+'/participants','B')
        self.stop_worker()
        with self.factory() as db,db.begin():
            now=database_now(db);reported=now-timedelta(hours=25)
            game=db.get(Game,ident)
            game.status='COMPLETED'
            game.scheduled_start_at=reported-timedelta(minutes=5)
            game.actual_end_at=reported+timedelta(minutes=55)
            participant=db.scalar(select(GameParticipant.id).where(GameParticipant.game_id==ident,GameParticipant.user_id==self.ids['B']))
            audit=GameLifecycleEvent(game_id=ident,participant_id=participant,actor_user_id=self.ids['STUDENT'],
                event_type='NO_SHOW_REPORTED',occurred_at=reported,reason='Synthetic aged report fixture; not historical backfill')
            db.add(audit);db.flush()
            report=NoShowReport(game_id=ident,actor_user_id=self.ids['STUDENT'],request_id=str(uuid4()),
                payload_hash=hashlib.sha256(b'synthetic-aged-report-fixture').hexdigest(),occurred_at=reported,
                lifecycle_event_id=audit.id,participant_id=participant,statement='Synthetic aged report fixture',
                evidence='Test only',dispute_deadline=reported+timedelta(hours=24))
            db.add(report);db.flush();return ident,report.id

    def penalty_fixture(self,game_id,*,expired=False):
        from app.models.game import GameLifecycleEvent
        from app.models.game_penalty import GamePenaltyLedgerEntry
        from app.models.restrictions import RestrictionState
        from app.services.lifecycle import database_now
        with self.factory() as db,db.begin():
            now=database_now(db);occurred=now-timedelta(hours=73) if expired else now
            state=db.get(RestrictionState,self.ids['B'])
            if state is None:
                state=RestrictionState(user_id=self.ids['B'],reviewed=True)
                db.add(state)
            state.points=5;state.cycle_started_at=occurred
            state.restricted_until=occurred+timedelta(hours=72)
            event=GameLifecycleEvent(game_id=game_id,actor_user_id=self.ids['B'],event_type='TEST_PENALTY_FIXTURE',
                occurred_at=occurred,reason='Synthetic test-only penalty and restriction cycle')
            db.add(event);db.flush()
            penalty=GamePenaltyLedgerEntry(user_id=self.ids['B'],game_id=game_id,source_event_id=event.id,points_delta=5,created_at=occurred)
            db.add(penalty);db.flush();return penalty.id

    def test_01_late_confirmed_decision_exact_replay_without_invented_points(self):
        from sqlalchemy import select,func
        from app.models.attendance import NoShowDecision
        from app.models.game_penalty import GamePenaltyLedgerEntry
        with self.client() as client:
            game,report=self.historical_report(client)
            path='/coordinator/no-show-reports/'+report+'/decision'
            command=dict(request_id=str(uuid4()),outcome='CONFIRMED',reason='Test review after full dispute window')
            first=self.api(client,'POST',path,'SPORTS_COORDINATOR',command).json()
            self.assertEqual(first['outcome'],'CONFIRMED')
            self.assertEqual(self.api(client,'POST',path,'SPORTS_COORDINATOR',command).json(),first)
            self.api(client,'POST',path,'SPORTS_COORDINATOR',{**command,'reason':'Changed replay'},expected=(409,))
            self.api(client,'POST','/no-show-reports/'+report+'/response','B',dict(request_id=str(uuid4()),statement='Late response',evidence='Test'),expected=(409,))
            with self.factory() as db:
                self.assertEqual(db.scalar(select(func.count()).select_from(NoShowDecision).where(NoShowDecision.report_id==report)),1)
                self.assertEqual(db.scalar(select(func.count()).select_from(GamePenaltyLedgerEntry).where(GamePenaltyLedgerEntry.game_id==game)),0)

    def test_02_opposing_late_decisions_serialize_to_one_final_fact(self):
        from sqlalchemy import select,func
        from app.models.attendance import NoShowDecision
        with self.client() as client:
            _,report=self.historical_report(client)
            self.headers['SPORTS_COORDINATOR']=self.login(client,'SPORTS_COORDINATOR')
            results=race(*(lambda outcome=outcome:self.api(client,'POST','/coordinator/no-show-reports/'+report+'/decision',
                'SPORTS_COORDINATOR',dict(request_id=str(uuid4()),outcome=outcome,reason='Competing test decision'),expected=(200,409)).status_code
                for outcome in ('CONFIRMED','OVERTURNED')))
            self.assertEqual(sorted(results),[200,409])
            with self.factory() as db:
                self.assertEqual(db.scalar(select(func.count()).select_from(NoShowDecision).where(NoShowDecision.report_id==report)),1)

    def test_03_expiry_races_join_and_summary_resets_once(self):
        from sqlalchemy import select,func
        from app.models.restrictions import RestrictionEvent
        with self.client() as client:
            game=self.make_game(client).json()['id'];self.penalty_fixture(game,expired=True)
            self.headers['B']=self.login(client,'B')
            results=race(lambda:self.api(client,'POST','/games/'+game+'/participants','B').status_code,
                lambda:self.api(client,'GET','/restrictions/me','B').status_code)
            self.assertEqual(results,[200,200])
            state=self.api(client,'GET','/restrictions/me','B').json()
            self.assertEqual(state['points'],0);self.assertIsNone(state['restricted_until'])
            with self.factory() as db:
                self.assertEqual(db.scalar(select(func.count()).select_from(RestrictionEvent).where(
                    RestrictionEvent.user_id==self.ids['B'],RestrictionEvent.kind=='RESTRICTION_EXPIRED')),1)

    def test_04_previous_cycle_waiver_does_not_reduce_new_points(self):
        from sqlalchemy.orm import Session
        from app.db.session import engine
        from app.repositories.user_repository import UserRepository
        from app.services.restrictions import RestrictionService
        with self.client() as client:
            game=self.make_game(client).json()['id'];penalty=self.penalty_fixture(game,expired=True)
            waiver=self.api(client,'POST','/penalty-waivers','B',dict(penalty_id=penalty,reason='Test old-cycle waiver')).json()
            self.api(client,'GET','/restrictions/me','B')
            def add_new_points():
                with Session(engine) as db:
                    service=RestrictionService(db);service.require_activation()
                    UserRepository(db).lock_many_by_id([self.ids['B']])
                    service.apply_penalty_locked(self.ids['B'],2,service.now());db.commit()
            self.headers['SPORTS_COORDINATOR']=self.login(client,'SPORTS_COORDINATOR')
            race(add_new_points,lambda:self.api(client,'POST','/penalty-waivers/'+waiver['id']+'/review',
                'SPORTS_COORDINATOR',dict(decision='APPROVE',reason='Old-cycle test review')))
            state=self.api(client,'GET','/restrictions/me','B').json()
            self.assertEqual(state['points'],2);self.assertIsNone(state['restricted_until'])

    def test_05_duplicate_waiver_requests_create_one_pending_record(self):
        from sqlalchemy import select,func
        from app.models.restrictions import PenaltyWaiver
        with self.client() as client:
            game=self.make_game(client).json()['id'];penalty=self.penalty_fixture(game)
            self.headers['B']=self.login(client,'B')
            def request():return self.api(client,'POST','/penalty-waivers','B',dict(penalty_id=penalty,reason='Concurrent test request'),expected=(200,409)).status_code
            self.assertEqual(sorted(race(request,request)),[200,409])
            with self.factory() as db:
                self.assertEqual(db.scalar(select(func.count()).select_from(PenaltyWaiver).where(PenaltyWaiver.penalty_id==penalty)),1)

    def test_06_duplicate_waiver_approvals_compensate_once(self):
        from sqlalchemy import select,func
        from app.models.game_penalty import GamePenaltyLedgerEntry
        with self.client() as client:
            game=self.make_game(client).json()['id'];penalty=self.penalty_fixture(game)
            waiver=self.api(client,'POST','/penalty-waivers','B',dict(penalty_id=penalty,reason='Test duplicate reviews')).json()
            self.headers['SPORTS_COORDINATOR']=self.login(client,'SPORTS_COORDINATOR')
            def review():return self.api(client,'POST','/penalty-waivers/'+waiver['id']+'/review',
                'SPORTS_COORDINATOR',dict(decision='APPROVE',reason='Concurrent test approval'),expected=(200,409)).status_code
            self.assertEqual(sorted(race(review,review)),[200,409])
            state=self.api(client,'GET','/restrictions/me','B').json()
            self.assertEqual(state['points'],0);self.assertIsNone(state['restricted_until'])
            with self.factory() as db:
                self.assertEqual(db.scalar(select(func.count()).select_from(GamePenaltyLedgerEntry).where(
                    GamePenaltyLedgerEntry.game_id==game,GamePenaltyLedgerEntry.points_delta<0)),1)

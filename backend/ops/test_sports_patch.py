"""Offline proposed activation boundaries; mocked evidence is not MySQL acceptance."""
from contextlib import contextmanager
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import socket
import sys
import tempfile
from types import ModuleType,SimpleNamespace
import unittest
from unittest.mock import patch
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session
from ops.prospective_sports import verified_sources
from ops.prepare_sports_activation import source_routes


@contextmanager
def modules():
    sources=verified_sources();namespace={}
    for name in ('app/services/deployment_scope.py','app/services/sports_route_policy.py','app/services/worker_readiness.py',
                 'app/services/restrictions.py','app/services/attendance.py','app/services/administration.py'):
        ident=name[:-3].replace('/','.');namespace[ident]=ModuleType(ident);namespace[ident].__file__=str(Path(__file__).resolve().parents[1]/name)
    with patch.dict(sys.modules,namespace):
        for ident,mod in namespace.items():exec(compile(sources[ident.replace('.','/')+'.py'],'<review:'+ident+'>','exec'),mod.__dict__)
        yield namespace


class SportsPatchTests(unittest.TestCase):
    def setUp(self):
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden'))
        guard.start();self.addCleanup(guard.stop)

    def test_exact_eleven_files_and_no_schema_changes(self):
        sources=verified_sources();self.assertEqual(len(sources),11)
        self.assertFalse(any('alembic' in name or '/models/' in name for name in sources))

    def test_ordinary_reads_keep_server_readonly_and_maintenance_routes_use_write_pool(self):
        source=verified_sources()['app/db/session.py']
        self.assertIn('SET SESSION TRANSACTION READ ONLY',source)
        self.assertIn('SET SESSION TRANSACTION READ WRITE',source)
        self.assertIn('rule.mutates:selected=engine',source)
        self.assertIn('selected=read_engine',source)

    def test_read_engine_never_gets_write_authority(self):
        with modules() as mods:
            scope=mods['app.services.deployment_scope']
            self.assertFalse(scope.READ_CAPABILITIES&{scope.ADMIN_WRITE,scope.SPORTS_WRITE,scope.ATTENDANCE_WRITE,scope.AUTH_WRITE})

    def test_unknown_route_denied_even_with_all_caps(self):
        with modules() as mods:
            scope=mods['app.services.deployment_scope'];engine=SimpleNamespace(dialect=SimpleNamespace(name='mysql'))
            # Do not fabricate MySQL readiness; this tests dispatch after an
            # explicitly mocked guard within an offline unit only.
            with patch.object(scope,'require_capability'):
                with self.assertRaises(scope.DeploymentUnavailable):scope.inspect_http_scope(engine,method='POST',route_template='/api/v1/new-route',api_prefix='/api/v1')

    def test_new_commitments_check_worker_but_exits_and_responses_do_not(self):
        with modules() as mods:
            scope=mods['app.services.deployment_scope'];worker=mods['app.services.worker_readiness']
            for method,path in [('POST','/games'),('POST','/games/{game_id}/participants'),('POST','/games/{game_id}/waitlist/claim')]:
                with patch.object(scope,'require_capability'),patch.object(worker,'require_worker',side_effect=scope.DeploymentUnavailable('offline')) as guard:
                    with self.assertRaises(scope.DeploymentUnavailable):scope.inspect_http_scope(None,method=method,route_template='/api/v1'+path,api_prefix='/api/v1')
                    guard.assert_called_once()
            for method,path in [('DELETE','/games/{game_id}/participants/me'),('POST','/games/{game_id}/cancel'),('POST','/no-show-reports/{report_id}/response')]:
                with patch.object(scope,'require_capability'),patch.object(worker,'require_worker') as guard:
                    scope.inspect_http_scope(None,method=method,route_template='/api/v1'+path,api_prefix='/api/v1');guard.assert_not_called()

    def test_service_guards_do_not_begin_a_transaction(self):
        with modules() as mods:
            scope=mods['app.services.deployment_scope']
            engine=create_engine('mysql+pymysql://offline:offline@127.0.0.1:1/unisport_ai_test')
            with patch.object(scope,'_inspect_database'),scope.startup_evidence(engine):
                with Session(engine) as db:
                    mods['app.services.restrictions'].RestrictionService(db).require_activation()
                    mods['app.services.administration'].AdministrationService(db).require_management_activation()
                    mods['app.services.attendance'].AttendanceService(db).require_activation(write=True)
                    self.assertFalse(db.in_transaction())
            engine.dispose()

    def test_all_routes_are_copied_to_runtime_policy(self):
        with modules() as mods:self.assertEqual(set(mods['app.services.sports_route_policy'].rules()),source_routes())

    def test_worker_evidence_missing_stale_wrong_endpoint_or_dead_process_rejects(self):
        with modules() as mods,tempfile.TemporaryDirectory() as folder:
            worker=mods['app.services.worker_readiness'];scope=mods['app.services.deployment_scope']
            engine=SimpleNamespace(url=URL.create('mysql+pymysql',host='127.0.0.1',port=3306,database='unisport_ai_test',username='test'))
            target=Path(folder)/'receipt.json';now=datetime.now(timezone.utc)
            value=dict(endpoint_key=worker.endpoint_key(engine.url),state='RUNNING',updated_at=now.isoformat(),last_success_at=now.isoformat(),supervisor_pid=123,worker_pid=124)
            with patch.object(worker,'receipt_path',return_value=target),patch.object(worker,'process_alive',return_value=True):
                with self.assertRaises(scope.DeploymentUnavailable):worker.require_worker(engine)
                target.write_text(json.dumps(value));worker.require_worker(engine)
                for key,bad in [('endpoint_key','other'),('state','BACKOFF'),('last_success_at',(now-timedelta(seconds=61)).isoformat()),('updated_at',(now-timedelta(seconds=31)).isoformat())]:
                    target.write_text(json.dumps({**value,key:bad}))
                    with self.assertRaises(scope.DeploymentUnavailable):worker.require_worker(engine)
                target.write_text(json.dumps(value))
                with patch.object(worker,'process_alive',return_value=False):
                    with self.assertRaises(scope.DeploymentUnavailable):worker.require_worker(engine)

    def test_policy_switches_remain_authoritative_in_existing_services(self):
        sources=verified_sources()
        self.assertNotIn('app/services/university_policy.py',sources)
        self.assertNotIn('app/services/game_service.py',sources)
        self.assertNotIn('app/services/auth_service.py',sources)


if __name__=='__main__':unittest.main()

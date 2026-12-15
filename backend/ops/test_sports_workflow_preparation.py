"""Offline safety and collection only. Never opens a database or starts a worker."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import unittest
from unittest.mock import patch
from ops import sports_workflow_cases as cases
from ops.prospective_sports import verified_sources


class WorkflowPreparationTests(unittest.TestCase):
    def setUp(self):
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('No network'))
        guard.start();self.addCleanup(guard.stop)

    def test_nine_cases_collect_without_setups(self):
        suite=unittest.defaultTestLoader.loadTestsFromTestCase(cases.SportsWorkflowCases)
        self.assertEqual(suite.countTestCases(),9)

    def test_case_setup_requires_authorized_fixture_runner(self):
        from ops import inspection_mysql_cases as fixtures
        with patch.object(fixtures,'AUTHORIZED',False),patch('subprocess.Popen') as process:
            with self.assertRaises(RuntimeError):cases.SportsWorkflowCases('test_01_actual_receipt_endpoint_lock_and_restart').setUp()
            process.assert_not_called()

    def test_runner_requires_all_three_write_worker_exclusive_optins(self):
        from ops.run_sports_workflow_acceptance import main
        required=('SPORTS_WORKFLOW_WRITE_APPROVED','SPORTS_WORKFLOW_TEST_EXCLUSIVE','SPORTS_WORKFLOW_WORKERS_APPROVED')
        for missing in required:
            env={k:'YES' for k in required if k!=missing}
            with patch.dict(os.environ,env,clear=True),patch('sys.argv',['acceptance','--run']),patch('sys.stderr',new_callable=io.StringIO):
                with self.assertRaises(SystemExit):main()

    def test_worker_entry_refuses_without_approval(self):
        from ops.sports_workflow_worker import main
        with patch.dict(os.environ,{},clear=True),patch('subprocess.Popen') as process:
            with self.assertRaises(RuntimeError):main()
            process.assert_not_called()

    def test_worker_entry_rejects_application_target(self):
        from ops.sports_workflow_worker import main
        with patch.dict(os.environ,{'SPORTS_WORKFLOW_WORKERS_APPROVED':'YES','TEST_DB_NAME':'unisport_ai'},clear=True),patch('sys.argv',['worker','--test-database']):
            with self.assertRaises(RuntimeError):main()

    def test_no_guard_readiness_or_eligibility_success_mocks(self):
        source=Path(cases.__file__).read_text(encoding='utf-8')
        self.assertNotIn('patch(',source);self.assertNotIn('monkeypatch',source)
        self.assertIn('require_worker(engine)',source)
        self.assertIn('self.stop_worker()',source)

    def test_proposal_and_applied_inspection_sources_still_match(self):
        self.assertEqual(len(verified_sources()),11)
        root=Path(__file__).resolve().parents[1]
        manifest=json.loads((root/'ops/inspection-activation.manifest.json').read_text())
        for path,value in manifest['changes'].items():
            self.assertEqual(hashlib.sha256((root/path).read_text(encoding='utf-8').encode()).hexdigest(),value['proposed_sha256'])

    def test_status_reader_retries_transient_windows_denial_without_health_success(self):
        case=cases.SportsWorkflowCases('test_01_actual_receipt_endpoint_lock_and_restart')
        case.control=Path('offline-status-fixture')
        with patch.object(Path,'read_text',side_effect=[PermissionError('Synthetic sharing denial'),'{"state":"RUNNING"}']):
            self.assertEqual(case.worker_state(),{})
            self.assertEqual(case.worker_state(),{'state':'RUNNING'})

    def test_persistent_status_denial_times_out_instead_of_passing(self):
        case=cases.SportsWorkflowCases('test_01_actual_receipt_endpoint_lock_and_restart')
        case.control=Path('offline-status-fixture')
        with patch.object(Path,'read_text',side_effect=PermissionError('Synthetic persistent denial')), \
             patch.object(cases.time,'monotonic',side_effect=[0,0,2]),patch.object(cases.time,'sleep'):
            with self.assertRaises(AssertionError):cases.wait_for(case.worker_state,timeout=1)


if __name__=='__main__':unittest.main()

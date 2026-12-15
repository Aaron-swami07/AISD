"""Offline preparation checks. No databases, workers or API activation."""
import hashlib
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch
from ops.sports_activation_policy import rules,admit
from ops.prepare_sports_activation import source_routes
from ops import supervise_worker as supervisor


class SportsPreparationTests(unittest.TestCase):
    def setUp(self):
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('No network'))
        guard.start();self.addCleanup(guard.stop)

    def test_all_actual_routes_are_classified(self):
        self.assertEqual(set(rules()),source_routes());self.assertEqual(len(rules()),54)

    def test_unknown_routes_methods_and_missing_policy_fail_closed(self):
        caps={'policy','sports.write'}
        self.assertFalse(admit('POST','/unknown',caps));self.assertFalse(admit('PUT','/games',caps))
        self.assertFalse(admit('GET','/games/slots',{'sports.write'}))

    def test_inspection_capabilities_do_not_allow_sports_writes(self):
        caps={'policy','admin.read','safe.read','auth.read'}
        for key,rule in rules().items():
            if rule.mutates and key!=('POST','/auth/login'):
                self.assertFalse(admit(*key,caps))

    def test_policy_switches_are_separate_and_must_be_true_booleans(self):
        caps={'policy','auth.write','sports.write'}
        self.assertFalse(admit('POST','/games',caps))
        self.assertFalse(admit('POST','/auth/register',caps,registration=1))
        self.assertTrue(admit('POST','/games',caps,creation=True))
        self.assertFalse(admit('POST','/auth/register',caps,creation=True))

    def test_mutating_gets_are_not_read_capabilities(self):
        for path in ('/games/slots','/restrictions/me','/games/{game_id}/waitlist/me','/games/{game_id}/ownership'):
            self.assertTrue(rules()[('GET',path)].mutates)
            self.assertEqual(rules()[('GET',path)].capability,'sports.write')

    def test_admin_and_attendance_mutations_need_distinct_authority(self):
        self.assertFalse(admit('PUT','/admin/settings',{'policy','admin.read','sports.write'}))
        self.assertFalse(admit('POST','/games/{game_id}/attendance/check-in',{'policy','attendance.read'}))

    def test_worker_test_command_has_test_flag_and_child_guards(self):
        cmd=supervisor.worker_command('2026-12-15T12:00:00+05:30',test_database=True)
        self.assertIn('--test-database',cmd);self.assertNotIn('--allow-application-database',cmd)
        self.assertIn('install_test_guards',cmd[4]);self.assertNotIn('--send-email',cmd);self.assertNotIn('--console-delivery',cmd)

    def test_worker_test_run_refuses_without_new_permission(self):
        with patch.dict('os.environ',{},clear=True),patch('subprocess.Popen') as child:
            with self.assertRaises(RuntimeError):supervisor.run('2026-12-15T12:00:00+05:30',test_database=True)
            child.assert_not_called()

    def test_acceptance_runner_checks_approval_before_connection(self):
        from ops.run_operational_supervisor_acceptance import main
        with patch.dict('os.environ',{},clear=True),patch('sys.argv',['acceptance','--run']),patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit):main()

    def test_inspection_source_hashes_are_unchanged(self):
        root=Path(__file__).resolve().parents[1]
        manifest=json.loads((root/'ops/inspection-activation.manifest.json').read_text())
        for p,value in manifest['changes'].items():
            self.assertEqual(hashlib.sha256((root/p).read_text(encoding='utf-8').encode()).hexdigest(),value['proposed_sha256'])


if __name__=='__main__':unittest.main()

"""Offline revised read contract, restore mode and supervisor safety boundaries."""
import ast
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from ops import supervise_worker as supervisor
from ops.prospective_inspection import verified_sources


class CompletionPreparationTests(unittest.TestCase):
    def setUp(self):
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden'))
        guard.start();self.addCleanup(guard.stop)

    def test_default_supervisor_plan_never_launches(self):
        with patch('sys.argv',['supervisor']),patch('subprocess.Popen') as child:
            self.assertEqual(supervisor.main(),0);child.assert_not_called()

    def test_run_needs_approval_before_process_or_private_directory(self):
        with patch.dict('os.environ',{},clear=True),patch('subprocess.Popen') as child:
            with self.assertRaises(RuntimeError):supervisor.run('2026-12-15T12:00:00+05:30')
            child.assert_not_called()

    def test_worker_command_has_no_delivery_transport_and_requires_zoned_cutoff(self):
        command=supervisor.worker_command('2026-12-15T12:00:00+05:30')
        self.assertIn('--allow-application-database',command)
        self.assertNotIn('--send-email',command);self.assertNotIn('--console-delivery',command)
        with self.assertRaises(ValueError):supervisor.worker_command('2026-12-15T12:00:00')

    def test_monitor_alerts_without_worker_heartbeat(self):
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'status.json'
            base=dict(state='RUNNING',updated_at=datetime.now(timezone.utc).isoformat(),heartbeat_age_seconds=None)
            with patch.object(supervisor,'STATUS',target):
                self.assertEqual(supervisor.inspect_status()['state'],'NOT_INSTALLED_OR_STARTED')
                target.write_text(json.dumps(base));self.assertTrue(supervisor.inspect_status()['monitor_alert'])
                base['heartbeat_age_seconds']=2;target.write_text(json.dumps(base))
                self.assertFalse(supervisor.inspect_status()['monitor_alert'])
                base['heartbeat_age_seconds']=61;target.write_text(json.dumps(base))
                self.assertTrue(supervisor.inspect_status()['monitor_alert'])

    def test_read_permissions_are_prospective_and_bound_to_engine_evidence(self):
        sources=verified_sources();source=sources['app/api/v1/admin.py']
        self.assertIn('require_capability(db.get_bind(), ADMIN_READ)',source)
        self.assertIn('settings_read=readable, audit_read=readable',source)
        self.assertIn('configuration=False, administrative_audit=False',source)
        self.assertNotIn('settings_read',Path('app/api/v1/admin.py').read_text())

    def test_current_restore_branch_has_no_migration_calls(self):
        tree=ast.parse(Path('ops/rehearse_recovery.py').read_text())
        branch=next(n for n in ast.walk(tree) if isinstance(n,ast.If) and ast.unparse(n.test)=='args.current_schema_only')
        calls=[ast.unparse(n.func) for b in branch.body for n in ast.walk(b) if isinstance(n,ast.Call)]
        self.assertNotIn('command.upgrade',calls);self.assertNotIn('command.downgrade',calls)
        self.assertIn('f80801000001',ast.unparse(branch.body))


if __name__=='__main__':unittest.main()

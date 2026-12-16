"""Offline runtime preparation checks: no settings, DB connection or real worker."""
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from ops import railway_runtime as runtime


class RailwayRuntimeTests(unittest.TestCase):
    def setUp(self):
        guard = patch.object(socket.socket, 'connect', side_effect=AssertionError('Offline only'))
        guard.start()
        self.addCleanup(guard.stop)

    def test_plan_imports_no_application_settings_and_launches_nothing(self):
        with patch.object(sys, 'argv', ['runtime']), patch.object(runtime.subprocess, 'Popen') as spawn:
            self.assertEqual(runtime.main(), 0)
            spawn.assert_not_called()

    def test_missing_approval_fails_before_platform_or_database_import(self):
        with patch.dict('os.environ', {}, clear=True), self.assertRaises(ValueError):
            runtime.run('2026-12-16T00:00:00+00:00')

    def test_cutoff_and_port_must_be_valid(self):
        env = {'RAILWAY_RUNTIME_START_APPROVED': 'YES', 'PORT': '8080'}
        self.assertEqual(runtime.validate_activation('2026-12-16T00:00:00+00:00', env), 8080)
        for cutoff in (None, '', 'invalid', '2026-12-16T00:00:00'):
            with self.assertRaises(ValueError): runtime.validate_activation(cutoff, env)
        with self.assertRaises(ValueError):
            runtime.validate_activation('2026-12-16T00:00:00+00:00', dict(env, PORT='65536'))

    def test_commands_keep_transport_disabled_and_single_api_process(self):
        command = runtime.worker_command('2026-12-16T00:00:00+00:00')
        self.assertIn('--allow-application-database', command)
        self.assertNotIn('--send-email', command)
        self.assertNotIn('--console-delivery', command)
        self.assertIn('app.worker', command)
        api = runtime.api_command(8080)
        self.assertEqual(api[api.index('--workers') + 1], '1')
        self.assertIn('--no-proxy-headers', api)

    def test_heartbeat_handles_split_lines_without_unbounded_buffer(self):
        stream = Mock()
        with patch.object(runtime.os, 'set_blocking'), patch.object(runtime.os, 'read',
                side_effect=[b'INFO Worker heart', BlockingIOError(),
                             b'beat games=2 restriction_users=1\n', BlockingIOError()]):
            scanner = runtime.Heartbeats(stream)
            self.assertFalse(scanner.poll())
            self.assertTrue(scanner.poll())
        with patch.object(runtime.os, 'read', side_effect=[b'x' * 65536, BlockingIOError()]):
            self.assertFalse(scanner.poll())
            self.assertLessEqual(len(scanner.tail), 1024)

    def test_graceful_and_forced_process_cleanup(self):
        child = Mock()
        child.poll.return_value = None
        runtime.stop_child(child)
        child.terminate.assert_called_once()
        child.kill.assert_not_called()
        child = Mock()
        child.poll.return_value = None
        child.wait.side_effect = [subprocess.TimeoutExpired('synthetic', 45), 0]
        runtime.stop_child(child)
        child.kill.assert_called_once()
        self.assertEqual(child.wait.call_count, 2)

    def test_published_receipts_pass_existing_gate_only_when_fresh_and_alive(self):
        from sqlalchemy.engine import URL
        from app.services import worker_readiness as readiness
        from app.services.deployment_scope import DeploymentUnavailable
        url = URL.create('mysql+pymysql', host='offline.invalid', database='synthetic', username='synthetic')
        engine = SimpleNamespace(url=url)
        child = SimpleNamespace(pid=123456)
        with tempfile.TemporaryDirectory() as folder:
            receipt = Path(folder) / 'receipt.json'
            key = readiness.endpoint_key(url)
            now = datetime.now(timezone.utc).isoformat()
            with patch.object(readiness, 'receipt_path', return_value=receipt), \
                    patch.object(readiness, 'process_alive', return_value=True):
                runtime.publish(receipt, key, child, 'RUNNING', now)
                readiness.require_worker(engine)
                for state in ('STARTING', 'BACKOFF', 'STOPPING', 'STOPPED'):
                    runtime.publish(receipt, key, child, state, now)
                    with self.assertRaises(DeploymentUnavailable): readiness.require_worker(engine)
                old = (datetime.now(timezone.utc) - timedelta(seconds=61)).isoformat()
                runtime.publish(receipt, key, child, 'RUNNING', old)
                with self.assertRaises(DeploymentUnavailable): readiness.require_worker(engine)
                runtime.publish(receipt, 'wrong-endpoint', child, 'RUNNING', now)
                with self.assertRaises(DeploymentUnavailable): readiness.require_worker(engine)
                runtime.publish(receipt, key, child, 'RUNNING', now)
                with patch.object(readiness, 'process_alive', return_value=False), \
                        self.assertRaises(DeploymentUnavailable): readiness.require_worker(engine)
            self.assertFalse(receipt.with_suffix('.pending.json').exists())

    def exercise_runtime(self, worker_crashes):
        from app.services import worker_readiness as readiness
        settings = SimpleNamespace(APP_ENV='production', DEBUG=False,
            DB_HOST='offline.invalid', DB_PORT=3306, DB_NAME='synthetic', DB_USER='synthetic')
        worker = Mock(pid=123456)
        worker.poll.return_value = 1 if worker_crashes else None
        api = Mock(pid=123457)
        api.poll.return_value = 17
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            control = root / '.local-ops/setup'
            receipt = control / 'worker-readiness/receipt.json'
            with patch.dict(sys.modules, {'fcntl': SimpleNamespace(LOCK_EX=2, LOCK_NB=4, flock=Mock()),
                    'app.core.config': SimpleNamespace(settings=settings)}), \
                    patch.object(runtime.sys, 'platform', 'linux'), \
                    patch.dict('os.environ', {'RAILWAY_RUNTIME_START_APPROVED': 'YES'}), \
                    patch.object(runtime, 'ROOT', root), patch.object(runtime, 'CONTROL', control), \
                    patch.object(readiness, 'receipt_path', return_value=receipt), \
                    patch.object(runtime, 'Heartbeats') as scanner, \
                    patch.object(runtime.signal, 'signal'), \
                    patch.object(runtime.time, 'sleep'), \
                    patch.object(runtime.subprocess, 'Popen',
                        side_effect=([worker] * 6 if worker_crashes else [worker, api])) as spawn:
                scanner.return_value.poll.return_value = True
                with self.assertRaises(RuntimeError):
                    runtime.run('2026-12-16T00:00:00+00:00')
                value = json.loads(receipt.read_text())
                self.assertEqual(value['state'], 'STOPPED')
                self.assertIsNone(value['last_success_at'])
                return spawn, worker, api

    def test_api_failure_revokes_receipt_and_stops_worker(self):
        spawn, worker, api = self.exercise_runtime(False)
        self.assertEqual(spawn.call_count, 2)
        worker.terminate.assert_called_once()
        api.wait.assert_called()

    def test_worker_crash_recovery_is_bounded_and_never_starts_api(self):
        spawn, worker, api = self.exercise_runtime(True)
        self.assertEqual(spawn.call_count, 6)
        self.assertTrue(all('app.worker' in call.args[0] for call in spawn.call_args_list))
        api.wait.assert_not_called()


if __name__ == '__main__':
    unittest.main()

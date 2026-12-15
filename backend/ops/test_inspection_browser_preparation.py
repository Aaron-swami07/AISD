"""Offline browser harness boundaries; no accounts, databases or servers."""
import io
from pathlib import Path
import socket
import unittest
from unittest.mock import patch

from ops import inspection_browser as browser


class BrowserPreparationTests(unittest.TestCase):
    def setUp(self):
        self.guard = patch.object(socket.socket, 'connect', side_effect=AssertionError('No network'))
        self.guard.start(); self.addCleanup(self.guard.stop)

    def test_plan_has_pagination_and_paused_prerequisites_without_connections(self):
        result = browser.browser_plan()
        self.assertEqual(result['users'], 28)
        self.assertFalse(result['registration_enabled'])
        self.assertFalse(result['lobby_creation_enabled'])
        self.assertEqual(result['database_connections'], 0)
        self.assertEqual(result['fixture_writes'], 0)

    def test_serve_and_cleanup_require_both_explicit_optins(self):
        for option in ('--serve', '--cleanup'):
            for env in ({}, {'ADMIN_BROWSER_WRITE_APPROVED': 'YES'}, {'ADMIN_BROWSER_TEST_EXCLUSIVE': 'YES'}):
                with self.subTest(option=option, env=env), patch.dict('os.environ', env, clear=True), \
                     patch('sys.argv', ['browser', option]), patch('sys.stderr', new_callable=io.StringIO):
                    with self.assertRaises(SystemExit): browser.main()

    def test_worker_audit_guard_rejects_worker_forms_only(self):
        for command in (['python', '-m', 'app.worker'], ['python', 'app\\worker.py'],
                        ['python', '-m', 'tests.supervised_worker_harness']):
            with self.assertRaises(RuntimeError): browser.worker_guard('subprocess.Popen', ('python', command))
        browser.worker_guard('subprocess.Popen', ('node', ['node', 'dev-test.mjs']))

    def test_scope_rejects_schema_app_and_unrelated_writes(self):
        for sql in ('DROP TABLE users', 'ALTER TABLE users ADD x INT', 'USE unisport_ai',
                    'SELECT * FROM unisport_ai.users', 'UPDATE users SET is_active=0',
                    'INSERT INTO games (id) VALUES (%s)', 'DELETE FROM notifications',
                    "SELECT LOAD_FILE('/etc/passwd')", 'RENAME TABLE users TO old_users'):
            with self.subTest(sql=sql), self.assertRaises(RuntimeError):
                browser.sql_scope(None, None, sql, None, None, False)

    def test_fixture_mutations_are_limited_to_five_expected_tables(self):
        self.assertEqual(len(browser.TABLES), 5)
        for table in browser.TABLES:
            for prefix in ('INSERT INTO', 'DELETE FROM'):
                browser.sql_scope(None, None, prefix + ' `' + table + '` WHERE id=%s', None, None, False)

    def test_real_patch_readonly_and_no_success_guard_override(self):
        from ops.prospective_inspection import verified_sources
        sources = verified_sources()
        self.assertIn('SET SESSION TRANSACTION READ ONLY', sources['app/db/session.py'])
        source = Path(browser.__file__).read_text(encoding='utf-8')
        self.assertNotIn('dependency_overrides', source)
        self.assertNotIn('patch.object', source)
        self.assertIn('host=\'127.0.0.1\', port=8001', source)

    def test_private_receipt_is_ignored_and_unapplied_patch_stays_absent(self):
        self.assertEqual(browser.STATE.parent, browser.ROOT / '.local-ops/setup')
        self.assertFalse((browser.ROOT / 'app/api/deployment.py').exists())


if __name__ == '__main__': unittest.main()

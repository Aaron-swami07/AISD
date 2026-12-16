"""Offline acceptance safety checks; no database or worker starts."""
import unittest
from ops.railway_acceptance_guards import approved_config, connection_guard, sql_guard


class AcceptanceGuardTests(unittest.TestCase):
    def config(self):
        return dict(RAILWAY_ACCEPTANCE_WRITES_APPROVED='YES', RAILWAY_ACCEPTANCE_WORKERS_APPROVED='YES',
            RAILWAY_ACCEPTANCE_TEST_EXCLUSIVE='YES', TEST_DB_HOST='offline.invalid', TEST_DB_PORT='3306',
            TEST_DB_NAME='unisport_ai_test', TEST_DB_USER='synthetic', TEST_DB_PASSWORD='synthetic')

    def test_approval_and_exact_test_database_required(self):
        env = self.config()
        self.assertEqual(approved_config(env)['NAME'], 'unisport_ai_test')
        for key in env:
            with self.assertRaises((ValueError, RuntimeError)):
                approved_config({k: v for k, v in env.items() if k != key})
        with self.assertRaises(RuntimeError): approved_config(dict(env, TEST_DB_NAME='unisport_ai'))

    def test_connection_guard_denies_application_and_wrong_endpoint(self):
        guard = connection_guard(approved_config(self.config()))
        params = dict(host='offline.invalid', port=3306, database='unisport_ai_test', user='synthetic')
        guard(None, None, None, params)
        for key, value in dict(host='other.invalid', port=3307, database='unisport_ai', user='root').items():
            with self.assertRaises(RuntimeError): guard(None, None, None, dict(params, **{key: value}))

    def test_sql_guard_rejects_schema_and_cross_database_operations(self):
        for sql in ('DROP TABLE games', 'ALTER TABLE games ADD x INT', 'CREATE TABLE x (id INT)',
                    'TRUNCATE games', 'USE unisport_ai', 'SELECT * FROM unisport_ai.users',
                    'SELECT 1; DELETE FROM games', '/* hidden */ DELETE FROM games',
                    "SELECT GET_LOCK('x',1)"):
            with self.assertRaises(RuntimeError): sql_guard(None, None, sql, None, None, None)
        for sql in ('SELECT 1', 'SHOW CREATE TABLE games', 'START TRANSACTION READ ONLY',
                    'INSERT INTO games (id) VALUES (%s)', 'DELETE FROM games WHERE id=%s'):
            sql_guard(None, None, sql, None, None, None)


if __name__ == '__main__': unittest.main()

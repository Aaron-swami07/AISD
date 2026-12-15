"""Offline checks for collection, execution opt-in and redacted test results."""
import json
import socket
import sys
import unittest
from unittest.mock import patch

from ops import initializer_mysql_cases as cases
from ops.run_initializer_acceptance import SafeResult


class AcceptanceRunnerSafetyTests(unittest.TestCase):
    def test_collection_has_eight_cases_without_connections(self):
        with patch.object(socket.socket,'connect',side_effect=AssertionError('Network prohibited')):
            suite=unittest.defaultTestLoader.loadTestsFromTestCase(cases.InitializerMySQLCases)
            self.assertEqual(suite.countTestCases(),8)

    def test_fixture_setup_requires_guarded_authorized_runner(self):
        with patch.object(cases,'RUN_AUTHORIZED',False),patch.object(socket.socket,'connect',side_effect=AssertionError('Network prohibited')):
            with self.assertRaises(RuntimeError):cases.InitializerMySQLCases('test_01_exact_creation_hashes_and_unverified_login_denial').setUp()

    def test_error_reporting_omits_exception_contents(self):
        result=SafeResult()
        try:raise RuntimeError('synthetic-sensitive-value-never-print')
        except RuntimeError:result.addError(self,sys.exc_info())
        self.assertTrue(result.shouldStop)
        self.assertNotIn('synthetic-sensitive-value-never-print',json.dumps(result.errors))


if __name__=='__main__':unittest.main()

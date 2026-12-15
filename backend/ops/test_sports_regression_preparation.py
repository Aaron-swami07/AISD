"""Offline guard/collection checks; no fixtures, database or worker execution."""
import ast
import io
import os
from pathlib import Path
import socket
import unittest
from unittest.mock import patch

from ops.run_sports_regression_acceptance import suite
from ops import sports_regression_cases as cases


class RegressionPreparationTests(unittest.TestCase):
    def setUp(self):
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden'))
        guard.start();self.addCleanup(guard.stop)

    def test_exact_27_case_composition_without_setups(self):
        result=suite();groups=list(result)
        self.assertEqual([group.countTestCases() for group in groups],[12,9,6])
        self.assertEqual(result.countTestCases(),27)

    def test_new_cases_require_authorized_fixture_setup(self):
        from ops import inspection_mysql_cases as fixtures
        with patch.object(fixtures,'AUTHORIZED',False),patch('subprocess.Popen') as process:
            with self.assertRaises(RuntimeError):
                cases.SportsRegressionCases('test_02_opposing_late_decisions_serialize_to_one_final_fact').setUp()
            process.assert_not_called()

    def test_regression_has_separate_result_and_approval_scope(self):
        from ops.run_sports_regression_acceptance import main
        with patch('ops.run_sports_workflow_acceptance.main',return_value=0) as guarded:
            self.assertEqual(main(),0)
        self.assertEqual(guarded.call_args.kwargs['expected_count'],27)
        self.assertEqual(guarded.call_args.kwargs['approval_prefix'],'SPORTS_REGRESSION')
        self.assertEqual(guarded.call_args.kwargs['report_name'],'sports-regression-result.json')

    def test_each_regression_optin_required_before_config_or_connections(self):
        from ops.run_sports_regression_acceptance import main
        required=('SPORTS_REGRESSION_WRITE_APPROVED','SPORTS_REGRESSION_TEST_EXCLUSIVE','SPORTS_REGRESSION_WORKERS_APPROVED')
        for missing in required:
            env={key:'YES' for key in required if key!=missing}
            # Existing workflow approval must not authorize this wider suite.
            env.update({key.replace('SPORTS_REGRESSION','SPORTS_WORKFLOW'):'YES' for key in required})
            with patch.dict(os.environ,env,clear=True),patch('sys.argv',['acceptance','--run']),patch('sys.stderr',new_callable=io.StringIO):
                with self.assertRaises(SystemExit):main()

    def test_additional_cases_never_mock_clock_or_guard_success(self):
        source=Path(__file__).with_name('sports_regression_cases.py').read_text()
        calls=[node for node in ast.walk(ast.parse(source)) if isinstance(node,ast.Call)]
        names={node.func.id for node in calls if isinstance(node.func,ast.Name)}
        self.assertFalse(names & {'patch','monkeypatch'})
        self.assertIn('service.require_activation()',source)
        self.assertIn('database_now(db)',source)

    def test_historical_case_is_inserted_as_fixture_without_fact_rewrites(self):
        source=Path(__file__).with_name('sports_regression_cases.py').read_text()
        tree=ast.parse(source)
        helper=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='historical_report')
        assignments=[target for node in ast.walk(helper) if isinstance(node,ast.Assign) for target in node.targets]
        self.assertFalse(any(isinstance(target,ast.Attribute) and isinstance(target.value,ast.Name) and target.value.id=='report' for target in assignments))
        self.assertIn('dispute_deadline=reported+timedelta(hours=24)',source)
        self.assertIn('Synthetic aged report fixture',source)


if __name__=='__main__':unittest.main()

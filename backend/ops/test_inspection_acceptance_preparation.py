"""Offline safety for exact prospective-patch loading and execution approvals."""
import io
import json
from pathlib import Path
import socket
from types import ModuleType
import unittest
from unittest.mock import patch

from ops.prospective_inspection import Overlay,verified_sources,load_overlay
from ops import inspection_mysql_cases as cases


class InspectionPreparationTests(unittest.TestCase):
    def setUp(self):
        self.net=patch.object(socket.socket,'connect',side_effect=AssertionError('Network prohibited'))
        self.net.start();self.addCleanup(self.net.stop)

    def test_exact_overlay_manifest_and_patch_match(self):
        sources=verified_sources();self.assertEqual(len(sources),7)
        self.assertIn('lifespan=inspection_lifespan(engine)',sources['app/main.py'])

    def test_twelve_cases_collect_without_fixture_setup(self):
        suite=unittest.defaultTestLoader.loadTestsFromTestCase(cases.InspectionMySQLCases)
        self.assertEqual(suite.countTestCases(),12)

    def test_case_setup_requires_approved_guarded_runner(self):
        with patch.object(cases,'AUTHORIZED',False):
            with self.assertRaises(RuntimeError):cases.InspectionMySQLCases('test_01_real_lifespan_login_profile_and_administrator_reads').setUp()

    def test_run_optins_checked_before_any_db_connection(self):
        from ops.run_inspection_acceptance import main
        with patch('sys.argv',['acceptance','--run']),patch.dict('os.environ',{'INSPECTION_MYSQL_WRITE_APPROVED':'NO','INSPECTION_TEST_EXCLUSIVE':'NO'}),patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit):main()

    def test_loader_redirects_only_named_review_sources(self):
        loader=Overlay({'synthetic/fixture.py':'RESULT="review-only"\n'})
        module=ModuleType('synthetic.fixture');loader.exec_module(module)
        self.assertEqual(module.RESULT,'review-only');self.assertIsNone(loader.find_spec('app.services.restrictions'))

    def test_live_sources_unchanged_and_overlay_requires_fresh_process(self):
        import sys
        from app.services import deployment_scope
        with self.assertRaises(RuntimeError):
            with load_overlay():pass
        self.assertFalse(deployment_scope.SOURCE_APPROVED_CAPABILITIES)
        root=Path(__file__).resolve().parents[1]
        self.assertNotIn('inspection_lifespan',(root/'app/main.py').read_text(encoding='utf-8'))
        self.assertFalse((root/'app/api/deployment.py').exists())

    def test_source_or_manifest_drift_stops_preparation(self):
        original=Path.read_text
        def changed(path,**kwargs):
            text=original(path,**kwargs)
            if path.name=='inspection-activation.manifest.json':
                value=json.loads(text);value['patch_sha256']='wrong';return json.dumps(value)
            return text
        with patch.object(Path,'read_text',new=changed):
            with self.assertRaises(RuntimeError):verified_sources()


if __name__=='__main__':unittest.main()

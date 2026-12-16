"""Offline candidate checks. No MySQL connection or lifecycle worker."""
from datetime import datetime,timedelta,timezone
import hashlib,json
from pathlib import Path
import socket,tempfile,unittest
from unittest.mock import patch
from ops import local_console


class LocalActivationPreparationTests(unittest.TestCase):
    def setUp(self):
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('Offline only'))
        guard.start();self.addCleanup(guard.stop)

    def test_exact_35_cases_collect_without_setups(self):
        from ops.run_local_activation_acceptance import suite
        self.assertEqual(suite().countTestCases(),35)

    def test_bundle_compiles_and_matches_acceptance_payload(self):
        from ops.activation_bundle import sources
        value=json.loads((Path(__file__).parent/'local-activation.bundle.json').read_text())
        self.assertEqual(sources(),value['backend'])
        for name,source in sources().items():compile(source,name,'exec')

    def test_console_delivery_is_protected_file_not_log_or_response(self):
        from ops.activation_bundle import sources
        source=sources()['app/services/email_service.py']
        self.assertIn('store_verification(',source)
        self.assertNotIn('[DEV CONSOLE EMAIL]',source)
        self.assertIn('Protected local verification delivery failed.',source)

    def test_local_token_roundtrip_and_normalized_recipient(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(local_console,'receipt_path',return_value=Path(folder)/'receipt.json'):
            local_console.store_verification(recipient_email='TEST@kletech.ac.in',verification_token='synthetic-private-token',expires_in_minutes=1)
            self.assertEqual(local_console.read_local_token('test@kletech.ac.in'),'synthetic-private-token')
            self.assertEqual(list(Path(folder).glob('verification-pending-*')),[])

    def test_expired_or_wrong_recipient_receipt_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(local_console,'receipt_path',return_value=Path(folder)/'receipt.json'):
            file=Path(folder)/'receipt.json'
            for email,expiry in [('other@kletech.ac.in',datetime.now(timezone.utc)+timedelta(minutes=5)),('test@kletech.ac.in',datetime.now(timezone.utc)-timedelta(seconds=1))]:
                file.write_text(json.dumps({'email':email,'token':'synthetic','expires_at':expiry.isoformat()}))
                with self.assertRaises(RuntimeError):local_console.read_local_token('test@kletech.ac.in')

    def test_registration_flush_and_commit_are_in_same_integrity_handler(self):
        import ast
        from ops.activation_bundle import sources
        source=sources()['app/services/auth_service.py'];tree=ast.parse(source)
        method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='register_student')
        blocks=[n for n in ast.walk(method) if isinstance(n,ast.Try) and any(isinstance(h.type,ast.Name) and h.type.id=='IntegrityError' for h in n.handlers)]
        self.assertEqual(len(blocks),1)
        calls={n.func.attr for statement in blocks[0].body for n in ast.walk(statement) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)}
        self.assertTrue({'flush','commit'}.issubset(calls));self.assertIn('uq_users_email',source)

    def test_activation_requires_matching_passing_35_case_result(self):
        source=(Path(__file__).parent/'apply_local_activation.py').read_text()
        self.assertIn("result['tests_run']!=35",source)
        self.assertIn("result['prospective_source_sha256']!=expected",source)
        self.assertIn("not result['baseline_restored']",source)

    def test_transient_status_publication_retries_but_persistent_failure_raises(self):
        import ast
        from types import SimpleNamespace
        from unittest.mock import Mock
        from ops.activation_bundle import sources
        tree=ast.parse(sources()['ops/supervise_worker.py'])
        function=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='replace_status')
        sleep=Mock();ns={'time':SimpleNamespace(sleep=sleep)}
        exec(compile(ast.Module(body=[function],type_ignores=[]),'offline-publication','exec'),ns)
        pending=Mock();pending.replace.side_effect=[PermissionError(),PermissionError(),None]
        ns['replace_status'](pending,'target')
        self.assertEqual(pending.replace.call_count,3);self.assertEqual(sleep.call_count,2)
        pending.reset_mock();sleep.reset_mock();pending.replace.side_effect=PermissionError()
        with self.assertRaises(PermissionError):ns['replace_status'](pending,'target')
        self.assertEqual(pending.replace.call_count,12);self.assertEqual(sleep.call_count,11)


if __name__=='__main__':unittest.main()

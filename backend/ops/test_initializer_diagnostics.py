"""Offline logging/redaction tests. No database, terminal input or launcher run."""
import io
import json
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch

from ops.initializer_diagnostics import (CURRENT,Diagnostics,STAGES,CODES,COMMITS,
    EXCEPTIONS,CLEANUP_CODES,OPERATIONS,mark,commit,error_code)
from ops.initialize_staff_catalog import SetupConflict,collect_staff_hashes,run_cli
from ops.test_staff_catalog_initializer import plan

SENSITIVE='Synthetic-secret-value-DoNotLog-12345'


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.network=patch.object(socket.socket,'connect',side_effect=AssertionError('Network prohibited'))
        self.network.start();self.addCleanup(self.network.stop)

    def invoke(self,operation):
        output=io.StringIO()
        with patch('ops.initialize_staff_catalog.main',side_effect=operation),patch('sys.stdout',output):
            code=run_cli()
        self.assertNotIn(SENSITIVE,output.getvalue())
        return code,json.loads(output.getvalue())

    def test_allowlist_matches_powershell_schema(self):
        schema=json.loads(Path(__file__).with_name('initializer-diagnostic-schema.json').read_text(encoding='utf-8'))
        for key,expected in [('stages',STAGES),('error_codes',CODES),('commit_states',COMMITS),('exception_types',EXCEPTIONS|{'Other'}),('cleanup_codes',CLEANUP_CODES),('operations',OPERATIONS)]:
            self.assertEqual(set(schema[key]),expected)

    def test_exception_messages_and_unknown_types_are_never_logged(self):
        sensitive_type=type(SENSITIVE,(Exception,),{})
        for exc in (ValueError(SENSITIVE),OSError(SENSITIVE),sensitive_type(SENSITIVE)):
            with self.subTest(type=type(exc).__name__ if type(exc)!=sensitive_type else 'synthetic'):
                def fail():
                    mark('PROPOSAL_VALIDATION');raise exc
                code,payload=self.invoke(fail)
                self.assertEqual(code,1);self.assertTrue(payload['details_redacted'])
                self.assertFalse(payload['automatic_retry_permitted'])

    def test_unknown_domain_code_is_sanitized(self):
        def fail():raise SetupConflict(SENSITIVE,code=SENSITIVE)
        _,payload=self.invoke(fail)
        self.assertEqual(payload['error_code'],'SETUP_CONFLICT')

    def test_invalid_cli_arguments_do_not_echo_values(self):
        output,error=io.StringIO(),io.StringIO()
        with patch('sys.argv',['initializer','--unknown',SENSITIVE]),patch('sys.stdout',output),patch('sys.stderr',error):
            self.assertEqual(run_cli(),1)
        self.assertNotIn(SENSITIVE,output.getvalue()+error.getvalue())
        self.assertEqual(json.loads(output.getvalue())['error_code'],'ARGUMENTS_INVALID')

    def test_password_confirmation_failure_has_safe_exact_stage(self):
        p=plan();batch={'staff_ids':['admin','coordinator']}
        def fail():collect_staff_hashes(p,batch)
        with patch('sys.stdin.isatty',return_value=True),patch('getpass.getpass',side_effect=[SENSITIVE,'different']):
            _,payload=self.invoke(fail)
        self.assertEqual(payload['stage'],'ADMINISTRATOR_PASSWORD_CONFIRMATION')
        self.assertEqual(payload['error_code'],'PASSWORD_CONFIRMATION_MISMATCH')
        self.assertEqual(payload['commit_state'],'NOT_STARTED')

    def test_short_staff_password_logged_without_length(self):
        def fail():collect_staff_hashes(plan(),{'staff_ids':['admin','coordinator']})
        with patch('sys.stdin.isatty',return_value=True),patch('getpass.getpass',side_effect=['Short123','Short123']):
            _,payload=self.invoke(fail)
        self.assertEqual(payload['error_code'],'STAFF_PASSWORD_TOO_SHORT')
        self.assertNotIn('length',json.dumps(payload).lower())
        self.assertNotIn('Short123',json.dumps(payload))

    def test_existing_password_policy_failure_is_redacted(self):
        def fail():collect_staff_hashes(plan(),{'staff_ids':['admin','coordinator']})
        with patch('sys.stdin.isatty',return_value=True),patch('getpass.getpass',side_effect=['letterswithoutdigits','letterswithoutdigits']):
            _,payload=self.invoke(fail)
        self.assertEqual(payload['error_code'],'PASSWORD_POLICY_REJECTED')
        self.assertEqual(payload['stage'],'ADMINISTRATOR_PASSWORD_VALIDATION')

    def test_noninteractive_input_never_attempts_getpass(self):
        with patch('sys.stdin.isatty',return_value=False),patch('getpass.getpass') as prompt:
            _,payload=self.invoke(lambda:collect_staff_hashes(plan(),{'staff_ids':['admin','coordinator']}))
            prompt.assert_not_called()
        self.assertEqual(payload['error_code'],'INTERACTIVE_INPUT_REQUIRED')

    def test_input_cancellation_is_logged_without_traceback(self):
        def fail():mark('SPORTS_COORDINATOR_PASSWORD_ENTRY');raise KeyboardInterrupt()
        _,payload=self.invoke(fail)
        self.assertEqual(payload['error_code'],'INPUT_CANCELLED')
        self.assertEqual(payload['stage'],'SPORTS_COORDINATOR_PASSWORD_ENTRY')

    def test_unknown_commit_requires_read_only_check(self):
        def fail():commit('UNKNOWN_CHECK_READ_ONLY');mark('COMMIT');raise RuntimeError(SENSITIVE)
        _,payload=self.invoke(fail)
        self.assertEqual(payload['commit_state'],'UNKNOWN_CHECK_READ_ONLY')

    def test_post_commit_receipt_failure_retains_committed_state(self):
        def fail():commit('COMMITTED');mark('RECEIPT_PUBLICATION');raise OSError(SENSITIVE)
        _,payload=self.invoke(fail)
        self.assertEqual(payload['commit_state'],'COMMITTED')
        self.assertEqual(payload['error_code'],'RECEIPT_WRITE_FAILED')

    def test_atomic_snapshot_keeps_stages_and_no_raw_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'initializer-diagnostic-test.json'
            def fail():
                CURRENT.get().path=path
                mark('CONFIGURATION');mark('SCHEMA_CHECK')
                raise RuntimeError(SENSITIVE)
            _,payload=self.invoke(fail)
            saved=json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(saved['error_code'],'SCHEMA_NOT_READY')
            self.assertEqual([e['stage'] for e in saved['events']],['CONFIGURATION','SCHEMA_CHECK'])
            self.assertNotIn(SENSITIVE,path.read_text(encoding='utf-8'))
            self.assertFalse(path.with_suffix('.pending').exists())
            self.assertEqual(payload['run_id'],saved['run_id'])

    def test_diagnostic_io_failure_is_redacted(self):
        diagnostic=Diagnostics()
        with tempfile.TemporaryDirectory() as directory:
            diagnostic.path=Path(directory)/'initializer-diagnostic-test.json'
            with patch.object(Path,'replace',side_effect=OSError(SENSITIVE)):
                with self.assertRaises(OSError) as caught:diagnostic.mark('CONFIGURATION')
                code=error_code(caught.exception,diagnostic)
                result=diagnostic.finish('FAILED',code,'OSError')
            self.assertEqual(result['error_code'],'DIAGNOSTIC_WRITE_FAILED')
            self.assertNotIn(SENSITIVE,json.dumps(result))

    def test_secret_cannot_be_used_as_stage_or_code(self):
        diagnostic=Diagnostics()
        with self.assertRaises(ValueError):diagnostic.mark(SENSITIVE)
        payload=diagnostic.payload(SENSITIVE,SENSITIVE,SENSITIVE)
        self.assertNotIn(SENSITIVE,json.dumps(payload))

    def test_contexts_do_not_mix_between_threads(self):
        results=[]
        def task(stage):
            d=Diagnostics();token=CURRENT.set(d)
            try:mark(stage);results.append(d.payload('FAILED','UNEXPECTED_ERROR','RuntimeError'))
            finally:CURRENT.reset(token)
        threads=[threading.Thread(target=task,args=(stage,)) for stage in ('SCHEMA_CHECK','ADMINISTRATOR_PASSWORD_ENTRY')]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual({r['stage'] for r in results},{'SCHEMA_CHECK','ADMINISTRATOR_PASSWORD_ENTRY'})
        self.assertEqual(len({r['run_id'] for r in results}),2)

    def test_launcher_has_no_console_or_input_capture(self):
        source=Path(__file__).with_name('launch_staff_catalog.ps1').read_text(encoding='utf-8')
        for forbidden in ('Start-Transcript','Tee-Object','2>&1','RedirectStandard','Get-Content Env:','$_ |'):
            self.assertNotIn(forbidden,source)
        self.assertIn('--diagnostics-file $staffDiagnostic',source)
        self.assertIn('$staffSafe.error_code -in $staffSchema.error_codes',source)
        self.assertNotIn('staff-catalog.application.launch-result.json',source)


if __name__=='__main__':unittest.main()

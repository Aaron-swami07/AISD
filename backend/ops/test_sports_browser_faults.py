"""Offline control/ordering checks; simulated callbacks, no database/server."""
import io
import json
import os
from pathlib import Path
import socket
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from ops import sports_browser_faults as faults


def immediate(operation):
    try:operation.send(None)
    except StopIteration as result:return result.value
    finally:operation.close()
    raise AssertionError('Offline fault simulation yielded external async work.')


class BrowserFaultTests(unittest.TestCase):
    def setUp(self):
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('Offline only'))
        guard.start();self.addCleanup(guard.stop)

    def test_read_fault_is_one_shot_and_exact_endpoint(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(faults,'CONTROL',Path(folder)/'control.json'),patch.object(faults,'CONSUMED',Path(folder)/'consumed.json'):
            faults.CONTROL.write_text(json.dumps({'mode':'fail_users'}))
            self.assertIsNone(faults.take_fault('POST','/api/v1/auth/login'))
            self.assertTrue(faults.CONTROL.exists())
            self.assertEqual(faults.take_fault('GET','/api/v1/admin/users'),'fail_users')
            self.assertIsNone(faults.take_fault('GET','/api/v1/admin/users'))

    def test_arbitrary_endpoint_or_duration_config_rejected(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(faults,'CONTROL',Path(folder)/'control.json'):
            for body in ({'mode':'unknown'},{'mode':'slow_users','seconds':999},{'mode':'fail_users','path':'/auth/login'}):
                faults.CONTROL.write_text(json.dumps(body))
                with self.assertRaises(RuntimeError):faults.take_fault('GET','/api/v1/admin/users')

    def simulate(self,mode,status=200):
        events=[]
        async def call_next(_request):events.append('real_handler');return SimpleNamespace(status_code=status)
        async def sleep(seconds):events.append(('delay',seconds))
        response=immediate(faults.apply_fault(mode,None,call_next,sleep=sleep))
        return response,events

    def test_read_503_never_dispatches_handler(self):
        response,events=self.simulate('fail_users')
        self.assertEqual(response.status_code,503);self.assertEqual(events,[])

    def test_slow_read_delays_before_real_handler(self):
        response,events=self.simulate('slow_users')
        self.assertEqual(events,[('delay',3),'real_handler']);self.assertEqual(response.status_code,200)

    def test_response_timeout_delays_after_real_success_without_resubmit(self):
        response,events=self.simulate('settings_response_timeout')
        self.assertEqual(events,['real_handler',('delay',20)]);self.assertEqual(response.status_code,200)

    def test_conflicts_and_errors_not_hidden_by_success_delay(self):
        for status in (403,409,422,500,503):
            response,events=self.simulate('settings_response_timeout',status)
            self.assertEqual(events,['real_handler']);self.assertEqual(response.status_code,status)

    def test_no_fault_does_not_change_handler_result(self):
        response,events=self.simulate(None);self.assertEqual(events,['real_handler']);self.assertEqual(response.status_code,200)

    def test_arming_requires_both_optins_before_receipt_read(self):
        for env in ({},{'SPORTS_BROWSER_WRITE_APPROVED':'YES'},{'SPORTS_BROWSER_TEST_EXCLUSIVE':'YES'}):
            with patch.dict(os.environ,env,clear=True),patch('sys.argv',['fault','--arm','fail_users']),patch('sys.stderr',new_callable=io.StringIO):
                with self.assertRaises(SystemExit):faults.main()

    def test_plan_does_not_read_fixture_receipt_or_connect(self):
        with patch('sys.argv',['fault']),patch.object(Path,'read_text',side_effect=AssertionError('No receipt read')),patch('sys.stdout',new_callable=io.StringIO):
            self.assertEqual(faults.main(),0)


if __name__=='__main__':unittest.main()

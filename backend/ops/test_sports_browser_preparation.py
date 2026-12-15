"""Offline browser scope checks; never starts server, worker or fixture setup."""
import asyncio
import io
import os
import socket
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ops import sports_browser as browser


class SportsBrowserPreparationTests(unittest.TestCase):
    def setUp(self):
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('Offline only'))
        guard.start();self.addCleanup(guard.stop)

    def test_plan_is_exact_sports_overlay_paused_no_connections(self):
        plan=browser.browser_plan()
        self.assertEqual(plan['users'],28);self.assertEqual(plan['notifications'],3)
        self.assertFalse(plan['registration_enabled']);self.assertFalse(plan['lobby_creation_enabled'])
        self.assertEqual(plan['database_connections'],0);self.assertEqual(plan['fixture_writes'],0)
        self.assertFalse(plan['workers_started'])

    def test_serve_cleanup_require_separate_scope_optins(self):
        for option in ('--serve','--cleanup'):
            for missing in ('SPORTS_BROWSER_WRITE_APPROVED','SPORTS_BROWSER_TEST_EXCLUSIVE'):
                env={name:'YES' for name in ('SPORTS_BROWSER_WRITE_APPROVED','SPORTS_BROWSER_TEST_EXCLUSIVE') if name!=missing}
                with patch.dict(os.environ,env,clear=True),patch('sys.argv',['browser',option]),patch('sys.stderr',new_callable=io.StringIO):
                    with self.assertRaises(SystemExit):browser.main()

    def test_destructive_cross_app_and_sports_sql_rejected(self):
        for sql in ('CREATE TABLE x (a INT)','DROP TABLE users','USE unisport_ai','SELECT * FROM unisport_ai.users',
                    'INSERT INTO games (id) VALUES (1)','UPDATE game_formats SET is_active=0','DELETE FROM college_time_slots'):
            with self.assertRaises(RuntimeError):browser.sql_scope(None,None,sql,None,None,False)

    def test_scoped_operational_tables_and_cleanup_sql_permitted(self):
        for sql in ('UPDATE users SET is_active=0 WHERE id=%s','INSERT INTO notifications (id) VALUES (%s)',
                    'DELETE FROM restriction_states WHERE user_id IN (%s)','DELETE FROM penalty_waivers WHERE requested_by IN (%s)'):
            browser.sql_scope(None,None,sql,None,None,False)
        from app.models.notifications import NotificationDelivery
        self.assertIn(NotificationDelivery.__tablename__,browser.TABLES)

    def allowed(self,method,path,body=None,accounts=None):
        async def json():return body
        request=SimpleNamespace(method=method,url=SimpleNamespace(path='/api/v1'+path),json=json)
        # Pure policy coroutine awaits only this immediate JSON stub. Driving it
        # directly avoids Windows event-loop self-pipe sockets in offline checks.
        operation=browser.allowed_request(request,accounts=accounts)
        try:operation.send(None)
        except StopIteration as result:return result.value
        finally:operation.close()
        self.fail('Policy unexpectedly required external async work.')

    def test_policy_unpause_is_never_in_browser_scope(self):
        for body in ({},{'registration_enabled':True,'lobby_creation_enabled':False},
                     {'registration_enabled':False,'lobby_creation_enabled':True},
                     {'registration_enabled':0,'lobby_creation_enabled':False}):
            self.assertFalse(self.allowed('PUT','/admin/settings',body))
        self.assertTrue(self.allowed('PUT','/admin/settings',{'registration_enabled':False,'lobby_creation_enabled':False}))

    def test_lobby_registration_email_and_timetable_actions_denied(self):
        for method,path in (('POST','/games'),('GET','/games/slots'),('POST','/auth/register'),
                            ('POST','/auth/resend-verification'),('POST','/auth/verify-email'),('POST','/penalty-waivers')):
            self.assertFalse(self.allowed(method,path))

    def test_login_admin_and_inbox_actions_scoped(self):
        ident='00000000-0000-0000-0000-000000000001'
        self.assertTrue(self.allowed('POST','/auth/login'))
        self.assertTrue(self.allowed('PATCH','/notifications/'+ident+'/read'))
        self.assertFalse(self.allowed('PATCH','/admin/users/'+ident+'/access'))
        self.assertTrue(self.allowed('PATCH','/admin/users/'+ident+'/access',
            {'role':'SPORTS_COORDINATOR','is_active':True},{'student_01':{'id':ident}}))
        self.assertFalse(self.allowed('DELETE','/admin/users/'+ident))

    def test_worker_launch_is_prohibited(self):
        with self.assertRaises(RuntimeError):browser.worker_guard('subprocess.Popen',('python',['python','-m','app.worker']))

    def test_bootstrap_staff_admin_promotion_and_unallocated_targets_denied(self):
        ident='00000000-0000-0000-0000-000000000001';path='/admin/users/'+ident+'/access'
        self.assertFalse(self.allowed('PATCH',path,{'role':'STUDENT','is_active':False},{'admin':{'id':ident}}))
        self.assertFalse(self.allowed('PATCH',path,{'role':'ADMINISTRATOR','is_active':True},{'student_01':{'id':ident}}))
        self.assertFalse(self.allowed('PATCH',path,{'role':'STUDENT','is_active':0},{'student_01':{'id':ident}}))


if __name__=='__main__':unittest.main()

"""Offline synthetic-engine scope checks; no real readiness grant or DB setup."""
import ast
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import socket
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from app.services import deployment_scope as scope
from ops.prepare_inspection_patch import proposed_sources

ROOT=Path(__file__).resolve().parents[1]


class FakeEngine:
    dialect=SimpleNamespace(name='mysql')


class DormantDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.net=patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden'))
        self.net.start();self.addCleanup(self.net.stop)
        self.engine=FakeEngine()
        self.inspect=patch.object(scope,'_inspect_database')
        self.inspector=self.inspect.start();self.addCleanup(self.inspect.stop)

    def startup(self,engine=None,capabilities=None):
        return scope.startup_evidence(engine or self.engine,capabilities=capabilities or scope.PROPOSED_INSPECTION_CAPABILITIES)

    def request(self,method,path,engine=None):
        return scope.inspect_http_scope(engine or self.engine,method=method,route_template='/api/v1'+path,api_prefix='/api/v1')

    def test_import_and_default_do_not_approve_or_inspect(self):
        self.assertEqual(scope.SOURCE_APPROVED_CAPABILITIES,frozenset())
        with self.assertRaises(scope.DeploymentUnavailable):
            with scope.startup_evidence(self.engine):pass
        self.inspector.assert_not_called()
        with self.assertRaises(scope.DeploymentUnavailable):scope.require_capability(self.engine,scope.ADMIN_READ)

    def test_pending_startup_does_not_grant_scope(self):
        def inspect(_):
            with self.assertRaises(scope.DeploymentUnavailable):scope.require_capability(self.engine,scope.POLICY)
        self.inspector.side_effect=inspect
        with self.startup():scope.require_capability(self.engine,scope.POLICY)

    def test_startup_failure_cannot_leave_readiness(self):
        self.inspector.side_effect=RuntimeError('Synthetic readiness failure')
        with self.assertRaises(RuntimeError):
            with self.startup():pass
        with self.assertRaises(scope.DeploymentUnavailable):scope.require_capability(self.engine,scope.POLICY)

    def test_shutdown_revokes_even_on_error(self):
        with self.assertRaises(ValueError):
            with self.startup():
                scope.require_capability(self.engine,scope.ADMIN_READ)
                raise ValueError('Synthetic request failure')
        with self.assertRaises(scope.DeploymentUnavailable):scope.require_capability(self.engine,scope.ADMIN_READ)

    def test_another_engine_cannot_use_evidence(self):
        with self.startup():
            with self.assertRaises(scope.DeploymentUnavailable):scope.require_capability(FakeEngine(),scope.ADMIN_READ)

    def test_connection_normalizes_to_exact_engine(self):
        with self.startup():scope.require_capability(SimpleNamespace(engine=self.engine),scope.ADMIN_READ)

    def test_forked_pid_cannot_reuse_evidence(self):
        pid=os.getpid()
        with self.startup(),patch.object(scope.os,'getpid',return_value=pid+1):
            with self.assertRaises(scope.DeploymentUnavailable):scope.require_capability(self.engine,scope.ADMIN_READ)

    def test_duplicate_lifespan_cannot_remove_first_owner(self):
        with self.startup():
            with self.assertRaises(scope.DeploymentUnavailable):
                with self.startup():pass
            scope.require_capability(self.engine,scope.ADMIN_READ)

    def test_concurrent_lifespan_has_one_owner(self):
        entered,release=Event(),Event()
        def owner():
            with self.startup():
                entered.set()
                if not release.wait(5):raise RuntimeError('Synthetic synchronization timeout')
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(owner)
            try:
                self.assertTrue(entered.wait(5))
                with self.assertRaises(scope.DeploymentUnavailable):
                    with self.startup():pass
            finally:release.set()
            future.result(timeout=5)

    def test_unknown_or_mutation_capability_never_granted(self):
        with self.assertRaises(scope.DeploymentUnavailable):
            with scope.startup_evidence(self.engine,capabilities={'admin.write'}):pass
        with self.startup():
            with self.assertRaises(scope.DeploymentUnavailable):scope.require_capability(self.engine,'admin.write')

    def test_scope_does_not_execute_sql_or_start_transaction(self):
        self.engine.connect=lambda:(_ for _ in ()).throw(AssertionError('Guard attempted connection'))
        with self.startup():
            scope.require_capability(self.engine,scope.ADMIN_READ)
            self.request('GET','/admin/settings')

    def test_exact_safe_gets_and_login_admitted(self):
        with self.startup():
            for route in scope.SAFE_GET_ROUTES:self.request('GET',route)
            self.request('POST','/auth/login')

    def test_registration_and_creation_remain_paused(self):
        with self.startup():
            for path in ('/auth/register','/games'):
                with self.assertRaises(scope.DeploymentUnavailable) as caught:self.request('POST',path)
                self.assertIn('paused',str(caught.exception))

    def test_get_maintenance_routes_are_denied(self):
        with self.startup():
            for path in ('/games/slots','/restrictions/me','/penalty-waivers','/attendance','/unknown'):
                with self.assertRaises(scope.DeploymentUnavailable):self.request('GET',path)

    def test_mutations_denied_including_resend_and_verify(self):
        with self.startup():
            for method,path in (('PUT','/admin/settings'),('PATCH','/admin/users/{user_id}'),
                ('PATCH','/notifications/{notification_id}/read'),('DELETE','/games/{game_id}/participants/me'),
                ('POST','/auth/resend-verification'),('POST','/auth/verify-email'),('POST','/penalty-waivers')):
                with self.assertRaises(scope.DeploymentUnavailable):self.request(method,path)

    def test_prefix_and_engine_scoping_cannot_be_spoofed(self):
        with self.startup():
            with self.assertRaises(scope.DeploymentUnavailable):scope.inspect_http_scope(self.engine,method='GET',route_template='/other/admin/settings',api_prefix='/api/v1')

    def test_nested_route_templates_normalize_only_against_real_path(self):
        self.assertEqual(scope.normalized_route_template('/auth/login','/api/v1/auth/login','/api/v1'),'/api/v1/auth/login')
        self.assertEqual(scope.normalized_route_template('/api/v1/auth/me','/api/v1/auth/me','/api/v1'),'/api/v1/auth/me')
        self.assertEqual(scope.normalized_route_template('/games/{game_id}','/api/v1/games/synthetic-id','/api/v1'),'/api/v1/games/{game_id}')
        for template,path in (('/auth/login','/other/auth/login'),('/auth/login','/api/v1/admin/settings'),('','/api/v1/auth/login'),('/auth/login','/api/v10/auth/login')):
            with self.assertRaises(scope.DeploymentUnavailable):scope.normalized_route_template(template,path,'/api/v1')

    def test_review_patch_has_readonly_sessions_and_separate_management_guard(self):
        proposed=proposed_sources()
        for source in proposed.values():ast.parse(source)
        self.assertIn('SET SESSION TRANSACTION READ ONLY',proposed['app/db/session.py'])
        self.assertIn('self.require_management_activation()',proposed['app/services/administration.py'])
        self.assertNotIn('except AdminActivationPending',proposed['app/services/university_policy.py'])
        self.assertIn('Depends(require_inspection_scope)',proposed['app/api/v1/router.py'])
        self.assertIn('lifespan=inspection_lifespan(engine)',proposed['app/main.py'])

    def test_startup_sql_guard_rejects_mutations_locks_and_side_effects(self):
        for sql in ('SELECT 1','SHOW TABLES','DESCRIBE alembic_version','START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY'):
            scope._guard_startup_reads(None,None,sql,None,None,None)
        for sql in ('UPDATE users SET is_active=0','DELETE FROM users','SELECT * FROM users FOR UPDATE',
                    'SELECT * FROM users LOCK IN SHARE MODE',"SELECT GET_LOCK('x',0)","SELECT 1 INTO OUTFILE 'x'",'SELECT SLEEP(1)','SELECT 1; DROP TABLE users'):
            with self.assertRaises(scope.DeploymentUnavailable):scope._guard_startup_reads(None,None,sql,None,None,None)

    def test_prospective_router_blocks_before_db_dependency(self):
        # Compile only review strings in an isolated module namespace. Current
        # runtime files are untouched; no real evidence or SQL can be acquired.
        self.net.stop()  # Windows asyncio requires its internal loopback socketpair.
        import sys
        from types import ModuleType
        from sqlalchemy.engine import Engine
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.db.session import get_db
        proposed=proposed_sources()
        dependency=ModuleType('app.api.deployment')
        exec(compile(proposed['app/api/deployment.py'],'<review-only dependency>','exec'),dependency.__dict__)
        dependency.engine=self.engine
        with patch.dict(sys.modules,{'app.api.deployment':dependency}):
            namespace={'__name__':'review_only_api_router'}
            exec(compile(proposed['app/api/v1/router.py'],'<review-only router>','exec'),namespace)
        calls=[]
        def forbidden_db():
            calls.append('db_requested')
            raise AssertionError('Denied route reached its DB dependency')
            yield
        app=FastAPI();app.include_router(namespace['api_router'],prefix='/api/v1')
        app.dependency_overrides[get_db]=forbidden_db
        with patch.object(Engine,'connect',side_effect=AssertionError('All databases forbidden')),self.startup(),TestClient(app,raise_server_exceptions=False) as client:
            for method,path in (('GET','/games/slots'),('GET','/restrictions/me'),('PUT','/admin/settings'),
                ('POST','/auth/register'),('POST','/auth/resend-verification'),('POST','/auth/verify-email'),
                ('PATCH','/notifications/00000000-0000-4000-8000-000000000000/read')):
                self.assertEqual(client.request(method,'/api/v1'+path,json={}).status_code,503)
            self.assertFalse(calls)

    def test_live_sources_not_wired_or_modified_by_generator(self):
        self.assertNotIn('deployment_scope',(ROOT/'app/main.py').read_text(encoding='utf-8'))
        self.assertNotIn('require_inspection_scope',(ROOT/'app/api/v1/router.py').read_text(encoding='utf-8'))
        self.assertFalse((ROOT/'app/api/deployment.py').exists())
        for name in ('restrictions','attendance','administration'):
            tree=ast.parse((ROOT/'app/services'/f'{name}.py').read_text(encoding='utf-8-sig'))
            guard=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='require_activation')
            self.assertEqual(len(guard.body),1);self.assertIsInstance(guard.body[0],ast.Raise)


if __name__=='__main__':unittest.main()

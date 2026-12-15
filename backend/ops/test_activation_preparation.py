"""Offline setup/readiness safety checks; no pytest fixtures or database setup."""
import ast
import copy
import io
import json
from pathlib import Path
import socket
import unittest
from unittest.mock import patch

from pydantic import ValidationError
from ops.setup_plan import SetupProposal,main
from app.services.activation_readiness import inspect_activation_prerequisites


def proposal():
    return dict(version=1,reason='Approved demo setup proposal',staff=[
        dict(full_name='Admin Example',email='admin@example.com',role='ADMINISTRATOR'),
        dict(full_name='Coordinator Example',email='coordinator@example.com',role='SPORTS_COORDINATOR')],
        campus=dict(campus_name='Example Campus',announcement='',registration_enabled=False,lobby_creation_enabled=False),
        sports=[dict(name='Example Sport',category='INDOOR',formats=[dict(name='Example Format',min_players=2,max_players=4)])])


class FakeConnection:
    class dialect:name='mysql'
    def __init__(self,values):self.values=iter(values);self.queries=[]
    def scalar(self,query):
        sql=str(query)
        if not sql.startswith('SELECT '):raise AssertionError('Readiness attempted a mutation')
        self.queries.append(sql)
        return next(self.values)


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.network=patch.object(socket.socket,'connect',side_effect=AssertionError('Network prohibited'))
        self.network.start();self.addCleanup(self.network.stop)

    def test_complete_paused_proposal_is_preview_only(self):
        result=SetupProposal.model_validate(proposal()).review_summary()
        self.assertEqual(result['database_writes'],0)
        self.assertFalse(result['activation']);self.assertFalse(result['registration_enabled'])
        self.assertNotIn('admin@example.com',json.dumps(result))

    def test_passwords_and_verification_override_are_rejected(self):
        for field,value in [('password','never-print-this-secret'),('password_hash','secret-hash'),('is_email_verified',True)]:
            value_plan=proposal();value_plan['staff'][0][field]=value
            with self.assertRaises(ValidationError):SetupProposal.model_validate(value_plan)

    def test_existing_student_promotion_not_in_proposal_contract(self):
        p=proposal();p['staff'][0]['existing_user_id']='some-user'
        with self.assertRaises(ValidationError):SetupProposal.model_validate(p)
        p=proposal();p['staff'][0]['role']='STUDENT'
        with self.assertRaises(ValidationError):SetupProposal.model_validate(p)

    def test_distinct_staff_and_both_roles_required(self):
        for same_email in (True,False):
            p=proposal()
            if same_email:p['staff'][1]['email']='ADMIN@example.com'
            else:p['staff'][1]['role']='ADMINISTRATOR'
            with self.assertRaises(ValidationError):SetupProposal.model_validate(p)

    def test_catalog_limits_and_strict_types(self):
        for low,high in ((0,4),(4,2),(True,4),(2,'4')):
            p=proposal();p['sports'][0]['formats'][0].update(min_players=low,max_players=high)
            with self.assertRaises(ValidationError):SetupProposal.model_validate(p)

    def test_accent_and_case_duplicate_names_rejected(self):
        p=proposal();p['sports'].append(copy.deepcopy(p['sports'][0]));p['sports'][1]['name']='ÉXAMPLE SPORT'
        with self.assertRaises(ValidationError):SetupProposal.model_validate(p)
        p=proposal();p['sports'][0]['formats'].append(dict(name='EXAMPLE FORMAT',min_players=2,max_players=4))
        with self.assertRaises(ValidationError):SetupProposal.model_validate(p)

    def test_no_venues_or_coerced_policy_switches(self):
        p=proposal();p['sports'][0]['venue_description']='Unapproved venue'
        with self.assertRaises(ValidationError):SetupProposal.model_validate(p)
        p=proposal();p['campus']['registration_enabled']='true'
        with self.assertRaises(ValidationError):SetupProposal.model_validate(p)

    def test_template_deliberately_blocks_incomplete_setup(self):
        path=Path(__file__).with_name('initial-setup.example.json')
        with self.assertRaises(ValidationError):SetupProposal.model_validate_json(path.read_text(encoding='utf-8'))

    def test_cli_validation_error_never_echoes_secrets(self):
        p=proposal();p['staff'][0]['password']='never-print-this-secret'
        output=io.StringIO()
        with patch('sys.argv',['preview','--plan','synthetic.json']),patch.object(Path,'read_text',return_value=json.dumps(p)),patch('sys.stdout',output):
            self.assertEqual(main(),2)
        self.assertNotIn('never-print-this-secret',output.getvalue())
        self.assertNotIn('admin@example.com',output.getvalue())

    def test_no_readiness_queries_in_write_session(self):
        connection=FakeConnection([0])
        with self.assertRaises(RuntimeError):inspect_activation_prerequisites(connection,schema_validator=lambda _:None)
        self.assertEqual(len(connection.queries),1)

    def test_schema_failure_is_not_treated_as_ready(self):
        def broken(_):raise RuntimeError('Schema mismatch')
        connection=FakeConnection([1])
        with self.assertRaises(RuntimeError):inspect_activation_prerequisites(connection,schema_validator=broken)
        self.assertEqual(len(connection.queries),1)

    def test_missing_initialization_blocks_without_writes(self):
        result=inspect_activation_prerequisites(FakeConnection([1,0,0,0,0,0,0,0]),schema_validator=lambda _:None)
        self.assertFalse(result.ready)
        self.assertEqual(len(result.blockers),4)

    def test_ready_with_initialized_paused_settings_no_activation(self):
        result=inspect_activation_prerequisites(FakeConnection([1,1,1,1,1,0,0,0]),schema_validator=lambda _:None)
        self.assertTrue(result.ready)
        self.assertFalse(hasattr(result,'activate'))

    def test_legacy_review_prevents_activation_recommendation(self):
        result=inspect_activation_prerequisites(FakeConnection([1,1,1,1,1,1,1,1]),schema_validator=lambda _:None)
        self.assertFalse(result.ready)
        self.assertEqual(len(result.blockers),3)

    def test_current_runtime_gates_and_startup_unchanged(self):
        root=Path(__file__).resolve().parents[1]
        for name in ('restrictions','attendance','administration'):
            tree=ast.parse((root/'app/services'/f'{name}.py').read_text(encoding='utf-8-sig'))
            gate=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='require_activation')
            self.assertTrue(any(isinstance(n,ast.Raise) for n in gate.body))
        self.assertNotIn('activation_readiness',(root/'app/main.py').read_text(encoding='utf-8'))


if __name__=='__main__':unittest.main()

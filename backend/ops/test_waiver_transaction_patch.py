"""Offline unit simulations only: no database, worker or successful readiness claim."""
import io
from pathlib import Path
import socket
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from sqlalchemy.exc import IntegrityError,OperationalError
from ops.test_sports_patch import modules


def duplicate(key='penalty_waivers.penalty_id',code=1062):
    return IntegrityError('SECRET_SQL',{'secret':'SECRET_PARAMETER'},Exception(code,"Duplicate entry 'SECRET_VALUE' for key '"+key+"'"))


class WaiverPatchTests(unittest.TestCase):
    def setUp(self):
        guard=patch.object(socket.socket,'connect',side_effect=AssertionError('Offline only'))
        guard.start();self.addCleanup(guard.stop)
        self.context=modules();mods=self.context.__enter__();self.addCleanup(self.context.__exit__,None,None,None)
        self.mod=mods['app.services.restrictions']

    def test_known_mysql_constraint_only(self):
        for key in ('penalty_id','penalty_waivers.penalty_id'):
            self.assertTrue(self.mod.duplicate_waiver_constraint(duplicate(key)))
        for key in ('PRIMARY','other.penalty_id','uq_unrelated','secret_penalty_id'):
            self.assertFalse(self.mod.duplicate_waiver_constraint(duplicate(key)))
        self.assertFalse(self.mod.duplicate_waiver_constraint(duplicate(code=1452)))
        self.assertFalse(self.mod.duplicate_waiver_constraint(duplicate(code=1213)))

    def test_other_driver_and_sqlite_errors_never_become_duplicate_conflict(self):
        self.assertFalse(self.mod.duplicate_waiver_constraint(IntegrityError('',{},Exception('UNIQUE constraint failed: penalty_waivers.penalty_id'))))
        self.assertFalse(self.mod.duplicate_waiver_constraint(OperationalError('',{},Exception(1062,"for key 'penalty_id'"))))

    def test_diagnostics_exclude_sql_values_and_driver_text(self):
        with self.assertLogs(self.mod.__name__,level='WARNING') as logs:
            self.mod.record_waiver_database_error('request',duplicate())
        row=self.mod.waiver_diagnostics()
        self.assertEqual(row,[{'operation':'request','exception_type':'IntegrityError','mysql_code':1062}])
        self.assertNotIn('SECRET',repr(row)+repr(logs.output))

    def test_diagnostics_bounded_and_allowlisted(self):
        with patch('logging.Logger.warning'):
            for _ in range(40):self.mod.record_waiver_database_error('SECRET',OperationalError('',{},Exception('SECRET_CODE')))
        rows=self.mod.waiver_diagnostics();self.assertEqual(len(rows),32)
        self.assertEqual(rows[0],dict(operation='unknown',exception_type='DBAPIError',mysql_code=None))

    def test_denied_source_guard_has_no_transaction_effects(self):
        db=Mock();service=self.mod.RestrictionService(db)
        with self.assertRaises(self.mod.RestrictionUnavailable):service.request_waiver(actor_id='actor',penalty_id='penalty',reason='Reason')
        db.rollback.assert_not_called();db.scalar.assert_not_called();db.commit.assert_not_called()

    def test_request_fresh_transaction_before_user_lock_and_current_waiver_read(self):
        db=Mock();events=[];db.rollback.side_effect=lambda:events.append('rollback')
        actor=SimpleNamespace(role=self.mod.UserRole.STUDENT,is_active=True,is_email_verified=True)
        db.get.return_value=SimpleNamespace(id='penalty',user_id='actor',points_delta=1)
        db.scalar.return_value=object() # Existing request must conflict, no insert.
        def user(*args,**kwargs):events.append('user_lock');return actor
        service=self.mod.RestrictionService(db)
        with patch.object(service,'require_activation',side_effect=lambda:events.append('guard')),patch.object(self.mod.UserRepository,'get_by_id',side_effect=user):
            with self.assertRaises(self.mod.WaiverConflict):service.request_waiver(actor_id='actor',penalty_id='penalty',reason='Reason')
        self.assertEqual(events[:3],['guard','rollback','user_lock'])
        statement=db.scalar.call_args.args[0]
        self.assertIsNotNone(statement._for_update_arg)
        self.assertTrue(statement.get_execution_options()['populate_existing'])
        db.add.assert_not_called();db.commit.assert_not_called()

    def test_request_known_duplicate_rolls_back_then_conflicts(self):
        db=Mock();service=self.mod.RestrictionService(db)
        with patch.object(service,'require_activation'),patch.object(self.mod.UserRepository,'get_by_id',side_effect=duplicate()),patch('logging.Logger.warning'):
            with self.assertRaises(self.mod.WaiverConflict):service.request_waiver(actor_id='actor',penalty_id='penalty',reason='Reason')
        self.assertEqual(db.rollback.call_count,2);db.commit.assert_not_called()
        self.assertEqual(self.mod.waiver_diagnostics()[0]['mysql_code'],1062)

    def test_unrelated_integrity_and_deadlock_errors_remain_errors(self):
        for exc in (duplicate('PRIMARY'),duplicate(code=1452),OperationalError('',{},Exception(1213,'SECRET'))):
            db=Mock();service=self.mod.RestrictionService(db)
            with patch.object(service,'require_activation'),patch.object(self.mod.UserRepository,'get_by_id',side_effect=exc),patch('logging.Logger.warning'):
                with self.assertRaises(type(exc)):service.request_waiver(actor_id='actor',penalty_id='penalty',reason='Reason')
            self.assertEqual(db.rollback.call_count,2);db.commit.assert_not_called()

    def test_review_refreshes_auth_snapshot_before_target_discovery(self):
        db=Mock();events=[];db.rollback.side_effect=lambda:events.append('rollback')
        def target(*args):events.append('target_read');return None
        db.scalar.side_effect=target;service=self.mod.RestrictionService(db)
        with patch.object(service,'require_activation',side_effect=lambda:events.append('guard')):
            with self.assertRaises(self.mod.WaiverConflict):service.review_waiver(actor_id='coordinator',waiver_id='missing',approve=True,reason='Reason')
        self.assertEqual(events[:3],['guard','rollback','target_read']);db.commit.assert_not_called()

    def test_review_missing_locked_waiver_is_conflict_not_attribute_error(self):
        db=Mock();db.scalar.side_effect=['target',None]
        actor=SimpleNamespace(role=self.mod.UserRole.SPORTS_COORDINATOR,is_active=True,is_email_verified=True)
        service=self.mod.RestrictionService(db)
        with patch.object(service,'require_activation'),patch.object(self.mod.UserRepository,'lock_many_by_id',return_value={'coordinator':actor}):
            with self.assertRaises(self.mod.WaiverConflict):service.review_waiver(actor_id='coordinator',waiver_id='missing',approve=True,reason='Reason')
        db.commit.assert_not_called();self.assertEqual(db.rollback.call_count,2)

    def test_review_database_error_reports_code_and_rolls_back(self):
        db=Mock();db.scalar.side_effect=OperationalError('',{},Exception(1213,'SECRET'))
        service=self.mod.RestrictionService(db)
        with patch.object(service,'require_activation'),patch('logging.Logger.warning'):
            with self.assertRaises(OperationalError):service.review_waiver(actor_id='actor',waiver_id='waiver',approve=True,reason='Reason')
        self.assertEqual(db.rollback.call_count,2)
        self.assertEqual(self.mod.waiver_diagnostics()[0]['operation'],'review')


if __name__=='__main__':unittest.main()

"""Guarded subprocess entry for collection and approved regression only."""
import json
import os
from pathlib import Path
import smtplib
import sys

from sqlalchemy import event
from sqlalchemy.engine import Engine


def blocked_email(*args, **kwargs):
    raise smtplib.SMTPException('External SMTP is blocked in final acceptance')


smtplib.SMTP = smtplib.SMTP_SSL = blocked_email
phase = sys.argv[1]
NO_WORKERS = os.environ.get('FINAL_REGRESSION_NO_WORKERS') == 'YES'
WORKER_EXCLUSIONS = (
    'tests/test_worker_mysql.py',
    'tests/test_worker_api_mysql.py',
    'tests/test_supervised_worker_mysql.py',
)


def worker_subprocess_guard(event_name, args):
    if event_name != 'subprocess.Popen':
        return
    command = args[1]
    parts = command if isinstance(command, (list, tuple)) else [command]
    value = ' '.join(str(part) for part in parts).lower().replace('\\', '/')
    if any(name in value for name in ('app.worker', 'app/worker', 'supervised_worker_harness',
                                      'app.supervisor', 'app/supervisor')):
        raise RuntimeError('Worker/supervisor subprocesses are forbidden in this profile')


if NO_WORKERS:
    sys.addaudithook(worker_subprocess_guard)
assert phase in ('collect', 'isolated', 'mysql')
if phase != 'collect':
    assert os.environ.get('FINAL_REGRESSION_WRITE_APPROVED') == 'YES', 'Owner-approved writes required'


@event.listens_for(Engine, 'do_connect')
def guarded_connection(dialect, connection_record, args, kwargs):
    if phase == 'collect':
        raise RuntimeError('Collection must not connect to any database')
    if dialect.name == 'sqlite' and phase == 'isolated':
        return  # Approved per-test temporary/in-memory SQLite only.
    if phase != 'mysql' or dialect.name != 'mysql' or (kwargs.get('database') or kwargs.get('db')) != 'unisport_ai_test':
        raise RuntimeError('Regression attempted a database outside its approved phase/target')


@event.listens_for(Engine, 'before_cursor_execute')
def no_mysql_schema_changes(connection, cursor, statement, parameters, context, executemany):
    if connection.dialect.name == 'mysql' and statement.lstrip().split(None, 1)[0].upper() in {
        'CREATE', 'ALTER', 'DROP', 'TRUNCATE', 'RENAME', 'GRANT', 'REVOKE'}:
        raise RuntimeError('MySQL schema or permission changes are forbidden')


class Report:
    def __init__(self):
        self.items = []
        self.passed = self.failed = self.skipped = self.errors = 0
    def pytest_collection_finish(self, session):
        self.items = [dict(node=item.nodeid, integration=bool(item.get_closest_marker('integration'))) for item in session.items]
    def pytest_runtest_logreport(self, report):
        if report.skipped:
            self.skipped += 1
        elif report.failed:
            if report.when == 'call':
                self.failed += 1
            else:
                self.errors += 1
        elif report.when == 'call' and report.passed:
            self.passed += 1
    def pytest_sessionfinish(self, session, exitstatus):
        path = Path(os.environ['FINAL_REGRESSION_REPORT'])
        path.write_text(json.dumps(dict(items=self.items, passed=self.passed, failed=self.failed,
            skipped=self.skipped, errors=self.errors, exit_code=int(exitstatus))), encoding='utf8')


if __name__ == '__main__':
    import pytest
    report = Report()
    args = ['tests', '--ignore=tests/test_sports_catalog_mysql.py', '-q', '--tb=short', '--show-capture=no', '--maxfail=1', '-p', 'no:cacheprovider']
    if NO_WORKERS:
        args += ['--ignore=' + name for name in WORKER_EXCLUSIONS]
    if phase == 'collect':
        args += ['--collect-only']
    else:
        args += ['-m', 'integration' if phase == 'mysql' else 'not integration']
    raise SystemExit(pytest.main(args, plugins=[report]))

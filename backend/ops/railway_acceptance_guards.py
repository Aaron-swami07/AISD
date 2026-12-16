"""Test-only guard preparation. Import and configuration checks never connect.

Every acceptance process, including runtime and its API/worker children, must
install these guards BEFORE importing app settings or creating an engine.
"""
import os
import re


def approved_config(environ):
    for key in ('RAILWAY_ACCEPTANCE_WRITES_APPROVED', 'RAILWAY_ACCEPTANCE_WORKERS_APPROVED',
                'RAILWAY_ACCEPTANCE_TEST_EXCLUSIVE'):
        if environ.get(key) != 'YES':
            raise RuntimeError('Explicit test-write, worker and exclusivity approval required.')
    config = {key: environ.get('TEST_DB_' + key) for key in ('HOST', 'PORT', 'NAME', 'USER', 'PASSWORD')}
    if not all(config.values()) or config['NAME'] != 'unisport_ai_test':
        raise RuntimeError('Complete explicit dedicated test configuration required.')
    if not 1 <= int(config['PORT']) <= 65535:
        raise RuntimeError('Invalid test port.')
    return config


def connection_guard(config):
    def guard(_dialect, _record, _args, params):
        actual = (params.get('host'), int(params.get('port', 3306)),
                  params.get('database') or params.get('db'), params.get('user'))
        expected = (config['HOST'], int(config['PORT']), 'unisport_ai_test', config['USER'])
        if actual != expected:
            raise RuntimeError('Non-test database connection forbidden.')
    return guard


def sql_guard(_conn, _cursor, statement, _params, _context, _many):
    # Comments/stacked commands fail closed rather than trying to parse arbitrary SQL.
    sql = statement.strip()
    if ';' in sql or re.search(r'/\*|--|#|`?unisport_ai`?\s*\.', sql, re.I):
        raise RuntimeError('Ambiguous or cross-application SQL forbidden.')
    if not re.match(r'^(SELECT|SHOW|DESCRIBE|SET|START|INSERT|UPDATE|DELETE|SAVEPOINT|RELEASE|ROLLBACK)\b', sql, re.I):
        raise RuntimeError('Schema/permission or unrecognized SQL forbidden.')
    if re.search(r'\b(INTO\s+(OUTFILE|DUMPFILE)|LOAD_FILE|GET_LOCK|RELEASE_LOCK|SLEEP|BENCHMARK)\b', sql, re.I):
        raise RuntimeError('SQL side-effect function forbidden.')


def install():
    """Call only in an approved isolated acceptance process. Never application startup."""
    config = approved_config(os.environ)
    import smtplib
    from sqlalchemy import event
    from sqlalchemy.engine import Engine
    def blocked(*_args, **_kwargs):
        raise RuntimeError('External email forbidden in Railway acceptance.')
    smtplib.SMTP = smtplib.SMTP_SSL = blocked
    event.listen(Engine, 'do_connect', connection_guard(config))
    event.listen(Engine, 'before_cursor_execute', sql_guard)
    for key, value in config.items():
        os.environ['DB_' + key] = str(value)
    return config

"""Prepare/count or run an explicitly approved final regression. Never migrates.

--collect-only never connects. --preflight-only performs test SELECT/reflection.
--run requires FINAL_REGRESSION_WRITE_APPROVED=YES and exclusive test availability.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT/'.venv/final-regression-report.json'


def child(phase, env):
    child_env = env.copy()
    if phase == 'isolated':
        # dotenv settings copied by the parent must not become environment
        # overrides for Settings(_env_file=None) default-validation tests.
        from app.core.config import Settings
        for key in Settings.model_fields:
            child_env.pop(key, None)
    child_env.update(DEBUG='false', FINAL_REGRESSION_REPORT=str(REPORT),
        DB_HOST='127.0.0.1', DB_PORT='1', DB_NAME='unisport_ai',
        DB_USER='disabled_for_acceptance', DB_PASSWORD='disabled_for_acceptance')
    # Application database credentials are disabled; the child also blocks all
    # connections except its approved target and blocks both SMTP constructors.
    REPORT.unlink(missing_ok=True)
    result = subprocess.run([sys.executable, '-B', '-m', 'tests.final_regression_child', phase],
        cwd=ROOT, env=child_env, capture_output=True, text=True)
    if not REPORT.exists():
        raise RuntimeError('Regression child failed before writing its status report; no stale result will be used')
    data = json.loads(REPORT.read_text(encoding='utf8'))
    if result.returncode:
        # No locals, captured application logs or environment dumps are requested.
        print(result.stdout[-16000:], flush=True)
        print(result.stderr[-2000:], flush=True)
    return result.returncode, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--collect-only', action='store_true')
    mode.add_argument('--preflight-only', action='store_true')
    mode.add_argument('--run', action='store_true')
    parser.add_argument('--no-workers', action='store_true',
        help='Exclude worker MySQL suites and forbid worker/supervisor subprocesses.')
    args = parser.parse_args()
    if args.no_workers:
        os.environ['FINAL_REGRESSION_NO_WORKERS'] = 'YES'
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    if args.collect_only:
        code, data = child('collect', os.environ.copy())
        assert code == 0
        mysql = sum(item['integration'] for item in data['items'])
        print(f"Collected without connections or fixtures: {len(data['items'])-mysql} isolated and {mysql} MySQL tests. Four catalog DDL tests excluded. No-workers profile: {args.no_workers}.")
        return 0
    if args.run:
        assert os.environ.get('FINAL_REGRESSION_WRITE_APPROVED') == 'YES', 'Explicit owner approval required before test writes'
    from dotenv import load_dotenv
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.engine import URL
    from tests.acceptance_schema import verify_test_schema
    load_dotenv(ROOT/'.env', override=False)
    assert os.environ.get('TEST_DB_NAME') == 'unisport_ai_test'
    config = {key: os.environ['TEST_DB_'+key] for key in ('HOST', 'PORT', 'NAME', 'USER', 'PASSWORD')}
    assert all(config.values())
    engine = create_engine(URL.create('mysql+pymysql', host=config['HOST'], port=int(config['PORT']),
        database=config['NAME'], username=config['USER'], password=config['PASSWORD']), echo=False, connect_args={'connect_timeout': 5})
    def snapshot():
        with engine.connect() as db:
            verify_test_schema(db)
            names = inspect(db).get_table_names()
            return {name: db.execute(text('SHOW CREATE TABLE `'+name+'`')).first()[1] for name in names}, {
                name: db.scalar(text('SELECT COUNT(*) FROM `'+name+'`')) for name in names}
    try:
        baseline = snapshot()
        assert all(count == 0 for name, count in baseline[1].items() if name != 'alembic_version'), 'Empty exclusive baseline required'
        print('Read-only preflight passed: unisport_ai_test, f80801000001, 31 tables, zero data rows, matching models.', flush=True)
        if args.preflight_only:
            return 0
        env = os.environ.copy()
        # No .env changes; all opt-ins live only in the approved child process.
        env.update(TEST_DB_ALLOW_SCHEMA_CHANGES='NO', TEST_DB_ALLOW_RECOVERY_WRITES='YES',
            TEST_DB_ALLOW_SUPERVISED_WRITES='NO' if args.no_workers else 'YES', ADMIN_MYSQL_WRITE_APPROVED='1', FRONTEND_ADMIN_WRITE_APPROVED='1',
            UNIVERSITY_POLICY_MYSQL_WRITE_APPROVED='1', STUDENT_COMMITMENTS_WRITE_APPROVED='1', WITNESS_MYSQL_WRITE_APPROVED='1',
            CROSS_SERVICE_MYSQL_WRITE_APPROVED='1', FINAL_DELIVERY_MYSQL_WRITE_APPROVED='1')
        for phase in ('isolated', 'mysql'):
            code, data = child(phase, env)
            assert snapshot() == baseline, f'{phase} phase changed schema/count baseline; investigate test-owned cleanup'
            print(f"{phase}: {data['passed']} passed, {data['failed']} failed, {data['errors']} errors, {data['skipped']} skipped; all 31 baselines restored.", flush=True)
            assert code == 0 and data['passed'] == len(data['items']) and data['skipped'] == data['failed'] == data['errors'] == 0, 'Regression did not pass completely'
        print('Approved combined regression completed; no MySQL migrations/schema changes, SMTP or application access.', flush=True)
        return 0
    finally:
        engine.dispose()


if __name__ == '__main__':
    raise SystemExit(main())

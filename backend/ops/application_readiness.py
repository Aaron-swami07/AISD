"""Owner-approved, aggregate-only application audit; no migrations or mutations.

Help/default invocation never connects. --application-read-only must be supplied
only after the project owner approves reading unisport_ai. Never imports the API,
worker, sessions, or Alembic env.py. Reports contain schema names and counts only.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
TARGET = 'unisport_ai'


def guard_statement(_conn, _cursor, statement, _params, _context, _many):
    sql = statement.strip()
    if sql == 'START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY':
        return
    if not re.match(r'^(SELECT|SHOW)\b', sql, re.I):
        raise RuntimeError('Read-only audit rejected a non-read statement.')
    if re.search(r';|\b(FOR\s+UPDATE|LOCK\s+IN\s+SHARE\s+MODE|INTO\s+(OUTFILE|DUMPFILE)|GET_LOCK|RELEASE_LOCK|SLEEP|BENCHMARK|LOAD_FILE)\b', sql, re.I):
        raise RuntimeError('Read-only audit rejected a statement with side effects.')


def audit(connection):
    from sqlalchemy import inspect, text
    from sqlalchemy.schema import CheckConstraint
    from alembic.autogenerate import compare_metadata
    from alembic.config import Config
    from alembic.migration import MigrationContext
    from alembic.script import ScriptDirectory
    from app.db.base import Base
    import app.models  # Register models only; no session or connection creation.

    if connection.scalar(text('SELECT DATABASE()')) != TARGET:
        raise RuntimeError('Application audit target mismatch.')
    if connection.scalar(text('SELECT @@session.transaction_read_only')) != 1:
        raise RuntimeError('Server must enforce a read-only session.')
    inspector = inspect(connection)
    quote = connection.dialect.identifier_preparer.quote
    names = set(inspector.get_table_names())
    expected = set(Base.metadata.tables) | {'alembic_version'}
    schemas = {}
    for name in sorted(names):
        schemas[name] = {
            'columns': [dict(name=c['name'], type=str(c['type']), nullable=c['nullable']) for c in inspector.get_columns(name)],
            'primary_key': inspector.get_pk_constraint(name),
            'foreign_keys': inspector.get_foreign_keys(name),
            'indexes': inspector.get_indexes(name),
            'unique_constraints': inspector.get_unique_constraints(name),
            'check_constraints': inspector.get_check_constraints(name),
        }
    columns = {name: {c['name'] for c in schema['columns']} for name, schema in schemas.items()}
    counts = {name: int(connection.scalar(text('SELECT COUNT(*) FROM ' + quote(name)))) for name in sorted(names)}
    config = Config()
    config.set_main_option('script_location', str(ROOT / 'alembic'))
    scripts = ScriptDirectory.from_config(config)
    revisions = list(connection.execute(text('SELECT version_num FROM alembic_version')).scalars()) if 'alembic_version' in names else []
    heads = list(scripts.get_heads())
    pending = None
    if len(revisions) == len(heads) == 1:
        try:
            pending = [r.revision for r in reversed(list(scripts.iterate_revisions(heads[0], revisions[0])))]
        except Exception:
            pending = None  # Unknown/divergent revision needs manual review.

    diffs = compare_metadata(MigrationContext.configure(connection, opts={'compare_type': True}), Base.metadata)
    diff_counts = Counter()
    def count_diff(item):
        if isinstance(item, list):
            for child in item:
                count_diff(child)
        else:
            diff_counts[item[0]] += 1
    for item in diffs:
        count_diff(item)
    structural = {}
    for name in sorted(names & set(Base.metadata.tables)):
        model = Base.metadata.tables[name]
        actual_checks = {c['name'] for c in schemas[name]['check_constraints']}
        model_checks = {c.name for c in model.constraints if isinstance(c, CheckConstraint) and c.name}
        expected_pk = [c.name for c in model.primary_key]
        structural[name] = {
            'missing_columns': sorted(set(model.columns.keys()) - columns[name]),
            'unexpected_columns': sorted(columns[name] - set(model.columns.keys())),
            'primary_key_matches': schemas[name]['primary_key']['constrained_columns'] == expected_pk,
            'missing_named_check_constraints': sorted(model_checks - actual_checks),
        }

    aggregates = {}
    def measure(label, required, query):
        if all(table in columns and set(fields) <= columns[table] for table, fields in required.items()):
            aggregates[label] = int(connection.scalar(text(query)))
        else:
            aggregates[label] = None

    measure('active_verified_administrators', {'users': ['role', 'is_active', 'is_email_verified']},
            "SELECT COUNT(*) FROM users WHERE role='ADMINISTRATOR' AND is_active=1 AND is_email_verified=1")
    measure('active_verified_coordinators', {'users': ['role', 'is_active', 'is_email_verified']},
            "SELECT COUNT(*) FROM users WHERE role='SPORTS_COORDINATOR' AND is_active=1 AND is_email_verified=1")
    measure('settings_singleton_rows', {'university_settings': ['id']}, 'SELECT COUNT(*) FROM university_settings WHERE id=1')
    measure('active_games', {'games': ['status']}, "SELECT COUNT(*) FROM games WHERE status IN ('CONFIRMED','IN_PROGRESS')")
    schedule = ['starting_slot_id', 'actual_end_at', 'extension_minutes', 'booked_slot_count']
    measure('legacy_games_without_slot_metadata', {'games': schedule},
            'SELECT COUNT(*) FROM games WHERE ' + ' AND '.join(f'{c} IS NULL' for c in schedule))
    measure('games_with_partial_slot_metadata', {'games': schedule},
            'SELECT COUNT(*) FROM games WHERE (' + ' OR '.join(f'{c} IS NULL' for c in schedule) + ') AND (' + ' OR '.join(f'{c} IS NOT NULL' for c in schedule) + ')')
    measure('active_games_without_authoritative_end', {'games': ['status', 'actual_end_at']},
            "SELECT COUNT(*) FROM games WHERE status IN ('CONFIRMED','IN_PROGRESS') AND actual_end_at IS NULL")
    measure('legacy_null_current_owner', {'games': ['current_owner_id']}, 'SELECT COUNT(*) FROM games WHERE current_owner_id IS NULL')
    measure('owners_above_two_active_games', {'games': ['creator_id', 'current_owner_id', 'status']},
            "SELECT COUNT(*) FROM (SELECT COALESCE(current_owner_id,creator_id) FROM games WHERE status IN ('CONFIRMED','IN_PROGRESS') GROUP BY COALESCE(current_owner_id,creator_id) HAVING COUNT(*)>2) owner_groups")
    measure('participants_without_participation_facts', {'game_participants': ['id'], 'game_participation_events': ['participant_id']},
            'SELECT COUNT(*) FROM game_participants p WHERE NOT EXISTS (SELECT 1 FROM game_participation_events e WHERE e.participant_id=p.id)')
    measure('penalty_users_missing_restriction_state', {'game_penalty_ledger': ['user_id'], 'restriction_states': ['user_id']},
            'SELECT COUNT(DISTINCT p.user_id) FROM game_penalty_ledger p LEFT JOIN restriction_states r ON r.user_id=p.user_id WHERE r.user_id IS NULL')
    measure('unreviewed_restriction_states', {'restriction_states': ['reviewed']}, 'SELECT COUNT(*) FROM restriction_states WHERE reviewed=0')
    measure('pending_or_inflight_email_jobs', {'notification_deliveries': ['status']},
            "SELECT COUNT(*) FROM notification_deliveries WHERE status IN ('PENDING','IN_FLIGHT')")

    orphans = {}
    for name, schema in schemas.items():
        for index, fk in enumerate(schema['foreign_keys']):
            parent = fk['referred_table']
            local, remote = fk['constrained_columns'], fk['referred_columns']
            if fk.get('referred_schema') not in (None, TARGET) or parent not in names or not local or not remote:
                continue
            joins = ' AND '.join(f'c.{quote(a)}=p.{quote(b)}' for a, b in zip(local, remote))
            valid = ' AND '.join(f'c.{quote(c)} IS NOT NULL' for c in local)
            query = f'SELECT COUNT(*) FROM {quote(name)} c LEFT JOIN {quote(parent)} p ON {joins} WHERE {valid} AND p.{quote(remote[0])} IS NULL'
            orphans[name + ':' + (fk['name'] or str(index))] = int(connection.scalar(text(query)))
    checks = list(connection.execute(text("SELECT TABLE_NAME, CONSTRAINT_NAME, ENFORCED FROM information_schema.TABLE_CONSTRAINTS WHERE CONSTRAINT_SCHEMA=DATABASE() AND CONSTRAINT_TYPE='CHECK'")))
    engines = {row[0]: row[1] for row in connection.execute(text("SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_TYPE='BASE TABLE'"))}
    database_objects = {}
    for label, query in {
        'views': 'SELECT COUNT(*) FROM information_schema.VIEWS WHERE TABLE_SCHEMA=DATABASE()',
        'triggers': 'SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=DATABASE()',
        'routines': 'SELECT COUNT(*) FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA=DATABASE()',
        'scheduled_events': 'SELECT COUNT(*) FROM information_schema.EVENTS WHERE EVENT_SCHEMA=DATABASE()',
    }.items():
        database_objects[label] = int(connection.scalar(text(query)))
    return {
        'database': TARGET, 'read_only_enforced': True,
        'server_version': connection.scalar(text('SELECT VERSION()')),
        'server_utc': str(connection.scalar(text('SELECT UTC_TIMESTAMP(6)'))),
        'applied_revisions': revisions, 'source_heads': heads, 'pending_revisions': pending,
        'table_count': len(names), 'missing_model_tables': sorted(expected - names),
        'unexpected_tables': sorted(names - expected), 'row_counts': counts,
        'model_difference_counts': dict(diff_counts), 'structural_comparison': structural,
        'foreign_key_orphan_counts': orphans,
        'unenforced_check_constraints': [dict(table=r[0], constraint=r[1]) for r in checks if r[2] != 'YES'],
        'aggregate_legacy_checks': aggregates,
        'schema_fingerprint': hashlib.sha256(json.dumps(schemas, sort_keys=True, default=str).encode()).hexdigest(),
        'schema_inventory': schemas,
        'non_innodb_tables': sorted(name for name, engine in engines.items() if engine != 'InnoDB'),
        'visible_database_object_counts': database_objects,
        'boundaries': {'data_writes': 0, 'migrations': 0, 'emails': 0, 'workers_started': 0,
                       'test_database_access': False, 'activation': False},
        'limitations': ['No historical values inferred or repaired.',
                       'Model diff does not prove all CHECK expressions equivalent; inventory requires review.',
                       'No writer quiescence or restore drill established by this audit.'],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--application-read-only', action='store_true', help='Requires explicit owner approval to read unisport_ai')
    parser.add_argument('--report', type=Path, help='Write aggregate/schema JSON locally; no row data or credentials')
    args = parser.parse_args()
    if not args.application_read_only:
        parser.error('No database accessed. Explicit --application-read-only and owner approval are required.')
    from sqlalchemy import create_engine, event
    from sqlalchemy.engine import URL
    from sqlalchemy.pool import NullPool
    from app.core.config import settings
    if settings.DB_NAME != TARGET:
        raise RuntimeError('Configured application database must be unisport_ai.')
    engine = create_engine(URL.create('mysql+pymysql', username=settings.DB_USER, password=settings.DB_PASSWORD,
        host=settings.DB_HOST, port=settings.DB_PORT, database=TARGET), echo=False, hide_parameters=True,
        poolclass=NullPool, isolation_level='REPEATABLE READ',
        connect_args={'connect_timeout': 5, 'read_timeout': 30, 'write_timeout': 10,
                      'init_command': 'SET SESSION TRANSACTION READ ONLY'})
    event.listen(engine, 'before_cursor_execute', guard_statement)
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            try:
                report = audit(connection)
            finally:
                connection.rollback()
        if args.report:
            args.report.write_text(json.dumps(report, indent=2, sort_keys=True, default=str) + '\n', encoding='utf-8')
        summary = {k: v for k, v in report.items() if k not in ('schema_inventory', 'structural_comparison', 'foreign_key_orphan_counts')}
        summary['foreign_key_orphan_total'] = sum(report['foreign_key_orphan_counts'].values())
        print(json.dumps(summary, indent=2, sort_keys=True, default=str))
    finally:
        engine.dispose()


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        # Do not print SQLAlchemy/driver exception strings, DSNs, parameters or locals.
        print(json.dumps({'audit_failed': True, 'error_category': type(exc).__name__, 'details_redacted': True}))
        raise SystemExit(1) from None

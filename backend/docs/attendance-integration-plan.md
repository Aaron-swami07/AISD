# Attendance and private no-show cases: implementation status

Witness discovery and the statement form are now prepared in source with minimal
private projections and fresh eligibility checks, preserving the closed attendance
gate and original case-detail boundaries. No schema change is needed. The
[witness integration record](witness-integration.md) documents database-free checks,
read-only f80801000001 verification, desktop/mobile visual fixtures and eight
owner-approved MySQL cases that passed, including 18 real-client HTTP checks.
All 31 schema/count baselines were restored with scoped cleanup. No migrations,
emails or application-database access occurred. Older statements that the witness
discovery contract or its scoped acceptance is pending are superseded by this
result. Final combined regression and production activation remain separate.

Source implementation is prepared following owner approval to proceed. Migration
`e70701000001` follows `d60601000001` and was applied ONLY to `unisport_ai_test`
with owner approval. All eight MySQL acceptance tests passed with test-owned
writes and cleanup. No external emails or application database writes occurred.

## Source delivered

- Five additive immutable fact models: attendance_checkins, no_show_reports,
  no_show_statements, no_show_responses and no_show_decisions.
- UUID-scoped composite participant/report foreign keys, per-actor request IDs,
  payload fingerprints, uniqueness constraints and UTC DATETIME(6) timestamps.
- Read-only personal attendance, eligible roster, personal case lists, private
  details and coordinator queues. Reads never create state or advance cases.
- Check-in, report, corroboration, response and final decision commands using
  sorted user locks before game/participant/case locks and full rollback.
- Exact idempotent replay returns the original fact; changing a payload with the
  same request ID is a conflict. Uncertain commits are not automatically retried.
- The canonical 24-hour window is preserved even when the target responds early.
  Both disputed and undisputed cases require manual review after the deadline.
- No no-show point value is invented. Decisions record an outcome without
  changing points. Existing cancellation/waiver behavior remains unchanged.
- Check-in is accepted from scheduled start through, but not including, recorded
  end. Missing legacy end times fail explicitly. No historical facts are seeded.
- Reporting does not require prior check-in. A target's check-in is retained as
  contradictory evidence rather than used to dismiss or confirm a report.
- Coordinator recusal covers the reporter, target and corroborating witnesses.
- Private notifications are staged atomically. Generic game broadcasting skips
  private attendance/case event types, including during worker processing.
- Witnesses see their own corroboration but not other parties' private evidence
  or response. Unrelated users and administrators do not inherit case access.

## Activation and safety

`AttendanceService.require_activation()` remains closed by default, independent
of the existing restriction/booking/claim gates. New routes return a controlled
503 after authentication, before touching unmigrated tables. There is no public
or environment flag bypass. Production authentication and existing gates remain
unchanged. New routes are registered, but the connected frontend still labels
attendance/report/dispute workflows unavailable until migration and acceptance.

No existing model columns, tables, keys, records or relationships were replaced.
Downgrade requires an explicit empty-schema approval option and refuses ANY
populated attendance/case table. Operational rollback should disable the feature
and retain its facts. MySQL DDL is not assumed to roll back transactionally.

## Validation and pending approval

The isolated tests in test_attendance.py exercise in-memory SQLite only. The
migration unit tests compile MySQL DDL offline and compare its definitions with
the models without applying DDL. The separate approved MySQL run now supplies concurrency evidence for the eight
scenarios below; isolated tests alone are not that evidence.

Eight prepared tests in test_attendance_mysql.py are integration-marked and do
not write during collection. They require revision e70701000001 and an empty,
exclusively available unisport_ai_test database. They cover simultaneous check-ins,
simultaneous reports, check-in versus report, duplicate target responses,
conflicting final decisions, response versus review at the deadline, UTC precision,
unchanged public gates and authenticated HTTP access/evidence privacy.

These tests inject only a test-local attendance service to exercise the new
workflow while its public gate stays closed. They do not disable the existing
restriction gate. A controlled case clock makes race boundaries reproducible;
a separate check exercises the real MySQL UTC clock. SMTP and application DB
connections are blocked. Only UUID-scoped fixtures and their generated children
are removed. All table counts and schema definitions are compared with baseline.

The owner approved and completed the test-only migration and eight-test run.
Post-run revision is e70701000001, with 29 tables and zero data rows. Schema
definitions and table counts were restored to each post-migration test baseline.
MySQL reflection spells out inherited string collations; acceptance verifies the
collation explicitly and compares the remaining type separately. No migration
was repeated to address this test-comparison issue. Do not run a generic
Alembic upgrade with the application .env: migration configuration currently uses
DB_* settings, not TEST_DB_* automatically. Verify the resolved target before DDL.
Existing older acceptance helpers pin d60601000001 and must be reviewed before a
later full regression on the upgraded test schema; do not weaken their safeguards.

Application database migration/activation and external SMTP sends remain separate
approvals. A scoped desktop/mobile browser check is documented in the root README:
public auth pages were read without submission, while populated attendance/case
screens used labeled fixtures with no database connection and all writes blocked.
This does not constitute authenticated browser acceptance against MySQL.
Administrator integration also remains a separate pending milestone.

# Final combined regression

## Broader no-workers regression passed — 15 December 2026

The newly approved run passed all **561 isolated and 130 MySQL tests**, with
zero failures, errors or skips. Temporary SQLite setup and scoped MySQL fixtures
and cleanup ran only within the approved acceptance process. Both phases restored
all 31 MySQL table definitions and row-count baselines. An independent read-only
post-check confirmed unisport_ai_test at f80801000001, model parity and zero
business rows. See [the result](no-workers-regression-result.json).

This run used `tests.run_final_regression --run --no-workers`. The profile excludes
test_worker_mysql.py, test_worker_api_mysql.py and test_supervised_worker_mysql.py
(17 MySQL cases), in addition to the four already excluded catalog DDL cases.
A subprocess audit hook rejects worker/supervisor launches, and the supervised
write opt-in is NO. Database-free worker policy/source tests and direct local-fake
delivery-service tests remain in the selection; none starts a worker or sends
external email. Excluded cases are not counted as passes.

Current gate/startup/policy source, the private environment file and review patch
matched their pre-run hashes. No application database connection, migration,
MySQL schema change, worker, email, live gate/switch change or activation occurred.
The corrected inspection patch remains unapplied. Existing legacy-suite fixtures
substitute gates within their test process; this run supplements, rather than
replaces, the separate twelve-case exact prospective-patch acceptance.

The preceding browser attempt was stopped by the user before validation completed;
the unused database-free visual preview server has now been stopped. Authenticated
administrator browser/device acceptance remains pending, including separate
approval for temporary account/campus prerequisites and scoped cleanup. Existing
configuration/audit UI visibility must still be reviewed against the prospective
read-only capability contract. A current application backup and explicit rollout
approval also remain separate. Future database writes require new approval.

## Historical full worker-inclusive regression — 14 December 2026

## Approved execution result

The owner-approved final run passed all 561 isolated tests and all 147 MySQL
tests (708 backend cases) with zero failures, errors or skips. Each phase's
schema/count comparison restored all 31 table definitions and the original empty
data baseline at f80801000001. All 99 frontend tests and the production build
also passed during this milestone. Four catalog DDL tests remain deliberately
excluded; they were not run or silently counted as passes.

The MySQL phase includes all nine new administrator/participation/quota races,
all eight new reminder/outbox cases, existing worker-versus-API races, auth and
frontend HTTP integrations, attendance/privacy, restrictions/waivers, waitlist,
ownership and settings/audit acceptance. The supervised worker test passed its
real heartbeat, controlled child crash/restart, catch-up idempotency and graceful
shutdown assertions. Transport tests used local fakes only. Outbox SENT in the
crash/retry case denotes a mock acceptance, not external email delivery.

Two stopped attempts exposed a worker-preflight issue before the successful
run. On both attempts, 561 isolated and 112 MySQL tests passed before the
supervised worker timed out awaiting a heartbeat; cleanup restored the complete
baseline. The initial worker log confirmed an old d60601000001-only revision
requirement. The worker now requires f80801000001 and verifies actual tables and
model/type parity. The first version of that stricter validator omitted Alembic's
own version table, causing the second rejection; expected tables now explicitly
include alembic_version. No database was altered to satisfy these checks.

The worker's real --test-database read-only preflight then passed without starting
a write loop or delivery transport. Fifteen focused worker/supervisor/reminder
checks passed, including rejection of old revisions, missing tables and model
drift. The complete 561/147 selection subsequently passed against the corrected
source. API restriction/attendance/administrator gates were checked and remain
closed; no runtime bypass or acceptance default was introduced.

No MySQL schema change, migration, external email, application database access,
record reset or permanent worker/service installation occurred. Only approved
test fixtures, timetable/action records, temporary subprocesses and scoped cleanup
were used. Existing Starlette/httpx, HTTP 422 naming and static-render warnings
remain non-failing. This result supersedes the prepared/not-run status below.

Remaining deployment work: unattended worker provisioning/monitoring,
application schema/legacy verification,
backups and separately approved application migration/initialization/activation.
No test-database result establishes schema parity or rollout approval for
unisport_ai. Wider browser/device coverage is separate from the documented scoped
visual/authenticated administrator checks. Additional database writes need new
owner approval.

Email scope update: Gmail configuration has been removed for the local/demo
setup. Console-mode verification, in-app notifications and optional SMTP code
remain. Real SMTP acceptance is deferred and is required only before enabling
external email in a future deployment, with separately approved sends. Console
mode remains forbidden in production. See [email delivery](email-delivery.md).

## Current evidence and boundaries

Read-only verification succeeded on unisport_ai_test at f80801000001: 31 tables,
zero non-version data rows, model/type parity and matching Alembic source head.
All table constraints/indexes were inspected. No application database access,
migration, database write or email occurred during preparation.

The selected suite contains 561 isolated tests and 147 MySQL tests (708
backend tests). Collection completed without connecting to any database or
executing fixtures. Four tests in test_sports_catalog_mysql.py are deliberately
excluded because they create/drop catalog schema; this run forbids MySQL DDL.
Counts include inherited test functions and parameterized cases as collected by
pytest, not a count of manually distinct specifications. Older successful suite
counts are historical and do not establish a pass on the current source/schema.

Completed now: 38 focused database-free checks (five new reminder cases plus
existing witness/policy checks), all 99 frontend tests and the production build.
The SQLite and MySQL fixture suites have now run with owner approval as recorded
above. Existing dependency/static-render warnings remain. Future executions need
owner approval for fixture writes and exclusive test availability.

## Final-schema fixture corrections

Existing auth, student, lobby/operations and attendance HTTP fixtures pinned
older d60601000001/e70701000001 revisions, although the owner already migrated
the test database to f80801000001. Those stale guards are now reconciled with
the verified final schema, not removed. tests/acceptance_schema.py requires the
exact test target, exact current revision, 31 tables and live model/type parity.
The dedicated test-engine fixture invokes it before yielding an engine. A wrong
revision/schema fails before fixture writes; no migration or repair is attempted.
Older attendance revision skips were replaced by an explicit final-schema
assertion; a skipped safety check will never count as passed regression evidence.

## Additional cross-service coverage

Nine passed cases in test_cross_service_mysql.py cover:

- Eight parameterized races: administrator deactivation or promotion to staff
  against join, seat claim, Undo Leave and ownership claim. Either access changes
  first and the new commitment rejects, or a confirmed commitment wins and the
  administrator command rejects. Existing confirmed ownership-claim members
  already protect access before a claim. Audit writes must match actual changes.
- One simultaneous lobby creation versus ownership claim when the student
  already owns one game. Exactly one operation may fill the second ownership
  slot; the other must reject, with no third active owned game.

Tests use the actual restriction/eligibility checks and fresh-session commands.
Only deployment activation is replaced inside the isolated acceptance process,
as in prior approved suites. Bounded explicit retries may handle documented
contention responses; unavailable outcomes never count as business successes.
Administrator retries preserve the exact command UUID/payload. Source gates and
capabilities remain closed. These races passed in the final MySQL selection.

Eight passed cases in test_final_delivery_mysql.py cover:

- Exact 25h/24h/1h/start reminder cutoffs with idempotent staging (four cases).
- Suppression of an unsent 24h reminder once the 1h reminder is due.
- Bounded transient retry exhaustion ending in DEAD after eight mock attempts.
- A simulated crash after local transport acceptance but before acknowledgement:
  lease expiry permits retry with stable message identity; stale acknowledgement
  rejects. Two mock acceptances illustrate documented at-least-once delivery.
- A permanent simulated SMTP response stops after one attempt.

Source review found that queued 24h reminders were still actionable in the 1h
window even though staging discards missed 24h reminders at that cutoff.
notifications.actionable now suppresses that stale 24h delivery at exactly 1h.
Five new database-free tests cover the cutoff and preserve the live 1h reminder.
No game history, reminder timestamp or recipient is rewritten by this fix.

The crash-delivery test sets an outbox row to SENT only after an in-memory fake
sender succeeds; it does not contact SMTP or deliver an email. Network transport
acceptance and unattended production worker provisioning remain separate work.

## Runner safeguards and proposed execution

tests/run_final_regression.py offers three explicit modes:

- --collect-only: child blocks all database connections; no fixtures run.
- --preflight-only: dedicated test SELECT/reflection/model checks, no tests/writes.
- --run: requires FINAL_REGRESSION_WRITE_APPROVED=YES, then runs isolated and
  MySQL phases in separate child processes against the verified baseline.

The --collect-only and --preflight-only modes have been exercised successfully.
The --run mode completed successfully with explicit owner approval. The child disables application credentials,
permits SQLite only in the isolated phase and exact unisport_ai_test MySQL only
in the integration phase, blocks both SMTP constructors and MySQL DDL/permission
statements, excludes the catalog schema tests and sets schema-change opt-in NO.
No environment file is edited. Parent-copied settings are removed for isolated
Settings(_env_file=None) validation tests so real .env values do not become false
environment defaults. Tests that need configuration or transports replace them
only within their fixture scope. Captured application logs and locals are omitted
from failure output; the local ignored report contains statuses/node IDs only.

Execution stops on the first failure. Full schema definitions and all table
counts must match the original baseline after each phase. Every collected phase
item must pass with zero skips/errors/failures. A failed test or cleanup mismatch
requires diagnosis and scoped cleanup, never a reset or schema-wide deletion.
Passing this runner is evidence only for its explicit selection; it will not
activate production features or certify external email delivery.

## Approved execution scope; future runs still require approval

The owner approved the 561 isolated tests including their own in-memory/temporary SQLite
schema setup and fixture writes, plus 147 MySQL tests with test-owned writes and
cleanup on exclusively available unisport_ai_test. MySQL writes include temporary
users/catalog/game/slot/reservation/participation fixtures, registration and
verification tokens, restrictions/waivers/penalties, waitlist and ownership offers,
attendance/case facts, administrator settings/access/audits, notifications/outbox
states, timetable generation and deliberate membership changes.

The selection includes the bounded temporary supervisor/worker subprocess test,
controlled child crash/restart and graceful shutdown, with test-owned lifecycle/
notification writes. No permanent service/Scheduled Task is installed. Delivery
tests use local test doubles only; no real emails. Existing fixture scopes and
cleanup order remain in use; no databases/tables are recreated, reset or migrated.
No MySQL schema change, external email or access to unisport_ai is authorized by
the preparation step. General rollout and production gate removal remain pending.

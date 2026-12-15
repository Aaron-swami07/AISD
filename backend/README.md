# UniSport AI Backend — Authentication & Verification Guide

## Current activation review

Prospective inspection activation passed all twelve approved MySQL/HTTP cases,
with full cleanup and independent post-run preflight. A nested route-prefix issue
was corrected in the review artifact; all 113 offline checks passed. No live
source integration, app access, switch/gate change, workers, migrations or emails
occurred. Broader regression/UI/browser work and rollout approval remain; see
[the result](docs/inspection-mysql-http-acceptance.md).

Exact prospective scoped-activation acceptance is prepared: twelve MySQL/HTTP
cases using a source-hash-verified process-local overlay, with no patch applied
to the application. All 112 offline checks and read-only test preflight passed;
fixture execution still requires approval. Gates/switches remain unchanged.
See [the acceptance scope](docs/inspection-mysql-http-acceptance.md).

Dormant startup-readiness and scoped inspection activation are now prepared as a
review-only seven-file diff, not applied. All 105 offline checks and applicability
checks passed. Current runtime gates and both paused switches remain unchanged;
no database access/writes, workers or emails occurred. See
[the review package](docs/dormant-startup-patch-review.md).

Feature-activation review: database prerequisites pass read-only and both stored
policy switches remain false. Source activation is not yet approved or implemented:
startup validation and consistent route coverage still need an accepted patch.
No workers/emails/writes ran. See [the plan](docs/feature-activation-plan.md).

Application campus initialization completed: one paused version-1 singleton and
one SETTINGS_INITIALIZED audit. Independent read-only verification confirmed
actor/payload/request/time and full pre-existing data preservation. No workers,
emails or gate changes occurred; see
[the completed settings result](docs/campus-settings-application-result.json).

Campus-settings acceptance passed all eight owner-approved MySQL cases, with no
errors/failures/skips and full 31-table baseline restoration. Independent read-only
verification passed afterward. No application access, migrations, workers, emails
or activation occurred. Application initialization remains separately approval-gated;
see [the result](docs/campus-settings-initialization.md).

Campus settings initialization is prepared, not applied: KLE TECHNOLOGICAL
UNIVERSITY, empty announcement, registration and lobby creation both false, and
one factual SETTINGS_INITIALIZED audit by the authenticated verified Administrator.
All 85 offline checks and both read-only preflights passed. Eight MySQL acceptance
cases await explicit fixture-write approval. No gates changed; see
[the review](docs/campus-settings-initialization.md).

Staff auth acceptance passed: both accounts returned HTTP 200 for login and
protected profile, valid JWTs, and expected negative-token/password/role checks.
Actual routes ran in-process with read-only MySQL sessions; no writes, secret
persistence, settings, workers, emails or activation occurred. Gates remain closed.
See [the completed auth result](docs/staff-auth-readonly.md).

Staff console verification is complete and independently confirmed read-only.
Both staff are active/verified with one consumed console token each. The approved
three expired rate buckets were cleaned up; unrelated records/catalog remain
unchanged. The runner stopped in final reporting; it was not rerun. Settings,
workers, external email and deployment gates remain untouched. See
[the verification record](docs/staff-console-verification.md).

Application provisioning is complete: the approved logged retry created two
unverified staff, five sports and eight formats. Independent read-only checks
passed, preserving all eight original records at the final 31-table schema with
zero FK orphans. No verification, settings, workers, emails or activation occurred.
Gates remain closed. See [the result](docs/staff-catalog-application-result.json).

Initializer MySQL acceptance passed: all eight owner-approved cases, zero
errors/failures/skips, all 31 schema/count baselines restored, independent read-only
post-run confirmation and private test-file cleanup. No application access,
migrations, schema changes, activation or emails occurred. Application provisioning
is still pending approval; see [the result](docs/initializer-mysql-acceptance.md).

The initial staff/catalog writer is prepared for review: default offline preview,
two unverified staff plus five sports/eight formats, stable private batch IDs,
conflict protection and no settings or activation writes. All 34 offline checks
passed; neither database was accessed. Real MySQL acceptance remains pending
separate write approval. See [the review](docs/staff-catalog-initializer-review.md).

Activation/setup preparation now includes a preview-only proposal validator and
dormant read-only readiness inspector. Fifteen offline safety tests passed; no
database connection/write, startup/gate change, verification action or email
occurred. The owner must supply campus/staff/catalog choices before a concrete
initializer and activation patch can be approved. See
[the preparation record](docs/activation-preparation.md).

The explicitly approved application upgrade completed on 15 December 2026:
`unisport_ai` is at `f80801000001` with 31 model-consistent tables and zero FK
orphans. All eight original business rows were preserved after each revision.
No initialization, worker operation, emails or API activation occurred, and the
test database was untouched. Deployment gates remain closed. This supersedes
older application-migration-pending notes below. See
[the migration result](docs/application-migration-result.json) and
[the current rollout record](docs/deployment-readiness.md).

The isolated restore/migration rehearsal passed on 15 December 2026: 22 restored
tables upgraded through all three revisions to 31 tables at `f80801000001`, with
all eight original business rows preserved after each step and final model/type
parity. The temporary server shut down cleanly and credentials were cleaned up.
Neither existing application nor test server was accessed. This supersedes older
recovery-pending notes below; application migration and activation remain pending.
See [the recovery result](docs/recovery-rehearsal-result.json).

The subsequently approved private backup export completed on 15 December 2026:
22 table definitions, 36,791 bytes, verified SHA-256, restrictive file ACLs and
temporary credential cleanup. It is ignored by Git. No restore or migration has
run; isolated recovery acceptance remains the next approval checkpoint.

Owner-approved read-only inspection of `unisport_ai` confirmed revision
`cf0501000001`, 22 tables, one user and no game/participation history. The source
head is `f80801000001`; three migrations and nine new tables are pending on the
application database. No data was changed. Backup/recovery acceptance, explicit
migration approval, staff/catalog/settings initialization, activation and permanent
worker supervision remain pending. See the
[activation and operations plan](docs/deployment-readiness.md) and
[aggregate/schema evidence](docs/application-readiness-audit.json).

## Current email scope — local/demo

Gmail configuration has been removed from the local environment. Verification
continues in console mode, and in-app notifications and optional SMTP code are
preserved. External email acceptance is deferred for the demo; older SMTP-pending
notes below refer to a future deployment that enables external email. Production
validation and deployment gates are unchanged. See
[email delivery scope and local verification](docs/email-delivery.md).

## Final combined regression passed — 14 December 2026

All 561 isolated and 147 MySQL cases passed with zero skips/errors/failures after
the worker's stale schema-revision check was corrected. Its preflight now requires
f80801000001, actual model/type parity and the complete table set including
alembic_version, before starting any loop. Unknown/inconsistent schemas still
reject; restriction/attendance/administrator API gates remain closed. The run
includes the real supervised worker crash/restart test and new cross-service
authority/quota and local delivery-recovery tests. Full test-owned cleanup restored
all 31 table definitions/counts with zero data rows and the unchanged revision.
No migrations, MySQL DDL, external emails or application database access occurred.
The four catalog DDL tests were excluded. See
[the final regression record](docs/final-regression-plan.md) for the stopped
attempts, complete scope and remaining separately approved deployment work.
This supersedes older final-regression/worker-revision status below. Permanent
worker operation and application schema/rollout acceptance remain pending.
Real SMTP acceptance is deferred unless external email is enabled for deployment.

## Supervised worker acceptance result

With explicit owner approval, the real worker ran on exclusively available
unisport_ai_test under the temporary test supervisor. The initial test detected a
Windows virtual-environment launcher/PID mismatch and timed out matching the
restarted worker's PID log. Its cleanup completed and no test Python processes
remained. The harness now invokes the base interpreter directly with the current
import paths, giving Popen the actual worker process handle instead of a venv
redirector. Both supervisor and worker PIDs are checked. This is a test-harness
fix, not a relaxation of production lifecycle or restriction behavior.

Four database-free supervisor safety checks pass. The supervised acceptance rerun
passed: heartbeat, catch-up completion, one controlled real child crash, automatic
restart with a different PID, idempotent lifecycle facts, and graceful shutdown
without forced termination. Email transport was disabled; no delivery row was
allowed to become SENT. Fixture-owned cleanup ran after both attempts.

No migrations/schema changes, application-database writes, external email sends
or permanent Windows service/Scheduled Task installation occurred. Production
deployment gates remain closed. This demonstrates temporary subprocess supervision;
unattended production service provisioning, operational rollout and real SMTP
acceptance still require separate approval.

## Supervised subprocess acceptance — prepared, awaiting write approval

`test_supervised_worker_mysql.py` collects one end-to-end case that starts the
actual persistent worker under a bounded test supervisor, observes its heartbeat
and catch-up completion, injects one child crash, verifies automatic restart with
a new PID, checks no duplicate lifecycle transitions, and requests graceful stop.
Logs/status/control files are isolated to pytest's temporary directory. The helper
uses Popen handles and CREATE_NO_WINDOW on Windows; it never installs a system
service, Scheduled Task, startup entry or permanent supervisor.

The worker supports a supervisor-owned --stop-file checked between transaction
units and Windows SIGBREAK as well as existing signals. It logs PID start/clean
stop events without credentials. The acceptance supervisor enforces test target,
disabled application connections, maximum three restarts and bounded shutdown.
On failure the test also writes the child stop marker before stopping its own
supervisor. Tests confirm the restarted child exits cleanly without forced kill.

Execution requires explicit owner approval for extra fixture/timetable/lifecycle/
notification writes and test-owned cleanup, plus exclusive unisport_ai_test use.
It sets TEST_DB_ALLOW_SUPERVISED_WRITES=YES only in the approved runner. The child
receives neither --send-email nor --console-delivery; email transport is disabled
and outbox rows must remain unsent. The bridge cutoff is captured from the DB clock
at fixture setup, covering only the test's fresh sources, never application history.
No migrations or schema changes are performed; production gates remain closed.

Preparation checks: three database-free supervisor safety tests pass, acceptance
collection passes, and CLI help is available without DB access. The separately
approved read-only worker preflight does not start a writing loop. This test does
not establish unattended Windows-service deployment or SMTP acceptance; those are
separate operational decisions. No supervised worker has run during preparation.

## Full Milestone 6 regression and worker/API acceptance result

The explicitly approved selection completed with 417 isolated tests and 79 MySQL
tests passing (496 total). The four catalogue migration tests were deliberately
excluded because schema creation/drop was not authorized. No runtime skips were
reported in either executed selection. Existing dependency deprecations remain.

The first isolated run found 12 fixture failures: ownership scenarios had no
trustworthy actual-end metadata, and the Undo cutoff case lacked a valid
minimum-player checkpoint history. Fixture-only corrections provide explicit
scheduling and immutable JOINED/LEFT test facts; the production lifecycle rules
were not weakened. The affected 14 tests passed, then the full 417 passed.

The initial 79-test MySQL run passed but cleanup inspection found 20 generated
timetable rows. The dedicated database was confirmed empty/exclusive before the
run and all remaining identities matched deterministic generated slot IDs. An
initial status-restricted cleanup guard stopped before deletion because four
slots retained RESERVED status despite having no games/reservations. All other
business tables were checked empty; the approved ID-scoped cleanup removed the
20 test-owned rows. The generation-idempotency test now snapshots existing IDs
and removes only its newly generated, unreferenced rows in finally. A subsequent
79-test pass exposed another 16 unreferenced generated rows from whole-date
cancellation. Its fixture now also tracks the complete pre-existing timetable
ID set and removes only newly generated, unreferenced rows. Those 16 fixture rows
were cleaned under the same approval. The full 79-test suite then passed again;
final read-only inspection confirmed every business table empty, 24 tables
retained and revision d60601000001 unchanged.

Application connections were disabled in both runners. SMTP and SMTP_SSL were
blocked; transport tests used mocks. No migration/schema change, application
write, external email or standalone worker startup occurred. Production gates
remain closed. This proves the selected regression and worker-transaction/API
races, not supervised worker deployment or real SMTP acceptance. Those operational
checks, retry-exhaustion/reminder crash scenarios and application rollout remain
separate approval boundaries.

## Full regression / worker-API race preparation — execution pending approval

Eight new cases in test_worker_api_mysql.py exercise the actual process_game and
process_restriction worker transaction functions concurrently with authenticated
HTTP calls: ready/under-minimum checkpoint versus join, completion versus late
join, waitlist expiry versus claim, open/expired ownership versus claim,
restriction expiry versus join, and Coordinator cancellation versus readiness.
Worker units were extracted unchanged from the CLI loop so tests execute its real
locking/transaction path; no standalone worker is launched. Transient lock failures
and membership-discovery changes may retry within documented bounds, never count
as a passing business result. Production activation source remains unchanged.

Full collection succeeds: 500 cases, comprising 417 isolated/pure/SQLite cases
and 83 MySQL integration cases. Proposed execution excludes the four Sports
Catalog migration tests because they create/drop schema. The remaining 79 MySQL
cases include the eight new races and earlier acceptance suites. No unconditional
skip decorators remain in this selection; runtime safety skips/failures must still
be reported. Legacy MySQL fixture teardown now removes only notification and
restriction children belonging to each fixture's UUID users before parent cleanup.

Collection and syntax checks do not execute fixtures. Additional fixture writes,
timetable generation/restoration and test-owned cleanup require explicit owner
approval, exclusive use of unisport_ai_test, and unchanged d60601000001 schema.
The runner must disable application connections, block external SMTP, set
TEST_DB_ALLOW_SCHEMA_CHANGES=NO and omit test_sports_catalog_mysql.py. No migrations,
schema modifications or writes to unisport_ai are included in this scope.

## Milestone 6 dedicated MySQL acceptance result

Following explicit owner approval, revision d60601000001 was applied ONLY to
the exclusively available unisport_ai_test database, from cf0501000001. All eight
prepared tests in test_worker_mysql.py passed: competing readiness workers,
under-minimum cancellation, downtime completion, unknown-history review, outbox
deduplication, competing/expired leases, transport retry and authenticated inbox
isolation. Test-owned cleanup ran. Application-database connections were disabled
in the test process, and SMTP/SMTP_SSL constructors were blocked to prohibit
external email. One existing dependency-deprecation warning was reported.

This supersedes earlier preparation-time statements that the migration was wholly
unapplied: the APPLICATION database remains unmigrated and deployment gates stay
closed. No standalone worker was started. The eight passes do not establish full
Milestone 6 acceptance: affected regression suites, worker-versus-API races,
supervised worker operation, reminder/retry-exhaustion/crash tests and real SMTP
delivery remain pending separate approvals. No application writes or external
email sends were performed by this acceptance run.

## Milestone 6 source implementation — migration NOT applied

Revision `d60601000001` is prepared after `cf0501000001`. It adds the approved
nullable readiness pair/index/CHECK to games, private notifications, and leased
notification_deliveries. It does not backfill or rewrite legacy facts. Downgrade
refuses existing readiness or delivery/inbox history. This code requires the new
schema before deployment; do not restart a running application against the old
schema with this checkout. No migration has been applied by this implementation.

Implemented source includes a persistent worker (`python -m app.worker --help`),
transaction-owned lifecycle advancement, notification staging, delivery leasing,
private inbox/read endpoints and SMTP/console transport. Help, syntax, ORM mapping,
OpenAPI construction and offline DDL checks do not connect to a database.
Twenty-five pure/offline checks pass. Eight MySQL lifecycle/outbox/lease/inbox tests
are prepared and collect successfully; they have NOT executed. Neither database
was written, no worker was started and no email was sent during source validation.
Production activation still raises RestrictionUnavailable.

### Runtime behavior and operator controls

The worker defaults to a schema-only check and refuses revisions other than its
expected Milestone 6 revision. `--allow-writes` requires an explicit, approved
timezone-aware `--since` bridge cutoff. Separate `--test-database` credentials are
mandatory for unisport_ai_test; application writes require an additional explicit
flag and separate owner approval. No worker command performs migrations. Do not
run any writing command just because its flag exists: owner approval is required.

For development, `--console-delivery` simulates transport and marks delivery rows
SENT without sending email; it must never be used as evidence of real email
delivery. Default delivery is disabled. `--send-email` enables SMTP and requires
separate approval plus SMTP configuration. Development console logs contain only
notification IDs. Supervisor setup/start remains pending the approved environment;
the worker logs heartbeat/failure categories and supports graceful termination.

Lifecycle APIs now advance due states under the game lock before admitting new
participation/claims. Missing legacy histories fail closed. Worker catch-up uses
readiness-at-deadline reconstructed from immutable JOINED/LEFT/UNDO_LEFT facts,
and records effective time separately in audit detail from processing time. It
does not invent slot/end times or reopen terminal games. Domain transactions stage
new notification sources and inbox/email intents atomically. Old offer/restriction
intent bridges use --since; operators must approve the cutoff to avoid unsolicited
historical notifications. Milestone 6 is not deployment-accepted until these
transactional changes pass database regression and concurrency tests.

In-app GET `/api/v1/notifications` uses a private descending cursor
(`before_at`, `before_id`) and bounded page size. PATCH
`/api/v1/notifications/{id}/read` changes only the authenticated recipient's read
state. Other recipients' IDs return 404. SMTP delivery uses short SKIP LOCKED
leases, sends outside DB transactions, and acknowledges only the unexpired token.
Transient errors back off; permanent/exhausted failures dead-letter. Stale offers
and reminders are checked again before transport. SMTP is at-least-once: a crash
after provider acceptance can duplicate email despite a stable Message-ID.

### Next approval boundary

Obtain explicit approval to migrate ONLY the dedicated test database and run the
eight prepared MySQL tests with UUID-owned writes/cleanup and generated data.
Reconfirm exclusive test DB use and inspect revision/schema before that action.
No application schema migration/write or external email is included in that
approval. Re-run affected regression suites only under their separately approved
fixture-write scope. Further MySQL races (worker versus live APIs, retry exhaustion,
reminder cutoff/deduplication, full crash recovery) and supervisor/real SMTP
acceptance remain required before general production activation.

## Milestone 6 preparation — schema proposal awaiting approval

Database-free lifecycle and delivery policies are implemented in
`app/services/lifecycle_policy.py` and `app/services/delivery_policy.py`.
`python -m unittest tests.test_worker_policy_unit -v` passes 19 tests without
importing application settings or connecting to a database. These policies do
not constitute a running worker or delivered notifications. Production gates
remain intact. No new model, migration, schema or database write is part of this
preparation. The following design requires the owner's approval before implementation.

### Proposed schema delta

Add nullable `readiness_checked_at` (UTC DATETIME(6)) and
`readiness_player_count` (nonnegative integer) to games. Add a CHECK requiring
both to be NULL or both populated, and an index supporting due lifecycle scans.
Existing rows remain NULL; no readiness or history is invented. Record the decision
with an immutable lifecycle event. Missing legacy histories route to investigation.

Add `notifications`: UUID, user FK with RESTRICT, game FK with RESTRICT where
applicable, source deduplication key, event kind, title/body, created_at, and
nullable read_at. Unique (source_key, user_id) prevents duplicate inbox records.
Index (user_id, created_at, id) supports a private cursor-paginated inbox.
Read/unread mutation always derives the recipient from authentication.

Add `notification_deliveries`: UUID, notification FK with RESTRICT, channel,
status, attempt count, next_attempt_at, lease token/until, sent_at, and sanitized
failure category. Unique (notification_id, channel) prevents duplicate tasks;
index (status, next_attempt_at, id) supports due work. CHECK constraints bound
states and attempt counts. Delivery rows form the transactional email outbox.
The inbox record and delivery task are inserted with the business transaction.
No duplicate game, participation, ownership or waitlist domain tables are added.

Existing waitlist_notices, ownership_notices and restriction_events remain intact.
An idempotent bridge uses their existing IDs/timestamps as sources, never guesses
delivery or creates fake historical events. A cutoff/backfill policy is reviewed
before application deployment; expired actionable offers must not be emailed as
available. Registration/email-verification token delivery remains separate.

Prepare one NEW revision after cf0501000001; never rewrite applied migrations.
Stop writers for an approved schema deployment, test first on unisport_ai_test,
verify existing record preservation and constraints. Never migrate unisport_ai
without separate explicit authorization. Prefer a forward fix; downgrade must
refuse removal if readiness decisions, inbox or delivery history exist.

### Worker and integration plan

One separate supervised persistent Python process, with graceful shutdown,
bounded batches, structured logs and database-authoritative UTC time. No Celery,
Redis, browser timer or public deployment-gate bypass. It ensures the IST rolling
five-day timetable; evaluates readiness, start and completion; expires shared
offers and restrictions; generates 24-hour/one-hour reminders; and dispatches
notification outbox work. The service runner is not started during development
without approval for the selected database's writes.

Each lifecycle operation discovers lock keys, locks users/games in stable order,
refreshes state, rechecks due times and commits events/state/notification intent
atomically. Persisted readiness and deduplication keys make restarts idempotent.
Due games missed during downtime catch up chronologically using immutable
participation events at the checkpoint, not today's participant count. Transition
effective time and processing time must both be preserved explicitly in audit
detail; no legacy timestamps are rewritten. Terminal games never reopen.

Participation and claim APIs invoke due lifecycle processing within their existing
transactions, so worker lag cannot admit players to an under-minimum game after
the checkpoint. Deadline actions and seat/ownership claims require MySQL races.
Restricted users' existing commitments remain valid. Natural/under-minimum and
ownership-timeout closures carry zero creator penalty and release reservations.

Claim delivery leases with SELECT FOR UPDATE SKIP LOCKED in a short transaction,
send SMTP outside locks, then acknowledge using the lease token. Recover expired
leases after downtime; old workers cannot acknowledge another worker's lease.
Transient failures retry at bounded exponential delays (eight attempts proposed);
permanent/exhausted failures dead-letter for investigation. Never log credentials,
tokens or unredacted SMTP responses. Console transport for development tests;
no actual email transmission in tests without explicit approval.

Inbox insertion is idempotent; SMTP is at-least-once, not guaranteed exactly-once.
A stable Message-ID assists downstream deduplication, but a crash after SMTP
acceptance and before acknowledgement can cause another email. Sent records must
not be marked successful merely because a lease was acquired.

### Required approval and validation

Approve the schema DESIGN/source implementation and preparation of the new
migration first. Applying it to the dedicated test DB, running database-writing
fixtures/workers, and any external email sends are separate approvals. Application
database writes remain prohibited. Proposed tests cover boundary deadlines,
unknown history, catch-up/idempotency, lifecycle-versus-API races, duplicate workers,
lease expiry/stale acknowledgement, retries, reminder deduplication, private inbox
access and rollback. Database-specific evidence requires MySQL; the 19 pure policy
tests do not replace those acceptance tests.

## Step 1 activation-gap acceptance

Undo Leave now discovers both confirmed participation and WAITING commitments,
locks candidate games in UUID order, and refreshes waitlist entries/offers before
checking overlaps. Removed/expired memberships, expired offers and started/terminal
waitlist games do not create active commitments. Confirmed-game conflicts remain
enforced. No waitlist history is deleted or rewritten by these checks.

The previously skipped creation API cases now use test-process activation with
real restriction checks. Timing fixtures use the authoritative service clock;
creation boundary assertions distinguish invalid requests from unavailable slots.
The two creation MySQL race tests now use fixed-slot requests, real restrictions,
and UUID-scoped cleanup, replacing obsolete arbitrary-start-time fixtures.

`test_activation_acceptance_mysql.py` adds waitlist-versus-Undo regression cases,
join-versus-seat-claim/recovery races, ownership claims, restriction/waiver versus
join races, and HTTP JWT/authorization/validation/restriction responses. These
tests replace only activation in their process; production eligibility checks,
JWT validation and deployment gate source are preserved. The shared real-scenario
fixture requires exclusive use of the empty dedicated test database to attribute
and remove generated timetable rows safely. An explicit client retry handles
documented transient contention; it does not count a transient failure as success.

Following explicit owner approval, all 105 selected isolated SQLite tests and all
23 selected MySQL tests passed. The MySQL selection includes the 21 new activation
cases plus the two adapted creation races. Tests used real restrictions and JWT
authentication, with only activation replaced inside their isolated test process.
Application database connections were disabled and no migrations or schema changes
were run. Dependency deprecation warnings remain. Production gates are unchanged;
activation is a separate decision after operational blockers are resolved.

## MySQL claim concurrency acceptance follow-up

The approved 11-test 4C–5 acceptance set was executed on `unisport_ai_test`
(MySQL 8.0.46, revision `cf0501000001`). The initial run had eight passes and
three failures from competing Undo Leave, waitlist and ownership claims surfacing
InnoDB deadlocks. The exact InnoDB lock graph could not be inspected because the
test identity lacks permission for SHOW ENGINE INNODB STATUS; do not claim a
specific lock-cycle diagnosis from that run.

The three claim services now retry the complete operation after rollback, up to
three attempts, only for MySQL 1213 deadlocks and 1205 lock timeouts. Each attempt
re-reads eligibility, ownership, deadline and capacity under the existing locking
protocol. Other errors are not automatically retried, including uncertain connection
failures. Exhaustion retains the retryable API error. No external notifications
are sent within these operations; notification intents roll back with the transaction.
Undo Leave's missing-idempotency-key query no longer requests a gap lock because
the actor user-row lock already serializes that actor's requests.

The same 11 MySQL tests passed after the change and passed again with assertions
for exactly one restored seat/JOINED event or ownership transfer. Fifty-two isolated
tests passed, including injected failures before flush, rollback before retry,
idempotency, non-lock errors and retry exhaustion. These are bounded transaction
recovery guarantees, not a promise that InnoDB can never detect a deadlock.

Only test-owned records were written/cleaned. The test process disabled application
database connections and schema-change flags. No migrations, schema changes or
application-database writes were performed. Deployment acceptance gates remain
intact. The tests still use explicitly scoped eligibility doubles for claim races;
full deployment acceptance, including real restriction integration, is separate.

## Milestone 5 restrictions and penalties (activation pending)

Prepared migration `cf0501000001` adds restriction state, waiver decisions and
immutable restriction audit events. No migration is applied. Live schema and
dedicated MySQL acceptance remain pending. All original migrations are preserved.

Cancellation points apply to current owners: +1 more than four hours before start,
+2 at or inside four hours. Five accumulated points starts 72 hours. Additional
penalties during that interval do not extend its deadline. At expiry points reset;
existing participation/ownership commitments are not deleted or invalidated.
MySQL UTC time controls restriction checks; actor rows serialize points and claims.

Legacy penalties without reviewed restriction state are NOT summed into invented
historical bans. New commitments fail closed pending an approved reconciliation
plan. Existing-game cancellation still records its ledger/event and a reconciliation
required audit event. No automatic legacy backfill or historical timestamp changes.

Student POST `/api/v1/penalty-waivers` accepts penalty_id and reason; only the
penalty recipient can request once. GET `/penalty-waivers/me` lists their requests.
Coordinator GET `/penalty-waivers` lists pending cases and POST
`/penalty-waivers/{id}/review` accepts APPROVE/REJECT and a mandatory reason.
Approval inserts a compensating ledger row; original penalties remain immutable.
It removes current-cycle points and clears a restriction if below five. Prior-cycle
waivers reverse the historical ledger without subtracting new-cycle points.
Rejection preserves points. User and waiver locks serialize decisions and points;
duplicate decisions fail without another compensation. No arbitrary points API.

GET `/restrictions/me` locks the student row, persists expiry/reset when due and
returns points, deadline and server time. This is a state-maintaining request,
not a read-only database audit endpoint. Waiver decisions and restriction events
are persisted; asynchronous student notification delivery remains Milestone 6.

Creation and joining now have transactional implementations behind a hard
deployment-acceptance gate. Waitlist, seat claims, ownership claims and Undo Leave
use the same restriction service behind that gate. No environment/UI bypass exists.
Isolated tests explicitly replace activation only within test scope; production
remains 503 until approved MySQL migration/concurrency and integration acceptance.
The previously skipped successful-operation tests still require adaptation and
reactivation as part of that acceptance. Do not claim Milestone 5 deployment ready.

Rollback: prefer a forward fix; downgrade refuses if restriction state, events or
waiver history exists. Stop writers during approved schema deployment. MySQL tests
use the existing dedicated-test safeguards and UUID-scoped records; never run them
against the application database or infer concurrency correctness from SQLite.

## Milestone 4E ownership foundation (claims not activated)

Prepared migration `be4e01000001` follows 4D. It adds nullable current_owner_id,
ownership offer history and notification intents. No migration has been applied.
Existing records retain NULL and explicitly fall back to creator ownership; no
historical transfer is invented. ORM changes to original creator identity are
rejected; raw SQL/bulk writes still require controlled database permissions.

POST `/api/v1/games/{game_id}/ownership/relinquish` requires a reason. Only the
current owner or an active verified Coordinator recording inability can initiate.
The Coordinator cannot select a successor. Existing confirmed participants except
the owner receive simultaneous durable notification intents and one shared window
of at most ten minutes, ending no later than game start. Final-four-hour transfers
are allowed. Browser closure and network loss do not trigger transfer.

POST `/ownership/claim` accepts only offer_id. It remains 503 until Milestone 5
integrates authoritative restrictions. There is no activation flag. Test subclasses
exercise claim logic without enabling production. Claimants must be invited,
confirmed students. User locks serialize their ownership quota changes; game locks
are acquired in UUID order. Maximum two CONFIRMED/IN_PROGRESS owned games applies
across sports and dates. Unique active-game keys prevent duplicate active rounds.
The winner becomes current owner; original creator and participation history remain.
Cancellation authority, penalty recipient, owner-leave guard, Undo Leave guard and
ownership quota queries now use effective current ownership. Original is_creator
remains historical; API is_owner describes authority. Old owner retains authority
until successful transfer; repeated claims return conflict without a new transfer.

GET `/ownership` is a read-only status view for confirmed participants/Coordinator.
Expiry is lazily resolved on ownership mutations and through `maintain_locked`
(caller owns the game lock and transaction). No successor closes the game without
penalty and releases reservations. No other remaining participant closes immediately.
Milestone 6 must schedule expiry and deliver/retry notification intents. Lifecycle
history records initiation, verified inability, transfer and timeout. Terminal-game
offers are closed lazily. Existing current owner remains on terminal game history.

Live schema verification, dedicated MySQL execution, and deployment remain pending.
Do not deploy code requiring new columns before an approved schema deployment.
Downgrade refuses when ownership history/current-owner assignments exist; prefer a
forward fix. Existing applied migrations are unchanged. The opt-in MySQL tests use
4C's explicitly authorized UUID-scoped disposable fixture and require all approved
migrations; they never apply migrations. Further restriction/quota races must be
tested against the final Milestone 5 integration before activation.

## Milestone 4C — Undo Leave foundation (not activated)

### Milestone 4D waitlist foundation (not activated)

Waitlist POST and claim POST routes under `/api/v1/games/{game_id}/waitlist`
remain fail-closed until Milestone 5 integrates restrictions. DELETE `/me`
removes membership without penalty; GET `/me` reports only the caller's status
and unexpired offer. No public switch enables gated operations.

Prepared migration `ab4d01000001` follows 4C and adds entries, shared offer rounds,
and per-recipient notification intents. It is NOT applied. It preserves existing
records and refuses downgrade when any waitlist history exists. Live schema and
MySQL verification are pending. Stop writers and obtain explicit approval before
deploying either migration; application code requires the matching schema.

Non-owner leave stages one shared offer for all waiting students with the same
deadline, at most ten minutes or game start, in the leave transaction. All
recipients receive durable SEAT_AVAILABLE intents simultaneously; actual in-app
and email delivery awaits Milestone 6. Claim locks the user and games in stable
order, rechecks conflicts/capacity, and allocates participation plus JOINED event
atomically. Losing claimants cannot exceed capacity. Repeated successful claims
return conflict without allocating another seat. Offer timeout removes offered
students from active waitlist state while retaining rows/history.

Expiry is currently processed lazily during waitlist mutations; the worker must
call `maintain_locked` under a game lock and commit for punctual background expiry.
Worker automation, delivery retries, and future ordinary join/recovery integration
must be completed before activation. Never infer real MySQL race correctness from
the isolated SQLite tests. The opt-in MySQL claim race uses the 4C UUID-scoped
fixture and requires its explicit test-write permission and both approved migrations.

The source includes recovery transaction logic, creator-leave protection, an
unapplied migration `f26c4a01b903`, and isolated/MySQL test coverage. This is not
deployment acceptance. Live schema verification and MySQL execution remain pending.
Do not apply migrations to either existing database without the owner's approval.

Ordinary creator leave now returns 409. Creator identity is not reassigned, and
legacy creator-LEFT records are not rewritten. Milestone 4E must update this guard
to current ownership when that separate field and workflow are introduced.

Successful non-owner leave returns `leave_event_id` and `undo_leave_deadline` in
the game response. MySQL time determines the leave timestamp. The deadline is two
minutes after the immutable LEFT event; exactly at the deadline recovery expires.
An accepted leave's recovery window can cross the four-hour cutoff. Available
capacity, rather than an individually numbered seat, determines restoration.

`POST /api/v1/games/{game_id}/participants/me/undo-leave` accepts UUID fields
`leave_event_id` and `request_id`. Production returns 503 until Milestone 5
implements BOTH authoritative service availability and transactional restriction
eligibility. There is no runtime enablement switch. Creation/join gates are unchanged.
Tests use explicit test doubles, which are not evidence of completed restrictions.

When integrated, restoration preserves the participant ID and appends UNDO_LEFT
plus a recovery-attempt record in one transaction. Expected denials return 409
with the attempt ID/outcome. Reuse the same request ID after uncertain network
delivery: replay returns the original outcome without another allocation. Reusing
it for a different game/event returns 409. Unknown/foreign leave events return 404
and do not create records referencing another student's history. An unavailable
restriction service returns 503 without a recovery attempt. Infrastructure outages
cannot guarantee a persisted attempt; the request UUID is the correlation key.

`GET /api/v1/games/{game_id}/leave-recovery-attempts?limit=50&offset=0` is
Coordinator-only, read-only investigation. It exposes actor/participant IDs only
to that role. It cannot force recovery, edit penalties, or transfer ownership.

Migration preparation: adds one append-only table, a scoped event uniqueness key,
and expands the participation-event CHECK to allow UNDO_LEFT. It performs no
legacy backfill, guessed timestamps, slot assignments, or record deletion.
Keep writers stopped during an approved migration. Inspect the actual schema and
revision first; MySQL DDL cannot be assumed to roll back atomically. Prefer a forward
fix. Downgrade refuses if recovery attempts or UNDO_LEFT history exist.

Isolated tests use temporary SQLite databases and offline MySQL DDL compilation.
The new MySQL tests never create tables or apply migrations. They require an
already migrated `test_unisport_ai`, separate TEST_DB credentials, and explicit
`TEST_DB_ALLOW_RECOVERY_WRITES=YES`. They insert unique fixture records and delete
only those records on teardown. Do not set that flag or run them without approval.
The seat-allocation race uses a test allocator because production joining remains
gated. Full real join/recovery races must be repeated after Milestone 5 integration.

## Overview

The authentication subsystem uses FastAPI, SQLAlchemy 2.x, MySQL 8 (InnoDB), Argon2id password hashing, SHA-256 hashed single-use email verification tokens, and PyJWT bearer access tokens.

## Database Compatibility

MySQL **8.0.16 or newer** is required. The Sports Catalog schema relies on enforced `CHECK` constraints for sport categories and game-format player limits; MySQL versions before 8.0.16 parse but ignore `CHECK` constraints.

Public registration creates `STUDENT` accounts only and restricts email addresses to the configured university domain allowlist (`UNIVERSITY_EMAIL_DOMAINS=kletech.ac.in`).

## Timestamp Convention

- Application datetimes are timezone-aware UTC values. MySQL connections establish UTC as the session timezone.
- Existing authentication and Sports Catalog timestamp columns retain their current database precision.
- New gameplay deadline and lifecycle timestamp columns must use SQLAlchemy `UTCDateTime(fsp=6)` and matching MySQL `DATETIME(6)` migration columns.
- Any model column declared with `UTCDateTime(fsp=6)` must have the same fractional-second precision in its migration.
- Python datetime microsecond support does not mean the database column preserves microseconds; verify the mapped SQL type and migration precision together.

## Authentication Workflows

### 1. Student Registration (`POST /api/v1/auth/register`)

- Accepts `full_name`, `email`, and `password` (`extra="forbid"` rejects role/status fields).
- Normalizes email to lowercase and enforces `UNIVERSITY_EMAIL_DOMAINS` (fails closed if empty).
- Hashes passwords with Argon2id (8–128 characters, at least one letter and one digit).
- Stores the new `User` (`role=STUDENT`, `is_email_verified=False`, `is_active=True`) and a SHA-256 hash of a random single-use verification token in `email_verification_tokens`.
- Sends verification instructions via the configured `EmailService`. If email delivery fails, the user account is preserved (`verification_email_sent: false`) so the student can request another email.

### 2. University Email Verification (`POST /api/v1/auth/verify-email`)

- Accepts `{"token": "<raw-token>"}`.
- Hashes the token with SHA-256, checks existence, non-revoked status, unused status, and expiration (`EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES`).
- Atomically marks the token as consumed (`used_at`), marks `users.is_email_verified = True`, and revokes any older unused tokens for that user.

### 3. Resend Verification (`POST /api/v1/auth/resend-verification`)

- Accepts `{"email": "<university-email>"}`.
- Uses shared MySQL-backed rate limiting (`auth_rate_limits`, keyed by SHA-256 hashed IP and email identifiers with `SELECT ... FOR UPDATE` row locking and batched expired-row cleanup) to enforce:
  - Per-IP quota (`RESEND_IP_RATE_LIMIT_MAX_REQUESTS` per `RESEND_IP_RATE_LIMIT_WINDOW_MINUTES`, honoring `X-Forwarded-For` **only** when the peer IP is in `TRUSTED_PROXY_IPS`).
  - Per-email cooldown (`EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS`) and successful resend quota (`EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW` for `PENDING`/`SENT` tokens per `EMAIL_VERIFICATION_RATE_LIMIT_WINDOW_MINUTES`).
  - Bounded transient SMTP failure retry allowance (`EMAIL_VERIFICATION_MAX_FAILED_ATTEMPTS_PER_WINDOW` for `FAILED` tokens), separate from the successful resend quota.
- Prevents overlapping `PENDING` token deliveries even when `EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS=0` using a lease of `SMTP_TIMEOUT_SECONDS + EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS`; stale `PENDING` tokens past the lease are automatically recovered as `FAILED` (revoked).
- Locks the user row (`SELECT ... FOR UPDATE`), commits a `PENDING` token, sends outside DB locks, and transitions only unrevoked `PENDING` tokens (`mark_delivery_sent` / `mark_delivery_failed` ownership checks). Earlier `SENT` tokens are revoked only after delivery succeeds, and an older SMTP request finishing or failing after its lease expired cannot mark a recovered token `SENT` or erase a newer attempt's cooldown/quota.
- Uses an **approximate soft cap** (`AUTH_RATE_LIMIT_MAX_ACTIVE_RECORDS`) evaluated once per unseen identifier via a lock-free indexed probe (`is_soft_capacity_reached`) after bounded multi-batch expired cleanup (`AUTH_RATE_LIMIT_CLEANUP_BATCH_SIZE`). Deliberately avoids a global table lock on every resend so concurrent users are not serialized; bursts near the limit can briefly exceed `AUTH_RATE_LIMIT_MAX_ACTIVE_RECORDS`. When pressure reaches the soft cap, unseen nonexistent/ineligible emails fail closed (`429`) while existing active unverified students continue working under per-user DB token limits (`email_verification_tokens`).
- **Deployment recommendation**: Configure reverse-proxy / API-gateway IP rate limiting (e.g., Nginx `limit_req`) in front of `/api/v1/auth/resend-verification` as the primary flood defense, set `TRUSTED_PROXY_IPS` only to explicit reverse-proxy IPs/CIDRs, and optionally run an external cron or MySQL event to purge `auth_rate_limits WHERE expires_at <= NOW()` off-peak.
- Returns a generic `200 OK` message whether the account is unverified, already verified, or nonexistent to prevent account enumeration.

### 4. Local Development Email Testing (Console Mode)

To test registration and email verification locally without SMTP credentials, set the following in `backend/.env`:

```env
APP_ENV=development
EMAIL_DELIVERY_MODE=console
```

In console mode, `EmailService` logs `[DEV CONSOLE EMAIL]` with the verification token and link to application logs. Console mode is permitted **only** when `APP_ENV` is `development`, `dev`, `local`, or `test`, and is blocked in `production`, `prod`, `staging`, or unknown environments. When `APP_ENV` is `production` or `prod`, startup validation also requires a non-placeholder `JWT_SECRET_KEY` (32+ non-whitespace characters) and valid `SMTP_HOST`/`SMTP_FROM_EMAIL` when `EMAIL_DELIVERY_MODE=smtp`.

### 5. Login (`POST /api/v1/auth/login`)

- Accepts `email` and `password`.
- Verifies password with Argon2id (returning generic `401 Unauthorized` for invalid credentials).
- Rejects unverified accounts (`403 Forbidden`) and inactive accounts (`403 Forbidden`).
- Issues a signed JWT access token containing `sub`, `role`, `type="access"`, `iat`, `exp`, and `jti`.

### 6. Protected Endpoints (`GET /api/v1/auth/me` & RBAC)

Include the access token in the `Authorization` header:

```http
Authorization: Bearer <access_token>
```

- `get_current_user` (`app/api/deps.py`) validates the Bearer JWT signature and expiration, reloads the authoritative `User` record from the database, and rejects missing, expired, malformed, deleted, inactive, or unverified users.
- `require_roles(*roles)` (`require_student`, `require_coordinator`, `require_admin`, `require_staff`) enforces role checks against the database user's `role`.

## Required Environment Variables

See `backend/.env.example` for all supported variables and safe placeholders:

- **Database**: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- **University domain**: `UNIVERSITY_EMAIL_DOMAINS` (`kletech.ac.in`)
- **JWT**: `JWT_SECRET_KEY` (32+ random characters; required for login/protected routes), `JWT_ALGORITHM` (`HS256`), `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` (`30`)
- **Email verification**: `EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES`, `EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS`, `EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW`, `EMAIL_VERIFICATION_RATE_LIMIT_WINDOW_MINUTES`, `EMAIL_DELIVERY_MODE` (`smtp` or dev-only `console`), `FRONTEND_VERIFY_EMAIL_URL`
- **SMTP** (when `EMAIL_DELIVERY_MODE=smtp`): `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_USE_TLS`, `SMTP_USE_SSL`

## Fixed campus timetable (Milestone 4B)

The slot engine generates four fixed campus-local slots (`14:00–15:00`, `15:00–16:00`, `16:00–17:00`, `17:00–18:00`) for today and the next four Asia/Kolkata calendar dates. Authenticated slot-list requests idempotently maintain this five-day window. Game creation currently fails closed until Milestone 5 restriction integration, so it does not generate slots. There is no persistent worker yet, so request-triggered maintenance cannot guarantee generation exactly at the date boundary while the service receives no traffic. Milestone 6 must run the same generation service from a persistent worker.

Slot-cancellation routes leave the authentication request session read-only and open a separate operation session bound to that request's engine. For whole-date cancellation, generation starts when its short-lived session first executes `ensure_window`; it captures the selected date's slot metadata, commits the idempotent window, and closes before the operation session's first database read. That operation transaction begins with unlocked reads to discover affected reservation, game, and creator IDs; its first row locks then follow user, game, slot, reservation order. The route builds the response and commits only after all cancellation changes are staged; any error rolls back that entire cancellation transaction, and `finally` closes the session. Generated window rows may remain if the later cancellation conflicts or rolls back; they are timetable maintenance, not a partial cancellation. Single-slot cancellation skips the generation transaction and begins its operation transaction with unlocked cancellation-candidate reads. SlotService reservation/release/cancellation methods do not commit caller-owned transactions (apart from the explicitly separate idempotent window-generation transaction). When game creation is enabled after Milestone 5, GameService must own one transaction containing the game, creator seat, creation event, and all slot reservations.

Students select a generated slot ID and an extension of 0, 15, 30, or 45 minutes; arbitrary start times are rejected. Any nonzero extension reserves the complete next slot, while student conflict checks use the actual playing interval. Sports Coordinators may view generated slots and cancel one slot or a campus date with a required reason. Cancelling a reserved slot cancels its confirmed game without a student penalty and releases the game's other reservation in the same transaction.

Games created before fixed slots have nullable slot metadata and are not assigned invented times or slots by the migration. Booking fails closed while any `CONFIRMED` or `IN_PROGRESS` legacy game lacks a slot mapping, because its actual duration is unknown. Inspect the deployment data and resolve such active games through an approved operational process before expecting new bookings to succeed. The migration refuses to fabricate historical leave timestamps; if legacy `LEFT` participants exist, migration preflight aborts before DDL and requires a reviewed history-resolution plan.

Game creation and joining intentionally return `503 Service Unavailable` until the authoritative Milestone 5 penalty restriction service exists. Game creation grants the creator a confirmed participant seat, so it must remain disabled alongside joining. The current `User` model cannot establish that a student is unrestricted; do not bypass this guard or infer restriction status from a penalty balance. Both operations may be enabled only after Milestone 5 integrates the authoritative restriction service.

### Resolving active legacy games before fixed-slot booking

The booking guard remains fail-closed while any `CONFIRMED` or `IN_PROGRESS` game lacks fixed-slot metadata or an actual playing end time. Before enabling booking, an authorized operator must inventory and review these games; do not assign guessed slot IDs or end times.

- For a `CONFIRMED` legacy game, obtain an explicit Coordinator decision. If cancellation is approved, use `POST /api/v1/games/{game_id}/coordinator-cancel` with a nonblank reason that identifies the legacy schedule issue. This records the cancellation and lifecycle event while preserving the game, participant, lifecycle, and penalty history; it does not invent slot metadata.
- For an `IN_PROGRESS` legacy game, this milestone has no supported completion or cancellation operation. Keep booking blocked and escalate for an approved, auditable resolution workflow. Do not silently change its status or timestamps, create slot reservations, or make direct database edits.

Record the reviewed game IDs, decision, authorized actor, and resolution evidence in the project’s approved operational audit process. The global booking guard can be considered clear only after no active unmapped records remain through supported, auditable actions. The `IN_PROGRESS` case requires a later approved lifecycle capability if it cannot otherwise be resolved safely.

### Milestone 4B migration deployment sequence

This migration's `LEFT`-participant preflight is an online data check, not a lock against application writes. A participant could become `LEFT` after the check if writers remain active. The migration therefore refuses offline SQL generation and is **not race-proof while writers are running**. Never treat generated SQL or a preflight run against a live-writing application as sufficient safety evidence.

For deployment, stop all application writers and place the service in maintenance/quiescent mode; inspect the legacy `LEFT` participant count; execute the Alembic upgrade online; verify schema revision, event backfill counts, and preserved legacy rows; then deploy or restart application code compatible with the new schema. If the preflight finds legacy `LEFT` rows, stop and obtain an approved history-preserving resolution—never invent a leave timestamp or omit those rows silently. Keep writers stopped until migration verification is complete.

`GameLifecycleEvent` and `GameParticipationEvent` use guarded ordinary ORM inserts and reject instance updates/deletes. Application code must never mutate these audit tables through bulk ORM `UPDATE`/`DELETE` or raw SQL; such paths bypass mapper hooks. Record new facts as new events.


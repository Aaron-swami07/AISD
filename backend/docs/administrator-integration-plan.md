# Administrator integration — source review, 14 December 2026

Operational-policy integration is now prepared in source behind the existing
closed administrator gate. Registration and creation enforce existing switches
only after approved activation, with shared current reads and fail-closed missing
settings. Existing registration is preserved before rollout. The earlier stored-
only implementation notes below describe history; see
[the current policy acceptance record](university-policy-integration.md) for 26
database-free checks and nine owner-approved MySQL cases that passed with scoped
cleanup restoring all 31 schema/count baselines. No migration, email or
application-database access occurred; production gates remain closed.

## Authenticated administrator browser acceptance completed

On 14 December 2026, owner-approved temporary verified Administrator and Student
accounts were created only on exclusively available unisport_ai_test. Read-only
preflight confirmed revision f80801000001, all 31 table definitions/counts, an
empty data baseline and no model/schema differences. The two accounts used real
password hashes and the ordinary login/JWT/profile flow. Passwords were kept in
an ignored local fixture-state file, never printed or saved in the browser.

Brave checks covered full desktop and a 400 × 641 responsive mobile viewport.
Administrator login loaded the real overview and directory; server-side search
reduced two loaded users to the matching Student. Analytics returned the empty
database's zero game totals with campus-date filters. Management controls remained
disabled, and settings/audit displayed their unavailable states. Reload restored
the Administrator session through the protected profile endpoint. Real identities
and long emails fit mobile cards and filters. Normal logout returned to login.

Student login reached the student dashboard. Direct navigation to /#/admin showed
Administrator access required on mobile and desktop, without administrator tabs
or data. The Student profile showed the authoritative verified role, and normal
logout cleared the session. A profile dashboard anchor had dark text on its dark
pill because the generic account-link selector overrode its color; a targeted
account-page authSubmit anchor rule restores white text. The corrected button was
visually rechecked in the browser. All 91 frontend tests and the production build
passed afterward.

The preview API was pinned to TEST_DB settings and rejected SQL writes, API writes
other than read-only login, and SMTP connections. No gate overrides or service
injections were used for this browser run. Only the two approved fixture inserts
and their scoped deletion wrote to the test database. Both preview services were
stopped; cleanup restored every original table definition/count (zero data rows)
and removed the local credential file. Task tabs were closed and responsive mode
and DevTools restored. No migrations, schema changes, emails, application-database
access or deployment activation occurred.

This completes scoped authenticated administrator read/gate browser acceptance
and supersedes earlier statements that it is pending. Populated game analytics,
enabled management/settings/audit writes, other browsers and physical mobile
devices were outside this run. Earlier labeled visual fixtures and the separate
HTTP/MySQL write-acceptance scenario remain distinct evidence. Production gates,
SMTP acceptance and the separately approved application rollout remain pending.

## Scoped administrator browser validation completed

Brave desktop (1523 × 728 content area) and responsive mobile (400 × 641)
inspection completed using the actual administrator React components inside the
separate labeled visual-preview harness. No authenticated database account was
created: read-only verification confirmed unisport_ai_test at f80801000001,
31 tables and zero non-version rows. The browser preview has no API proxy/database
connection; every non-GET API request is rejected. Populated settings/audit flags
exist only in these labeled visual fixtures and cannot activate a backend gate.

Two real integration defects were found and corrected: AdminLive's main element
was selected/hidden by the carousel's global page switch, and the section nav
inherited the carousel's global absolute navigation positioning. Admin content
now uses a div with role=main, and its section switcher uses role=navigation
without the conflicting element selectors. Accessibility landmarks and Liquid
Glass styling are retained. A rendering regression assertion covers both conflicts.

Observed checks: desktop overview, users/long identities and pagination (2 to 3
loaded users), analytics/status definitions, gated settings/audit, and populated
settings/audit snapshots. Mobile tabs and filters wrap; long user names/emails
remain within cards; analytics cards and before/after audit snapshots stack.
Script-like audit evidence remained visible plain text. Both disabled dialogs
were inspected on mobile with close/disabled-confirm buttons reachable by
scrolling; settings dialog controls were also checked at desktop width. No
confirmation was submitted. Responsive mode/DevTools were restored and the
task-created tab and temporary preview server were closed afterward.

All 91 frontend tests and the production build passed after the fixes. Expected
React Router development warnings and static-render useLayoutEffect warnings
were observed; no runtime exception appeared in the inspected browser console.
This is scoped visual/read interaction evidence on labeled fixtures, not a new
authenticated browser acceptance against MySQL or a cross-browser/device audit.
The earlier 29-check real-client HTTP/MySQL acceptance remains separate evidence.
No database writes, migrations, emails or deployment gate changes occurred in
this visual step. Wider regression/deployment activation remain pending.

## Administrator frontend HTTP/MySQL acceptance completed

On 14 December 2026 the owner approved the administrator HTTP/MySQL scenario on
exclusively available unisport_ai_test, including temporary users, settings/access
changes, audit writes and cleanup. The approved scenario passed: one test with
29 real JavaScript client checks (8 public-gate checks and 21 accepted-service
checks). Runtime was 1.56 seconds; one existing Starlette/httpx deprecation warning
was emitted. No application or test migration was run for this scenario.

The read-only preflight verified f80801000001, 31 tables, zero non-version rows
and no model/schema differences. The public phase verified real JWT/profile
authentication, student denial, closed capability flags and 503 gate responses.
Only the isolated server then injected AcceptedAdministration; no production
service or capability flag changed. Accepted checks exercised directory search,
role/status filters, credential redaction, empty game analytics with campus dates,
explicit settings initialization, version increments, request replay, stale
settings/access conflicts, role changes, audit records/text/filter/cursor behavior
and authorization revocation for an existing JWT after administrator demotion.

Harness: tests/run_admin_frontend_acceptance.py. Its subprocess rejects all
database targets except unisport_ai_test and blocks SMTP/SMTP_SSL. The fixture
also blocks application engine connections and pool checkouts. JWTs stay in
subprocess stdin/memory; no credentials, tokens or .env contents were printed.
Fixture cleanup restored reflected schema/counts; the independent final harness
comparison also verified all 31 SHOW CREATE TABLE definitions and row counts
against the pre-test baseline. Final revision: f80801000001; zero data rows.

This supersedes pending execution statements below for this scenario only.
Production gates remain closed. Authenticated browser visual/interaction checks,
broader regression on the final schema and deployment activation remain pending.

## Frontend integration source completed

The administrator frontend now consumes directory, analytics and capability reads;
settings/audit and access mutation clients follow their exact existing contracts.
False capabilities display unavailable states and disable access changes. Public
capabilities and AdministrationService activation remain unchanged. Explicit
commands carry reason, expected state/version and a stable in-memory request UUID;
the UI refreshes capability before submission and server data afterward. API
validation messages allowlist admin field names without copying rejected values.
The read-only test API now pins f80801000001 and allowlists administrator GETs only.

All 91 frontend mock/static tests and the build passed; 27 administrator backend
isolated checks passed. Fresh read-only test verification found f80801000001,
31 tables, no data rows and no model/schema differences. No additional MySQL writes,
emails or migrations occurred in this frontend step.

One prepared scenario in tests/test_admin_frontend_mysql.py has been collected
only. Before fixture setup it requires FRONTEND_ADMIN_WRITE_APPROVED=1; its reused
test fixture also requires ADMIN_MYSQL_WRITE_APPROVED=1 and the empty, exclusive
test database at f80801000001. Approval must explicitly cover temporary users,
settings initialization/update, role changes, audit writes and scoped cleanup.
No game fixtures or schema changes are needed. It uses real JS modules over a
temporary loopback server and JWTs passed only through subprocess stdin. It
checks public gates first, then injects the test-local service only in that isolated
server. Capability flags remain closed throughout. There is no production override.
The same fixture blocks app engine connection/checkouts and SMTP and verifies
all table counts/reflected schema after cleanup. Browser visual/interactive
acceptance for the administrator UI is still separate and pending.

## Approved MySQL migration and acceptance completed

On 14 December 2026 the owner approved applying f80801000001 only to the exclusively
available unisport_ai_test and running the 18 prepared cases with test-owned cleanup.
The approved run completed successfully: 18 passed in 3.45 seconds. One existing
Starlette/httpx deprecation warning was emitted; there were no test failures.

Read-only preflight confirmed revision e70701000001, 29 tables, no data rows and
no model/schema differences for the existing schema. Alembic applied exactly
e70701000001 -> f80801000001 using dedicated TEST_DB values mapped only into the
migration child process. Post-migration verification confirmed 31 tables, no seed
rows, unchanged existing table definitions and agreement with current models.

Each acceptance fixture restored its reflected schema/count baseline. A final
independent SHOW CREATE TABLE/count comparison across all 31 tables also matched
the post-migration baseline, with zero non-version data rows and unchanged revision.
Temporary settings, users, audit events and sport/format/game/participation records
were removed only within test-owned scope. No applied migration was rewritten.

Harness: tests/run_admin_acceptance.py. Child processes deny every database target
except unisport_ai_test and block SMTP/SMTP_SSL. The acceptance fixtures additionally
block both connections and pool checkouts on the application engine. Application
database credentials were not redirected in the test process; authentication used
explicit test-engine dependency overrides. No .env file was modified and no
credentials or JWTs were printed. An initial harness invocation stopped on an
import-path error before any connection or DDL; correcting the script search path
allowed the approved run to proceed.

The source AdministrationService gate and capability flags remain closed. Passing
these tests did not activate public mutation/settings/audit endpoints. Application
schema verification/migration, wider regression on the new test revision, frontend
administrator wiring and final activation review remain separate work. Earlier
prepared/pending paragraphs below describe the pre-acceptance design history;
this completion record supersedes their test-migration pending status only.

## Administrator services prepared (public gate closed)

AdministrationService now implements explicit settings initialization/update,
role/active-state changes, private audit reads and bounded paired time/UUID audit
pagination. Schemas forbid unknown fields and require strict booleans, expected
access state/settings version, UUID request ID and a nonblank reason. Snapshots
are built from explicit role/active or settings allowlists. No password/token,
actor identity or client timestamp is accepted as command authority.

Every mutation uses its own fresh Session/transaction. Lock order is singleton
settings, then sorted actor/target users; authority is checked again under locks.
Role changes require initialized settings. Initial settings values must be
explicit and are audited without historical backfill. Version conflicts/no-op
changes are rejected. Self-access edits are forbidden; active administrator
promotion requires verification, and the last active verified administrator is
protected. Deactivation or moving a Student into a staff role is blocked while
they own or participate in a CONFIRMED/IN_PROGRESS game. This intentionally
requires resolving commitments first; no ownership/history is silently rewritten.
Cross-service join/ownership concurrency still needs final activation review.

Actor/request uniqueness and a canonical payload hash make explicit same-ID
replay return its original audit result. A changed payload conflicts, and revoked
actors cannot replay privileged commands. Audit failure rolls back the associated
access/settings change. Lock/connection failures roll back and return unavailable;
there is no automatic retry. Concurrent first initialization may encounter MySQL
gap-lock contention; an explicit same-ID retry is supported after rollback.

Prepared endpoints: PATCH /admin/users/{id}/access, GET/PUT /admin/settings and
GET /admin/audit. All use existing authoritative Administrator authentication.
The default service refuses them before storage access. Capabilities remain false
for user management/configuration/audit; no public switch or test flag activates
the production service. Operational settings are stored only; registration,
booking policy and deployment gates have not been wired to or overridden by them.

The unapplied f80801000001 check expressions use LENGTH(TRIM(...)) > 0, preserving
the nonblank invariant in MySQL and isolated SQLite. No applied migration was
rewritten and no migration was run.

Validation for this service step: 27 focused administrator API/service/schema
checks passed using mocks or in-memory SQLite, plus 77 existing game API regression
checks passed on isolated SQLite fixtures. The 18 prepared MySQL cases were
collected only, without fixture setup or database connections. No MySQL writes,
schema application or external email occurred. The isolated checks establish
transaction/contract behavior but do not prove MySQL locking correctness.

Prepared MySQL suite: tests/test_administration_mysql.py, 18 cases. It requires
explicit ADMIN_MYSQL_WRITE_APPROVED=1, the dedicated unisport_ai_test at
f80801000001 and an exclusively available empty baseline. It blocks application
engine connections/checkouts and SMTP. Cases include settings/access races,
cross-administrator demotion with authority recheck, initialization races,
same-ID claims, rollback, replay mismatch, stale state, unverified promotion,
audit pagination, immutable evidence, real JWT/HTTP authorization/revocation,
closed public gates and active game ownership/participation protection.
Only test-owned users/settings/audit and temporary sport/format/legacy-style game
fixtures are cleaned up. All table counts and reflected schema definitions must
match baseline afterward. Collection is read-only; this suite has NOT run.

Next approval boundary: separately approve applying f80801000001 only to the test
database and executing these 18 cases with the described fixture writes/cleanup.
Verify the schema again before application. Do not use generic Alembic with the
application .env: it resolves DB_*, not TEST_DB_* automatically. No application DB
migration/write or email delivery is covered by that future test approval.

## Approved source preparation completed

Read-only verification subsequently succeeded outside the sandbox on 14 December
2026. The sandbox attempt failed with MySQL error 2003; the same dedicated TEST_DB
connection succeeded with host access. Resolved database: unisport_ai_test;
revision e70701000001; 29 tables; zero non-version rows. Alembic compare_metadata
reported no differences before source changes (type comparison enabled, server
default comparison disabled). Reflection covered 130 foreign/unique/check
constraints and 87 indexes. This is not verification of unisport_ai. No application
connection, data write or migration was performed.

Prepared migration f80801000001 follows e70701000001. It creates only
university_settings and administrative_audit_events; there is no seed, backfill,
ALTER of existing tables or historical-value invention. Existing test schema is
intentionally behind the new source head until a separately approved migration.
Fifteen offline/mock tests passed, including MySQL DDL compilation, model/migration
signatures, downgrade safeguards and existing administrator read checks. No
database was created by these tests. Runtime MySQL constraints/concurrency have
not been tested for these new tables.

Settings have an explicit singleton ID=1, positive version, campus name (80),
announcement (240), registration_enabled, lobby_creation_enabled, modifying user
and UTC microsecond timestamp. No defaults are assigned. These fields correspond
to existing admin UI options, but are not wired into application behavior yet.
Initialization needs owner-approved values and an audit event in one transaction;
missing singleton must block future admin mutations, never trigger implicit seed.
Future effective registration/creation permission must combine these operational
switches with all existing policy checks and deployment gates, never replace them.

Audit includes actor/optional target user, optional settings singleton, action,
reason, before/after JSON, request UUID, payload hash and UTC timestamp. All FKs
restrict deletion. The action/target check selects exactly a user or settings
target. Actor/request uniqueness supports idempotency; ordered time/ID and target
indexes support audit pagination. User-access snapshots must allowlist only role
and active status; settings snapshots must allowlist the settings fields/version.
Never store credentials, tokens or unrelated personal/case evidence in JSON.
These payload rules remain a required service-layer implementation, not a claim
that SQL JSON columns enforce redaction.

The ORM rejects audit updates/deletes; raw SQL/bulk operations are not prevented
by those hooks. Future production DB privileges and services must enforce append
only use. Settings mapper version checking is enabled with explicit version
increments; future mutation services must lock the singleton first, reauthenticate
the actor, then lock affected users and check the last active administrator.
Neither mapper configuration nor schema alone supplies that concurrency guarantee.

Rollback: disable future mutation routes and preserve tables/history. Downgrade
refuses offline execution, requires explicit allow_empty_admin_downgrade=true and
refuses either populated table. It is still destructive and requires separate
owner approval. MySQL DDL is not assumed atomic. Do not apply this migration yet.

## Implemented read foundation

GET /api/v1/admin/users supports bounded UUID keyset pagination, literal name/email
search, role and active filters. Only explicit public directory fields are selected.
GET /api/v1/admin/analytics groups games by current status over an inclusive campus
date range (at most 366 days); cancelled games remain explicit and non-cancelled
means all states except CANCELLED. It does not claim attendance or participation
rates. GET /api/v1/admin/capabilities reports mutation/config/audit unavailable.
All routes use the existing authoritative administrator dependency and no-store
responses. Existing deployment gates are untouched. Frontend wiring is pending.

Nine API/unit checks passed using mocks without database connections or fixture
writes. They cover role denial, response projection, pagination, date boundaries
and disabled write capabilities. They do not constitute real JWT/MySQL acceptance.

Read-only TEST_DB connection attempted on 14 December 2026 with the target locked
to unisport_ai_test; it failed with OperationalError. No credentials were printed.
Current schema/revision/records remain unverified in this step. No migrations,
database writes or schema changes occurred.

## Schema proposal requiring approval and successful verification

Role and suspension writes need atomic audit persistence. Proposed additive tables:
administrative_audit_events (UUID primary key, actor/target users with RESTRICT
foreign keys, action, reason, redacted before/after JSON, request UUID and payload
hash, UTC timestamp; unique actor/request and timestamp/ID pagination index), and
university_settings (singleton key, version, approved booking/registration settings,
updated timestamp). A locked settings singleton can serialize administrator changes
to protect the last active administrator. Precise settings fields must be reconciled
with existing booking/registration policy before implementation; no generic JSON
configuration should bypass deployment gates.

Existing users and games need no rewritten records or historical audit backfill.
Initial settings require explicitly approved semantic defaults. Prepare a new
additive Alembic migration only after approval; do not rewrite applied migrations.
Test first on the dedicated test database after separate write/migration approval,
including concurrent last-admin changes, idempotency and audit rollback. Operational
rollback disables mutation routes and retains audit records; dropping populated
audit/settings tables is not a safe rollback. Existing primary/foreign keys and
historical records must remain intact. Full schema comparison is still a prerequisite.

The registered API routers do not provide an administrator user directory, role
mutation, aggregate analytics, shared configuration or administrative audit API.
The existing User model already owns role and is_active; preserve that model and
its keys. GameLifecycleEvent is game history, not a replacement general admin log.
No live schema verification or database writes were performed for this review.

The authenticated /admin frontend now displays explicit unavailable states and
the authenticated profile. It no longer opens the local demo management UI.
It creates no demo records, requests no invented endpoints and submits no writes.
All backend authorization and deployment gates still require their own approval.

## Proposed implementation sequence

1. Read-only verification of models, relationships, all Alembic history, actual
   test schema/revision, indexes and legacy records before database development.
   Reconcile differences before finalizing schema changes. Never infer application
   schema parity from test migration success.
2. Add administrator-only paginated directory reads with explicit response fields
   (never password hashes or verification tokens). Define server-side search and
   filters; derive the actor from JWT. Add aggregate analytics with explicit campus
   date boundaries, cancelled-game handling and documented denominators.
3. Design an append-only administrative audit table and versioned shared settings
   only where existing models cannot satisfy approved requirements. Prepare the
   precise additive migration, safe legacy handling and rollback proposal for
   owner approval. Do not apply a migration during source implementation.
4. Implement role/active-state changes with reason, immutable audit entry and
   transaction locking. Prevent self-demotion/deactivation and removal of the last
   active administrator under concurrent changes. Re-check current roles on every
   request. Explicitly decide how disabling an owner affects existing games before
   enabling account suspension; preserve history and ownership identity.
5. Connect UI reads, confirmations, field validation, conflict refresh and audit
   pagination. Never optimistically grant privileges or retry writes automatically.
   Configuration must not activate any deployment gate. Existing games must retain
   their original rules/history when future-booking settings change.

## Required acceptance evidence

Isolated API tests: unauthenticated/Student/Coordinator denial, explicit response
redaction, filter/cursor validation, timezone boundaries, aggregate definitions,
disabled controls, and local storage unable to grant privileges.

Owner-approved MySQL tests on exclusively available unisport_ai_test: simultaneous
last-administrator demotions, conflicting role updates, role revocation during a
request, audit atomicity/rollback, settings version conflicts and immutable game
history. HTTP tests must use actual frontend clients and test-owned fixtures.
Block application DB connections and SMTP; compare schema and table counts with
baseline after scoped cleanup. New writes require approval.

Activation remains separate: verified application schema, approved migrations,
backups/restore procedure, full regression on the final schema, SMTP acceptance
and an owner-approved rollout. A passing visual fixture check does not activate it.

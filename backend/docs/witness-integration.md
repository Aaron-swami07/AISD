# Private witness discovery and statements — acceptance, 14 December 2026

## Approved MySQL acceptance completed

With explicit owner approval and exclusive availability of unisport_ai_test,
the prepared eight-test suite passed in 3.57 seconds with no skips. Read-only
preflight confirmed f80801000001, all 31 tables, zero non-version rows and no
model/schema differences. Discovery/privacy/pagination, one-statement replay,
membership changes, staging rollback, duplicate submissions and statement-versus-
review races all passed using real MySQL transactions and row locks.

The embedded real JavaScript-client HTTP scenario passed 18 checks: three
confirmed that public discovery/eligibility/submission remain gated, then 15
exercised the isolated test service, minimal context, fresh form eligibility,
statement/replay, My cases and restricted evidence visibility. Test-local service
injection changed no production gate; authoritative authentication and membership
rules remained in use. One existing Starlette/httpx deprecation warning remains.

Test-owned fixtures and case/lifecycle/private-notification records were removed.
Final verification restored all 31 original table definitions/counts, zero data
rows and the unchanged revision. SMTP and other database connections were blocked.
No migrations, schema changes, external emails or access to unisport_ai occurred.

This completes scoped witness MySQL acceptance alongside the earlier source,
database-free and labeled desktop/mobile visual checks. It is not a new
authenticated browser run against MySQL, final combined regression or deployment
approval. Production gates remain closed. Additional database writes require new
approval. The prepared/unexecuted status below is superseded by this result.

## Scope and privacy boundary

Lobby attendance now includes a Supporting statements panel using two new reads:

- GET /api/v1/games/{game_id}/witness-opportunities
- GET /api/v1/no-show-reports/{report_id}/witness-eligibility

Both use the existing AttendanceService activation gate before SQL. No production
gate, model, relationship, environment configuration or migration changed. The
read-only test preview permits only these new GET routes in addition to its
existing allowlist; SQL writes and SMTP remain blocked there.

An active verified user must be a CONFIRMED participant in the exact game,
separate from the reporter and reported participant, with no previous supporting
statement and no final decision. Ownership, roster visibility, Administrator or
Coordinator role alone never grants witness discovery. Existing staff participants
can witness under the same membership rules; involved coordinators still recuse.
No new attendance/check-in prerequisite or submission deadline was invented:
the existing statement command accepts one observation until final review, even
after the reported student's 24-hour response window closes.

Discovery selects only report reference, game reference, reported player's name
and report time plus can_submit=true. It never loads original report/evidence
columns, reporter identities, other statements or student response text. The
reported player's name is the minimum disclosed identity needed to describe an
observation; this limited disclosure is restricted to eligible game participants.
Discovery does not grant case-detail access. Eligible witnesses receive a new
eligibility check when opening the form; the existing transaction then rechecks
current membership/parties/final state under its user/game/case locks on submit.

Case eligibility returns the same 404 for missing, unrelated, resolved,
already-submitted and reporter/target contexts. Game discovery returns the same
404 for a missing/unrelated game or absent confirmed membership. Eligible games
with no outstanding opportunities return an empty list. Inactive/unverified
accounts retain their existing authentication/authorization rejection.

The statement transaction now rejects unrelated new submissions before checking
whether a final decision exists. Missing/unrelated statement references share a
generic witness-unavailable 404. This closes a final-state inference path without
opening case evidence. Existing same-ID/same-payload replay, duplicate-statement
uniqueness, atomic lifecycle/notification staging and immutable case facts remain.
Replays return only the actor's previously submitted fact, never others' evidence.
After success, the existing case view lets an ordinary witness read only their own
statement and limited case context; reporter/target/coordinator access is unchanged.
No new broadcast or witness-invitation notifications are sent to the game roster.

## Read and frontend behavior

Reads use no_autoflush, select-only queries, private/no-store caching and bounded
paired time/UUID pagination (maximum 50). They do not lock rows, commit, advance
lifecycle, generate slots, record attendance, add penalties or expire cases.
Missing storage returns a redacted unavailable message. Query and response
projections are explicitly allowlisted; no ORM entity is dumped for discovery.

The Liquid Glass panel shows minimal cards, empty/unavailable states, independent
refresh/retry and older-page loading. Fresh eligibility must match the selected
game and report before opening the statement dialog. Only request_id, trimmed
statement and optional text evidence are submitted through the existing endpoint.
The server derives witness identity/participant, timestamp and case authority.
The dialog explains who can read the statement, shows bounded text fields, freezes
the payload/request UUID for an explicit uncertain-network retry and blocks
403/404/409/503 errors until closing and refreshing. It never auto-submits or
auto-retries. Successful submission opens the restricted My cases view.

## Completed verification (no database writes)

Read-only preflight verified only unisport_ai_test at f80801000001: 31 tables,
zero non-version rows, model/schema parity and matching Alembic head. Existing
attendance/participation foreign keys, indexes and unique constraints were
inspected. The existing schema supports this feature; no migration is necessary.
A subsequent SELECT-only smoke check executed the real minimal witness query on
the empty test database and compared all 31 schema definitions/counts unchanged.
No application database connection, fixture write, migration or email occurred.

Sixteen new database-free witness checks plus 46 student/policy checks passed
(62 total). These block database connections/pool checkout and SMTP, with no
SQLite setup or database writes. They cover public gates before SQL, Student and
staff membership boundaries, minimal query/response projection, pagination,
authentication, uniform 404s, invalid cursors and redacted storage failures.
All 99 frontend tests and the production build passed, including client command
allowlisting, immutable evidence, matching eligibility context and escaped dialog/
opportunity markup. Existing dependency/static-render warnings remain.

Brave visual-fixture checks passed at desktop and 400 × 641 responsive viewport:
minimal opportunity/long-name wrapping, fresh-eligibility dialog opening, privacy
explanation, bounded text fields, disabled empty confirmation, reachable Close,
empty opportunities and closed-gate unavailable view. No statement was submitted.
Expected simulated 503 and existing React Router warnings appeared; no runtime
exception appeared in the populated view. The labeled fixture server has no DB
or authentication connection and rejects every non-GET API call. Responsive mode
and DevTools were restored; task tab/server were closed. This is scoped visual
evidence, not authenticated browser/MySQL acceptance.

## MySQL acceptance coverage and execution safeguards

The eight passed tests in tests/test_witness_mysql.py cover:

1. Minimal actor-scoped discovery, pagination, read-only facts and staff-without-
   membership denial.
2. One supporting statement, same-request replay, changed-payload conflict,
   witness evidence redaction and private notification recipients.
3. Departed participants, reporter/target and unrelated accounts rejected after
   discovery without new statement facts.
4. Notification staging failure rolls back statement, lifecycle fact and outbox.
5. Simultaneous duplicate witness submissions preserve one immutable statement.
6. Statement versus final review serializes; final decisions forbid late facts.
7. Concurrent membership change after discovery is rechecked by the command.
8. Actual JavaScript clients over HTTP/MySQL check public gates first, then an
   isolated test attendance instance exercises discovery, fresh eligibility,
   supporting submission/replay, My cases and private evidence visibility.

tests/run_witness_acceptance.py requires exclusive empty unisport_ai_test at
f80801000001, verifies schema/models/counts read-only before fixture creation,
blocks other database connections and SMTP, and compares all 31 definitions/
counts after scoped cleanup. It contains no migration or schema-creation path.
Test-local service injection changes no production gate or capability. A controlled
case clock permits exact review boundaries; MySQL supplies real row locking.

Execution requires owner approval for temporary nine-user/catalog/game/single-
slot/participation fixtures, reports/responses/statements/decisions, lifecycle and
private notification/outbox writes, deliberate membership changes, and test-owned
cleanup. No emails are delivered. Cleanup removes only the scoped children and
parents, preserving the original empty baseline. No settings/access commands or
application database writes occurred in this run. Existing attendance SQLite
regressions and broader final-schema regression have not been rerun in this step;
their fixture writes also require approval. Production activation stays separate.

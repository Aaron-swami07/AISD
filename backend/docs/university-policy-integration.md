# University operational policy — acceptance, 14 December 2026

## MySQL acceptance completed

With explicit owner approval and exclusive availability of unisport_ai_test,
tests/run_university_policy_acceptance.py passed all nine MySQL cases in 3.17
seconds, with no skips. Read-only preflight confirmed the exact test target,
revision f80801000001, 31 tables, zero non-version rows and no model/schema
differences. Both admitted-operation versus settings-disable races and both
stale-identity checks passed using MySQL shared/exclusive row locks. Registration,
verification/password-JWT login and real fixed-slot creation also passed within
the scoped scenarios. One existing Starlette/httpx deprecation warning remains.

Test-local activation seams exercised the prepared services only in the child
process; no production activation code changed. Verification email data was
captured only in memory, with SMTP and other database connections blocked. No
external email, migration, schema change or access to unisport_ai occurred.

Fixture teardown and the runner's final verification restored all 31 original
table definitions/counts, zero data rows and the unchanged revision. This
completes the scoped settings-policy MySQL acceptance, not full cross-service
regression or deployment approval. All production gates remain closed. The
next functional item is the student joined-game schedule and personal waitlist
summary; additional database writes still require separate approval.

## Scope and activation

Registration and lobby creation now consult the existing university_settings
switches through UniversityPolicyService. No models, relationships, migrations,
constraints, environment files or database records were changed. The latest
approved browser-fixture cleanup verified f80801000001 and restored all 31
schema/count baselines; this source step made no new live database connection.

Enforcement is staged behind AdministrationService.require_activation. Its
unchanged closed behavior now raises a specific AdminActivationPending subtype
of AdminUnavailable. Only that explicit pre-rollout condition preserves existing
registration/creation behavior without querying a possibly unapplied settings
table. Any other activation failure is unavailable, not permission to continue.
There is no runtime/environment/frontend activation flag. Removing the existing
administrator gate remains a separate owner-approved deployment decision.

After activation, absent settings or storage failures return a redacted 503.
No default settings are invented or automatically seeded. A false registration
switch rejects new registration before user creation, hashing, token creation or
email delivery. A false creation switch rejects new lobbies before user locks,
restriction-state changes, timetable generation or game insertion. Both endpoints
surface a paused/unavailable response without automatic retries.

Creation still checks its restriction deployment gate first. Enabling a setting
cannot grant eligibility or bypass that gate, format/capacity checks, the two-game
ownership limit, overlap checks, row locking or fixed-slot reservation rules.
Joining uses its existing restriction checks and is not governed by a switch
specifically named lobby_creation_enabled. Existing accounts can still verify,
resend and log in; existing games, ownership and history are not rewritten.
Campus name/announcement remain administrative values in this scoped step.

## Transaction order and race semantics

The policy SELECT uses a current shared locking read of singleton ID 1 and
populate_existing=True, avoiding an old REPEATABLE READ snapshot or ORM identity.
The caller retains the shared lock until its creation commit or rollback. The
policy service itself performs no commit, rollback, seeding or ORM writes.
Administrator settings updates already acquire an exclusive lock on this row.
Lock order is settings -> users -> games/slots; creation discards authentication's
snapshot before acquiring these locks. Registration sends email only after its
account/token commit, outside the settings lock.

An operation admitted first may finish before a disabling settings update; the
update waits and then commits. If disabling commits first, the subsequent current
read rejects the operation. This defines ordering without changing existing
records or cancelling already admitted transactions. Enabling registration still
requires the university domain and password rules. The scoped real MySQL races
above validate this ordering; wider cross-service acceptance remains separate.

## Validation completed without databases

Seventeen new mock/HTTP/SQL-compilation checks plus nine existing administrator
read checks passed (26). Connections, pool checkout and SMTP are explicitly
blocked in the new unit suite. Coverage includes closed gates before SQL, both
switch values, missing settings, redacted storage failures, no write/email side
effects on rejection, domain validation, creation lock order, join independence
and endpoint 503 responses. All 91 frontend tests and the production build passed.
Existing Starlette/httpx and static-render warnings remain.

The nine passed MySQL cases cover:

1. Paused registration creates no user, token or delivery.
2. Active policy with absent settings rejects both operations without seeding.
3. Real registration uses local email capture; later pausing does not prevent
   verification and password/JWT login for that account.
4. Paused creation generates no timetable or game rows.
5. Enabled creation uses real restrictions and booking; later disabling preserves
   the game; restoring the public restriction gate still rejects new creation.
6. Registration admitted first holds its lock until account/token commit, then
   a concurrent administrator disable completes; the next request is rejected.
7. The equivalent lobby-creation versus settings-disable race.
8. A committed registration disable is honored despite an older ORM snapshot.
9. The equivalent creation-disable stale-snapshot check.

## Execution safety and remaining activation boundary

Before execution, obtain owner approval for these nine tests and exclusive use
of unisport_ai_test. tests/run_university_policy_acceptance.py performs a fresh
read-only target/revision/schema/count/model comparison, refuses any target other
than that database and any revision other than f80801000001, and requires an empty
baseline. It has no migration or schema-creation path. Its child process blocks
all other database connections and SMTP. Test-local activation seams exercise
prepared paths without changing public service code or deployment capabilities.

Required writes: UUID-scoped administrator/student/catalog fixtures, explicit
settings changes and their immutable audit rows, registration users/tokens,
verification, generated timetable rows, game/participation/lifecycle records,
restriction state and notifications, and test-owned cleanup. EmailService is
captured locally in memory; no SMTP connection or external email is permitted.
Cleanup removes only scoped children/users/catalog and unreferenced generated
slots, then compares all 31 table definitions/counts with baseline. Existing
records are never reset. No application database connection is permitted.

No new schema rollback is required. Operational rollback means keeping the
administrator/restriction gates closed, with no changes to historical data.
Application schema verification, explicit singleton initialization, final
cross-service regression, SMTP acceptance and approved activation remain separate.

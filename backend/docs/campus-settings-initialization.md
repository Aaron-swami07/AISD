# Campus settings initialization — application completed and verified

## Application result — 15 December 2026

The owner explicitly approved the two application inserts. Fresh read-only
preflight verified the active verified Administrator, exact final schema and empty
settings/audit tables; a private HMAC baseline of all existing business records
was captured. The local hidden-password initializer completed with exit code zero
and status INITIALIZED, version 1, new_rows=2. No password or JWT was saved.

Independent server-enforced read-only inspection confirmed exactly one settings
row (ID 1/version 1) for KLE TECHNOLOGICAL UNIVERSITY, empty announcement,
registration_enabled=false and lobby_creation_enabled=false, plus exactly one
SETTINGS_INITIALIZED audit. Its actor matches the verified Administrator, and
before/after state, request UUID, fingerprint, reason and real timestamp match
the approved command. The settings/audit timestamps match. See
[the independent application result](campus-settings-application-result.json) and
[the read-only verifier](../ops/read_campus_settings_result.py).

All pre-existing records match the private baseline; schema remains at
f80801000001 with 31 model-consistent tables. No test database access, migrations,
workers, external emails or API gate activation occurred in the application step.
The read-only verification performed zero writes. Stored paused policy values do
not themselves activate the existing gated policy enforcement.

The application request/result and preservation baseline remain private under
.local-ops/setup. Historical pending/not-applied statements below are superseded
by this completed result. No repeat apply or policy change is authorized. The next
stage is source activation readiness review and separate approval; all three
current deployment guards still raise.

## Approved test execution completed — 15 December 2026

All eight owner-approved MySQL acceptance cases passed on exclusively available
`unisport_ai_test`, with zero errors, failures or skips. See
[the actual test result](campus-settings-mysql-result.json). Tests exercised real
settings/audit inserts, verified-actor authority, exact retries, conflicts, failure
rollback after both flushes, concurrent initializer admission, fresh authority
recheck and rejection of enabled policies/nonzero initial versions.

UUID-scoped fixture cleanup restored all 31 schema definitions and table counts
after every case and at suite completion. A separate read-only preflight confirmed
revision f80801000001, 31 model-consistent tables and zero non-version rows after
the run. No application database was accessed, no migrations/schema changes or
emails occurred, and all source gates remain closed. No worker was started.

Application settings have not been initialized. The private application request
and paused proposal remain ready, but their two inserts require separate owner
approval and hidden local entry of the existing Administrator password. The
completed test approval is not permission for application writes or activation.
The pending/unrun descriptions below are preparation history superseded by this
completed test result; further test writes still need fresh authorization.

Date: 15 December 2026. Staff provisioning, console verification and read-only
login/JWT/profile acceptance are complete. The present step prepares only initial
campus settings and a corresponding audit event. No database writes, migrations,
workers, external emails or feature activation occurred in this preparation.

## Exact proposed initial values

| Field | Proposed value |
| --- | --- |
| Settings ID / version | 1 / 1 |
| Campus | KLE TECHNOLOGICAL UNIVERSITY |
| Announcement | Empty string |
| Registration enabled | false |
| Lobby creation enabled | false |
| Actor | The existing, authenticated, active verified Administrator |
| Reason | Owner-approved initial campus settings with registration and lobby creation paused. |
| Audit action | SETTINGS_INITIALIZED |

The [read-only application preflight](campus-settings-preflight.json) confirmed
the schema at f80801000001, the verified active Administrator and zero existing
settings/audit rows. These values are a proposal, not permission to insert.
The empty announcement is explicitly visible for review; no default content or
historical initialization time is invented.

## Prepared source and private requests

- [Initializer](../ops/campus_settings.py), defaulting to offline preview.
- [Offline checks](../ops/test_campus_settings_offline.py).
- [Eight prepared MySQL cases](../ops/campus_settings_mysql_cases.py).
- [Guarded MySQL runner](../ops/run_campus_settings_acceptance.py).

Preview of the actual private proposal passed with exactly one settings insert
and one audit insert, zero connections and no activation. The proposal digest is
`1ba3b2b6ee833374edf211a300a3a59b0cc94fa315f71b141aeef85b69480140`.
Stable request UUIDs are prepared locally in the restricted, Git-ignored files
`campus-settings.application.request.json` and `campus-settings.test.request.json`.
They hold target/digest/request metadata, no passwords or tokens. They were not
submitted to either database. Reuse the same request after an uncertain outcome;
do not generate another UUID to circumvent a conflict.

The three command modes are intentionally distinct:

```powershell
# Offline preview only
.\.venv\Scripts\python.exe -B -m ops.campus_settings --plan .local-ops\setup\proposal.json

# Private local request metadata only, no DB
.\.venv\Scripts\python.exe -B -m ops.campus_settings --plan .local-ops\setup\proposal.json --prepare-request --target application
```

The --apply path remains unexecuted and requires new explicit owner write approval,
an exact proposal digest, selected application/test target and matching private
request. It is not authorized by preparing the command or request files.

## One-time transaction and authentication contract

The standalone initializer is not an administrator API route and does not replace,
patch, subclass or call a successful version of any activation guard. All existing
API gates remain closed. It supports initial paused settings only; it cannot
update access roles, change existing settings, unpause a switch or seed other data.

Before a future apply, it validates final schema and prompts locally for the
existing Administrator password using hidden input. Actual authentication and
JWT validation run on independent server-enforced read-only sessions; returned
password/JWT references are discarded, never printed or saved. This preparation
did not prompt for a real password or perform login again. The authenticated ID
must match the planned Administrator, and authority is rechecked under the write
transaction's current user lock. No offline actor assertion grants authority.

On the separate write connection, an advisory lock serializes initializer runs.
Its fresh Session locks settings first, then the Administrator, matching current
administration lock order. The insert transaction requires current verified,
active Administrator authority. It writes version-1 singleton settings, flushes
the parent, writes its genuine immutable audit and flushes again, then commits
both together. The audit has before_state={}, the exact after_state with version
1, real actor, stable request UUID and a database-UTC timestamp shared with the
settings update. Its payload hash uses the existing AdministrationService command
fingerprint format. No migration or new audit event type is required.

If the exact request/audit/settings already match, a verified authorized caller
receives ALREADY_INITIALIZED without inserts or timestamp changes. A differing
request, payload, actor, existing settings or partial/mismatched audit state is a
conflict; there is no update, deletion, merge or repair path. The same request ID
cannot be reused for different content. Any transactional failure rolls back both
inserts. Receipt-file failure after commit requires read-only inspection before
retry, not assumption that the database is empty.

The target-specific, non-echoing engine rejects other endpoints, blocks SMTP and
allows SQL inserts only into university_settings and administrative_audit_events.
Existing users, tokens, rate buckets, catalog, games and history are not mutated.
The CLI emits safe status/settings values only; it does not output raw exceptions,
passwords, hashes, JWTs or SQL parameters. If it stops, no automatic retry occurs.

Stored switches false will affect registration/creation once their existing
administrator-policy gate is separately activated. Preparing/initializing these
settings does not itself change the current pre-activation behavior or open gates.
No business-feature activation is part of the settings command.

## Preparation evidence

All 85 offline checks passed: 13 new settings checks plus the preceding 72.
They use fake units of work/synthetic identities, not SQLite or MySQL fixtures.
Coverage includes paused validation, verified actor enforcement, two inserts,
factual audit/actor/time/fingerprint, failures at both flushes, exact retry,
conflicts, fresh transaction requirements and no-write preview. MySQL collection
found eight cases without running fixtures. Direct case setup and runner execution
reject missing explicit approval opt-ins before creating fixtures/connections.

The new runner's own server-enforced read-only preflight passed on
unisport_ai_test: f80801000001, 31 model-consistent tables and zero business rows.
No test data was created. Offline fake-transaction rollback is not evidence of
real MySQL atomicity, gap locks or concurrency; the following suite remains unrun.

## Eight prepared MySQL acceptance cases — approval needed

| Case | Required evidence |
| --- | --- |
| 01 | Exactly one paused version-1 singleton and factual linked audit, with the same real database time. |
| 02 | Exact same-request retry creates no second audit and no updates. |
| 03 | Changed payload or different request conflicts with existing settings without overwriting. |
| 04 | Coordinator cannot initialize settings. |
| 05 | Exceptions after each flush roll back both inserts. |
| 06 | Competing initializers produce one winner and an explicit conflict; one settings/audit pair. |
| 07 | A verification-status change before current-authority recheck blocks initialization. |
| 08 | Enabled initial switches or nonzero expected version cause no inserts. |

These transaction-focused cases create temporary verified fixture users solely
on the exclusively available test database. They do not repeat production console
verification or local password authentication, which already has separate evidence.
They invoke the actual initializer transaction with its real lock order and the
same advisory-lock protocol; public API activation gates are never overridden.

The runner blocks every endpoint except configured unisport_ai_test, blocks DDL,
schema switching and SMTP, and requires an empty exclusive baseline. Each case
cleans only audit/settings rows owned by its recorded fixture users, followed by
those users. Raw test-only deletes permit cleanup of immutable facts without
weakening the application's ORM history protections. All 31 table definitions
and counts must match before/after each case and the run. No full-table delete,
schema reset, migrations or application access is permitted.

Before running, obtain explicit approval for these eight tests, temporary user
fixtures, settings/audit inserts, test-owned verification-status mutation, failure
injection, concurrent connections and scoped cleanup on exclusively available
unisport_ai_test. The separate opt-ins CAMPUS_SETTINGS_MYSQL_WRITE_APPROVED=YES
and CAMPUS_SETTINGS_TEST_DB_EXCLUSIVE=YES are process-local execution guards,
not standing authorization to add to .env. No test-writing command has run.

After those cases pass and cleanup is verified, application settings initialization
still requires explicit approval for exactly the two proposed inserts and local
Administrator password entry. Gated feature activation, workers, external emails,
browser business-feature acceptance and future policy changes remain later scopes.

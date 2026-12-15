# Staff and sports catalog initializer — application setup completed

Staff verification update: both staff accounts are now active and verified after
the owner's explicitly approved console workflow. Each has one consumed console
token. Exactly three approved expired rate buckets were removed and two staff
resend buckets created. The runner stopped during final reporting, so independent
read-only checks established the committed result without retrying writes. Original
account/tokens, catalog and schema are preserved. Gates, settings, workers and
external email remain unchanged. See [the result](staff-console-verification.md).
This supersedes unverified-state descriptions below; those describe provisioning.

Console-verification preparation update: read-only preflight confirmed both staff
accounts active/unverified with no tokens or email buckets, and three expired
authentication rate buckets. The prepared normal-service verification scope needs
approval for tokens, verification flags, staff buckets and the normal expired-row
cleanup. No verification writes have run; 66 offline tests passed. See
[the exact scope and safeguards](staff-console-verification.md).

## Successful application provisioning and read-only verification — 15 December 2026

The owner-approved run `b17dacdbd15f4c87bfd72bd1fd0f7bca` completed with Python
status SUCCEEDED, stage COMPLETED, error NONE, commit state COMMITTED and launcher
exit code zero. Its private receipt matches the original stable application batch
and approved proposal digest. See
[the independent verification result](staff-catalog-application-result.json).

Exactly two new active, unverified staff accounts, five sports and eight formats
were created in `unisport_ai`. Read-only checks confirmed the staff roles/identity
fields, unverified flags, Argon2id hash format, approved catalog/categories/player
limits, correct sport/format relationships and empty supplied venue descriptions.
No password values or hashes were displayed. All eight original business records
matched their pre-apply HMAC fingerprints, excluding only the known new IDs.

The schema remains model-consistent at `f80801000001` with 31 tables and zero FK
orphans. University settings and administrative audit tables remain empty. No
account verification, settings initialization, worker, email, migration or
activation action occurred; independent verification itself performed no database
writes and did not access the test database. Existing source guards still raise.

Both initial policy switches remain false in the private proposal; settings have
not yet been initialized in the database. Staff cannot log in until the existing
verification flow succeeds under a separately approved write scope. Console
verification and then authenticated, audited campus-settings initialization are
next stages; do not bypass verification or fabricate bootstrap audit records.

This success supersedes the pending/failed statuses retained below. The earlier
unlogged and password-policy failures are historical evidence, not current setup
status. Safe logs and the original failure result are preserved. Any further
database writes, verification or activation need separate owner approval.

Owner-requested policy update: staff setup now requires **9–128 characters**
(more than eight), including at least one letter and one number. The initializer,
local checker and launcher instructions agree on the new minimum. The existing
Student authentication policy and all gates are unchanged. All 61 offline checks
passed, including 8/9-character boundaries. No database writes or initializer
retry occurred while making this update. Older failure results below were produced
under the previous 16-character staff policy and are retained as historical evidence.

Latest retry update: the separately approved safe-logging run again exited 1 at
ADMINISTRATOR_PASSWORD_VALIDATION with PASSWORD_POLICY_REJECTED/ValueError and
commit state NOT_STARTED. No APPLIED receipt exists. Independent read-only checks
confirmed one original user, zero sports/formats/settings/audits, all eight original
records unchanged, and model parity at f80801000001. No further apply was retried.
See [the latest read-only result](staff-catalog-latest-readonly-result.json).

To avoid another blind write attempt, a separate
[local password-only policy checker](../ops/check_staff_password_locally.py) is
prepared. It uses the actual staff validator, reports only fixed failed-rule codes,
requires hidden local input and blocks network connections. It neither calls the
initializer nor creates/authenticates/verifies any account. Candidate passwords,
confirmations and hashes are not saved. Its six offline checks passed together
with the preceding 53 (59 total). No real password was entered into the checker;
the owner is choosing whether to open it or run its command locally. Database
retry remains separately approval-gated; all source feature gates remain closed.

Logged retry result: safe Python and launcher logs both report FAILED/exit 1 at
ADMINISTRATOR_PASSWORD_VALIDATION with PASSWORD_POLICY_REJECTED (ValueError),
commit state NOT_STARTED and no cleanup issues. The Administrator password failed
the existing strength validator before hashing or any business transaction. The
specific failed rule/value was intentionally not logged. A valid staff password
must contain 16–128 characters including a letter and a number; its value stays
local. No authentication requirement was weakened or bypassed.

Owner-requested independent read-only verification confirmed zero allocated staff,
sports or formats, all eight original records unchanged by HMAC comparison, and
the unchanged model-consistent 31-table schema at f80801000001. No retry, account
verification, settings/audit write, worker, activation or email action occurred.
See [the read-only result](staff-catalog-logged-retry-readonly-result.json).
The first unlogged attempt's exact cause remains unknown; this diagnostic applies
to the later safely logged retry. Further writes require renewed approval.

Logged retry update, 15 December 2026: the owner explicitly approved retrying the
same application staff/catalog batch with safe logging and local password entry.
Fresh read-only preflight confirmed the final 31-table schema, empty catalog,
one original user and unchanged HMAC fingerprints for all eight original rows.
The new visible window has a distinct `UniSport staff setup - safe logging - ...`
title. Safe logging was observed at ADMINISTRATOR_PASSWORD_ENTRY with status
RUNNING and commit state NOT_STARTED; no apply receipt existed at that check.
Completion and independent read-only verification await local password input.
No verification, settings, worker, email, migration or activation scope is included.

Safe diagnostic update: the initializer and launcher now record allowlisted stages,
error codes and commit state without capturing credentials or native streams.
All 53 offline checks and launcher parser checks passed. No database access,
initializer write retry, verification or gate change occurred. The prior failure
log is preserved; new apply/test writes require renewed approval. See
[the diagnostic implementation record](initializer-safe-diagnostics.md).

Read-only application verification update, 15 December 2026: after local password
entry, the launcher reported exit code 1 and no APPLIED receipt was present. The
owner requested read-only verification only. Direct server-enforced read-only
inspection found zero allocated staff, sport or format records; global counts
remain one original user, zero sports and zero formats. No setup transaction
committed. All eight original business records matched the private pre-apply HMAC
baseline, with no record contents or HMAC material printed. The 31-table schema
remains at `f80801000001`, model-consistent with zero foreign-key orphans.

See [the read-only diagnosis](staff-catalog-application-diagnosis.json) and
[schema/count evidence](staff-catalog-application-diagnostic-audit.json). There
was no retry, account verification, settings/audit write, activation, worker or
email action. No test database access occurred. The precise local failure cause
has not been captured; the non-secret PowerShell error/category and prompt stage
are requested before proposing a fix. Do not assume password mismatch, credential
policy failure or database failure without evidence. Any further apply attempt
requires authorization after diagnosis; this read-only request authorizes no retry.
This supersedes the waiting-for-local-entry status below.

Application provisioning update: the owner explicitly approved the two unverified
staff, five sports and eight formats on 15 December 2026. Fresh application
read-only preflight passed at `f80801000001` with 31 model-consistent tables,
one existing user, four tokens and three rate-limit records. A private HMAC
preservation baseline was captured without displaying record contents. The
approved initializer is launched in a visible local PowerShell window for hidden
password entry. Its Python process was confirmed running; independent post-apply
verification is pending local entry/completion. No passwords are requested in chat.
Verification, settings, gate activation, workers and emails remain excluded.

The prepared [post-apply verifier](../ops/verify_staff_catalog_application.py)
uses a server-enforced read-only transaction. It checks the private receipt, all
15 allocated rows and original-record fingerprints excluding only the known new
IDs, final schema and absence of settings/audit initialization. It does not
connect until an actual apply receipt exists. No successful application execution
result is claimed until that independent verifier passes.

MySQL acceptance update: all eight explicitly approved cases passed with zero
errors/failures/skips on 15 December 2026. Every schema/count baseline was restored,
and a separate read-only preflight reconfirmed the empty final test schema.
Test-owned private files were cleaned up. The application database was not
accessed; actual staff/catalog provisioning remains unapproved. See
[the result and exact boundaries](initializer-mysql-acceptance.md). This supersedes
older pending/not-run notes below. Initial switches and gates remain unchanged.

Acceptance preparation update: the eight-case target-locked MySQL runner is now
prepared, offline collection passed, all 37 combined offline checks passed, and
the runner's read-only `unisport_ai_test` preflight confirmed the final empty
31-table schema. The database-writing cases have not run and require explicit
approval plus exclusive availability. See
[the exact acceptance scope](initializer-mysql-acceptance.md).

Date: 15 December 2026. The initializer source and private ID batches are prepared.
No application or test database was accessed or written during preparation. No
account was created, no password was requested, no migration ran, and no runtime
gate, API startup, worker, Liquid Glass UI or email setting changed.

Source: [ops/initialize_staff_catalog.py](../ops/initialize_staff_catalog.py).
Offline checks: [ops/test_staff_catalog_initializer.py](../ops/test_staff_catalog_initializer.py).

## Exact proposed scope

The private proposal contains the owner-supplied campus/staff details, the approved
five-sport/eight-format catalog, and both initial policy switches false. Its
canonical SHA-256 is:

```text
1ba3b2b6ee833374edf211a300a3a59b0cc94fa315f71b141aeef85b69480140
```

This digest identifies the proposed values, not permission to write them.
The prepared first phase creates exactly 15 rows in one transaction:

| Table | New rows | Behavior |
| --- | ---: | --- |
| users | 2 | New Administrator and Coordinator, active but unverified; hidden local password entry and existing Argon2id hashing. |
| sports | 5 | Approved sport/category values, active, no supplied venue description. |
| game_formats | 8 | Approved names and exact minimum/maximum totals, active, linked to the new sports. |

It does not modify existing users, roles, tokens, games, history, penalties or
catalog rows. It does not create university settings, verification tokens, audit
events, timetable rows or notifications. It does not verify accounts, send emails
or activate any gate. The existing Student is never adopted or promoted.

Both future settings switches remain paused in the private proposal and an enabled
switch is rejected by this initializer. Since no settings write is included, this
does not claim that editing the draft has changed current registration behavior.
Campus settings will be initialized in a later approved phase by a genuinely
verified Administrator, with a real SETTINGS_INITIALIZED audit event.

## Preview and local ID preparation

Default execution validates files and prints redacted counts/digest only:

```powershell
.\.venv\Scripts\python.exe -B -m ops.initialize_staff_catalog --plan .local-ops\setup\proposal.json
```

The actual proposal preview passed: two staff, five sports, eight formats, 15
planned inserts, zero settings writes, both future switches paused, zero database
connections and no activation. It does not expose staff names/emails.

Two distinct local-only batch manifests have been prepared under the restricted,
Git-ignored `.local-ops/setup` directory:

- `staff-catalog.application.batch.json`, pinned to `unisport_ai`.
- `staff-catalog.test.batch.json`, pinned to `unisport_ai_test`.

They hold stable UUIDs, batch identity, proposal digest and exact database name;
they hold no passwords or password hashes. Generating/revalidating these manifests
requires `--prepare-batch`, not `--apply`, and makes no database connection.
Do not delete or regenerate a manifest to get around an apply conflict: its stable
IDs identify committed records after a crash or receipt-publication failure.

## Prepared apply safeguards — not executed

Application/test targets are explicit; neither falls back to the other. Apply
requires a private matching batch, `--apply`, an exact
`--approved-proposal-sha256`, and a separately authorized target. These arguments
prevent accidental execution; they do not replace the owner's required approval.
Catalog values must still match the recorded catalog approval; a changed proposal
or enabled switch fails before a database connection.

The apply path constructs its own non-echoing engine from the selected DB/TEST_DB
configuration without importing the application's session factory. It checks the
exact current database, final schema/model parity and configured university-email
domain. A connection-scoped MySQL advisory lock serializes initializer processes.
No source gate is bypassed or monkeypatched; this is a standalone, owner-authorized
provisioning operation, not an API activation route.

Database collisions are checked before password entry and again in a fresh atomic
transaction. Existing staff-email collisions, any pre-existing catalog on first
apply, partial batch presence, changed owned identities, or mismatched batch
target/digest require review. No merge, upsert, update, delete, repair or destructive
cleanup path exists. Per-engine SQL checks permit reads and INSERT statements only
for users, sports and game_formats; other mutations are rejected.

An entirely matching owned batch returns ALREADY_APPLIED without password prompts
or inserts. A later normal verification of its staff accounts does not trigger
duplicate account creation. Role, activation, name or catalog changes to an owned
record cause a conflict, never an overwrite. An all-records match is required;
the initializer never tries to complete a partially present set automatically.

Passwords are collected only in a local interactive terminal using hidden input
and confirmation. Noninteractive execution fails before prompting, so getpass
cannot fall back to echoed input. The existing password validator is retained,
with the owner-requested minimum 9-character staff requirement. Hashing happens outside a database
transaction while the dedicated initializer advisory lock remains held. Plaintext
passwords are not accepted in proposal files, arguments, environment variables or
receipts, and are never printed. No actual password was entered during preparation.

All 15 inserts commit together. A factual private receipt is published atomically
after commit; if publication fails, the durable batch still permits a no-write
ALREADY_APPLIED result on retry. Missing receipt reconciliation must be reviewed;
do not claim a new creation time for an earlier committed batch. Error reports
omit raw exception inputs, SQL parameters, staff details and secrets.

## Offline validation completed

All 34 offline tests passed: 19 initializer checks and the 15 earlier setup/readiness
checks. Socket connections were blocked. Tests used in-memory fake units of work,
not SQLite or MySQL. Coverage includes exact insert scope, unverified staff, no
legacy-user mutation, target/digest binding, batch identity collisions, conflicting
catalog/email records, retry recognition, refusal to repair partial state, secret
validation, private paths and the unchanged startup/guard source. One initial test
mocking issue was corrected; the final combined run passed.

These checks do not prove real MySQL atomic rollback, unique/collation behavior,
advisory-lock concurrency or crash recovery. No prepared apply command has been
run on either database. No integration test write is authorized by this record.

## MySQL acceptance to prepare before application execution

Next prepare a target-locked acceptance runner for exclusively available
`unisport_ai_test`, blocking application connections and SMTP. It must verify
schema/count baseline read-only before requesting/running approved writes.
Required cases include:

1. First insert creates exactly two unverified staff/five sports/eight formats,
   with valid Argon2id login verification and unchanged original fixture records.
2. Existing Student email collision rejects without promotion or modification.
3. Catalog/collation conflict rejects without merge or replacement.
4. Injected failures during each insert/flush stage roll back all 15 rows.
5. Complete retry is a no-write ALREADY_APPLIED result; publication failure after
   commit also retries without duplicates or a fabricated creation receipt.
6. Partial/mutated batch presence rejects without repair or password reset.
7. Simultaneous initializers and competing email creation yield either one valid
   batch commit or explicit conflict; no partial batch, overwrites or deadlocks.
8. Wrong database/digest/catalog/policy, noninteractive secret input and unexpected
   SQL mutations fail closed. Exact test-owned cleanup restores schema/count baseline.

Approval must cover temporary staff/catalog/original-user/conflict fixtures,
password-hash creation, action writes, failure injection, concurrent connections,
private receipt files and test-owned cleanup. No migrations, schema changes,
application writes, settings/audit rows, verification, activation or emails are
included in this phase. Do not request application-write approval until this
MySQL acceptance runner is prepared, separately approved and passes.

## Subsequent phases

After explicit application provisioning approval and successful apply, separately
approve console verification/token/rate-limit writes for the new staff and normal
login/JWT/profile checks. Keep them unverified until the real verification flow
succeeds. Next prepare audited campus-settings initialization with both switches
false and a verified Administrator actor. Existing audit actions do not represent
first-account/catalog creation; retain the private owner-approved provisioning
receipt without inventing database audit facts or changing schema.

Feature activation remains a separately reviewed source patch. Existing
restriction, attendance and administrator guards still raise. Worker installation,
worker writes and activated HTTP/browser acceptance remain later scopes.

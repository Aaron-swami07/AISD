# Local/demo activation readiness — 14 December 2026

## Local activation verified complete — 16 December 2026

The owner entered the original Administrator password locally and the normal
settings service completed its audited change. Independent server-enforced
read-only verification confirmed registration_enabled=true,
lobby_creation_enabled=true and settings version 2. The audit has the expected
false/false version-1 before state and true/true version-2 after state, attributed
to an active verified Administrator. Campus name and announcement are preserved.

Frontend, API and supervised lifecycle worker are healthy. The schema still
matches all 31 tables at f80801000001; no migration/schema change occurred.
This verification created no accounts/games and wrote no database records;
credentials/tokens were not printed. The earlier invalid-credentials attempt and
pending-input notes below are history, superseded by this successful result.
See [current activation evidence](local-activation-result.json).

Students can now use `http://127.0.0.1:5173/#/register`. Verification remains a
supervised local demo: the operator runs `npm run verify:local` and completes the
latest link in the browser. No external email or outbox email simulation is
activated. `npm run dev` starts the frontend/API/worker together. This activates
the local application; physical-device/full browser matrix, OS service auto-start
and public deployment operations are not certified by this settings check.

## Current activation checkpoint: services healthy, Administrator login required

Live existing Student login, protected profile and sports catalog through the
frontend proxy returned 200. The local policy attempt returned InvalidCredentialsError,
so that attempt did not alter settings. A fresh password prompt was opened for
manual entry of the existing Administrator credentials. Do not bypass or reset
that password, infer that campus switches are enabled, or retry a password from
another account. The public result records AUTHENTICATION_REQUIRED; source/API/
frontend/worker activation is ready, but signup and lobby policy unpause await a
successful locally authenticated command and read-only result verification.

## Full local source activated; campus unpause awaits local Administrator — 16 December 2026

The owner requested full activation. The revised 15-backend-file/one-frontend-file
candidate passed all 35 actual-source MySQL/HTTP cases, 71 offline checks and all
99 frontend tests/build. The first auth run exposed a quota fixture/cleanup issue;
a subsequent restart stopped early. Both stopped reports are retained. Bounded
Windows publication retries were added, and the final combined run passed with
full cleanup, independent read-only verification and all test processes exited.

A fresh protected application export was retained alongside older backups. The
current export's checksum/completion was verified; the prior isolated recovery
passed, but the new export was not restored again. Read-only schema/legacy audit
passed at f80801000001, all 31 tables with zero model diffs or orphaned FKs. No
migration or schema change was needed. Applying the source preserved all 31
application definitions/counts/fingerprints before worker startup.

The accepted bundle is now applied, with private source rollback receipt. The
frontend, API and lifecycle supervisor/worker are running through the new single
`npm run dev` launcher. Worker readiness/heartbeat, API and proxy health passed.
The worker generated timetable rows only; existing application records/schema
and private environment remained unchanged at post-start comparison. Source
gates now admit reviewed operations; current campus policy still governs signup
and lobby creation. No external email or outbox delivery simulation is enabled.

The existing Administrator must authenticate locally for the final audited switch
change. The window “UniSport - activate local application - Administrator password”
was opened; both switches were false/version 1 at the last read-only observation.
Do not claim signup/creation enabled until its result and stored policy are
verified. This password is not sent to chat, saved, reset or bypassed. The helper
retains campus text and uses the current version/role checks plus SETTINGS_CHANGED
audit. See [current rollout evidence](local-activation-result.json).

Local verification now uses owner-only receipts without console/API token output.
The operator runs `npm run verify:local` to open a verification link on this
computer. This is supervised local/demo verification, not real remote mailbox
ownership proof. Optional SMTP remains available but unconfigured for sending.
The worker is supervised while the local launcher is running, not installed as a
Windows service. Public deployment, OS auto-start, log rotation/monitoring and the
uncompleted page/viewport matrix remain separate acceptance/operational work.
See [local running instructions](../../LOCAL-RUN.md).

## Registration-only activation plan prepared — 16 December 2026

A separate local/demo signup plan preserves lobby=false and all sports gates.
It proposes exact auth-write routes with separate read/command pools, profile-aware
startup, protected console verification, duplicate-signup conflict coverage and
an authenticated versioned/audited local policy command. Source application and
registration unpause are distinct approval steps. Sixteen MySQL scenario groups
and frontend acceptance are proposed, not collected or run. No database connection,
write, migration, gate/switch change, restart, worker or email occurred; live
source/configuration hashes and the existing sports proposal match. See
[the concrete plan, findings and rollback](registration-activation-plan.md).

## Targeted remaining checks executed; cleanup verified — 16 December 2026

Owner-approved browser execution passed independent-session deactivation and
restoration, same-session Coordinator promotion/access and subsequent denial,
inactive/unverified login rejection, and slow/503/offline read recovery. The
post-commit settings response timed out without automatic resend; explicit retry
left version 2 and exactly one settings-change audit. Both switches stayed false.
Read-only checks confirmed both changed Students restored and exactly four
access-change audits. Bootstrap staff and email verification were unchanged.

At 360x800 and 768x1024, inspected Student and Administrator views remained usable;
the open settings draft survived resizing, action controls were reachable, and
Tab/Shift+Tab/Escape showed visible focus and returned focus to the opener.
Keyboard inbox read/unread worked after refocusing. The action loses focus during
its update, so an immediate repeated Space did not toggle; record this usability
limitation, not a data-integrity failure.

This is not a full-checklist PASS: page-by-viewport matrix, Student+Active filter
combination, full keyboard-only access traversal/wraparound, Student-only request
during promotion and rapid busy double-submit remain unverified. Existing exact
JWT/API acceptance remains separate; JWT bytes were not displayed or compared.
See [per-scenario observations](remaining-browser-observation-result.json).

Cleanup restored all 31 definitions/counts/fingerprints. Independent read-only
postcheck confirmed f80801000001, model parity and zero business rows; test
API/frontend listeners closed, private receipt/fault markers removed, private
browser context closed and Administrator logged out. Live source/private-config
hashes match. No app database access, workers, migrations, schema changes, emails
or gate/switch changes occurred. See [safe cleanup evidence](sports-browser-session-result.json).

Any new fixture/action run needs approval. Positive sports browser workflows and
permanent worker operations remain separate, and the sports patch is unapplied.

## Remaining browser checks prepared offline

All 63 offline checks passed for the narrowed fixture access scope and one-shot
read delay/failure and successful-settings response timeout. No database, server,
worker or email operation occurred. Live sources/configuration/gates/switches
are unchanged. Roles/status, multiple viewports, keyboard/focus and network
scenarios are ready for review; browser execution remains pending approval.
See [the ordered scenarios and fault controls](remaining-browser-checks.md).

## First observed browser pass — partial coverage, cleanup verified

Owner-approved fixtures and scoped actions ran on unisport_ai_test. Actual native
Chrome login/profile passed for Administrator, Student and Coordinator. The user
directory loaded 25 then all 28 fixtures. Administrator announcement save advanced
settings version 1 to 2 with both switches Disabled; its settings-changed audit
entry was visible. Student mark-read persisted across reload, then was restored
unread. Student empty dashboard/schedule/waitlist and Coordinator empty no-show
queue rendered. Desktop window was 1536x816; mobile emulation was 390x844.
Inspected mobile settings/audit/profile/dashboard/inbox/queue fit visibly within
the page. This does not certify physical devices or all overflow/focus behavior.

The browser connector was unavailable; native Windows Chrome control was used
through the computer-use skill. Credential-save prompts were declined, passwords
remained masked and the final session was logged out. The correct frontend entry
is `http://127.0.0.1:5181/#/login` because this application uses HashRouter. Initial
sandbox frontend connectivity and an incorrect /login path were corrected before
login; no product change was required.

This is **partial browser acceptance**, not an all-checklist pass. Role/status
change/restore and stale-JWT browser tests, directory filters, inactive/unverified
login rejection, 360px/768px, keyboard/focus and network interruption checks remain
unrun. Positive sports workflows remain outside this no-worker fixture scope.
See [observed outcomes and limitations](sports-browser-observation-result.json).

Scoped teardown restored all 31 definitions/counts/fingerprints. Independent
read-only postcheck confirmed f80801000001, model parity and zero business rows;
private fixture receipt removed, test API/frontend listener ports 8001/5181 closed.
Live source/private configuration hashes match. No app database access, workers,
migrations, schema changes, emails or live gate/switch changes occurred. See
[the safe server and cleanup result](sports-browser-session-result.json).

Next: prepare the remaining browser checks for a repeatable native-control or
restored browser-connector session, then request fixture/action-write approval
before recreating records. No temporary fixtures or servers are left running.

## Paused desktop/mobile browser checkpoint prepared

The exact-sports browser harness and desktop/mobile checklist are ready. All 53
offline checks passed; live source/configuration hashes remain unchanged. No
database connection/write, fixture, server or worker ran. The proposed checkpoint
uses 28 temporary accounts, paused settings/catalog and three inbox notifications,
with scoped administrator/inbox actions and cleanup. Workers and policy unpause
are prohibited. Positive sports browser workflows require a later separate scope.
See [the review and observation checklist](sports-browser-acceptance.md). Execution
requires fixture/action-write approval and exclusive unisport_ai_test availability.

## Revised 27-case MySQL acceptance passed — 15 December 2026

All 27 owner-approved exact-source MySQL/HTTP cases passed with zero failures,
errors or skips against exclusively available unisport_ai_test. This includes
concurrent duplicate waiver requests (one success/one conflict), duplicate
approvals (one compensation), late case decisions and restriction expiry/old-cycle
races. Full 31-table definitions/counts/fingerprints were restored. Independent
read-only verification confirmed f80801000001, model parity and zero business
rows. All sixteen test supervisors stopped cleanly; one controlled worker restart
succeeded, and no recorded test process remains running.

The accepted revised normalized patch hash is
4d2b3cbca1f26bfcd4fe4a5a54e327c62702a2ced0f0c2a39b38ec0597f1c34d;
physical hash is 473d00182fe88179c5ebc3462c77cad81a3e8e5a404e86798c97d54695629aa4.
No waiver database error diagnostics were recorded in this successful run. The
race is resolved in this acceptance run; the original underlying DB exception
was not captured, so the prior stale-snapshot diagnosis remains source-supported
rather than exception-confirmed.

Live inspection source/configuration hashes, gates and both policy switches are
unchanged. No application access, migrations, schema changes or emails occurred.
The eleven-file sports patch remains **unapplied**. See
[the safe acceptance result](sports-regression-result.json). The earlier pending
and failed-run notes below are retained as history and superseded by this result.

Next: prepare exact-source desktop/mobile browser acceptance and its scoped
fixtures/actions for review; additional database writes or worker runs require
approval. Remaining worker failure/recovery, monitoring and permanent supervision
acceptance still precede separately approved live activation. This focused suite
does not replace the full legacy regression or certify all browser behavior.

## Waiver correction remains unvalidated on MySQL

The new unapplied patch passes 45 offline checks and 27-case collection; it has
not run against either database. Old acceptance hashes differ. Live sources,
configuration, gates and policy switches remain unchanged. Another concrete
test-write/worker/cleanup approval is required. See [the fix review](waiver-fix-review.md).

## Duplicate waiver race remains a blocker

The combined rerun passed 25 cases and stopped on duplicate waiver HTTP 500 at
case 26; the final case did not run. Complete baseline restoration, independent
read-only test-schema verification and process exit passed. Live configuration,
sources, gates and switches remain unchanged. No app access, migration, schema
change or email occurred. Product transaction/error-handling review and corrected
acceptance must precede activation. See [current evidence and plan](sports-regression-plan.md).

## Combined run needs approved rerun — 15 December 2026

The 27-case run stopped at case 19 on a test-harness status-file PermissionError:
18 passed, one error, eight not run. Complete scoped cleanup, independent read-only
31-table verification and recorded test process exit passed. A test-only bounded
polling correction passes 34 offline checks; no database writes have been retried.
Live sources/configuration/gates/switches remain unchanged and the product patch
is unapplied. No application access, migration, schema change or email occurred.
See [the stopped result and concrete rerun scope](sports-regression-plan.md).

## Combined prospective regression ready for approval — 15 December 2026

The next prepared checkpoint collects 27 exact-source boundary/workflow/race cases,
including six new late Coordinator decision, restriction expiry and duplicate/old-
cycle waiver scenarios. All 32 offline preparation checks, 99 frontend tests/build
and read-only empty-test-schema preflight passed. Execution, real test workers
and fixture writes await new approval; live sports patch/gates/switches are
unchanged. Browser and remaining operational acceptance follow. See
[the concrete scope](sports-regression-plan.md).

## Healthy-worker sports workflows accepted — 15 December 2026

All nine owner-approved exact-source workflow cases passed with zero errors,
failures or skips, including actual worker readiness/restart and shared claim,
quota/restriction races. Complete 31-table baseline restoration, independent
read-only schema/empty-data verification and recorded process exit passed. Live
inspection sources/configuration and policy switches are unchanged; the sports
patch remains unapplied. No application access, migration, schema change,
permanent service or email occurred. Broader prospective regression/browser,
late case decisions and remaining operational recovery acceptance are next before
separately approved activation. See [the result](sports-workflow-result.json) and
[coverage limits](sports-workflow-acceptance.md).

## Prospective sports boundaries accepted — 15 December 2026

All 12 owner-approved exact-source MySQL/HTTP boundary cases passed with complete
31-table baseline restoration and independent read-only postcheck. Separate pools,
SQL-free guards, paused registration, missing-worker denial, admin CAS/replay,
notification privacy and maintenance paths passed. Live inspection/configuration
stay unchanged; the eleven-file sports patch is unapplied. No app access, worker,
migration, schema change or email. Positive workflows/races with actual prospective
worker readiness and broader UI/operational acceptance remain pending. See
[the result and limits](sports-activation-patch-review.md).

## Actual operational-supervisor acceptance passed — 15 December 2026

Two approved MySQL cases passed for the actual operational supervisor: real
heartbeats, duplicate rejection, one controlled worker crash/restart, lifecycle
idempotency and clean stop. Full 31-table baseline restored; independent read-only
postcheck passed and test processes exited. No app access, permanent service,
application worker, migration, source gate/switch change or email. Live inspection
source/configuration hashes match. Full sports activation is still review-only;
its exact source patch and prospective acceptance are next, before production
worker/OS supervision and policy unpause. See
[the actual result](operational-supervisor-result.json).

## Inspection-only activation accepted — 15 December 2026

Both existing staff accounts passed actual network login/JWT/profile checks.
Administrator inspection endpoints returned 200; Coordinator administrator reads
returned 403. Independent read-only post-check preserved all 31 definitions/counts/
fingerprints, paused switches and private configuration. API remains running with
read-only database sessions. No application write, migration, worker or email.
This supersedes the pending staff-input status below. Full sports-write activation,
policy unpause and permanent worker operations still need separate preparation,
acceptance and approval. See [final rollout status](inspection-rollout-result.json).

## Inspection-only activation performed — 15 December 2026

The owner-approved exact eight-file patch is applied and FastAPI is running on
localhost:8000. Actual public smoke checks and server-enforced read-only engine
checks passed. Complete 31-table definitions/counts/fingerprints and private config
match the pre-rollout baseline. Both live policy switches stay false; management,
sports writes and maintenance routes remain blocked. No database write, migration,
worker or email occurred. Authenticated live staff smoke checks await hidden local
password entry and report verification. The old manifest's review-only label is
historical; see [the current rollout state](inspection-rollout-result.json) and
[checkpoint details](completion-phase.md). Full sports operation is not active.

## Current backup and recovery accepted — 15 December 2026

Owner-approved current application export completed in protected local storage;
checksum/completion verified and older backups retained. That exact snapshot
restored into an isolated temporary MySQL instance at f80801000001 with all 31
tables and model parity; zero migrations, clean shutdown and temporary credential
removal. No existing database write, test access, live gate/switch/config change,
worker, email or activation occurred. No independent source-record fingerprint
comparison is claimed. The next checkpoint needs separate approval for read-only
application revalidation, exact eight-file inspection patch application and API
restart. See [the current evidence](current-backup-recovery-result.json) and
[remaining rollout boundaries](completion-phase.md).

## Revised read permissions accepted — 15 December 2026

All 12 revised prospective MySQL cases and scoped administrator browser acceptance
passed with owner approval. Settings/Audit reads are visible at desktop/390px,
mutation authority stays closed, and complete fixture cleanup plus independent
read-only verification passed. The exact revised eight-file patch is still
unapplied; live source/config/gates/switches are unchanged. No application access,
migration, worker or email occurred. Current private application backup and
isolated recovery acceptance are next, pending separate approval. See
[completion checkpoint evidence](completion-phase.md).

## Completion-phase patch revised — 15 December 2026

Settings/Audit frontend reads now use separate explicit read permissions; mutation
controls retain independent authority checks. The review-only patch adds those
read flags after engine-bound startup evidence and now contains eight files.
It remains unapplied. The prior twelve-case/browser results below describe the
previous patch and do not certify this new revision. All 99 frontend tests/build,
120 existing offline checks and six new completion checks passed; actual revised
MySQL/browser reruns await approval. Current-schema isolated recovery and a dormant
worker supervisor are prepared but unexecuted. No new database access/write,
gate/switch change, worker or email occurred. See
[the remaining checkpoints](completion-phase.md).

## Scoped administrator browser checks completed — 15 December 2026

The separately approved 32-row browser fixture scenario completed on
unisport_ai_test. Real Chrome desktop/390px views covered login/profile, directory
pagination/search/role/status/empty states, zero-game analytics and date validation,
closed Settings/Audit states, Student denial and logged-out routing. Both servers
stopped and cleanup restored all 31 definitions/counts/fingerprints, independently
confirmed read-only. Current source/config/review hashes remain unchanged; the
patch is unapplied and no live gate/switch changed. No application access,
migration, worker or email occurred. Settings/Audit read visibility still requires
a scoped capability/UI design change; populated read panels were not certified.
The console showed a favicon 404 and existing Router warnings. Physical-device/
other-engine coverage, current application backup and rollout approval remain
separate. See [observations and boundaries](administrator-browser-validation.md).

## Broader no-workers regression passed — 15 December 2026

All newly approved 561 isolated and 130 MySQL tests passed with zero failures,
errors or skips. Both phases restored the full 31-table definition/count baseline;
independent read-only verification confirmed final schema/model parity and no
business rows in unisport_ai_test. Gate/startup/policy/configuration/review artifacts
remained unchanged. No application access, migration, MySQL DDL, worker, external
email or activation occurred. The review patch remains unapplied. Administrator
browser/device validation, read-only UI capability review, current application
backup and explicit rollout approval remain pending. See
[the current regression record](final-regression-plan.md).

## Prospective scoped activation acceptance passed — 15 December 2026

All twelve approved MySQL/HTTP cases passed on the exclusive test database, with
complete 31-table schema/count/data restoration and read-only post-run confirmation.
A nested FastAPI route-prefix mismatch was fixed only in the dormant module/review
patch; all 113 offline checks passed afterward. Current source gates/startup remain
unchanged and both application switches remain paused. No application access,
migrations, workers, emails or application activation occurred. The corrected
patch remains unapplied; broader regression, UI/browser acceptance, current backup
and separate rollout approval remain pending. See
[the actual acceptance result](inspection-mysql-http-acceptance.md).

## Exact prospective MySQL/HTTP acceptance prepared — 15 December 2026

A manifest-pinned, process-local overlay now prepares twelve cases against the
exact seven-file review patch. All 112 offline checks, collection, import without
connections and read-only test preflight passed. No fixture writes, application
access, actual patch application, gate/switch changes, workers or emails occurred.
See [the suite and approval scope](inspection-mysql-http-acceptance.md).

## Dormant startup and scoped patch prepared — 15 December 2026

The unintegrated deployment-scope module and seven-file review-only diff are
prepared for inspection-only startup. Defaults remain empty, current gates/router/
startup are unchanged and both stored switches remain paused. All 105 offline
checks and patch applicability passed; no database access/writes, activation,
workers or emails occurred. Real prospective-patch MySQL/browser acceptance is
still pending. See [the exact patch review](dormant-startup-patch-review.md).

## Feature activation review — 15 December 2026

Read-only database prerequisite inspection now passes with both stored switches
false, verified staff, catalog, final schema and initialized settings. All three
source gates remain closed. Activation is still a no-go: startup/capability and
route coverage changes need preparation/acceptance; a current deployment backup
and later worker/browser readiness are pending. No writes, worker, emails, API
restart or activation occurred. See [the staged plan](feature-activation-plan.md)
and [read-only evidence](feature-activation-readiness.json).

## Application paused campus settings completed — 15 December 2026

The explicitly approved initializer committed settings ID 1/version 1 and one
SETTINGS_INITIALIZED audit after local Administrator authentication. Independent
read-only checks confirmed KLE TECHNOLOGICAL UNIVERSITY, empty announcement,
both switches false, a factual matching audit and preservation of all prior rows.
Schema remains model-consistent at f80801000001 with 31 tables. No workers,
emails, migrations, test DB access or gate changes occurred. Source activation
review/approval remains next; see
[the completed record](campus-settings-initialization.md).

## Campus settings MySQL acceptance passed — 15 December 2026

All eight approved cases passed with zero errors/failures/skips on the dedicated
test database. All 31 schema/count baselines were restored, and independent
read-only verification reconfirmed its empty final schema. No application access,
migrations, schema changes, workers, emails or gate changes occurred. Application
settings initialization remains the next separate approval step. See
[the completed acceptance record](campus-settings-initialization.md).

## Paused campus settings prepared — 15 December 2026

The preview-only-by-default initializer and eight target-locked MySQL cases are
prepared for the version-1 singleton plus SETTINGS_INITIALIZED audit. Both initial
policy switches are false. Application and test read-only preflights passed;
all 85 offline checks passed. No database writes, settings initialization or gate
changes occurred. See [the exact pending scope](campus-settings-initialization.md).

## Staff authentication acceptance passed — 15 December 2026

Administrator and Coordinator login/JWT/protected-profile checks passed through
actual auth routes in-process with real server-enforced read-only sessions. Each
login/profile returned 200; missing, tampered and expired tokens, wrong passwords
and inappropriate role-dependency access were rejected. No database writes,
password/token/profile persistence, settings, workers, emails or activation
occurred. Gates remain closed. This supersedes pending-entry notes below. See
[the completed scope](staff-auth-readonly.md).

## Staff auth acceptance prepared — 15 December 2026

Read-only schema/staff/JWT configuration preflight passed; all 72 offline checks
passed. The actual-auth-route in-process HTTP runner is awaiting existing staff
passwords in its local hidden-input window. All connections are read-only, SMTP
blocked and gates unchanged. No success is claimed yet. See
[the scope and pending local results](staff-auth-readonly.md).

## Staff console verification confirmed — 15 December 2026

Both staff are verified through the existing token services, with one consumed
console token each, the approved three expired buckets removed, and exactly two
staff resend buckets. Original account/tokens and catalog remain intact. The
runner exited 1 in final readback; independent read-only recovery verification
confirmed the completed writes, without retrying token issuance or consumption.
No settings, workers, external emails or gate changes occurred. Normal staff
login/JWT/profile acceptance and audited campus settings remain next separate
stages. See [the honest execution record](staff-console-verification.md).

## Application staff/catalog provisioning passed — 15 December 2026

The approved logged retry committed two unverified staff, five sports and eight
formats. Independent read-only verification confirmed every allocated record,
original eight-row HMAC preservation, model-consistent schema at f80801000001 and
zero FK orphans. No verification, campus settings/audit initialization, worker,
email or activation occurred. Gates remain closed and no test DB was accessed.
See [the successful setup record](staff-catalog-initializer-review.md) and
[verification result](staff-catalog-application-result.json).

This supersedes the older failed-setup notes below. Next separate scopes are
staff console verification, normal authentication acceptance and audited campus
settings with both initial switches paused, followed by approved source activation.

## Application setup did not commit — read-only verification, 15 December 2026

The approved staff/catalog initializer's local launcher exited 1 without a receipt.
Owner-requested read-only verification found no new allocated accounts, sports or
formats, with all eight original records unchanged and the final 31-table schema
intact. No retry, verification, settings, activation, worker or email action was
performed. The non-secret local error is needed for diagnosis. See
[the provisioning review and diagnostic evidence](staff-catalog-initializer-review.md).

## Initializer MySQL acceptance passed — 15 December 2026

All eight owner-approved tests passed on exclusively available `unisport_ai_test`,
with zero errors/failures/skips, full 31-table schema/count restoration and private
test-file cleanup. Independent read-only verification confirmed the empty final
schema. No application-database access, schema changes, migrations, emails or gate
changes occurred. Actual application provisioning remains the next separate
approval step. See [the acceptance result](initializer-mysql-acceptance.md).

## Initializer MySQL acceptance prepared — 15 December 2026

Eight real MySQL cases are prepared; all 37 offline safety checks passed, and
collection made no connection. Read-only `unisport_ai_test` preflight passed at
`f80801000001` with 31 model-consistent tables and no business rows. No MySQL
case or fixture write has executed; gates remain closed. See
[the pending approval scope](initializer-mysql-acceptance.md).

## Staff/catalog initializer prepared — 15 December 2026

The owner-approved catalog, supplied staff identities and paused-policy proposal
now have a preview-first initializer and private stable-ID batches. All 34 offline
safety checks passed. No database access/writes, account creation, verification,
settings initialization, migrations or activation occurred in this step. Actual
MySQL transaction/concurrency acceptance remains unrun and needs approval. See
[the initializer review](staff-catalog-initializer-review.md).

## Activation/setup preparation — 15 December 2026

The preview-only setup validator, deliberately incomplete proposal template and
dormant read-only initialization-readiness inspector are prepared. All 15 offline
safety tests passed with socket connections blocked. No database access, writes,
gate/startup changes or activation occurred in this preparation. Owner staff,
campus and catalog choices are pending. See the
[activation and provisioning review](activation-preparation.md) for the concrete
source, verification/bootstrap sequence and proposed MySQL acceptance scope.

## Application migration completed — 15 December 2026

After explicit owner approval, the three existing application revisions
`d60601000001`, `e70701000001` and `f80801000001` were applied to the existing
`unisport_ai` database. This supersedes older application-migration-pending notes
below. See [the migration result](application-migration-result.json) and
[the post-migration schema audit](application-post-migration-audit.json).

The fresh read-only preflight matched the original schema fingerprint and table
counts at `cf0501000001`. Local listener/process inspection found no running
UniSport API or worker, so no process needed stopping or restarting. The runner
required no other visible application-database sessions and held a dedicated
migration advisory lock. It compared current data-only dump INSERT statements
with the verified backup in memory before making any change; record contents
matched exactly and were not printed or written to another data export.

The first attempt stopped before changing schema because the new SQL scope guard
omitted Alembic's required read-only `DESCRIBE` introspection. A separate read-only
audit proved the revision, schema fingerprint and table counts were unchanged.
After permitting `DESCRIBE` while retaining all mutation limits, the explicit
approved operation was rerun with the full preflight and backup comparison.

Each revision was applied through Alembic in sequence. Fingerprints of every
original business-table row and original columns matched after each revision.
All eight rows were preserved: one user, four verification tokens and three
rate-limit records. Existing keys and relationships remain; no records were
reset, deleted, backfilled or initialized. Only the approved additive schema
operations and Alembic version updates were performed.

Final read-only verification confirmed `f80801000001`, 31 tables, no model/type
differences, matching primary keys and named CHECK coverage, enforced inspected
CHECK constraints, no missing tables and zero foreign-key orphans. All nine new
tables remain empty. The worker's schema validator passed without starting a
worker. The advisory lock was released, connections closed, temporary client
credentials removed, and the original backup checksum independently rechecked.

The test database was not accessed. No external email, API activation, account
or role change, university-settings/catalog initialization, timetable generation,
worker processing or permanent service installation occurred. The restriction,
attendance and administrator source gates still raise. No API was started.

Next: prepare and approve schema-readiness enforcement and gated activation source
changes, then explicitly choose staff identities, campus settings and sport/format
catalog before any approved initialization. The existing Student must not be
silently promoted. The university-settings dependency must be initialized in a
coordinated rollout so activated policy does not unexpectedly block registration.
Permanent worker supervision and activated browser/end-to-end acceptance remain
subsequent stages requiring their own write/installation approval.

## Recovery rehearsal passed — 15 December 2026

The owner explicitly approved the isolated restore/migration scope after the
initial approval-review rejection. Execution then completed successfully. See
[the structured result](recovery-rehearsal-result.json).

The verified private backup restored into a newly and securely initialized,
loopback-only MySQL instance with a separate private data directory and dynamic
port. Its restored revision was `cf0501000001` with 22 tables. Original restored
row counts matched the audited baseline: one user, four verification tokens and
three rate-limit records. No existing application or test server was accessed.

`d60601000001`, `e70701000001` and `f80801000001` were applied in order on the
isolated instance. After each revision, HMAC fingerprints of every original
business-table row and its original columns matched the pre-migration baseline.
All eight business rows were preserved; only Alembic's revision changed. Final
schema validation passed at `f80801000001`: 31 tables and model/type parity using
the real worker's schema preflight, without starting the worker.

The temporary server shut down cleanly. A subsequent check confirmed its listener
was closed, temporary client credentials were absent, the original backup checksum
was unchanged and all three source deployment gates still raised. Private recovery
data/logs remain in the ignored `.local-ops/recovery` directory; no recursive
deletion or permanent MySQL service installation occurred. Passwords, row contents
and record fingerprints were not printed. Email transport was blocked.

This establishes the scoped restore and migration-preservation rehearsal, not
application migration, feature activation or public deployment. No application
or test database writes, staff/catalog/settings initialization, API acceptance or
worker processing occurred. The application remains at its last inspected
`cf0501000001` until separately approved migration; do not infer its current state
from the isolated instance's result. The unchanged original backup manifest is
export-time evidence; the separate result records the later successful restore.

Next proposed scope: pause API/worker writers in a controlled maintenance window,
refresh the application's read-only schema/data preflight, and apply exactly these
three existing migrations to `unisport_ai` only after explicit approval. If the
preflight no longer matches the backed-up baseline, stop and obtain an approved
updated backup before migrating. Keep all gates closed; no account/catalog/settings
seeding or worker/email operation is included. Verify preserved records and final
schema after each step. The migration, risks and forward-repair/rollback strategy
below remain applicable. Permanent supervision and activated browser acceptance
are subsequent, separately approved stages.

## Historical preparation and approval boundary

[ops/rehearse_recovery.py](../ops/rehearse_recovery.py) is prepared. Help/default
operation does not access a database. Network-blocked import/syntax and connection
argument checks passed. Offline identity checks accept only the exact recovery
data directory/port and reject a different directory or the application port.
The prepared runner uses secure MySQL initialization, a loopback-only dynamic
port, private files, root credential rotation, isolated connection guards, SMTP
blocking, record fingerprints after each approved migration and supervised stop.

Execution was rejected by automatic approval review before the command launched:
the owner's nearby "next" message was not considered explicit approval for
creating a temporary instance, restoring sensitive records and applying migrations.
No recovery directory was created, no database was accessed in this preparation,
and all existing gates remain closed. This is prepared code, not a successful
restore or migration rehearsal. Explicit approval for that exact scope is needed.

The requested scope is initialization and writes on one separate temporary MySQL
instance under `.local-ops/recovery`, restore of the existing private backup there,
and migration rehearsal through `d60601000001`, `e70701000001`, `f80801000001`.
Neither existing application nor test server is accessed by the runner. No source
activation, permanent service installation, worker operation or email is included.

Status update, 15 December 2026: application read-only review and the subsequently
approved private backup export are complete. Recovery acceptance, three application
migrations and operational initialization approval still block activation. No
activation, migration, database record write, worker start or external email
occurred. The test database was not accessed.

The owner first approved aggregate-only inspection of `unisport_ai`, then requested
continuation of the proposed private backup export. That authorization does not
extend to restoration, migration, initialization, fixture writes or permanent task
installation.

## Evidence from the actual application database

The [aggregate/schema audit](application-readiness-audit.json) was captured using
a server-enforced read-only transaction and aggregate queries, without selecting
personal record contents or credentials. The reusable auditor is
[ops/application_readiness.py](../ops/application_readiness.py); its default
invocation refuses access without the explicit read-only argument.

| Check | Observed result |
| --- | --- |
| Server | MySQL 8.0.46 |
| Application revision | `cf0501000001` |
| Source head | `f80801000001` |
| Current tables | 22, all InnoDB; no unexpected tables |
| Preserved records | 1 user, 4 verification tokens, 3 rate-limit records |
| Games, participation, penalties and ownership history | Zero rows |
| Sport catalog and timetable | No sports, formats or slots |
| Active verified staff | No Administrators or Sports Coordinators |
| Foreign keys inspected | 41; zero orphan rows |
| Indexes / unique constraints / CHECK constraints inspected | 57 / 19 / 21 |
| Existing CHECK enforcement | All inspected CHECK constraints enforced |
| Missing current-model structures | 9 tables, 2 game columns, 7 indexes and the game readiness CHECK |
| Existing table primary keys | Match current model primary keys |
| Views, triggers, routines, scheduled events | Zero visible to the configured account |

The comparison returned additions only, consistent with the three unapplied
migrations below; no removal or type/nullability change was proposed by Alembic.
CHECK expressions are retained in the audit inventory for manual review; Alembic
autogenerate does not establish complete CHECK-expression equivalence. Object
visibility depends on the configured account's privileges. A read-only snapshot
does not establish writer quiescence or prove restore correctness.

Do not use ordinary browser/API GET requests as a substitute for this audit.
`GET /api/v1/restrictions/me` can initialize/expire restriction state and stage
notifications, and slot-window reads can generate timetable records. Some current
paths reference the unapplied notification tables. Keep application HTTP smoke
tests paused until schema readiness and their write scopes are approved; this
review made no application HTTP requests.

There is currently no historical game data to reconcile. Do not manufacture slot
IDs, extension values, attendance, current owners or restriction dates. Repeat the
audit if the application is used before rollout; these counts are point-in-time
evidence, not permission to reset any table. Existing account/token/rate records
must be preserved, including their keys and relationships.

## Proposed application migrations — not approved or applied

The [offline SQL review](../ops/migration-preview-cf0501000001-f80801000001.sql)
was generated with network connections blocked. It is a review artifact, not an
alternative migration runner. Do not execute the SQL file directly.

| Order | Existing revision | Models/tables affected |
| --- | --- | --- |
| 1 | `d60601000001` | Adds nullable `games.readiness_checked_at` and `readiness_player_count`, their paired CHECK and due index; creates `notifications` and `notification_deliveries` with delivery/inbox constraints and indexes. |
| 2 | `e70701000001` | Creates `attendance_checkins`, `no_show_reports`, `no_show_statements`, `no_show_responses`, `no_show_decisions`, including scoped foreign keys, uniqueness, deadlines and indexes. |
| 3 | `f80801000001` | Creates singleton `university_settings` and append-only `administrative_audit_events`, their role/settings audit constraints and indexes. |

These existing migrations create nine tables and add two nullable columns, seven
indexes and the readiness CHECK. They do not backfill historical facts, initialize
settings or create/promote accounts. Existing business rows are not updated; only
Alembic's revision records advance. Existing user/token/rate-limit records remain.

MySQL DDL is not a single rollback-safe transaction. Take and verify a backup
first, stop API and worker writers for the maintenance window, recheck the source
hashes/revision/schema, and obtain approval for the exact application revisions.
If an operation fails, inspect the actual partial schema before any retry; never
stamp a revision or reset tables to make checks pass.

These revisions already passed earlier owner-approved dedicated-test migration
and regression acceptance. No fresh test-database check or write was performed
in this review. The next rehearsal must use an explicitly approved isolated MySQL
recovery instance; neither existing database may be overwritten for a restore
drill. Obtain separate approval before creating or restoring any rehearsal schema.

After an approved application upgrade, rerun the read-only audit and worker
preflight. Require `f80801000001`, 31 tables, no model drift, preserved existing
record counts/keys/relationships and enforced constraints. Keep gates closed.

Rollback: stop worker/API mutations and restore the previously approved source
while retaining compatible additive tables and historical records. Prefer a
forward repair. Do not run automatic downgrades: these migration downgrades refuse
populated history, and administrator downgrade has an additional explicit guard.
A full backup restore is a separately approved recovery operation with a defined
write-loss window; it must not silently erase post-backup records.

## Private backup export completed — recovery acceptance pending

The approved export completed on 15 December 2026: 36,791 bytes, 22 table
definitions, SHA-256
`2db72755fb6532571179d0b357f9be5c446d1ce10fc203c516bc25eee76d2ab5`.
The SQL and manifest are private files under `backend/.local-ops/backups`; SQL
contents are not included in this report. Both are ignored by Git, and their
file ACLs were independently verified to allow only the owning Windows account
and SYSTEM. Stored-file size and checksum match the manifest. No temporary
credential files or partial exports remain. This is export/structure/checksum
evidence, not a successful restore.

The reusable [exporter](../ops/backup_application.py) requires `--export` and uses
the credential-free [directory protection helper](../ops/protect_backup_directory.ps1)
before writing credentials or records. Initial prerequisite attempts stopped
before export; Windows PowerShell module-path and DACL-only persistence fixes
resolved them without relaxing access restrictions. The completed export returned
exit code zero and has a dump-completion marker and required table definitions.
Raw grants, credentials and record contents were not displayed.

The execution used `--defaults-file` instead of the original proposed
`--defaults-extra-file`, avoiding unrelated options. MySQL login-path settings
were isolated and inherited MySQL credential/endpoint overrides removed. The
rest of the reviewed export options below were retained. The original proposal
below is retained as context; export approval and execution are now complete.

Next proposed scope requiring approval: initialize one temporary, loopback-only
MySQL 8.0 recovery instance with its own data directory under `.local-ops/recovery`,
restore this backup there, and rehearse `d60601000001`, `e70701000001` and
`f80801000001` on that instance only. Verify its separate port/data directory and
use locally held credentials. The original application and test databases are
not restore targets and receive no writes. Preserve the original backup. No
replacement of the active application database is proposed.

The local tools exist at `C:\Program Files\MySQL\MySQL Server 8.0\bin`.
Before application migration, export a private backup to the ignored
`backend/.local-ops/backups` directory with restrictive Windows ACLs. The export
contains real account and verification records; it must not be printed, attached
to chat, committed, or copied to an unapproved destination. This export is beyond
the approved aggregate-only inspection and needs owner approval.

The proposed `mysqldump` invocation uses a temporary, ACL-restricted option file
for credentials, passed as its first argument, and the following options:

```text
mysqldump --defaults-extra-file=<private-temporary-file>
  --single-transaction --quick --skip-lock-tables --no-tablespaces
  --set-gtid-purged=OFF --default-character-set=utf8mb4 --hex-blob
  --routines --events --triggers --databases unisport_ai
  --result-file=<private-timestamped-backup.sql>
```

Check required privileges without exposing grants/account secrets before export.
No `--force`, `--flush-logs`, schema changes or source-table writes are permitted.
Remove the temporary credential file in a `finally` block. Retain the dump only
on successful exit and validation; publish only file size/hash and status. Create
a SHA-256 manifest and restrict access before any row data is written. Confirm
ACLs and Git ignore behavior; this is not a substitute for backup encryption.

Do not claim recovery readiness from a successful dump alone. Restore into an
approved isolated MySQL recovery instance, verify revision/constraints and exact
data fingerprints, then rehearse the three upgrades there with preservation
checks. No existing `unisport_ai` or `unisport_ai_test` tables may be dropped or
replaced by the drill. The recovery target and write/DDL scope need explicit
approval first. Set retention, an approved encrypted off-device destination,
recovery-point/recovery-time objectives and periodic restore checks before public
deployment; these are not configured or certified by this review.

Reference: [MySQL mysqldump options and privileges](https://dev.mysql.com/doc/refman/8.0/en/mysqldump.html).

## Activation order and initialization

1. Complete private backup and isolated recovery/migration rehearsal; obtain
   approval for applying the exact three application migrations.
2. Upgrade in maintenance mode and verify preserved records and final schema.
3. Approve the initial campus settings, sport/format catalog and staff identities.
   Prepare a one-time audited initializer with strong locally supplied passwords,
   verified identity handling and no default credentials. Never silently promote
   the existing Student or invent a campus/catalog. Initialize settings singleton
   ID 1 with explicitly chosen registration/lobby-creation values.
4. Review a separate activation patch for `RestrictionService.require_activation`,
   `AttendanceService.require_activation` and
   `AdministrationService.require_activation`. Replace the pending guards with
   approved readiness validation, retaining every eligibility, role, lock,
   uniqueness and historical-review check. No public bypass flag or endpoint.
   Schema readiness must reject missing/inconsistent schema at API startup as
   well as worker startup; the API currently has no equivalent preflight.
5. Test that patch and the initializer on exclusively approved test data first,
   then approve application initialization and source activation. Coordinate
   settings initialization with administrator activation: active university
   policy fails closed when settings are absent. This dependency must not break
   registration during rollout. Restriction state remains lazy only for users
   without unresolved legacy penalties, with the current user-lock discipline.
6. Approve worker writes with one recorded UTC notification bridge cutoff, after
   reviewing catch-up effects. Start transport-disabled operation first. Do not
   use `--console-delivery` as an off switch; it marks outbox rows SENT.
7. Perform separately approved browser/API acceptance, then enable the agreed
   registration/creation settings for demo use. Roll back activation on failed
   checks without deleting records or audit history.

The current source gates remain unchanged. Prior regression results used local
test seams; they do not establish startup readiness or approval to activate the
application. The existing Liquid Glass frontend remains unchanged.

## Permanent worker supervision and monitoring design

Prepare a dedicated Windows Task Scheduler task after selecting its least-
privilege identity and approving the worker's database writes. No task has been
registered or started. The test-only supervisor is not a production service.

The reviewed task should use a fixed backend working directory, pinned Python
environment and hidden launch, a boot trigger for an approved unattended account,
`MultipleInstances=IgnoreNew`, bounded restart count/interval and no default
execution time limit. A logged-on-user task is suitable only for a local demo and
must be labeled as such. Do not embed credentials in task arguments or XML. Verify
environment-file ACLs and interpreter access for the selected identity.

The permanent supervisor still needs implementation and acceptance: launch and
track the real interpreter PID (the Windows venv launcher can spawn another PID),
bound restarts, rotate private logs, publish atomic heartbeat/status files and
stop through the worker stop-file before any forced termination. A current
heartbeat alone is insufficient because individual passes can fail; record last
successful pass, consecutive failures, restart exhaustion and deferred review
counts. Existing worker logs need these operational signals wired to monitoring.

Use local status/Windows Event Log alerts first; no email service is required.
Confirm worker liveness, last successful pass age, repeated contention, deferred
legacy reviews, restart exhaustion and backup/restore freshness. Keep SMTP
disabled and monitor email-outbox backlog separately; PENDING does not mean sent.
Verify stop/restart/reboot recovery on approved test fixtures before installing
an application-writing task. No supervisor task or monitoring schedule is created
by this plan.

Reference: [Windows Task Scheduler restart and instance settings](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtasksettingsset).

## Browser and end-to-end acceptance after approved activation

Use approved temporary accounts and cleanup on `unisport_ai_test` first, with
explicit approval for fixtures, action writes, timetable generation, penalties,
case/audit/notification rows and cleanup. Do not reuse the live application account
as a fixture. Keep external SMTP blocked and capture console tokens only locally.

| Scope | Required checks |
| --- | --- |
| Browsers | Installed Edge and Chrome desktop; Firefox if available; narrow mobile emulation and a real phone when available. Label emulation separately from real-device evidence. |
| Layout/accessibility | 360/390/768/1440 widths, keyboard/focus, reduced motion, carousel drag, scrolling, form errors, private-session restoration and logout. |
| Student | Register/verify/login, dashboard/discovery, create/join/leave/Undo Leave, waitlist simultaneous offers and safe claims, ownership expiry/claim and two-game limit. |
| Coordinator | Check-in, no-show reporting, privacy-safe witness discovery/statements, response/dispute deadlines, decisions and penalty waivers. |
| Administrator | Role/access changes, last-admin protections, policy settings, analytics, audit pagination and Student access denial. |
| Notifications/worker | In-app unread/read flow, lifecycle catch-up, duplicate prevention, supervised crash/restart/stop and disabled email transport. |
| Failure paths | Expired JWT, stale version/claim, simultaneous actions, unavailable API/database, private-data denial and refresh/retry behavior. |

Passing requires exact scoped cleanup, preserved schema, no credentials/tokens in
reports, no unauthorized writes and no unexpected 5xx responses. Reuse the last
561 isolated / 147 MySQL / 99 frontend result only as historical evidence; rerun
appropriate tests for the actual activation/supervisor changes after new write
approval. Application smoke tests require separate approval for each write scope.

## Email scope and public deployment boundary

This rollout targets a local/demo application using console-mode verification and
in-app notifications. Optional SMTP code remains; Gmail is not required. Public
deployment with real email verification needs a configured, accepted provider and
separately approved sends. Console mode is still forbidden in production. See
[email delivery scope](email-delivery.md). No public-deployment approval is implied.

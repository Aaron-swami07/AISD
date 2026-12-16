# Completion phase — 15 December 2026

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

## Waiver correction prepared offline; new MySQL acceptance required

The approved correction is in the unapplied sports proposal, with narrow duplicate
handling, fresh command transactions and safe diagnostics. All 45 offline checks
and 27-case collection passed; no database connection/write or worker occurred.
Live source/configuration/gates/switches remain unchanged. Old MySQL results do
not certify the new hashes. See [review and next scope](waiver-fix-review.md).

## Combined rerun: 25 passed; duplicate waiver race blocks rollout

The rerun passed case 19 and the four new decision/expiry/old-cycle race cases,
then duplicate waiver requests returned HTTP 500 at case 26. One final case did
not run. Full baseline restoration, independent 31-table read-only verification
and all test-process exits passed. Live sources/configuration/gates/switches are
unchanged; no app access, migrations, schema changes or emails. A stale auth
snapshot plus unhandled uniqueness conflict is suspected from source review,
but the underlying exception is not yet captured. Product correction and another
write run await approval. See [diagnosis and proposed scope](sports-regression-plan.md).

## Combined run stopped on test status polling; correction ready

Eighteen cases passed before case 19 encountered a Windows PermissionError in the
test supervisor status reader. Eight later cases did not run; zero assertion
failures/skips. Full database baseline restoration, independent read-only empty
31-table schema verification and all recorded test process exits passed. Live
inspection source/configuration and policy switches are unchanged; no app access,
migration, schema change or email occurred. A bounded test-only polling correction
and two new safety tests are ready; all 34 offline checks pass. The exact sports
patch remains unchanged/unapplied. No retry writes occurred; rerun approval is
pending. See [diagnosis and evidence](sports-regression-plan.md).

## Combined prospective regression prepared — awaiting write approval

A 27-case exact-source suite combines the twelve sports boundary cases, nine
healthy-worker cases and six new late-decision/expiry/waiver race cases. Thirty-two
offline preparation checks, 99 frontend tests/build and 27-case offline collection
passed. Read-only test preflight confirmed f80801000001, 31 model-consistent tables
and zero business rows. No fixture writes or workers ran during preparation;
live inspection sources, gates and both policy switches stay unchanged. The sports
patch remains unapplied. See [scope, commands and subsequent browser checkpoint](sports-regression-plan.md).

## Healthy-worker workflow acceptance passed

All nine owner-approved exact-source MySQL/HTTP cases passed with zero failures,
errors or skips on exclusively available unisport_ai_test. Full 31-table baseline
restoration and an independent read-only check passed: f80801000001, model parity
and zero business rows. Ten test supervisors stopped cleanly, one controlled
worker restart succeeded, and no recorded test process remains running. Live
inspection source/configuration and policy switches are unchanged. No application
access, migration, schema change, permanent service or email occurred; the sports
patch remains unapplied. See [the safe result](sports-workflow-result.json).

Next: broader prospective regression/browser coverage, positive late Coordinator
decisions and remaining worker failure/recovery acceptance before sports rollout.
Additional database writes, permanent worker installation/start and activation
require separate approval.

## Historical preparation scope for the passed workflow cases

Nine exact-source scenarios now prepare actual proposed supervisor receipts and
endpoint lock/restart, booking/join/Undo Leave, shared waitlist/ownership races,
two-game quota contention, five-point restrictions, worker-loss exits, attendance/
case privacy and waiver approval. Twenty-six offline sports/preparation checks
passed; all nine cases collected without connections/fixtures. No application
access, worker, migration, fixture or policy change occurred; live inspection
source hashes match and the eleven-file sports patch is unchanged/unapplied.
See [the exact proposed writes and remaining limits](sports-workflow-acceptance.md).

## Twelve exact sports-boundary cases passed

The separately approved suite passed all 12 MySQL/HTTP cases with zero failures,
errors/skips, restoring all 31 definitions/counts/fingerprints. Independent read-only
postcheck confirmed final model-consistent f80801000001 and an empty test baseline.
Current inspection sources/configuration are unchanged; the eleven-file sports
patch remains unapplied. No application access, worker, migration/schema change,
email or sports activation occurred. See [the actual result](sports-boundary-result.json).

The subsequent nine-case result above adds actual prospective worker receipts,
endpoint locks and positive workflows/races. Broader browser and operational
installation acceptance remain pending. New fixture/worker writes require approval.

## Exact operational sports patch prepared, not applied

An eleven-file hash-pinned review patch now proposes separate read/write engines,
exact route capabilities, SQL-free service admission and fresh worker-readiness
requirements for new commitments. Existing business rules remain unchanged. All
19 offline sports checks, compilation, patch applicability, 12-case collection and
read-only empty-test-schema preflight passed. Actual prospective MySQL writes have
not run; the running inspection source hashes remain unchanged. No app access,
worker, migration, policy change or email occurred. See
[the full patch and acceptance boundaries](sports-activation-patch-review.md).

## Actual operational-supervisor tests passed

Both separately approved MySQL cases passed with zero failures/errors/skips.
Real test-worker heartbeat, duplicate-instance rejection, controlled child crash/
restart, graceful shutdown and lifecycle idempotency passed with transport disabled.
Cleanup restored all 31 definitions/counts/fingerprints; independent read-only
preflight confirmed model-consistent f80801000001 and no business rows. Final
test supervisor/worker processes exited. Current inspection source/config hashes
are unchanged, no app DB accessed, no permanent service/application worker started,
no migrations/schema changes/emails. See
[the actual supervisor result](operational-supervisor-result.json).

Next: prepare the exact full sports activation source diff from the applied
inspection baseline, including actual guarded service transactions, writable
command sessions and fail-closed route capabilities. The 54-route policy alone
does not activate these. OS supervision installation/monitoring and application
worker startup remain separately approved operational work; both policy switches
stay paused until an explicitly approved unpause.

## Checkpoint 4 preparation — route policy and actual supervisor tests

A review-only method/template policy now classifies all 54 API routes and keeps
mutating GETs, sports writes, attendance and administration separate. It is not
integrated and does not activate sports operations. The actual dormant operational
supervisor has isolated guarded test-target support; two real MySQL cases are
collected for heartbeat/duplicate-instance/stop and crash/restart/idempotency.
Ten new offline checks and the read-only 31-table empty test preflight passed.
No fixture, worker, app access, gate/switch change, migration, service or email
occurred. Execution requires new test-write/worker/crash/cleanup approval. See
[the concrete scope](sports-operation-preparation.md).

## Checkpoint 3 completed — live staff acceptance passed

The owner entered existing staff passwords locally. Actual localhost HTTP checks
passed for both Administrator and Sports Coordinator: login/profile 200 and valid
JWT signature/claims. Administrator capability/directory/settings/audit reads
returned 200; the Coordinator was denied all four administrator endpoints with
403. Safe catalog/game/inbox reads passed. Passwords and JWTs were not saved or
displayed. No login retry was needed after the owner reported completion.

An independent read-only comparison after both staff checks confirmed all 31
definitions/counts/data fingerprints unchanged, both policy switches still false
and the private environment file unchanged. Applied source hashes still match the
accepted eight-file patch. Inspection-only activation is accepted and remains
running on localhost:8000. See [the final rollout receipt](inspection-rollout-result.json)
and [actual network results](inspection-live-smoke-result.json).

Full sports writes, policy unpause, permanent worker supervision and external
email remain inactive. Next work is checkpoint 4's separately reviewed sports-write
capability boundary and test-only worker-supervision acceptance, before any
application worker start, OS service/task installation or live write authorization.

## Earlier checkpoint 3 execution record

## Checkpoint 3 — inspection activated; staff input pending

With explicit owner approval, application prerequisites were rechecked read-only
and passed. Both stored policy switches were false. A private before-state of all
31 table definitions/counts/data fingerprints and the environment file was recorded.
No server was listening on port 8000. The exact accepted eight-file patch was
applied and every normalized source digest matched its accepted proposed digest.
A private pre-application source copy is retained for controlled rollback.

FastAPI was started on localhost:8000, without reload or worker processes. Actual
network smoke checks passed: root/health/database health 200, protected anonymous
reads 401, and registration/create/verification/resend/settings-write plus slot/
restriction maintenance paths 503. No request reached an enabled mutation. The
actual API engine's MySQL session was independently confirmed read-only. The
complete 31-table before/after baseline and private environment hash matched.
See [the rollout receipt](inspection-rollout-result.json) and
[actual live HTTP smoke result](inspection-live-smoke-result.json).

Authenticated staff network checks require local hidden input. The window titled
"UniSport inspection staff checks - hidden passwords" runs normal login/JWT/profile,
Administrator settings/audit read capabilities, Coordinator admin denials and safe
catalog/game/inbox reads. It never saves passwords or JWTs. After both roles pass,
the launcher runs another full read-only preservation comparison. Staff acceptance
must not be marked passed until its actual report is read.

The hash-pinned review manifest is retained unchanged as the accepted before/after
artifact; its historical REVIEW_ONLY_NOT_APPLIED label is not current rollout state.
The rollout receipt is authoritative for application status. Preparation-only
overlay/source-closed tests intentionally describe the pre-activation checkout;
do not regenerate the original patch or treat those tests as deployed-state tests.
Live restriction/attendance guards remain closed; administrator management stays
denied, while approved read readiness is now active. Both policy switches remain
false. No application rows, schema, migrations, worker, email or full sports
activation occurred. Permanent worker supervision and sports-write activation still
need their own reviewed capabilities, acceptance and owner approvals.

## Checkpoint 2 completed — current private backup and isolated restore

With explicit owner approval, a fresh read-only export of unisport_ai completed
into ACL-protected, Git-ignored local backup storage. All previous backups were
retained. The export contained 31 tables; its SHA256 verified before and after
restore. Temporary export credentials were removed. Dump contents, passwords and
record-level data were not displayed. See
[the redacted combined result](current-backup-recovery-result.json).

The exact new manifest was selected for --current-schema-only recovery. A separate
MySQL instance used a new protected data directory and localhost port; identity
checks verified that instance, not either existing database. It restored all 31
tables at f80801000001, passed actual model/schema parity, and contained 26
non-version rows. No migration ran. The instance shut down cleanly and temporary
credential files were removed. The stopped protected recovery data/logs remain
local; no recursive deletion or replacement of existing databases occurred.

This verifies checksum/completion and actual restoreability of this snapshot.
It does not claim an independent live source-versus-restore row fingerprint
comparison or point-in-time recovery of later transactions. The combined result
explicitly retains source_record_comparison=NOT_PERFORMED. The recovery runner's
application_server_access=false describes its isolated restore; the preceding
backup export necessarily read the real application server with owner permission.
The combined receipt makes that distinction explicit.

Source gate/startup/policy/configuration and unapplied review patch hashes match
the pre-run baseline. Neither existing database was written, no test DB accessed,
no migrations/worker/email/activation ran and no live policy switch changed.

Checkpoint 3 is next: separately approve a read-only application prerequisite
recheck, application of the accepted eight-file inspection patch and controlled
API restart with read-only smoke checks. Both policy switches stay false. Full
sports writes and permanent worker operation are still separate rollout work.

## Checkpoint 1 completed — revised patch acceptance

The owner approved and the runner passed all 12 revised MySQL cases, zero errors,
failures/skips, complete baseline restoration. The exact eight-file patch physical
SHA256 is 13382f8fa96be26a61af1354c2fd08769fd6089efa3ef06204793da8545fbf11;
normalized text SHA256 is c525ce99e2ad1ddf610d68f4da650dc9fb234740fbc767e4a507eb4e556b0923.
See [the actual case result](inspection-acceptance-result.json).

The separately approved browser scenario also completed: real Administrator login/
profile, populated Settings read-only with both switches Disabled and no edit
controls, populated Audit with initialization before/after values, malformed-ID
validation preserving results, valid empty filtering, reset and refresh. Both read
panels were inspected at desktop and Chrome 390px responsive width. Directory
pagination showed 25 then 28 users with disabled management controls; zero-game
analytics still loaded. Student administrator access was denied; logout followed
by direct administrator navigation returned to login. This run focused on revised
read-panel behavior; broader directory/date-validation observations from the prior
browser session remain separate. Plain-text audit values were observed, but no
malicious audit fixture was inserted: escaping has offline render-test evidence.
Physical-device, other browser and full accessibility coverage are not claimed.

API counts include three Settings reads and four Audit reads, all 200. The
[actual browser/cleanup report](admin-browser-session-result.json) confirms fixture
data remained unchanged, complete 31-table definitions/counts/fingerprints restored
and no application access/migration/worker/email. The private credential receipt
was removed; both test servers stopped and the owned tab closed after logout.
Independent read-only verification confirmed f80801000001/model parity/zero
business rows. All pre-run source/config/review hashes match. Live switches and
gates remain unchanged; the activation patch is still unapplied.

Checkpoint 2 is next and requires separate application read/export and isolated
recovery-write approval. No backup export or recovery instance has started here.

## Historical preparation details

Status: implementation/preparation in progress. No new MySQL fixtures, application
database access, migration, worker startup or live activation in this phase.
Both live policy switches and the three source gates remain unchanged.

## Implemented and checked without database writes

- Administrator frontend uses explicit settings_read/audit_read flags. Neither is
  inferred from management flags. Settings display has a read-only notice and no
  edit/initialize/dialog path unless configuration is explicitly true. Existing
  dialog pre-submit capability recheck and API enforcement remain unchanged.
- Review-only activation patch now includes eight files, adding the administrator
  capability endpoint. It reports reads only after exact engine ADMIN_READ evidence
  exists; configuration, administrative_audit and user_management remain false.
  The current endpoint/source gates stay unchanged. No new schema is needed.
- Production build and all 99 frontend tests passed, including paused Settings
  rendering without mutation controls. All 120 existing offline checks passed;
  six additional completion boundary checks passed (41 focused checks including
  the existing 35). No broader MySQL result is claimed for this revised patch.
- Current-schema recovery mode accepts an explicit private backup manifest,
  restores into a private isolated MySQL instance and validates f80801000001/model
  parity without migration calls. The legacy restore/migration path is retained.
  Neither restore mode has run in this phase. The current-only mode does not claim
  a source-record fingerprint comparison; historical audit counts are not reused.
- Dormant ops.supervise_worker defaults to a no-connection plan. Runtime requires
  explicit application-write/start approval plus a timezone-aware bridge cutoff.
  It owns one local instance lock/child, allows at most five restarts with backoff,
  writes ACL-protected logs/status, supports a stop marker, and alerts on missing/
  stale heartbeats via --status. SMTP and simulated SENT delivery flags are absent.
  No worker/service/task has started or been installed. Runtime restart/recovery
  acceptance, alert routing, log rotation and OS supervision installation remain
  pending. A status file is not proof of a successful worker pass without heartbeat.

## Checkpoint 1 — proposed test writes; explicit approval required

Rerun the twelve existing prospective acceptance cases, now asserting settings_read
and audit_read true while every management flag remains false. The existing suite
includes test-only paused/enabled policy variations, staff status/role variations,
startup failure/engine ownership checks and exact fixture cleanup. Source gates
and live switches do not change. SMTP, worker starts, DDL and application endpoints
remain blocked by the guarded runner.

Then rerun the approved-shape administrator browser scenario: 28 temporary users,
one sport, one format, paused settings and one initialization audit (32 rows),
private generated credentials, localhost servers only and scoped cleanup. In
addition to prior desktop/390px checks, verify actual populated Settings and Audit
reads, disabled/absent edits, audit plain-text escaping, refresh/filter/empty states
and Student/logged-out denials. Stop both servers, compare complete fixture and
baseline fingerprints and perform an independent read-only post-check. Use only
unisport_ai_test, exclusively available, no emails/migrations/workers/app access.
Both cases are prepared and collected, not rerun yet.

## Checkpoint 2 — application backup/recovery; separate approval required

Request permission to read unisport_ai and export a current private snapshot using
ops.backup_application --export. This copies sensitive data to protected local
storage without changing source records; never print dump contents or credentials.
Select that exact generated manifest for ops.rehearse_recovery --run
--current-schema-only --backup-manifest <private manifest>. This initializes only
an isolated recovery server/data directory and restores the dump there. It never
replaces the existing application or test database and performs zero migrations.
Approval must cover isolated recovery writes and temporary server startup.
Retain the old backup; verify checksum, restored schema and clean shutdown.

## Checkpoint 3 — inspection rollout; separate activation approval required

After new test/browser results and current backup acceptance, present the exact
eight-file hash-pinned patch. Approve application read-only prerequisite recheck,
source patch application and API restart separately. Both switches remain false;
write/maintenance routes stay denied and API database connections read-only.
Verify staff authentication, settings/audit reads and denied operations on the real
deployment only with approval. On failure, stop traffic first; the old policy
fallback does not guarantee paused registration after a blind rollback.

This checkpoint is inspection-only, not full sports-feature activation.

## Checkpoint 4 — full sports operation and permanent supervision

The existing review patch intentionally cannot authorize sports writes. A further
reviewed capability/route patch must admit the intended business operations,
preserve per-command role/restriction/quota/conflict/transaction checks and use
appropriate write sessions. Remove no gate by unconditional success. Keep
registration/lobby creation false until explicitly approved to unpause them.
Extend actual prospective MySQL/race/API/browser acceptance for those capabilities
before application rollout. Prior legacy mutation tests substitute gates inside
fixtures and do not certify a new activation boundary.

Worker supervision acceptance needs separate test-write/worker permission; it is
not covered by checkpoint 1's no-workers scope. Then review a Windows Scheduled
Task/service installation using a dedicated least-privilege local identity, fixed
working directory/interpreter/cutoff, no concurrent instances, startup recovery,
graceful stop and private log retention. Do not store passwords in XML/argv or
tasks. Installation/start and application timetable/lifecycle/notification writes
need explicit approval. Monitor process/heartbeat age and repeated pass failures,
prove a restart and a private alert destination, and schedule backups/retention
only after the owner approves destinations and data handling.

External email is optional for the local demo and remains disabled. Physical
device/other browser and broader accessibility acceptance remain separate evidence;
do not claim them from one Chrome responsive viewport. Completion means approved
operations are actually running and accepted, not merely that source scripts exist.

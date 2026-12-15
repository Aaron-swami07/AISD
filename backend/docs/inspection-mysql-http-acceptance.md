# Prospective scoped activation — MySQL/HTTP acceptance passed

## Subsequent scoped browser validation — 15 December 2026

The separately approved administrator browser session completed on test-only
fixtures, with actual Chrome desktop and 390px responsive observations. Cleanup
restored all 31 definitions/counts/fingerprints and independent read-only postcheck
passed. Source/configuration stayed unchanged and this patch remains unapplied.
The current UI intentionally still hides Settings/Audit because its capability
flags are false; enabling their inspection reads without permitting mutations is
the remaining scoped UI/capability follow-up. See
[the observed browser record](administrator-browser-validation.md).

## Subsequent broader regression — 15 December 2026

All 561 isolated and 130 MySQL cases in the separately approved no-workers
profile passed, with zero failures/errors/skips and complete 31-table definition/
count cleanup. Independent read-only test preflight passed afterward. Source and
private configuration hashes stayed unchanged; this review patch remains
unapplied. No application access, migration, worker or email occurred. This
supersedes the broader-regression-pending note below; browser/UI acceptance,
current application backup and rollout approval are still pending. See
[the result and exclusions](final-regression-plan.md).

## Approved execution result — 15 December 2026

All twelve owner-approved cases passed on exclusively available unisport_ai_test,
with zero errors, failures or skips. See
[the actual result](inspection-acceptance-result.json). The exact prospective
source loaded in-process; current application files were never patched or
activated. Real startup/read-only MySQL sessions and actual HTTP routes ran on
test fixtures only, without success-returning guard overrides.

Every case and the final suite restored all 31 schema definitions, row counts
and canonical data fingerprints. A separate read-only post-run preflight confirmed
f80801000001, 31 model-consistent tables and zero business rows. No application
connection, live gate/switch change, migration, schema change, worker or external
email occurred. Current source hashes match the review's unapplied baseline.

### Failure found and corrected in the review patch

Three initial attempts stopped in the first login case, restoring baseline each
time. The first report intentionally omitted exception detail; source-line and
allowlisted HTTP metadata were added for diagnosis without credentials, response
bodies or token output. See [the first stopped report](inspection-acceptance-stopped-first.json).

The observed status was HTTP 503. This FastAPI version exposes the nested route
template as /auth/login, while the proposed scope required /api/v1/auth/login.
The prospective guard therefore rejected legitimate login. The dormant module
and review-only dependency were corrected to normalize the routed template
against the configured API prefix and require it to match the actual request
path using the routed template's regex. This does not replace allowlist keys with
arbitrary user URLs or permit a different prefix. The live API was not modified.

A new offline boundary test covers prefixed/unprefixed nested templates and
rejects mismatched/empty/outside-prefix contexts. All 113 combined offline checks
passed after the correction; the complete twelve-case suite subsequently passed
against the regenerated patch. Patch applicability passed without applying it.

The successful result's exact_patch_sha256 records physical patch-file bytes.
The manifest's patch_sha256 records normalized UTF-8 source text. On Windows
CRLF these are different; both were independently verified against the unchanged
file, and every current/prospective source digest matched. This was a reporting
comparison issue, not patch drift. Future runner reports also include the
normalized_patch_sha256 explicitly. The successful result is retained unmodified.

### Scope and remaining work

The twelve cases establish the prepared inspection-only HTTP/startup contract,
including real DB read-only rejection, private inbox reads, role changes taking
effect for existing JWTs, lifecycle ownership/restart and rejection of all tested
write/maintenance paths. They do not certify the full pre-existing mutation suite,
live application rollout, actual browser UI or permanent worker operation.
The old broad regression predates this patch; relevant broader regression/build
and read-only UI/browser integration are still pending. The capability endpoint's
mutation flags remain false, and current UI read-only settings/audit visibility
needs its separate review. A current application backup must precede any approved
deployment. All application switches remain at their last verified false values.

The execution opt-ins were used only for the approved test command. Future writes
or application activation still need explicit authorization. Preparation-only
sections below are historical and superseded by this completed result.

Prepared 15 December 2026. No fixture-write or application-activation approval has
been granted for this suite. Current guards/startup/router remain unchanged;
both application policy switches remain at their last verified false values.
This step ran no database writes, migrations, workers or emails.

## Exact-patch isolation

The [runner](../ops/run_inspection_acceptance.py) uses a fresh Python process and
[manifest-verified import overlay](../ops/prospective_inspection.py) to load the
exact seven prospective modules. It never applies the diff to the workspace or
replaces active application files. Existing and proposed hashes plus the patch
content hash must all match the review manifest before any connection or fixture.
Source drift stops preparation rather than testing a different implementation.

The prospective module set cannot be partially reloaded into an already-imported
process; that is rejected. Fixture scenarios import the overlay's real API
create_app/lifespan, administrator inspection service, policy handling and route
dependency. Successful readiness is not monkeypatched, and current source gates
are not opened. Schema rejection is injected in one failure-only scenario,
without changing schema or manufacturing a successful readiness result.

The separate fixture-write engine targets only `unisport_ai_test`. The prospective
API and its startup inspection create their own server-enforced read-only engines.
Global connection guards permit only the exact configured test endpoint/database;
DDL, schema switching, application-qualified SQL and SMTP are blocked. DB/TEST_DB
configuration is changed only inside the disposable test process before Settings
loads; neither .env nor the user's application endpoint is edited or contacted.

HTTP requests use TestClient against actual prospective routes in-process. There
is no network HTTP server, port-8000 deployment test, worker start or browser run.
The actual lifespan executes on fixture data only after write approval. That is
test-local prospective readiness evidence, not application feature activation.

## Preparation results

- All **112 offline checks passed**, including seven new overlay/runner checks.
- Collection found **12 MySQL/HTTP cases** with no connection or fixture execution.
- The runner's own server-enforced read-only preflight passed: `unisport_ai_test`,
  `f80801000001`, 31 model-consistent tables, zero business rows.
- Exact prospective app import succeeded with all Engine.connect calls blocked;
  importing/creating the prospective app did not install readiness or start lifespan.
- Review patch applicability passed without applying it. Runtime gates and empty
  source-approved capabilities in the workspace were independently checked.

The reviewed allowlist omitted a frontend read dependency, GET
`/admin/capabilities`. It was added to the dormant allowlist and the patch/manifest
regenerated before these checks. No current API behavior changed. The endpoint
continues to report mutations disabled. Existing frontend configuration/audit
visibility flags remain false; this suite proves the allowed HTTP reads, not a
completed read-only settings/audit UX. Browser/UI scope remains a later review.

The existing Starlette/httpx warning remains non-failing. No actual fixture case
has run, and no successful MySQL result is fabricated from collection/preflight.
The future runner writes its result only after execution.

## Twelve prepared cases

Source: [ops/inspection_mysql_cases.py](../ops/inspection_mysql_cases.py).

| Case | Intended evidence |
| --- | --- |
| 01 | Real lifespan passes on final populated prerequisites, login/profile and admin capability/directory/analytics/settings/audit reads return expected statuses with secret fields absent. |
| 02 | Missing settings rejects startup. Deletes are confined to test-owned settings and its audit fixture. |
| 03 | Inactive or unverified Coordinator fixture rejects startup; each variant is restored locally. |
| 04 | Inactive format fixture rejects startup. |
| 05 | Intentionally enabled registration/creation values in test-only settings reject startup; each is returned to false. Application switches are never touched. |
| 06 | Injected schema rejection leaves no installed evidence; no migration/DDL or success guard replacement. |
| 07 | Register/create, verification/resend, admin commands, mark-read, leave and waiver writes reject with 503; schema/count/data fingerprints remain unchanged. |
| 08 | Slot-window, restriction-summary and waiver maintenance GETs reject without generating state or slots. |
| 09 | Catalog/game/personal/inbox reads work, notification privacy holds, non-admin reads are forbidden and missing-token profile is rejected. |
| 10 | An accidental write is rejected by MySQL read-only enforcement; read/management guard checks don't implicitly begin a request transaction. |
| 11 | Duplicate real lifespans, a different engine, shutdown revocation and subsequent restart cannot borrow or leak readiness. This is app-lifespan testing, not a worker/process-crash test. |
| 12 | An existing JWT loses admin access when the authoritative fixture role changes; disabling the fixture blocks its profile. |

There are twelve top-level unittest cases with internal variants. Cases 01/07/08/09
compare canonical row fingerprints in memory as well as schema/counts so a mutation
cannot hide behind an unchanged count. No data fingerprints or actual rows appear
in reports. An unknown-route deny is already covered offline; real new endpoint
coverage must be extended whenever routed templates change.

This scoped suite does not prove all previous mutation/race rules, every possible
legacy readiness anomaly, all platform/browser behavior or operational supervision.
Full sports capabilities remain closed. Broader regression and browser acceptance
for the final reviewed source remain required before application deployment.

## Proposed fixtures and cleanup requiring approval

Each case creates only test-owned fixtures: one Administrator, one Coordinator,
one Student, one sport/format, one paused singleton with a real fixture audit,
and three private inbox notifications. Passwords are randomly generated test-only
values retained in memory; password hashes are fixture data, not real staff hashes.
Fixture users are explicitly verified for this scoped startup test, which does
not claim to repeat the application console-verification workflow.

Test-only variations modify status/role, format activity and policy flags, and
remove test-owned settings/audit rows to prove startup rejection. These changes
are part of the requested fixture-write scope, not live application policy changes.
The actual application staff IDs, request files and passwords are never used.
No game, timetable, participation, penalty, dispute, verification token, resend
bucket or delivery fixtures are needed by this selection.

Cleanup uses recorded UUIDs, child-before-parent order and a singleton predicate
requiring the fixture actor. Only corresponding notifications, fixture audit,
fixture settings, format/sport and fixture users are deleted. It never resets a
table/schema or adopts pre-existing data. The baseline must be empty/exclusive;
otherwise execution stops before writes. After each case and the suite, all 31
table definitions, row counts and canonical data fingerprints must match baseline.
Failure stops later cases while registered cleanup still runs. Never bypass a
cleanup mismatch with broad deletion or DDL.

Safe reports include only case IDs, exception categories, counts, patch hash and
boundaries. Tracebacks, captured request/response logs, personal identity fields,
passwords, JWTs, SQL parameters and raw exception messages are not printed. Logging
is disabled in the test process; report failure does not authorize an automatic retry.

## Execution modes and approval checkpoint

Collection and read-only preflight have already run:

```powershell
.\.venv\Scripts\python.exe -B -m ops.run_inspection_acceptance --collect-only
.\.venv\Scripts\python.exe -B -m ops.run_inspection_acceptance --preflight-only
```

Actual execution requires explicit owner approval for twelve tests, temporary
fixture/settings/audit/notification writes, fixture role/verification/activity and
policy variations (including invalid true-switch startup tests), concurrent
lifespans/connections, failure injection and UUID-scoped cleanup on exclusively
available `unisport_ai_test`. Only afterward may the supervised test command use
process-local INSPECTION_MYSQL_WRITE_APPROVED=YES and INSPECTION_TEST_EXCLUSIVE=YES.
Do not put these opt-ins into .env as standing permission.

No application access, source patch application, live gate change, live switch
change, migrations/schema changes, worker operation or email is included. Those
remain excluded even if the prospective fixture API starts successfully. After
this suite passes, further source regression, UI/browser readiness and an updated
private application backup precede any separate application activation approval.

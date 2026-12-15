# Healthy-worker sports workflow acceptance — nine cases passed

Executed with owner approval on 15 December 2026 against exclusively available
unisport_ai_test. All nine cases passed with zero errors, failures or skips.
The [safe result](sports-workflow-result.json) records the unchanged exact patch
hashes and full baseline restoration. Independent read-only verification confirmed
f80801000001, 31 model-consistent tables and zero business rows. All ten test
supervisors stopped cleanly; the one controlled worker restart succeeded, and no
recorded test process remains running. Private diagnostic logs remain local.

Live inspection source and private configuration hashes are unchanged. The sports
patch remains unapplied and live policy switches were not changed. No application
database access, migration, schema change, permanent service or external email
occurred. The scope and remaining acceptance limits below still apply.

Prepared 15 December 2026. The eleven-file sports patch is unchanged and remains
unapplied. The live inspection source hashes match the accepted inspection patch;
no application DB access, fixture write, worker, migration or email occurred during
that preparation stage.

The [nine prepared cases](../ops/sports_workflow_cases.py) and
[guarded runner](../ops/run_sports_workflow_acceptance.py) load the exact same
prospective source as the twelve passed boundary cases. A fresh child entry loads
the exact proposed supervisor/receipt publisher; actual worker processes use the
real lifecycle code and exact test-endpoint/DDL/SMTP guards. No successful worker,
readiness, restriction, eligibility, clock or service guard is mocked.

Collection found exactly nine cases with no fixture setup/connections. Seven new
offline preparation checks plus the existing nineteen sports checks passed (26
total). Read-only test preflight also passed: f80801000001, 31 model-consistent
tables and zero business rows. The subsequent approved MySQL execution passed as
recorded above.

## Passed runtime cases

1. Real endpoint-bound worker receipt and OS PID/time checks; reject a second
   supervisor using a different control directory on the same database endpoint;
   controlled test-worker termination, restart/new heartbeat and new worker PID.
2. API create, join, leave, Undo Leave and exact request replay.
3. Two waitlisted students receive the same approximately ten-minute offer and
   race for one seat; exactly one succeeds and confirmed count stays at target.
4. Existing confirmed participants share a ten-minute ownership offer and race
   to claim; exactly one succeeds.
5. A student with one owned game races new creation against ownership claim;
   only one can fill the second ownership slot.
6. Real five-point restriction activation races join; either join wins before
   restriction or it rejects, while the restriction becomes approximately 72 hours.
7. Stop the worker: new joins reject, existing student leave and owner cancellation
   remain available. Restart a real test supervisor and require healthy evidence.
8. API attendance check-in, no-show report, target response and participant witness
   statement. An unrelated student cannot read the case; Coordinator decision
   before the 24-hour window rejects. This case does not certify a positive final
   decision after the deadline; that remains further prospective case coverage.
9. Synthetic fixture penalty/ledger plus real restriction service, then API waiver
   request and Coordinator approval: compensating points clear the restriction.

Contention retries are bounded; a 503 is never counted as business success. No
external email or simulated outbox SENT transport is enabled. HTTP authentication
uses generated test accounts and normal login/JWT paths. Secrets stay in memory;
only safe exception class/source-location/status metadata can enter reports.

## Executed fixture and worker permission scope

Each case starts from an empty, exclusively available unisport_ai_test at
f80801000001. Fixtures include seven verified generated users (Administrator,
Coordinator and five Students), one sport/format, three private notifications,
paused initial settings and one initialization audit. The test fixture explicitly
sets lobby creation true in **test only**, leaves registration false, and expands
the test format to up to four players. These are synthetic records, not staff,
historical backfills or changes to real campus policy.

Writes include actual game/participation/leave recovery, slot/reservation, waitlist/
ownership offer and notice, lifecycle, restriction/event/penalty/waiver, attendance/
case/evidence, audit/notification/outbox records as applicable. One case alters its
own synthetic game's schedule/status to exercise the live attendance window after
stopping its worker; immutable case facts are not rewritten. The waiver case adds
an explicitly labelled synthetic test ledger fact rather than inventing real
historical penalties. All fixture/game/user IDs are scoped for deletion.

Actual test supervisor/worker processes and endpoint receipts/control/log files
are created in protected local test storage. The endpoint identity includes the
test host/port/database/username, never a password. At least one controlled child
crash/restart and a stop/start cycle are included. No permanent OS task/service,
application worker or network API server is installed or started. No application
database connection, migration/schema change or email is allowed.

Cleanup stops test workers first; no fixture cleanup proceeds while a known test
worker remains alive. It deletes only fixture user children and fixture-created
game IDs in FK order, then test catalog/settings/audit and generated unreferenced
slots. No table reset, database replacement or migration occurs. Complete 31-table
definitions/counts/data fingerprints must match after each case and at suite end;
an independent read-only postcheck and process-exit verification follow execution.
Private diagnostic status/logs remain local for investigation.

## Approval-only execution

```powershell
$env:SPORTS_WORKFLOW_WRITE_APPROVED = 'YES'
$env:SPORTS_WORKFLOW_TEST_EXCLUSIVE = 'YES'
$env:SPORTS_WORKFLOW_WORKERS_APPROVED = 'YES'
.\.venv\Scripts\python.exe -B -m ops.run_sports_workflow_acceptance --run
```

All three opt-ins are required before writes. The completed run was approved for nine
cases, temporary policy variations, fixtures/action writes, real test processes,
controlled restart, local receipts and scoped cleanup. It does not authorize
changing the running inspection API or either live policy switch.

Passing these cases supplements the boundary suite; it does not replace broader
prospective regression/browser checks, positive late Coordinator decisions,
restriction expiry/waiver-cycle races, worker restart-exhaustion/log retention,
OS reboot recovery or permanent monitoring/alert acceptance. Full application
activation/unpause and worker installation/start require separate owner approval.

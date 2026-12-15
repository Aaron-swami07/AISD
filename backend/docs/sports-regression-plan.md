# Combined prospective regression — all 27 cases passed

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

## Revised waiver patch prepared — MySQL acceptance pending

The owner-approved source correction is now prepared in the unapplied eleven-file
proposal. All 45 offline checks and exact 27-case collection passed; no database
connections/writes or workers ran. Live source/configuration hashes, gates and
switches are unchanged. New patch hashes supersede the tested revision: the
results below do not certify this correction. See [fix and diagnostic scope](waiver-fix-review.md).

## Rerun result — duplicate waiver HTTP 500 blocks activation

The approved rerun passed 25 cases before duplicate waiver requests returned HTTP
500 at case 26. There were no test errors/skips, one assertion failure and one
unrun final case. The prior Windows status-reader failure did not recur. All
twelve boundary cases, nine workflow cases, late Coordinator decisions, expiry
race and previous-cycle waiver/new-points race passed. This is not a passing
27-case result. See [current evidence](sports-regression-result.json); the earlier
harness failure is retained in [its separate report](sports-regression-stopped-first.json).

Full baseline cleanup and independent read-only schema verification passed:
f80801000001, 31 matching tables, zero business rows. All fifteen test supervisors
stopped cleanly, the controlled restart succeeded, and recorded processes exited.
Live source/configuration hashes are unchanged; no application access, migrations,
schema changes, emails or live gate/switch changes occurred.

Read-only source review identified a likely transaction problem: JWT authentication
opens a consistent-read snapshot; request_waiver locks the user without discarding
that snapshot, then checks for an existing waiver using a normal read. A competing
committed insert may therefore be invisible before the unique constraint rejects
the second insert. The broad exception handler rolls back but does not translate
integrity errors into WaiverConflict. This is a suspected explanation; the runner
recorded HTTP 500 but not the underlying database exception, so it is not an
exception-confirmed root cause.

Proposed next change, pending approval: safely capture allowlisted exception type
and numeric MySQL code without SQL/parameters, start waiver commands with a fresh
transaction before deterministic locking, and handle only the known duplicate
waiver constraint as a conflict. Preserve all authority/eligibility checks, exact
uniqueness and rollback behavior; inspect review_waiver for the same snapshot
boundary. Add isolated safety coverage and rerun the exact approved suite only
after renewed test-write approval. Do not weaken the race assertion or change
schema. No product fix or further database writes have been performed.

## Execution result — 15 December 2026

The owner-approved run stopped at case 19: 18 passed, one test-harness error,
zero assertion failures/skips, and eight cases not run. The worker-loss stop/start
case encountered PermissionError while reading its test supervisor status file.
The reader handled missing/partial files but did not handle this exception. A
subsequent read succeeded after shutdown, consistent with transient Windows file
sharing during atomic publication; the exact OS error subcode was not captured.
No product assertion failure was reported, but this is not a passing 27-case run.

Scoped cleanup restored the complete 31-table baseline. Independent read-only
verification confirmed f80801000001, model parity and zero business rows. Eight
test supervisors stopped cleanly; the one controlled restart succeeded and all
recorded supervisor/worker PIDs exited. Live inspection source/configuration
hashes are unchanged; no application access, migration, schema change, email or
live activation occurred. See [the safe result](sports-regression-result.json).

The test-only reader now treats PermissionError as unavailable state for bounded
polling; shutdown also polls for an actual STOPPED state. Persistent denial still
times out, and the real source receipt/PID/age checks remain required. Two new
offline tests cover transient recovery and persistent failure: all 34 offline
sports/preparation checks pass, and collection still finds exactly 27 cases.
The proposed eleven-file product patch is unchanged/unapplied. No database write
has been retried. A full rerun requires renewed write/worker/cleanup approval for
the same concrete scope below. Earlier preparation notes are historical.

Prepared 15 December 2026. The eleven-file sports activation patch remains
unapplied. Current inspection source, private configuration, live gates and both
live policy switches stay unchanged. No database or worker execution is part of
this preparation.

Preparation validation passed: 32 offline sports/preparation checks, 99 frontend
tests and the frontend build. Offline collection found exactly 27 cases without
connections or fixture execution. Read-only MySQL preflight confirmed
unisport_ai_test at f80801000001, 31 model-consistent tables and zero business
rows. No combined MySQL case or worker has run at this checkpoint.

## Concrete next checkpoint

[The runner](../ops/run_sports_regression_acceptance.py) collects 27 cases against
the exact hash-verified proposed source in one fresh process: the twelve boundary
cases, nine healthy-worker workflow cases and [six additional cases](../ops/sports_regression_cases.py).
It uses the existing workflow runner's endpoint guard, SMTP block, empty baseline,
schema verification and full 31-table definition/count/fingerprint comparisons.
The wider suite has distinct approval variables and a separate result artifact;
old workflow approval does not authorize running it.

The six additions cover:

1. A Coordinator confirms an aged case after its full 24-hour window; exact
   replay returns the same decision, changed replay/late response reject and no
   unspecified no-show penalty is invented.
2. Opposing final decisions race: one succeeds and one conflicts, with one fact.
3. Expired restriction maintenance races join: points clear once, participation
   succeeds and exactly one expiry event is recorded.
4. Approval of a previous-cycle waiver races new-cycle points; those points survive.
5. Duplicate waiver requests race: exactly one pending record is created.
6. Duplicate approvals race: exactly one compensating penalty entry is created.

These are prepared assertions, not passing MySQL results. The existing legacy
regression contains gate-overriding subclasses/mocks and expectations of closed
deployment gates. Its historical results remain useful for those contracts, but
cannot certify this operational source. This 27-case suite adds focused combined
coverage; it does not claim to replace all 561 isolated and 130 legacy MySQL tests.

## Requested execution scope

Exclusively available unisport_ai_test at f80801000001 is required. First verify
schema read-only, then use case-owned fixtures: up to seven generated verified
users per worker case, sport/format, settings/audit/notifications, timetable rows,
games, participation, offers, restriction/penalty/waiver and attendance/case facts.
Only test settings vary; the inherited worker fixture enables lobby creation in
test while registration stays paused. Boundary cases also exercise policy/status
and administrator variations under their existing scoped cleanup.

The aged report is inserted as an explicitly labelled synthetic historical test
fixture with a 24-hour deadline already elapsed. It never edits a submitted case
fact, mocks the service clock or backfills an application record. Synthetic
restriction cycles/ledgers exercise expiry and old-cycle rules. Only these
temporary fixtures are used; no real users, passwords or tokens are displayed.

Actual test supervisors/workers run the exact prospective receipt publisher with
email transport disabled. This suite includes the previously covered controlled
child termination/restart and worker stop/start. It does not install a service or
start a worker on the application database. Cleanup stops workers first, removes
only allocated fixture records/generated unreferenced slots, then checks the full
baseline. Independent read-only verification and process-exit checks follow.
Private test diagnostics remain local.

No application database access, MySQL schema changes, migrations, emails, live API
restart, live gate/switch changes or source patch application is authorized here.

```powershell
$env:SPORTS_REGRESSION_WRITE_APPROVED = 'YES'
$env:SPORTS_REGRESSION_TEST_EXCLUSIVE = 'YES'
$env:SPORTS_REGRESSION_WORKERS_APPROVED = 'YES'
.\.venv\Scripts\python.exe -B -m ops.run_sports_regression_acceptance --run
```

## Subsequent browser and operational checkpoint

After combined execution, prepare a separate exact-source localhost test server
and scoped browser fixture runner. Desktop and mobile Liquid Glass acceptance
should cover Administrator users/roles/settings/audit and Coordinator cases, plus
Student discovery/create/details/commitments/notifications. Check loading/empty/
error states, permission changes, forms, keyboard/focus and horizontal overflow.
Any action writes or real test worker must be included in that separate approval.
Do not reuse the inspection-only browser harness unchanged: it loads an older
overlay and blocks operational HTTP writes.

Stalled-heartbeat/restart-exhaustion acceptance, permanent least-privilege worker
installation, reboot recovery, log rotation/monitoring and live activation remain
later checkpoints. Each needs concrete reviewed scope before its corresponding
database writes, worker start or live activation.

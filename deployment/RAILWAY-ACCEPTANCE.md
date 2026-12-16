# Prepared Railway MySQL/HTTP acceptance specification

Status: preparation only. The scenario matrix below is not an executed test result.
The production runtime and readiness gates are unchanged. Test-process guards and
their offline checks are implemented; the Linux subprocess/fixture orchestration
must still be wired and reviewed before the matrix is runnable as one batch.

## Windows container validation

Docker Desktop is not currently installed/discoverable, including its standard
executable path. WSL's executable alone is not a running Linux Docker engine.
No software was installed, virtualization enabled or host configuration changed.

After Docker Desktop is installed and started in Linux-container mode:

```powershell
./deployment/validate-container.ps1
./deployment/validate-container.ps1 -Build
```

The first command checks availability only. The second builds the candidate and
runs its default offline plan and non-root/no-.env checks with networking disabled,
read-only filesystem and no mounts/ports. The build needs internet for the Python
base image and existing dependencies. Neither command supplies DB credentials or
worker activation. These are Linux containers hosted on Windows, not Windows images.

## Required isolated harness contract

- Require explicit fixture-write, worker/crash/restart and test-exclusivity approval.
  The three `RAILWAY_ACCEPTANCE_*` flags in `ops.railway_acceptance_guards` must be
  set only after approval. Exact five TEST_DB settings must name unisport_ai_test.
- Install guards before settings/engine imports in **each** driver, runtime, API
  and worker process. A parent SQLAlchemy listener is not inherited by subprocesses.
  A test-only bootstrap must install guards then run the unchanged module through
  runpy. Keep this bootstrap out of production entrypoints. Never let the runtime's
  ordinary Popen commands launch unguarded children in this harness.
- Keep APP_ENV=production, DEBUG=false and valid synthetic JWT/SMTP settings. Block
  SMTP in every process; do not register users or invoke verification delivery.
  Use test-owned verified fixture accounts and real login/JWT/profile requests.
- Run API and worker in the same Linux container; use a temporary container-local
  control directory, one runtime, one API worker, real readiness checks, no receipt
  fabrication and no patched success return from require_worker.
- Before fixture writes, separately approved read-only preflight compares actual
  test schema/constraints/indexes and Alembic revision to current models. Abort on
  mismatch. No create_all, migrations, resets, TRUNCATE or schema repair.
- Snapshot baseline records privately. Refuse nonempty business data for this
  worker batch: the worker scans global timetable/game/restriction state, not just
  rows belonging to one test. Never clear an existing baseline to make it fit.
- Give every account/game/catalog row an identifiable random batch identity and
  track primary keys immediately. Generate timetable rows only within the approved
  exclusive batch. Account for every worker-generated penalty, notification and
  relationship row. Stop/reap workers and API before FK-safe scoped cleanup, then
  compare baseline schema and records. Cleanup failures fail the batch; never issue
  unrestricted DELETE or hide leaks behind a successful result.

## Twelve acceptance scenarios to implement in that harness

| ID | Trigger | Required HTTP/MySQL evidence |
|---|---|---|
| RW01 | Clean boot with populated prerequisites | Schema preflight passes; genuine worker heartbeat precedes API startup; /health=200; fixture login/profile succeed; receipt matches endpoint and live PIDs. |
| RW02 | Valid available slot and healthy worker | Student creates lobby then another joins via HTTP; one game/slot reservation and exact participant counts; repeat request cannot duplicate commitment. |
| RW03 | Worker terminated during normal operation | Receipt becomes unavailable; create/join return existing 503 gate response with no new commitments; existing leave/case-response paths retain their intended behavior. |
| RW04 | Automatic worker recovery | New worker PID, fresh real heartbeat, unchanged cutoff; API accepts valid creation/join again; no duplicate lifecycle notifications. |
| RW05 | Two students claim the final seat together | Real concurrent HTTP requests; exactly one seat claim commits; loser receives existing conflict result; capacity never exceeded. |
| RW06 | Shared waitlist and ownership claims | Simultaneous 10-minute offers/claims; expiry and two-game ownership limit remain enforced with exact ownership/participation rows. |
| RW07 | Restriction crosses five-point threshold during join | Existing user locks serialize race; 72-hour restriction enforced; correct penalty/waiver records and no prohibited commitment. |
| RW08 | Registration/create switches paused | Correct existing policy rejection; healthy worker does not override policy, role, authentication or verification checks. No token/email operations. |
| RW09 | Startup schema/prerequisite failure | API never becomes available, readiness never RUNNING; no migrations/seed writes; bounded restart stops safely. |
| RW10 | No heartbeat, worker crash loop, API failure | Time-based readiness expires; bounded restart attempts; API exit triggers full shutdown; no leaked child processes or accepting stale receipt. |
| RW11 | SIGTERM and hard container restart | Readiness revoked before orderly child stop; no new commitments during drain; children reaped; fresh boot ignores dead receipts and resumes only after real heartbeat. |
| RW12 | Deployment handoff and cleanup | Old worker stopped before replacement, one active replica; original cutoff preserved; baseline restored, schema unchanged, SMTP attempts zero. |

Assertions must use exact API response codes from the current service contract;
do not convert legitimate conflicts into blanket success. Capture only scenario ID,
status code, redacted exception category and aggregate cleanup outcome. Never log
passwords, JWTs, DB URLs, user records or SQL bound parameters.

## Next approval boundary

No database test run is requested yet. First finish Linux image validation and
the guarded child-process/fixture orchestration, collect its cases offline and
present the exact prepared batch. Then request explicit permission for read-only
test-schema verification and, separately, fixture writes, generated timetable,
real workers, crash/restart and scoped cleanup. No application DB, migrations,
external email or live activation are included.

# Sports operation and actual supervisor acceptance — prepared

## Actual supervisor acceptance passed — 15 December 2026

With explicit owner approval, both actual operational-supervisor MySQL cases
passed on exclusively available unisport_ai_test: 2 passed, zero failures/errors/
skips. Heartbeats, duplicate-instance rejection, controlled test-child termination,
one restart with a new worker PID/heartbeat, graceful shutdown and lifecycle
catch-up idempotency all passed. Neither case produced SENT delivery records.
All 31 definitions/counts/fingerprints restored after test-owned cleanup. Independent
read-only preflight confirmed f80801000001, model parity and zero business rows.

Private test status reports confirmed STOPPED without forced shutdown and restart
counts 0 and 1. All four recorded final supervisor/worker PIDs were independently
confirmed exited. The inspection API source hashes and private environment file
remain unchanged; no application DB access, MySQL schema change/migration, permanent
service, application worker or email occurred. Private diagnostic logs/status are
retained locally. See [the completed result](operational-supervisor-result.json).

This supersedes the prepared/not-run notes below for those two cases only. It does
not prove bounded restart exhaustion, stale-heartbeat intervention, OS reboot/task
recovery, alert delivery or log rotation. Full sports API capabilities remain
review-only and unwired. Next is the exact sports-source activation patch and its
actual prospective acceptance, followed by separately approved OS supervision and
application worker startup. Existing policy switches remain paused.

## Historical preparation scope

Prepared 15 December 2026. The running inspection-only API, accepted source hashes
and paused application switches are unchanged. No application database access,
new fixtures, workers, migration, service installation or email occurred here.

## Review-only sports route boundary

The [54-route inventory](sports-route-review.json) matches every current versioned
API method/template, derived from AST without importing the app or opening an
engine. The [pure proposal](../ops/sports_activation_policy.py) distinguishes auth
reads/writes, ordinary reads, administrator reads/writes, sports reads/writes,
inbox writes and attendance reads/writes. Unknown routes/methods and missing policy
authority fail closed. Slot generation, restriction state and ownership/waitlist
maintenance GETs are conservatively marked mutating, not ordinary safe reads.
Registration and game creation require separate true policy switches as well as
their capabilities. Write authority cannot be inferred from read visibility.

This is an offline classification/policy proposal, **not the full sports activation
patch** and not installed in the running API. It does not replace service-level
eligibility, current roles, transaction locks, restrictions/waivers, conflict/quota
checks, ten-minute offer claims, attendance privacy or audit/idempotency rules.
The applied inspection API remains server read-only and denies those mutations.

Before sports activation, prepare a separate exact source diff binding those
capabilities to actual engine/startup evidence, guards and writable command
sessions; verify all maintenance and direct service call sites. Test startup and
policy failures, worker downtime, fresh transactions and all race/privacy cases
against actual prospective source, not success-returning gate overrides. The
current startup requires paused switches; a later unpause must have its own reviewed
startup/policy contract and owner approval. Neither stored switch is changed now.

## Actual operational supervisor test preparation

The existing dormant ops.supervise_worker now has a distinct --test-database mode
with an isolated worker-test-* control directory under protected local storage.
It requires WORKER_TEST_START_APPROVED independently of the application-start
approval. Test child code installs exact test-endpoint and DDL/cross-application
guards before app imports; no application credentials are used as test fallbacks.
Both SMTP constructors are blocked and both delivery flags are absent. Status,
private logs, stop markers and lock are separate from application worker controls.
Nothing was installed or started; this is still a prepared runtime awaiting tests.

The [two collected MySQL cases](../tests/test_operational_supervisor_mysql.py)
exercise the actual ops supervisor, not the older test-only supervisor harness:

1. Start a test worker, require its own real heartbeat, reject a duplicate local
   supervisor without affecting that child, and stop gracefully. Verify lifecycle
   catch-up and exactly one GAME_STARTED/GAME_COMPLETED pair.
2. Start the same operational supervisor on fresh scoped fixtures, deliberately
   terminate only its recorded test-owned worker child, require one restart/new PID
   and a new heartbeat, then graceful stop. Verify catch-up idempotency and no SENT
   delivery facts (transport remains disabled).

The cases reuse existing four-user/sport/format/game/participation fixtures and
their scoped teardown. Worker writes include generated timetable slots, lifecycle,
participation/restriction/notification facts as applicable. The existing fixture's
restriction activation seam is process-local only; it is not evidence that sports
API activation works. No test API server or application gate override is installed.
Private test logs/status remain for diagnosis; no passwords/JWTs are in arguments
or published reports. Test-owned generated slots and records must be cleaned.

The [guarded runner](../ops/run_operational_supervisor_acceptance.py) offers offline
--collect-only, read-only --preflight-only and approved --run. Collection found
exactly two cases with no fixtures/workers/connections. Read-only preflight passed
on unisport_ai_test, f80801000001, 31 model-consistent tables and zero business rows.
Ten new offline boundary checks passed. These are preparation results, not MySQL
runtime passes. Earlier supervisor tests do not certify this new runtime path.

## Requested approval scope

Only after explicit owner approval and exclusive test availability:

```powershell
$env:OPERATIONAL_SUPERVISOR_WRITE_APPROVED = 'YES'
$env:OPERATIONAL_SUPERVISOR_TEST_EXCLUSIVE = 'YES'
.\.venv\Scripts\python.exe -B -m ops.run_operational_supervisor_acceptance --run
```

Approval must include both fixture/action writes, generated timetable/lifecycle/
notification records, temporary supervisor/worker starts, one controlled test-child
crash/restart and test-owned cleanup. No migration, MySQL schema change, application
database access, application API restart, permanent task/service installation,
policy switch change, production worker or email. Complete before/after 31-table
definitions/counts/fingerprints must match. Failures require safe diagnosis and
scoped recovery; never reset data or silently count skipped tests as passes.

After successful acceptance, review permanent worker startup, monitoring/alerts,
log rotation, task/service identity and OS-start recovery separately. Application
worker start still needs its own approved cutoff and write authorization. Full
sports source activation and policy unpause remain separate decisions.

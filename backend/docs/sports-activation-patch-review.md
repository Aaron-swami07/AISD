# Operational sports activation patch — review only, not applied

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

## Waiver correction changes the proposal — acceptance pending

The eleven-file proposal now includes fresh waiver command transactions, current
waiver reads, narrow duplicate conflict handling and safe diagnostics. Forty-five
offline checks and 27-case collection passed without database/worker execution.
Live sources/configuration/gates/switches remain unchanged. Earlier accepted hashes
and MySQL results below describe the older revision; they do not certify this
correction. See [current fix review](waiver-fix-review.md).

## Healthy-worker workflow acceptance passed — 15 December 2026

All nine separately approved exact-source MySQL/HTTP workflow cases passed with
zero errors, failures or skips. Actual proposed supervisor receipts, endpoint
locking, controlled crash/restart, booking and Undo Leave, waitlist/ownership
claims, quota/restriction races, worker-loss exits, attendance privacy and waiver
approval passed. Full baseline restoration and independent read-only verification
confirmed 31 model-consistent tables, f80801000001 and zero business rows; all
recorded test processes exited. Live inspection sources/configuration and live
policy switches are unchanged. No application access, migration, schema change,
permanent service or email occurred. The eleven-file patch remains unapplied.
See [the result and remaining limits](sports-workflow-acceptance.md).

This supplements the boundary acceptance below. Broader prospective regression,
browser acceptance, positive late Coordinator decisions and remaining worker
failure/recovery acceptance still precede a separately approved sports rollout.

## First actual-source boundary acceptance passed — 15 December 2026

All twelve owner-approved MySQL/HTTP boundary cases passed with zero errors,
failures/skips on exclusively available unisport_ai_test. The exact eleven-file
prospective source was loaded in the test process; no real source file was applied.
The normalized patch hash is
6ec5de3c36c1142d488429ac60df92523732fd0bcc37273ca5c3915e0f7dcd99;
physical file hash is
846bed0750db6ea4ea9579b1d1d6fdcc775ab5c3094fbc482fdc4f7c3fbf1219.
See [the actual result](sports-boundary-result.json).

Real separate engine session modes and read-pool write rejection passed. Actual
service guards kept fresh transactions; paused registration and missing-worker
commitments changed no rows. Admin settings CAS/exact replay/stale rejection,
current JWT authority, private own-notification writes, restriction maintenance,
attendance privacy, twenty generated timetable slots, rejected waiver rollback
and separate-engine isolation passed under real prospective API/lifespan code.
No success-returning source guard override was used in these MySQL cases.

Scoped cleanup restored all 31 table definitions/counts/data fingerprints;
independent read-only preflight confirmed f80801000001, model parity and zero
business rows. Live inspection source hashes and the private environment file
are unchanged. No application access, migration/schema change, worker, external
email or sports activation occurred. The patch remains unapplied.

This supersedes the first-stage not-run notes below. These twelve boundary cases
alone do not certify healthy-worker workflows or full browser acceptance; the
separate nine-case workflow result above adds the former coverage.

Prepared 15 December 2026 against the exact accepted inspection source. The live
API is unchanged; no application database was accessed, no fixture written, no
worker started, no migration run and no external email sent during preparation.
Both live policy switches stay paused. No model or migration change is proposed.

## Concrete artifacts

- [Eleven-file review patch](../ops/sports-activation.review.patch).
- [Before/after normalized source hashes](../ops/sports-activation.manifest.json).
- [Offline generator](../ops/prepare_sports_patch.py) and
  [exact prospective loader](../ops/prospective_sports.py).
- [All 54 route classifications](sports-route-review.json).
- [Twelve prepared actual-source cases](../ops/sports_mysql_cases.py) and
  [guarded runner](../ops/run_sports_boundary_acceptance.py).

Every prospective Python source compiles, patch applicability passes without
applying it, and the 19 combined offline sports checks passed. The actual-source
suite collected exactly 12 cases without fixtures/connections. Its independent
read-only preflight passed on unisport_ai_test: f80801000001, 31 matching tables,
zero business rows. No MySQL case has executed for this proposed patch yet.

## Proposed changes

| File | Behavior only after a separately approved application rollout |
| --- | --- |
| app/services/sports_route_policy.py (new) | Exact method/template capabilities; unknown routes denied. Mutating GETs classified as writes. |
| app/services/worker_readiness.py (new) | New commitments require fresh status/success timestamps, matching endpoint identity and live supervisor/worker PIDs. No SQL or launch. |
| app/services/deployment_scope.py | Source-approved operational capabilities, separate read-only capability set and engine-owned startup evidence. |
| app/db/session.py | Separate server-enforced read-only/read-write engines. Request method/template selects the pool; health/outside-versioned reads stay read-only. |
| app/main.py | Validate/install/revoke evidence for both exact engines during lifespan. |
| app/api/deployment.py | Normalize actual nested route template and authorize the matching engine before endpoint dependencies. |
| app/services/restrictions.py | Exact engine sports-write guard, including public waiver command entry points; worker-owned internal facts retain their existing transaction contract. |
| app/services/attendance.py | Read/write guards separated; execute checks write authority before SQL/rollback/locking. |
| app/services/administration.py | Management requires distinct engine-bound admin.write evidence before opening the command transaction. |
| app/api/v1/admin.py | Read flags remain separate; mutations advertised only when the exact command engine has admin.write evidence. |
| ops/supervise_worker.py | Private endpoint-bound heartbeat receipt and endpoint-level single-supervisor lock, in addition to existing local control lock/status. |

No existing booking, ownership, waitlist, scheduling, restriction, attendance-case
eligibility, quota, idempotency or lock-order rule is replaced. Guards only inspect
process/engine evidence, not a SELECT that would open a transaction. Missing engine
evidence or worker status is fail-closed, not an environment/public activation flag.
Read-only sessions cannot inherit command capability from the separate engine.

## Policy and worker contract

Registration and creation retain the existing authoritative transactional policy
reads and shared settings lock. The route guard does not substitute a stale startup
copy. Initial application rollout must still verify both stored switches false.
The prospective startup validates legal switch values rather than forcing them
false forever: a later explicitly approved/audited policy unpause must survive a
restart. Applying this proposal is not permission to change either setting.

New game creation, joins, Undo Leave, waitlist enrollment/claims and ownership
claims also require a healthy worker. Leave, cancellation and dispute responses
remain available during worker outage under normal role/business constraints.
The receipt binds host/port/database/username without passwords, requires updates
within 30 seconds and a successful pass within 60 seconds, and rejects dead PIDs.
Receipt status narrows source-approved authority; it cannot create capabilities.
Receipt files are protected local operational data, not a public activation API.

The supervisor in this review is a new revision: the previous two passed actual
supervisor tests do not certify receipt publication/endpoint lock behavior here.
It needs actual prospective supervisor/API acceptance before rollout. Monitoring
and automatic restart after OS reboot, log rotation and alert routing remain
separate installation/operational evidence. No permanent task/service is installed.

## Prepared first acceptance stage — approval required before writes

The 12 cases run the exact hash-pinned prospective source in a fresh process,
without success-returning gate/readiness overrides:

1. Both real MySQL engine session modes and server rejection of a read-pool write.
2. Real authorized/unauthorized service guards without implicit transactions.
3. Paused registration returns unavailable without token/data changes.
4. Missing worker rejects new commitments with no row changes.
5. Actual administrator settings command, exact replay and stale-version rejection.
6. Current role/status overrides existing JWT authority.
7. Own-notification read/unread; cross-user write rejected.
8. Restriction-summary maintenance executes via the authorized write pool.
9. Attendance personal reads, Coordinator-only denial and missing-case privacy.
10. Coordinator timetable GET generates the approved five-day/20-slot test window.
11. Missing-penalty waiver request rejects and rolls back cleanly.
12. A separate engine cannot inherit command readiness.

Fixtures reuse three verified generated users, one sport/format, three private
notifications, one paused settings row and its initialization audit. Test actions
include a settings/audit change/replay, fixture role/status changes, own notification
updates, restriction state initialization and generated slots. No unrelated test
data is adopted: the runner requires an empty exclusively available test DB. Scoped
teardown removes allocated users/catalog/notifications/settings/audits, test-owned
restriction children and the newly generated unreferenced slot IDs. Every case and
the final suite compare all 31 definitions/counts/fingerprints with the baseline.
No schema reset or migration runs. SMTP and non-test database connections are
blocked. This stage starts neither workers nor network API servers.

```powershell
$env:SPORTS_BOUNDARY_WRITE_APPROVED = 'YES'
$env:SPORTS_BOUNDARY_TEST_EXCLUSIVE = 'YES'
.\.venv\Scripts\python.exe -B -m ops.run_sports_boundary_acceptance --run
```

## Required later acceptance before application activation

These 12 cases prove boundaries, not the complete sports launch. Follow with real
prospective supervisor receipts/endpoint locks, worker loss/restart and positive
book/create/join/leave/Undo Leave/waitlist/ownership/attendance/waiver/admin workflows.
Include real restrictions, simultaneous claims, ownership quota races and rollback
checks against the new writable/read-only pools without gate-success substitutions.
Temporarily enabled test policy fixtures need explicit approval. Reconcile the
legacy suites' pre-inspection startup assumptions with the prospective loader;
do not simply disable the new router guards to make old tests pass. Complete UI/
browser acceptance and fresh backup/recovery verification as needed before live
write access, worker installation/start or policy unpause is approved.

Rollback must stop traffic first and restore the accepted inspection-only source,
read-only engine and closed write scopes, preserving data. Never reset, downgrade
or restore an older database as an automatic source rollback. The inspection
baseline is the safe fallback, not the original pre-readiness policy implementation.

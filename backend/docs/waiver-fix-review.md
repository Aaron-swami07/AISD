# Waiver transaction correction — MySQL accepted, not applied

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

Prepared 15 December 2026 under owner approval for source preparation and offline
tests only. No database connection/write, worker, migration, email or live
activation occurred. Live inspection source/configuration hashes remain unchanged;
gates and both live policy switches remain unchanged.

The previous combined run passed 25 cases, then duplicate waiver requests returned
HTTP 500. A retained authentication snapshot plus unhandled duplicate insertion is
the source-supported explanation, not yet an exception-confirmed root cause.

The correction is generated only into the eleven-file **unapplied** sports patch
by [the review transformer](../ops/waiver_transaction_patch.py). Live restrictions
source was not edited. The revised manifest has new hashes: previous MySQL results
describe the older patch and do not certify this revision. See
[current preparation evidence](waiver-fix-preparation-result.json).

Changes:

- Retain source capability admission before touching the transaction. Discard
  authentication's read snapshot before either waiver command begins its own
  user-lock sequence; refreshed authority checks still run under those locks.
- Read an existing penalty waiver with FOR UPDATE and populate_existing after
  locking the requester. Concurrent requests for that user serialize on the
  user row; the second request sees the committed waiver.
- After rollback, translate only MySQL IntegrityError 1062 naming the existing
  penalty_id or penalty_waivers.penalty_id unique key into WaiverConflict (409).
  Other keys, FK errors, deadlocks and other drivers remain errors. No uniqueness
  rule or database definition changes.
- Preserve deterministic review user locks and current waiver locking; check
  that the locked waiver still exists and belongs to the discovered target.
  Compensation, old-cycle rules and one-final-review behavior remain unchanged.
- Record at most 32 diagnostic entries containing fixed request/review operation,
  allowlisted exception family and numeric MySQL code. Never record SQL,
  parameters, driver messages, exception text/tracebacks, user IDs or evidence.
  The acceptance report includes this buffer even when application logging is
  disabled. Unexpected errors are not silently converted into business success.

All 45 offline checks passed, including eleven new waiver checks for transaction
ordering, current reads, denied admission, rollback, narrow duplicate mapping,
unrelated errors and diagnostic redaction/bounds. These unit simulations do not
prove MySQL concurrency. Exact-source collection still finds 27 cases without
connections or fixtures; all eleven prospective sources compile.

Next approval should cover a full 27-case rerun on exclusively available
unisport_ai_test, with the same previously reviewed temporary fixtures, synthetic
aged cases/restriction cycles, policy variations, real test workers, controlled
restart and scoped cleanup. First verify schema read-only; after execution verify
the full baseline and test process exit independently. No app database access,
schema changes, migrations, emails or live activation. If a failure persists,
use only safe diagnostics to refine the explanation before further work.

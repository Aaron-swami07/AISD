# Safe initializer diagnostics — implemented, no database retry

Date: 15 December 2026. The initializer and launcher now emit allowlisted stage
and error-code metadata. No database was accessed, no initializer apply/launcher
was run, and no gate or authentication rule was changed while implementing this.
The original failure remains undiagnosed beyond the established no-commit result;
new logging cannot reconstruct a past exception that was never retained.

## Source

- [Diagnostic implementation](../ops/initializer_diagnostics.py).
- [Instrumented initializer](../ops/initialize_staff_catalog.py).
- [Prepared PowerShell launcher](../ops/launch_staff_catalog.ps1).
- [Shared allowlists](../ops/initializer-diagnostic-schema.json).
- [Offline diagnostic/redaction tests](../ops/test_initializer_diagnostics.py).

The private `launch-approved-staff-catalog.ps1` now delegates to the reviewed
source launcher. Editing that file did not execute it. The old exit-code-only
`staff-catalog.application.launch-result.json` remains unchanged as historical
evidence. No active terminal input was read or entered.

## What is recorded

Diagnostics include a generated correlation UUID, UTC timestamps, operation
(PREVIEW, PREPARE_BATCH or APPLY), allowlisted stage/status/error/exception category,
conservative commit state, cleanup issue codes and `automatic_retry_permitted=false`.
There is no caller-supplied metadata dictionary or arbitrary exception serialization.
Stage history is bounded to 64 entries. Unknown class names, statuses and error
codes are replaced with fixed safe fallbacks.

Stages distinguish proposal/batch/configuration checks, connection/schema checks,
each staff role's password entry/confirmation/validation/hashing, parent/format
flushes, commit, receipt publication and resource cleanup. Role labels are fixed
enum values, not staff names/emails. CLI argument errors no longer echo argument
values. Schema, domain, collision and mutation guards retain their behavior.

Examples of diagnostic pairs:

| Stage | Error code |
| --- | --- |
| ADMINISTRATOR_PASSWORD_CONFIRMATION | PASSWORD_CONFIRMATION_MISMATCH |
| SPORTS_COORDINATOR_PASSWORD_VALIDATION | STAFF_PASSWORD_TOO_SHORT or PASSWORD_POLICY_REJECTED |
| INTERACTIVE_INPUT_CHECK | INTERACTIVE_INPUT_REQUIRED |
| SCHEMA_CHECK | SCHEMA_NOT_READY |
| EXISTING_RECORD_CHECK | EMAIL_COLLISION, CATALOG_COLLISION or PARTIAL_BATCH |
| PARENT_INSERTS / FORMAT_INSERTS | DATABASE_CONFLICT or DATABASE_UNAVAILABLE |
| RECEIPT_PUBLICATION | RECEIPT_WRITE_FAILED |

No password values or lengths, confirmation contents, password hashes, emails,
names, database usernames/passwords/URLs, SQL parameters, raw exception messages,
tracebacks, environment dumps or console/input transcripts are recorded. No
native stream is redirected, preserving `getpass` hidden-input/TTY behavior.
Only the existing redacted preview or receipt and safe diagnostic JSON reach stdout.

## Commit and cleanup interpretation

NOT_STARTED means the business transaction has not been entered. Once entered,
UNKNOWN_CHECK_READ_ONLY is deliberately conservative even when a rollback is
expected. COMMITTED is set only after the transaction context returns successfully.
EXISTING_BATCH_MATCHED means retry recognition found the complete owned batch and
performed no inserts. A receipt failure after commit retains COMMITTED rather than
suggesting no records exist. Uncertain outcomes always require read-only inspection.

Cleanup does not replace a primary failure's stage or exception category. Separate
allowlisted cleanup codes indicate connection/lock/dispose issues. All cleanup
operations are still attempted; no cleanup exception message is logged. Diagnostic
I/O failure fails closed and emits a redacted DIAGNOSTIC_WRITE_FAILED code where
possible. A committed database transaction is not undone by a later file failure;
stable IDs and independent read-only verification remain required.

## Private files on a future approved launcher run

The prepared launcher verifies the setup directory's private ACL before writing
logs. Each run uses unique paths under the Git-ignored `.local-ops/setup` folder:

```text
initializer-diagnostic-<run>.json
initializer-launch-<run>.json
initializer-launch-latest.json
```

The Python diagnostic snapshot is written via an exclusive `.pending` file and
atomic replacement. A pre-existing pending path is not followed or overwritten.
The destination must be an `initializer-diagnostic-*.json` file directly in the
private setup directory, with reparse-point checks. It cannot overwrite the
proposal, batch, receipt or old launch result.

The launcher writes a separate per-run result and a latest-result pointer instead
of overwriting previous launch logs. It imports only allowlisted fields from the
Python snapshot; raw console text and ErrorRecords are not captured. If Python
cannot produce a completed diagnostic, the launcher reports a fixed unavailable/
incomplete code rather than claiming success. If private-directory checks fail,
it reports a safe console error without persisting to an unverified directory.

After a future run, use the latest pointer to locate its result. The historical
exit-code-only file is not the status of a new run. Inspect the diagnostic stage,
error code and commit state before deciding what is safe; never infer permission
to retry from a log file.

## Validation and remaining boundary

All 53 offline tests passed: 16 new diagnostics checks plus 37 existing initializer,
setup/readiness and runner checks. They use fake secret values and blocked network
connections, not real credentials or databases. Tests cover secret redaction,
unknown exception/code rejection, argument redaction, password failures, cancellation,
commit/receipt semantics, atomic snapshot failure and thread-context separation.
Both PowerShell files passed parser checks without executing a launcher. The
actual proposal's offline preview passed with operation PREVIEW, NOT_STARTED
commit state and zero database connections/writes.

The earlier eight MySQL acceptance tests passed before this instrumentation. They
were not rerun because no further database writes are approved. No new hidden
password entry or live failure reproduction was attempted. No retry is authorized
by these changes; obtain explicit approval before any further database-writing
test or application apply. All restriction/attendance/administrator gates remain
closed, and both future policy switches remain false in the private proposal.

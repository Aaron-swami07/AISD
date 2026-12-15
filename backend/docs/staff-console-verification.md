# Console staff verification — committed and independently verified

## Execution and recovery result — 15 December 2026

The owner explicitly approved console token issuance/consumption, both verified
flags, staff resend buckets and cleanup of exactly three expired authentication
rate-limit rows. Both normal resend/verification service calls completed. The
runner subsequently stopped at FINAL_READBACK with exit code 1, listing both roles
as completed. It was not retried. Its original private progress log remains intact;
no raw token, exception detail or URL was printed or saved.

Independent server-enforced read-only inspection confirmed the intended outcome.
See [the verification result](staff-console-verification-result.json) and
[the independent verifier](../ops/read_staff_verification_result.py).

- Both batch-owned staff accounts are active and verified in their original roles.
- Each has exactly one new SENT console token, consumed once and not revoked.
- The three original expired authentication buckets are absent; exactly the two
  expected staff email buckets remain, each with one resend attempt.
- The original account and its four tokens match their private HMAC baseline.
  All original non-rate records and the approved sports/formats are preserved.
- Schema remains model-consistent at f80801000001 with 31 tables. Settings and
  administrative audit tables remain empty. All source deployment gates remain closed.

The result status is VERIFIED_BY_INDEPENDENT_READ_ONLY_CHECK, not a fabricated
zero-exit report for the original runner. Its exact final-readback exception was
not captured. Source review found an order-sensitive list comparison of unordered
SELECT results; that is a possible reporting defect, not a proven historical
failure cause. The independent verifier instead uses order-independent private
HMAC comparisons. No extra verification writes were performed to diagnose it.

No external emails, login/JWT/profile tests, settings initialization, migrations,
workers, test-database access or activation occurred. This is local console-mode
verification and does not prove access to an external mailbox. No verification
retry is needed: the tokens have already been consumed and the flags are true.
Further writes or activation still require separate owner approval.

The preparation sections below are retained as the original approved scope.

The owner requested preparation with approval required before database writes.
No verification token has been issued or consumed for this step. Neither staff
verification flag has been changed. No email, settings, worker or gate operation
is included.

## Read-only findings

The [preflight](staff-console-verification-preflight.json) confirmed the existing
`unisport_ai` schema at `f80801000001`, valid local console mode and both batch-owned
staff accounts active and unverified. Neither staff account had a verification
token or resend email-rate bucket. Three existing authentication rate-limit rows
were present, all expired at inspection time. The original account/token records,
catalog and game data were not modified.

The existing resend and token-consumption services support these staff accounts;
they do not restrict verification to the Student role. The prepared operation uses
those services, not direct verified-flag SQL or a fabricated token.

## Exact proposed database-write scope

For the two existing batch-owned staff accounts only:

1. Issue one new single-use token each through `AuthService.resend_verification`,
   retaining all configured domain, cooldown, quota, lease and token-hash checks.
2. Capture each real console token locally in process memory, without exposing or
   saving the raw token or verification URL. Match its hash to the appropriate
   account and confirm delivery state before consuming it.
3. Consume each token once through `AuthService.verify_email`, recording its used
   timestamp and setting the associated staff account's verified flag. Existing
   service-managed revocation/delivery updates are restricted to these accounts.
4. Create/update the two staff email-rate buckets as required by the normal resend
   flow. The direct service invocation supplies no HTTP client IP, so no IP bucket
   is created. No HTTP/IP-rate-limit acceptance is claimed by this operation.
5. Allow the normal resend housekeeping to delete exactly the three expired
   authentication rate-limit buckets observed in preflight. These buckets are not
   game, participation, audit or token history. The runner checks the approved
   expired count before any write and stops if it has changed.

The expired-bucket deletion is a real database deletion and therefore needs
explicit approval along with token/verification writes. It is not silently
excluded from the request or suppressed by changing normal authentication code.
The mutation guard rejects cleanup IDs outside the preflight expired set.

No staff password/hash, role, active flag or original account/token may be changed.
No user is created; no records are reset or schema/migration operations performed.
The existing sports/catalog/game/history/settings/audit data are outside this
write scope. No login/JWT/profile exercise is included yet; those are a subsequent
step with local password input if requested.

## Prepared runner and safeguards

[ops/verify_staff_console.py](../ops/verify_staff_console.py) defaults to
PREPARED_NOT_EXECUTED with no database connections. Its write path requires the
explicit `--verify` option and `--approved-expired-bucket-cleanup 3`, to be run only
after the owner approves this exact scope. It uses an independent non-echoing
engine rather than the application's configured session factory.

The runner rejects other database endpoints, requires console mode in an allowed
local/test environment, and blocks SMTP/SMTP_SSL. It never starts API servers or
workers and does not bypass deployment gates. Tokens are captured from the real
console transport's log arguments by a temporary private handler. Propagation and
other handlers on that logger are disabled during capture and restored afterward.
No replacement token generator, verification bypass or fake transport success is
introduced. In this mode SENT means console delivery, not an external email.

The handler does not format records, retain URLs or write tokens to files. Captured
tokens are removed from its map after each use; references are cleared on exit.
Python memory clearing is not a guarantee of cryptographic memory erasure. No
raw application log or exception input is included in reports.

Only safe stage names and completed-role labels are saved in the private progress
file. If the second account fails after the first succeeded, this is reported as
partial progress; there is no automatic retry or attempt to unverify an account.
Read-only inspection and new approval would precede any recovery write. Each
resend/consume service owns its existing multi-phase commits, so this operation
is not one atomic transaction across both accounts.

Final read-only checks confirm both verified flags, exactly one consumed SENT
token per staff account, unchanged protected staff fields and original account/
token contents, removal of only the approved expired bucket IDs, and final schema
readiness. A report is written only after successful execution; no successful
verification result is claimed from preparation alone.

## Offline checks

All 66 offline tests passed, including five new confidentiality/preparation checks
and the previous 61 setup/password/diagnostic checks. Network connections were
blocked in those tests. The new checks exercise the real console rendering path
with synthetic tokens, prevent propagation to existing handlers, clear captured
tokens after exceptions, restore logger configuration and confirm default mode
never connects or writes. They do not issue database tokens or prove a live
verification outcome. No MySQL write test or live verification has run here.

## Pending approval

Approve console verification for the two existing staff accounts on `unisport_ai`,
including token issuance/consumption, staff verified-flag changes, their resend
rate-limit writes and deletion of the three expired authentication rate-limit
rows. Keep raw tokens local, block external emails, preserve gates, and exclude
settings, workers, migrations, test-database access and unrelated writes.

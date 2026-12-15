# Failed application initializer — read-only diagnosis

Resolved setup status: the later explicitly approved logged retry succeeded on
15 December 2026, creating exactly two unverified staff, five sports and eight
formats with all original records preserved. Independent read-only verification
passed; see [the result](staff-catalog-application-result.json). The failures below
are retained as history and do not describe current provisioning status. No staff
verification, settings initialization, worker/email operation or activation is
implied by the successful provisioning.

Current staff policy update: the owner requested more than eight characters, so
the minimum is now nine (maximum 128), with a letter and a number. The local
checker and initializer are synchronized. The historical failures below predate
this policy change; no new database-writing attempt has been made.

Later logged retry diagnosis: following separate owner approval, the instrumented
retry failed at ADMINISTRATOR_PASSWORD_VALIDATION with PASSWORD_POLICY_REJECTED,
ValueError and commit state NOT_STARTED. Independent read-only verification
confirmed no new records and exact preservation of all eight original records.
This identifies the logged retry's failure as rejection by the existing password
strength validator, not a staff/catalog insert failure. The specific rule and
password were intentionally not retained. Staff secrets must be 16–128 characters
with a letter and a number. No retry or auth-policy change was made during this
verification. See [the result](staff-catalog-logged-retry-readonly-result.json).
The historical first-attempt analysis below is retained without attributing the
new evidence retroactively to that earlier unlogged failure.

Subsequent source update: the owner approved adding safe stage/error-code logging.
That instrumentation is now implemented and passed 53 offline checks, with no
database retry or access. It preserves the old failure result and does not claim
to recover the missing historical error. See
[safe diagnostics and file locations](initializer-safe-diagnostics.md). The
read-only findings below describe the original investigation.

Date: 15 December 2026. No initializer retry, database write, source gate change,
account verification, settings initialization, worker or email action occurred
during this diagnosis. No test database was accessed. Existing local logs and
launcher results were inspected without modifying them.

## Established evidence

The local launch-result JSON reports FINISHED with exit code 1 at
`2026-12-15T10:14:37.3266547Z`. No APPLIED receipt or pending receipt exists.
The private setup directory contains no retained initializer stdout/stderr log.
No PowerShell transcription policy was present in the inspected current-user or
machine policy locations. The launcher does not start transcription or redirect
Python output to a log; it persists only status, exit code and completion time.

Current server-enforced read-only checks confirm:

- `unisport_ai` remains at `f80801000001` with the final model-consistent schema.
- One original user, zero sports, zero formats, zero university settings.
- No planned staff-email collision; initializer advisory lock is free.
- Current account has direct INSERT grants covering users, sports and game_formats.
- All eight original business records match the private pre-apply HMAC baseline.
- Proposal, catalog approval, batch digest/UUID allocation, paths, console delivery
  and configured staff university domains validate. Initial policy flags are false.
- Private setup directory exists, is not marked read-only and retains restricted
  access. These are current observations, not proof of every past process state.

No staff/catalog transaction committed. This rules out a completed batch with only
a missing receipt. It does not distinguish a failure before insertion from a
transaction that rolled back. Current passing grants/configuration checks do not
retroactively prove what the local process encountered at failure time.

## Diagnostic limitation, not a guessed root cause

The initializer deliberately reports only exception class and redaction status.
Multiple causes share SetupConflict (including password-confirmation mismatch,
staff password length, input/target/state conflicts and SQL-scope checks); other
password-policy failures can be ValueError. Without the actual error category and
prompt stage, none can be identified as the past cause. No password value or
validation fact about the user's entered secrets is available, and no inference
about their password is made.

The exact diagnostic gap is in the launcher: Python console output was not retained,
and there is no stage-specific safe error code in its saved result. An empty
database alone cannot recover the original exception. This is an observability
issue, not evidence that database migrations or catalog values are defective.

A direct read-only attempt to attach to the existing console output was denied
with Windows error 5. No input buffer was read and no raw screen text exposed.
The installed computer-use workflow prohibits terminal application automation,
so no UI-based terminal read, typing, scrolling or retry was attempted.

## Next evidence and proposed remediation

If the local setup window still shows the output, obtain only its
`initializer_failed` JSON (especially `error_category`) and whether both staff
password prompts appeared. Never request or capture the entered passwords.
That information may narrow the failure stage without database writes.

Before another apply attempt, prepare safe stage/error-code diagnostics and retain
a private status report containing only known categories. Preserve redaction of
raw exceptions, credentials, SQL parameters and secret input; do not enable shell
tracing or password/console-input capture. If password validation needs checking,
do it locally without connecting to a database or rerunning provisioning.

No diagnostic instrumentation or runtime initializer source was changed in this
read-only investigation. Any write retry must be separately approved after the
cause is identified or the missing safe diagnostics are prepared and reviewed.

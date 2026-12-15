# Staff login, JWT and profile acceptance — passed

## Completed result — 15 December 2026

Both staff completed the local hidden-input run. The safe private result is PASSED,
stage COMPLETED, error NONE; launcher exit code is zero. The public completed
result exactly matches that private run. See
[the safe acceptance result](staff-auth-readonly-result.json).

| Check | Administrator | Sports Coordinator |
| --- | --- | --- |
| Actual login route | HTTP 200 | HTTP 200 |
| JWT signature/claims | Passed | Passed |
| Protected profile route | HTTP 200, correct account | HTTP 200, correct account |
| Missing/tampered/expired bearer token | Rejected | Rejected |
| Wrong password | Rejected | Rejected |
| Role dependency allow/deny | Passed | Passed |

Database writes and external emails were zero. No passwords, JWTs or full profiles
were saved. No settings, workers or activation occurred. The checks used actual
auth routes in-process with real read-only MySQL sessions, not the deployed
port-8000 server or a browser. This completes that scoped acceptance, not activated
business-feature or desktop/mobile browser acceptance.

The subsequent result inspection read local safe files only and made no database
connection. All source deployment gates were checked offline and remain closed.
The pending-entry descriptions below are retained as preparation history and are
superseded by this completed result. Further database writes/activation need
separate approval; campus-settings initialization is still pending.

Prepared on 15 December 2026. Both staff accounts completed console verification
in the preceding approved step. This operation tests their existing passwords,
JWT authentication and protected profiles without any database writes.

## Preparation completed

[ops/staff_auth_readonly.py](../ops/staff_auth_readonly.py) is prepared. Its
read-only preflight passed on `unisport_ai`: final schema/model parity, correct
staff identities/roles, active and verified state, and a synthetic JWT signed and
decoded using the existing configuration without printing the key or token.

All 72 offline tests passed, including six new auth-runner checks and the earlier
66 preparation checks. The new checks cover real JWT signature tampering and
expiration rejection, safe login-error reporting, actual profile-route missing/
invalid-token rejection, SQL mutation denial and redacted result metadata.
Windows asyncio requires a loopback socketpair for TestClient, so the offline
route test blocks every database engine rather than blocking that internal
socketpair. No MySQL fixture or write test ran. The existing Starlette/httpx
deprecation warning remains non-failing.

The local window `UniSport - STAFF LOGIN CHECK - READ ONLY` was opened. Its safe
progress result reached ADMINISTRATOR_PASSWORD_ENTRY, status RUNNING, with zero
database writes. Staff password entry and final role-specific execution results
are pending. No successful login acceptance is claimed until those results exist.

## Scope and boundaries

The local runner invokes the actual auth router and dependencies with an
in-process FastAPI HTTP client. It does not call the already-running port-8000
deployment, open a network HTTP listener, start app.main, or start workers.
Only POST /api/v1/auth/login and GET /api/v1/auth/me are admitted by its middleware;
all other routes are rejected before handlers/dependencies run.

The runner supplies independent injected sessions on a non-echoing engine.
Connections must target the configured application endpoint/database exactly and
include server-side `SET SESSION TRANSACTION READ ONLY` at connection setup.
SELECT/SHOW inspection is allowed while mutation/locking statements are rejected
by the additional SQL guard. Default application-session connections lack this
read-only prerequisite and are rejected. Sessions roll back on exit. SMTP and
SMTP_SSL are blocked. No verification, rate housekeeping, token consumption,
settings, catalog, migrations or activation actions are included.

Passwords are requested only through getpass in a local interactive terminal.
This uses existing account passwords, not new-password validation/provisioning.
No passwords appear in arguments, environment variables, reports, chat or console
transcripts. JWTs and safe profiles are held only in local response objects for
comparison; no token or complete profile is saved or printed. Logging is disabled
for this isolated process to prevent debug request/response output. These are
reference-clearing measures, not a claim of cryptographic memory erasure.

For each staff role, the intended checks are:

- Actual login response is HTTP 200 with the expected account and positive expiry.
- Existing JWT decoder validates signature, subject, role, access type, expiry and
  issuance claims; token identity is not printed.
- Actual protected GET /auth/me returns HTTP 200 and the same safe profile, with no
  password/hash/verification-secret fields.
- Missing, tampered and expired bearer tokens receive HTTP 401.
- One generated wrong-password attempt receives HTTP 401 without rate-table writes.
- Existing role-dependency functions admit the appropriate role and deny the
  other staff role with HTTP 403. This is dependency-level role evidence; protected
  profile acceptance separately exercises authoritative database user loading.
  No administrator/coordinator business API or activation gate is exercised.

A failure stops further checks and reports only stage, fixed error/status codes
and completed role booleans. No raw response body, exception text or traceback is
serialized. Any unexpected attempt to write must fail; if actual functionality
requires a write, obtain separate explicit approval before changing this scope.

## Safe local results

Per-run safe progress files and a latest pointer are stored privately under
`.local-ops/setup/staff-auth-*.json` and `staff-auth-latest.json`. They record role
labels, pass booleans, safe HTTP statuses and exclusion flags, not staff identity
fields or authentication secrets. The launcher also writes a safe exit result.
A public `docs/staff-auth-readonly-result.json` will be created only after both
roles pass. Preparation does not create a fabricated success report.

Use the latest pointer to inspect the actual local run after user entry. The
preflight result and a RUNNING password prompt are not completed login results.
All source restriction/attendance/administrator gates remain closed. No settings,
workers or emails are authorized by this testing request.

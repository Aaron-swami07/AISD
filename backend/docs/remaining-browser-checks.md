# Remaining paused browser acceptance — targeted results and outstanding matrix

## Targeted remaining checks executed; cleanup verified — 16 December 2026

Owner-approved browser execution passed independent-session deactivation and
restoration, same-session Coordinator promotion/access and subsequent denial,
inactive/unverified login rejection, and slow/503/offline read recovery. The
post-commit settings response timed out without automatic resend; explicit retry
left version 2 and exactly one settings-change audit. Both switches stayed false.
Read-only checks confirmed both changed Students restored and exactly four
access-change audits. Bootstrap staff and email verification were unchanged.

At 360x800 and 768x1024, inspected Student and Administrator views remained usable;
the open settings draft survived resizing, action controls were reachable, and
Tab/Shift+Tab/Escape showed visible focus and returned focus to the opener.
Keyboard inbox read/unread worked after refocusing. The action loses focus during
its update, so an immediate repeated Space did not toggle; record this usability
limitation, not a data-integrity failure.

This is not a full-checklist PASS: page-by-viewport matrix, Student+Active filter
combination, full keyboard-only access traversal/wraparound, Student-only request
during promotion and rapid busy double-submit remain unverified. Existing exact
JWT/API acceptance remains separate; JWT bytes were not displayed or compared.
See [per-scenario observations](remaining-browser-observation-result.json).

Cleanup restored all 31 definitions/counts/fingerprints. Independent read-only
postcheck confirmed f80801000001, model parity and zero business rows; test
API/frontend listeners closed, private receipt/fault markers removed, private
browser context closed and Administrator logged out. Live source/private-config
hashes match. No app database access, workers, migrations, schema changes, emails
or gate/switch changes occurred. See [safe cleanup evidence](sports-browser-session-result.json).

Any new fixture/action run needs approval. Positive sports browser workflows and
permanent worker operations remain separate, and the sports patch is unapplied.

This checkpoint extends the first partial browser pass; it does not overwrite
[observed results](sports-browser-observation-result.json). Preparation used no
database connection, fixture, server, worker or email. All 63 offline checks pass.
Live source/configuration hashes, gates and both policy switches are unchanged.
The exact sports proposal remains unapplied and hash-identical to its accepted
27-case MySQL run. Only the separate browser harness/test helpers changed.

## Repeatable setup and permission scope

After separate approval, verify unisport_ai_test read-only at f80801000001 with an
empty 31-table baseline. Recreate the same 28 accounts, one sport/format, paused
settings with initialization audit and three notifications using
[sports_browser.py](../ops/sports_browser.py). No application database access,
schema changes, migrations, emails or workers. No active games or sports actions.
Only generated student_01 and student_02 may change role/status; bootstrap
Administrator/Coordinator, inactive student_25 and unverified student_26 remain
unchanged. Allowed target roles are Student and Sports Coordinator; no extra
Administrator. The real service still enforces authority, expected state and audit.

Use separate browser storage contexts A (Administrator), B (student_01) and C
(student_02), via ordinary and separate private-browser sessions or supported
browser contexts. Do not clear the user's browser data or use another real
account. If independent contexts cannot be established safely, mark the
same-session revocation scenario BLOCKED; sequential new logins do not prove it.
Passwords/JWTs remain local and masked; decline credential saving. After each
native input refresh state before using indexes/coordinates; device emulation
needs screenshot-based coordinates when accessibility positions are inaccurate.
The frontend uses `http://127.0.0.1:5181/#/login`, not `/login`.

Both test switches stay false. Changing registration/creation to true is rejected
by the harness before service execution. The two existing browser approval
variables remain required; no previous execution approval authorizes a new run.

## Ordered scenarios and acceptance evidence

All scenarios below start NOT_RUN. Record actual outcome, role, viewport and
sanitized evidence; never infer browser success from unit tests or HTTP counters.

| ID | Steps | Required result |
| --- | --- | --- |
| R1 | In A search student_01 by fixture name; apply Student + Active filters, then clear. Filter inactive accounts and search a nonexistent name. Load >25 results after clearing. | Matching active fixture, student_25 inactive, explicit empty state, then 28 unique loaded users; filters reset pagination. |
| R2 | Open student_01 Review access, change draft status and enter reason; close without confirming. | No PATCH or audit; directory stays active. |
| R3 | B logs in as student_01; A deactivates that account with current expected role/status and reason. B refreshes its protected profile without logging in again. Attempt normal login while inactive. | A sees saved inactive state; B loses access, protected API rejects 403 and login rejects. No stale authorized data after refresh. |
| R4 | A restores student_01 to Student/Active; B logs in normally. | Successful login/profile; audit contains exactly the two confirmed status changes. |
| R5 | C logs in as student_02; A changes it Student → Coordinator. C refreshes profile without re-login and opens coordinator then Student-only operations. A restores Student and C repeats. | Current role determines authority on next request despite old login session; denied views show no privileged data. Audit has two role changes. Do not display or copy tokens. |
| R6 | Log in as unchanged student_25 and student_26, each once. | Inactive/unverified rejection, no successful profile or accidental verification. |
| V1 | At 360x800, 390x844, 768x1024 and desktop >=1280px, inspect Administrator Users, Settings/dialog and Audit; Student dashboard/discovery/inbox; Coordinator queue. | Cards/nav wrap; fields and buttons reachable; long fixture emails wrap; modal scroll reaches actions; no visible page-wide horizontal overflow. Record actual dimensions, not just requested values. |
| V2 | Rotate/change mobile width while settings dialog is open with unsaved draft; close it. | Draft remains usable, no unexpected submission; no hidden fixed actions. Physical devices remain untested. |
| K1 | With keyboard only, navigate directory filters, apply, open Review access, Tab and Shift+Tab through dialog, Escape to close. | Visible focus; focus stays within modal; Escape returns focus to opener and creates no write. |
| K2 | Submit empty reason, then valid reason via keyboard in an approved status change; press submit twice quickly. | Empty reason prevents submission; busy state avoids duplicate request; exactly one change/audit. Use one R3/R4 command for this check rather than introducing another mutation. |
| K3 | Keyboard navigate notification filter and mark read/unread; close mobile modal via Escape. | Controls work with Enter/Space as appropriate; focus is visible and restored. |
| N1 | Arm slow_users once, then refresh directory. | Visible Loading users state for ~3s; controls recover; real results replace loading; no write. |
| N2 | Arm fail_users once, refresh directory, then explicitly Refresh results. | First read shows a useful 503 error, no stale success; second ordinary read succeeds. No automatic write or login loss. |
| N3 | Open Settings with both switches Disabled, change announcement with reason. Arm settings_response_timeout, then confirm once. Observe at least the 15s client timeout without another click. | Handler commits once but browser times out; useful uncertain-outcome message; no automatic resend and no false saved indication. Values/request reference remain fixed if explicit retry offered. |
| N4 | After N3, explicitly Retry same request once. Read settings/audit afterward. | Exactly one settings version increment and one audit event for that request; retry returns original result. Confirm request identity locally without emitting it. If no retry is offered, close/refresh to reconcile and record that behavior as a deviation, not a pass for retry. |
| N5 | With browser offline emulation enabled only for a read, refresh inbox; restore normal network and explicitly retry. | Connection error and recovery, session retained; no write retry. Reset DevTools network settings before leaving. This tests transport loss, distinct from synthetic N2. |

Same-session authority checks are UI behavior checks; without a supported private
network observation they do not prove byte-for-byte JWT identity. Exact JWT
authority is separately covered by the accepted HTTP/MySQL cases. Do not expose
Authorization headers just to strengthen browser evidence.

## Controlled network modes

[sports_browser_faults.py](../ops/sports_browser_faults.py) is imported only by the
test harness, not product code. Default invocation is a plan with no receipt read
or connection. `--arm` requires both browser approval variables and the active
private receipt naming unisport_ai_test. It writes a protected one-shot mode file.
Matching is fixed by method/path; irrelevant requests do not consume the fault.
Only mode labels enter safe report counters; no request bodies or credentials.
No arbitrary endpoint/delay is configurable, and symlink control paths reject.

```powershell
# Only during a newly approved active browser session:
.\.venv\Scripts\python.exe -B -m ops.sports_browser_faults --arm slow_users
.\.venv\Scripts\python.exe -B -m ops.sports_browser_faults --arm fail_users
.\.venv\Scripts\python.exe -B -m ops.sports_browser_faults --arm settings_response_timeout
```

Arm one mode immediately before its intended action, never all at once. The
settings mode calls the real handler once and delays only a successful response
20s, beyond the frontend's 15s timeout. Errors such as 403/409 are delivered
normally. This is a test-induced post-handler response timeout, not a claim of
real TCP packet loss. Offline callbacks prove ordering only; actual browser
execution must establish commit, client timeout and idempotent retry behavior.

## Exit conditions and cleanup

Restore both mutated Students to Student/Active, log out all test sessions and
close private contexts. Keep both settings switches false. Allow outstanding
20s fault requests to finish, then stop only the allocated test API/frontend.
Scoped cleanup removes fixture children, audit/settings/catalog/users and exact
fault markers. Never delete tables or reset records. Compare all 31 definitions,
counts and fingerprints to baseline; independently verify empty test schema,
ports/process exit, receipt removal and live source/configuration hashes.

Output separate PASS/FAIL/BLOCKED/NOT_RUN per scenario and viewport. Existing
partial observation evidence stays intact. Any failed product behavior needs a
reviewed fix and appropriate acceptance before live activation. Additional writes
outside this concrete scope need approval. Positive booking/claims/attendance and
worker operation remain outside this checkpoint.

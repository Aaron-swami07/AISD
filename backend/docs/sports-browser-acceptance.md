# Desktop and mobile browser acceptance — first pass observed, remaining checks pending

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

## Remaining browser checks prepared offline

All 63 offline checks passed for the narrowed fixture access scope and one-shot
read delay/failure and successful-settings response timeout. No database, server,
worker or email operation occurred. Live sources/configuration/gates/switches
are unchanged. Roles/status, multiple viewports, keyboard/focus and network
scenarios are ready for review; browser execution remains pending approval.
See [the ordered scenarios and fault controls](remaining-browser-checks.md).

## First observed browser pass — partial coverage, cleanup verified

Owner-approved fixtures and scoped actions ran on unisport_ai_test. Actual native
Chrome login/profile passed for Administrator, Student and Coordinator. The user
directory loaded 25 then all 28 fixtures. Administrator announcement save advanced
settings version 1 to 2 with both switches Disabled; its settings-changed audit
entry was visible. Student mark-read persisted across reload, then was restored
unread. Student empty dashboard/schedule/waitlist and Coordinator empty no-show
queue rendered. Desktop window was 1536x816; mobile emulation was 390x844.
Inspected mobile settings/audit/profile/dashboard/inbox/queue fit visibly within
the page. This does not certify physical devices or all overflow/focus behavior.

The browser connector was unavailable; native Windows Chrome control was used
through the computer-use skill. Credential-save prompts were declined, passwords
remained masked and the final session was logged out. The correct frontend entry
is `http://127.0.0.1:5181/#/login` because this application uses HashRouter. Initial
sandbox frontend connectivity and an incorrect /login path were corrected before
login; no product change was required.

This is **partial browser acceptance**, not an all-checklist pass. Role/status
change/restore and stale-JWT browser tests, directory filters, inactive/unverified
login rejection, 360px/768px, keyboard/focus and network interruption checks remain
unrun. Positive sports workflows remain outside this no-worker fixture scope.
See [observed outcomes and limitations](sports-browser-observation-result.json).

Scoped teardown restored all 31 definitions/counts/fingerprints. Independent
read-only postcheck confirmed f80801000001, model parity and zero business rows;
private fixture receipt removed, test API/frontend listener ports 8001/5181 closed.
Live source/private configuration hashes match. No app database access, workers,
migrations, schema changes, emails or live gate/switch changes occurred. See
[the safe server and cleanup result](sports-browser-session-result.json).

Next: prepare the remaining browser checks for a repeatable native-control or
restored browser-connector session, then request fixture/action-write approval
before recreating records. No temporary fixtures or servers are left running.

Prepared 15 December 2026 against the revised eleven-file source accepted by all
27 MySQL/HTTP cases. No database connection/write, fixture, server, worker,
migration, email or live activation occurred during preparation. Live source and
configuration remain unchanged; the proposal is still unapplied.

## First browser checkpoint: paused campus, no workers

[The separate browser harness](../ops/sports_browser.py) loads the verified sports
overlay in its own process, binds API 127.0.0.1:8001 and uses existing
`npm run dev:test` on 5181. Never use the running application API on 8000.
Actual session pools, deployment capabilities, role checks and service guards run;
no successful readiness, authentication or eligibility result is fabricated.

This first checkpoint keeps both **test** policy switches false as well as leaving
live switches unchanged. No workers are allowed. It permits only login, GETs
except timetable generation, own-notification read actions, administrator access
changes and settings edits whose two switches are explicitly false. Other HTTP
writes reject before service execution. SQL guards restrict allowed tables and
forbid schema, cross-application and file operations. Service authorization and
fixture-only cleanup remain required; a table guard alone is not row authorization.

Positive booking, join, Undo Leave, waitlist/ownership claims and populated
attendance cases are outside this checkpoint. Their exact-source MySQL acceptance
has passed; interactive browser acceptance needs a later approved worker-enabled
fixture scenario. This checkpoint checks unavailable/empty states, not those
positive actions. Registration and verification remain paused; no email tokens
are issued.

## Proposed approval scope

Use exclusively available unisport_ai_test after read-only schema verification.
Require empty 31-table baseline at f80801000001; never reset pre-existing rows.
Create 28 temporary verified-by-fixture accounts: Administrator, Coordinator and
26 Students (one inactive and one unverified for rejection states), one sport and
format, paused settings with initialization audit and three inbox notifications.
The fixture flags do not verify any real account or send any email.

Allow generated-user role/status changes, campus text/announcement updates while
both switches remain false, associated audit records, own read/unread actions and
restriction-summary maintenance/notification outbox records if staged. Do not
modify real staff, application policy or historical records. The scope includes
scoped teardown of test-owned children and parent records.

Fixture IDs/password/baseline live only in an ACL-protected local receipt written
before inserts. Never print credentials, JWTs, private receipts, raw SQL or case
data; do not capture password entry in screenshots. The stop marker is
`.local-ops/setup/sports-browser.stop`. Normal exit cleans up; guarded `--cleanup`
supports review/recovery using that receipt if interrupted. Do not run cleanup
while the server is still accepting requests. Check all 31 definitions/counts/
fingerprints against baseline, then independently verify schema/empty rows and
that only the allocated test server/frontend processes have exited. Diagnostic
HTTP counts alone do not prove browser behavior; record observed results separately.

```powershell
$env:SPORTS_BROWSER_WRITE_APPROVED = 'YES'
$env:SPORTS_BROWSER_TEST_EXCLUSIVE = 'YES'
.\.venv\Scripts\python.exe -B -m ops.sports_browser --serve
# Separate terminal from project root, only after approval:
npm run dev:test
```

## Desktop/mobile observation checklist

Use actual browser at desktop 1440x900 and emulated mobile 390x844. Repeat key
navigation at 360px and a larger 768px viewport. Emulation does not certify a
physical mobile device. Retain Liquid Glass styles and check readable text,
clipping/overflow, touch targets and fixed/sticky controls.

| Area | Actions and required observations |
| --- | --- |
| Login/session | Each role uses normal login/profile; reload retains session; logout removes it; inactive/unverified reject without secrets in UI. |
| Administrator users | Search/filter and next/previous pagination across >25 users; open/cancel change dialog with no write; change one generated Student's role/status and restore it. Existing Student JWT loses invalid authority on next request. |
| Administrator settings | Both switches show paused; save a test campus announcement with reason and expected version; refresh reflects it. Confirm false/false persists. Never submit an unpause. |
| Audit/analytics | Role/settings actions appear with private fields excluded; audit pagination/filter controls fit; empty activity analytics render meaningful zeros. |
| Student dashboard/discovery | Empty discovery and schedule/waitlist states, visible restriction summary, navigation and refresh. Creation unavailable state is understandable with paused policy/no worker. |
| Notifications | Own fixture shown; mark read then unread, refresh and verify persisted state; empty filter state readable; another role sees only own records. |
| Coordinator/cases | Empty queues and date/filter controls; Student cannot access coordinator authority; unrelated case unavailable state does not reveal evidence. |
| Keyboard/dialogs | Tab order, visible focus, Enter/Space controls, Escape/cancel and focus return; mobile modal content can scroll without hiding action buttons. |
| Failure handling | Loading state during throttled local request; interrupted API produces useful recoverable UI without automatic write retry or stale success; restore only the allocated test API. |
| Layout | No page-level horizontal scrolling at each viewport; tables have intentional contained overflow; Liquid Glass cards/dialogs remain usable. |

Keep outcome per role/viewport/action as PASS/FAIL/NOT_RUN with sanitized screenshot
paths and limitations. Failures require source review before any additional write
scope. Product activation, permanent services, reboot recovery and public email
delivery are not part of this browser approval.

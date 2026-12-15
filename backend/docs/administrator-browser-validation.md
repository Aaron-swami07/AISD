# Administrator browser validation — scoped checks completed

## Revised read-panel acceptance passed — 15 December 2026

After separate approval, the new eight-file review patch passed all 12 actual
MySQL cases and the browser scenario. Settings and Audit now load in the real
frontend under read-only permissions, while all management flags stay false.
Settings refresh, Audit filtering/validation/empty/reset/refresh, desktop/390px
read panels, directory 25-to-28 pagination, analytics, Student denial and logged-out
redirect were observed. Full cleanup and independent read-only postcheck passed;
both servers stopped, private receipt removed, live source/config/gates/switches
unchanged and patch unapplied. This supersedes the hidden-read-panel finding below.
See [the exact revised scope and evidence](completion-phase.md).

## Observed result — 15 December 2026

The owner-approved browser session completed against the real frontend and the
exact prospective inspection API on unisport_ai_test. The review patch was loaded
only in the dedicated API process, never applied to application source. Chrome
desktop and its 390 × 647 responsive viewport were checked through native UI
automation and screenshots; this was not a mock visual fixture or physical phone.

Observed checks:

- Normal Administrator login landed on Administrator; profile showed the verified
  Administrator role. Logout cleared the session. Password-save bubbles were
  dismissed without saving credentials; no passwords or JWTs were displayed.
- Directory loaded 25 users and then displayed 28 loaded users after Load more.
  Searching student_25 returned one inactive account. Exact Administrator filtering
  returned only the current Administrator with its disabled Your account control.
  A nonexistent search showed zero users and the empty-result message. Re-entering
  the directory reset the filters; inactive status filtering returned one account.
  Initial accessibility output also included the unverified account badge.
- Analytics showed truthful zero-game totals for the current campus date. Reversed
  dates and a range longer than 366 days showed validation while preserving the
  last successful results. Refresh totals worked. The definition did not label
  scheduled-game counts as attendance or participation rates.
- Settings and Audit showed their unavailable states. Settings availability refresh
  kept it closed; no change form or submission was enabled. Account mutation
  controls remained disabled. Populated Settings/Audit UI reads were not tested:
  the current capability contract hides them even in prospective inspection mode.
- At 390px, navigation wrapped, filters/date controls stacked, generated long
  emails wrapped inside account cards, analytics cards stacked and disabled access
  controls remained reachable by scrolling. Native dropdown/date keyboard input
  and visible focus were observed. This is not a full accessibility audit.
- A normally authenticated Student saw Administrator access required with no
  directory, settings or audit data. After logout, direct administrator navigation
  returned to login. This session tested the UI boundary; direct HTTP role denials
  were separately covered by the earlier twelve-case prospective acceptance.

The API recorded two successful logins, eight successful profile reads, seven
directory reads and three analytics reads, plus capability/safe Student reads.
See [the actual server/cleanup result](admin-browser-session-result.json). Request
metadata alone is not browser evidence; the observations above came from the UI.
Native accessibility snapshots stopped tracking some dynamic DOM changes during
the session; fresh screenshots were used to judge those results. The screenshot
showing 28 loaded users, rather than the stale accessibility count of 25, was used
for pagination evidence. No automated duplicate-row assertion is claimed here.

All 32 approved fixture rows were removed by allocated IDs/request scope. Browser
requests preserved the complete fixture fingerprint. Cleanup restored all 31
definitions/counts/data fingerprints; independent read-only verification confirmed
f80801000001, model parity and zero business rows. Source/config/review hashes
matched the pre-run baseline. The owned tab was closed after logout, its runtime
credential binding cleared, the private receipt removed and both test servers
stopped. No application access, migration, MySQL DDL, worker, external email,
live gate/switch change or source patch application occurred.

## Findings and remaining scope

The main inspection-rollout follow-up is separating Settings/Audit read visibility
from mutation authority in the UI/capability contract. Do not enable configuration
or management wholesale to make these read panels appear. The browser console
also showed a missing favicon.ico (404) and the two existing React Router future
flag warnings; no application runtime exception was observed during these checks.
No source/UI fix was made in this validation run. Populated game analytics,
physical devices, other browser engines and a full accessibility audit remain
outside this scoped acceptance. Application backup and explicit rollout approval
remain separate. Future fixtures/database writes require new approval.

## Historical preparation record

Prepared 15 December 2026. The current test database read-only preflight passed:
unisport_ai_test, f80801000001, 31 model-consistent tables, zero business rows.
No new database fixture, account, setting, server, worker or email was created or
started during preparation. The activation patch remains unapplied. Seven new
offline launcher boundary checks passed, alongside the existing 28 focused
inspection/preparation checks (35 total). Browser observations are still pending.

## Approved fixture scope — completed and cleaned

The prepared [launcher](../ops/inspection_browser.py) creates 32 temporary rows:

- 28 generated users: one verified Administrator, one verified Coordinator and
  26 Students. Student 25 is inactive; Student 26 is unverified. The other 24
  Students are active/verified. More than 25 users exercises real cursor pagination.
- One active sport and one active two-player format, solely to satisfy the actual
  startup-readiness prerequisite. No games, slots or historical records are seeded.
- One test-only campus settings row with both registration and lobby creation false,
  and one SETTINGS_INITIALIZED audit via the existing initializer transaction.

There are no existing test business records to modify. UUIDs and a generated
test-only password are stored before inserts in an ACL-protected, Git-ignored
local receipt. Neither passwords nor JWTs are printed or committed. Test login
uses the normal authentication flow; no verification token/email send is needed.
The account and settings data are fixtures, not real staff or campus initialization.

## Server boundary and proposed execution

Both browser and API servers bind only to localhost, using the existing test
frontend at 5181 and a dedicated API at 8001. Port 8000 and unisport_ai are never
used. The exact manifest-pinned prospective patch loads only inside the browser
API process. No source file is patched, no source gate is removed and no live
policy switch changes. No success-returning readiness mocks or dependency
overrides are installed. Real startup readiness runs against these test fixtures.

The proposed API engine enforces MySQL session read-only. Endpoint/SQL guards
reject non-test connections and DDL. The fixture engine is separate; it permits
only scoped setup/cleanup operations in the five approved fixture tables.
Non-GET requests other than normal login are denied. Worker subprocess launches
and SMTP constructors are blocked. API request bodies, headers, query values,
response bodies and credentials are never logged; only allowlisted route/status
counts are recorded. A server status report alone does not count as browser proof.

Offline review command (no connections):

```powershell
.\.venv\Scripts\python.exe -B -m ops.inspection_browser --plan
```

After separate owner approval and confirmation of exclusive availability only:

```powershell
$env:ADMIN_BROWSER_WRITE_APPROVED = 'YES'
$env:ADMIN_BROWSER_TEST_EXCLUSIVE = 'YES'
.\.venv\Scripts\python.exe -B -m ops.inspection_browser --serve
```

Start the existing frontend separately with `npm run dev:test`; it explicitly
proxies to localhost:8001, never the application API. Use only the generated
accounts for this run. Stop gracefully after logging out/closing the owned browser
tab by creating the local `.local-ops/setup/admin-browser-inspection.stop` marker,
or with a normal interrupt. The server then deletes only allocated fixture IDs
and the exact initializer request's audit entry, and removes its private receipt
after all 31 definitions/counts/data fingerprints match the original baseline.
If forcibly interrupted, the same approval covers `--cleanup` for that receipt;
never reset tables or adopt/delete unrelated rows. An independent read-only
preflight follows cleanup. A cleanup failure keeps recovery IDs for review.

## Browser checklist

1. Desktop Chrome: normal Administrator login, authoritative role landing/profile,
   overview and availability states, no real credentials or JWTs in screenshots.
2. Directory: first 25 users, Load more to 28 without duplicates, search, exact
   role/status filters, reset filters, refresh and empty-result state. Check the
   inactive and unverified badges; Review access remains disabled.
3. Analytics: campus date inputs, validation for reversed/overlong ranges, refresh
   and truthful zero-game totals. Populated analytics is not covered by these
   fixtures; earlier MySQL/API and visual-fixture evidence remains separate.
4. Settings and audit: verify their present unavailable messages and refresh
   controls without submissions. These UI views use configuration/audit flags
   that remain false, even though the prospective HTTP read endpoints are admitted.
   Do not override capabilities or describe unavailable panels as populated-read
   acceptance. Separating read visibility from mutation authority is a remaining
   UI design/integration decision before inspection rollout.
5. Keyboard navigation and visible focus; narrow Chrome viewport around 390px,
   wrapping of generated names/emails, tabs/filters and reachable disabled controls.
   Chrome responsive emulation is not a physical mobile-device certification.
6. Sign in as an active Student and attempt the administrator route: no directory,
   audit or settings data may be shown. Log out; direct unauthenticated navigation
   must return to login. No user status/role is changed during the browser session.
7. Stop both test servers, verify fixtures were unchanged by requests and cleanup
   restored the baseline; verify live source/config hashes and unapplied patch.

Permanent worker provisioning, external email, application backup/export and actual
rollout are outside this proposal. Additional database writes still require approval.

# UniSport AI

## Current local status — 16 December 2026

The Sunday Liquid Glass appearance has been restored around the connected pages:
photo-led cards, glass panels, compact booking forms and responsive navigation.
The current API integrations and backend remain in place. See
[the design restoration record](DESIGN-RESTORATION.md).

Registration and lobby creation are enabled at campus settings version 2. The
student UI now enables creation and joining, retaining all server eligibility,
capacity, scheduling and restriction checks. Four clearly labelled, persisted
demo lobbies are available on 18–19 December using synthetic hosts. Real API
creation returned 201 and joining returned 200; a repeat seed performed no writes.
The schema remains at `f80801000001`; no migrations or external emails were used.

Run `npm run dev` and open [the local app](http://127.0.0.1:5173/). New accounts
still require normal console-mode email verification. See
[LOCAL-RUN.md](LOCAL-RUN.md) for verification, demo dates and operational limits.
Waitlist/seat/ownership claims and Undo Leave retain their existing UI gates.

The notes below record earlier milestones; their paused/unapplied status describes
those earlier checkpoints. The current local status above supersedes those claims.

The manual creation form loads the campus timetable automatically, filters the
four-hour booking cutoff and checks consecutive extension slots. A live check
through its actual frontend clients returned 201 and successful discovery/detail
reads; see [the manual-client acceptance record](backend/docs/manual-lobby-client-acceptance.json).

## Earlier implementation and acceptance notes

The scoped activation review patch passed twelve owner-approved MySQL/HTTP tests
on 15 December 2026 after correcting a nested route-prefix mismatch. All 113
offline checks passed; scoped cleanup restored the test baseline. The patch is
still unapplied, live gates/switches are unchanged, and broader regression/browser
and deployment approval remain pending. See
[the scoped acceptance record](backend/docs/inspection-mysql-http-acceptance.md).

Campus settings initialization completed on 15 December 2026: KLE TECHNOLOGICAL
UNIVERSITY, registration and lobby creation both stored paused, and one factual
Administrator audit. Independent read-only verification preserved all existing
records. Deployment gates remain closed; no workers or emails ran. See
[the settings result](backend/docs/campus-settings-initialization.md).

Campus-settings MySQL acceptance passed all eight approved cases on 15 December
2026, with complete scoped cleanup and independent read-only baseline verification.
Application settings initialization and activation are still pending approval;
gates remain closed. See
[the settings acceptance record](backend/docs/campus-settings-initialization.md).

Both verified staff accounts passed read-only login, JWT and protected-profile
acceptance on 15 December 2026, including invalid/expired token and role-denial
checks. No passwords/tokens were saved or database writes performed. Campus
settings, worker operation and feature activation remain pending; gates stay
closed. See [the auth acceptance record](backend/docs/staff-auth-readonly.md).

Both staff accounts completed local console verification on 15 December 2026.
Independent read-only checks confirmed consumed tokens, approved rate housekeeping
and preservation of existing records. Settings, worker operation and feature
activation remain pending; gates stay closed. See
[the verification result](backend/docs/staff-console-verification.md).

Application staff/catalog setup completed on 15 December 2026: two unverified
staff accounts, five sports and eight formats. Independent read-only verification
confirmed exact approved values, preservation of all eight original records and
the unchanged final schema. Staff verification, campus settings, workers and
feature activation remain pending; gates are still closed. See
[the successful setup record](backend/docs/staff-catalog-initializer-review.md).

All eight staff/catalog initializer MySQL acceptance tests passed on 15 December
2026 with full test-owned cleanup and restored schema/count baselines. No
application database access or feature activation occurred; actual staff/catalog
provisioning still requires separate approval. See
[the acceptance record](backend/docs/initializer-mysql-acceptance.md).

Feature activation and initial setup are now prepared for review: preview-only
proposal validation and dormant readiness inspection passed 15 offline safety
checks. Campus/staff/catalog choices are pending; no database writes or activation
were performed, and gates remain closed. See
[the setup preparation](backend/docs/activation-preparation.md).

The approved application migrations completed on 15 December 2026. The existing
`unisport_ai` database is at `f80801000001` with 31 tables, matching models and all
eight original business rows preserved. No records were initialized and no gates
were activated; the test database was untouched. Staff/catalog/settings setup,
source activation and permanent worker operation remain pending. See the
[current rollout record](backend/docs/deployment-readiness.md).

The isolated recovery rehearsal passed on 15 December 2026: the private backup
restored successfully, all three pending migrations reached `f80801000001`, and
all eight original business rows were preserved after each revision. The temporary
server shut down cleanly. No existing application/test server was accessed; actual
application migration and deployment activation still require approval. See the
[current rollout evidence](backend/docs/deployment-readiness.md).

The approved private application backup completed on 15 December 2026 with
22 table definitions, verified checksum and restricted local access. Recovery
rehearsal and application migrations remain pending; gates are still closed.

Application activation review found `unisport_ai` at `cf0501000001`, with 22
tables and three unapplied migrations. The owner-approved read-only audit found
one existing user and no game history; staff accounts, catalog and settings still
need approved initialization. Gates remain closed. See the
[current activation and operations plan](backend/docs/deployment-readiness.md).

Local/demo email delivery uses console-mode verification; Gmail configuration
has been removed. In-app notifications remain available under the existing gates.
External email is optional and deferred for this demo; provider-independent SMTP
code remains for a future approved deployment. See
[email delivery scope and local verification](backend/docs/email-delivery.md).

Final combined regression passed with owner approval: all 561 isolated and 147
MySQL tests, zero failures/errors/skips, plus all 99 frontend tests and the build.
Coverage includes administrator/commitment races, creation-versus-ownership quota,
reminder/retry/crash delivery and real supervised-worker crash/restart/shutdown.
The worker's stale revision preflight was corrected to require f80801000001 and
actual schema/model parity, including Alembic's version table. All 31 test-table
definitions/counts returned to baseline with zero data rows. Gates remain closed;
no migrations, MySQL schema changes, emails or application-database access occurred.
Four catalog DDL tests were deliberately excluded. See
[the final regression result and remaining rollout work](backend/docs/final-regression-plan.md).

Privacy-safe witness discovery and supporting-statement submission are prepared
behind the existing attendance gate. Confirmed separate participants receive
minimal case context and a fresh server eligibility check; submission preserves
one immutable statement and the existing private evidence boundaries. All 99
frontend tests, 62 focused database-free backend checks, the build and labeled
desktop/mobile fixture inspection passed. All eight owner-approved MySQL tests
subsequently passed, including 18 real-client HTTP checks. Test-owned cleanup
restored all 31 schema/count baselines with zero data rows at f80801000001.
No migrations, schema changes, emails, application-database access or production
gate changes occurred. Additional writes require new approval. See
[the witness acceptance record](backend/docs/witness-integration.md).

Student joined-game schedule and personal waitlist integration is implemented.
The dashboard uses private, Student-only paginated reads with server totals,
confirmed participation, recorded waitlist/offer state and server-based expiry
countdowns. Liquid Glass desktop/mobile visual-fixture checks, all 96 frontend
tests, 55 focused database-free backend checks and the build passed. Read-only
verification found the unchanged f80801000001 test schema with 31 empty tables.
The owner-approved populated HTTP/MySQL scenario subsequently passed 25 real-client
checks; test-owned fixtures were cleaned up and all 31 schema/count baselines
restored at f80801000001. No migrations, schema changes, emails, application-
database access or deployment activation occurred. Additional database writes
need new approval. See [the acceptance record](backend/docs/student-commitments-integration.md).

Administrator operational-policy source integration is prepared behind the
existing activation gate: registration and lobby creation will honor explicitly
initialized settings after activation. Current registration behavior and all
closed deployment gates are preserved. Missing active settings fail closed;
shared row locks order new operations against settings changes. All nine
owner-approved MySQL acceptance tests passed on unisport_ai_test; scoped cleanup
restored all 31 table definitions/counts with zero data rows at f80801000001.
No migrations, schema changes, emails or application-database access occurred.
Additional database writes and production activation need separate approval. See
[the policy acceptance record](backend/docs/university-policy-integration.md).

Authenticated administrator browser acceptance completed on 14 December 2026
using two approved temporary accounts on unisport_ai_test. Desktop and 400-pixel
mobile checks covered real login/profile/session restoration, directory search,
zero-total analytics, closed settings/audit gates, Student administrator-access
denial and logout. A profile button text-color defect was fixed; all 91 frontend
tests and the build passed. Both accounts were cleaned up, all 31 schema/count
baselines restored, local credentials removed and preview services stopped.
No migrations, emails, application-database access or gate changes occurred.
See [the acceptance record](backend/docs/administrator-integration-plan.md) for
scope and remaining activation work; this supersedes earlier browser-pending notes.

Open the parent folder's UniSport.code-workspace file in VS Code, or open this unisport folder directly.

Install Node.js 22 LTS or newer, then run these commands in VS Code's terminal.

```powershell
npm install
npm run dev
```

Open http://127.0.0.1:5173/ in your browser. Source edits update the development preview.

After installing dependencies, you can also press F5 and select Run UniSport AI to launch Microsoft Edge with the development server.

## Other commands

- `npm run build` generates the portable single-file website in dist/index.html.
- `npm run preview` serves the built website at http://127.0.0.1:4173/.
- `npm test` runs the business-rule tests.

The source lives in src. The project uses React, Vite, Tailwind, GSAP and raw WebGL.

Registration, login, email verification, verification resends and the account profile use the existing FastAPI backend. Start the backend separately on port 8000; Vite dev and preview proxy `/api` to `http://127.0.0.1:8000`. Open the frontend through Vite rather than opening the HTML with `file://`.

Register with an allowed university email and an 8–128 character password containing a letter and a number. Registration creates an unverified student; open the latest email link and click **Verify email**, then log in. The verification page also accepts the raw token or full link and can request a new email. These actions use the real configured backend and can create records or send email; the frontend never automatically submits verification or resend requests.

The JWT is kept in session storage for this tab; passwords and verification tokens are not persisted. Reload checks `/api/v1/auth/me`, and logout clears the local token. Backend JWT expiry still applies. Profile details are read-only because no profile update endpoint exists. Old browser-only demo accounts cannot log in to the backend.

The student dashboard, lobby discovery and My hosting pages now read authenticated game/catalog APIs, with connected lobby detail pages. Other sports operations pages still use browser-local demo data and show a demo notice. Staff navigation for authenticated accounts follows the backend role; browser role settings do not grant backend access. Backend deployment gates remain unchanged.

For a separately hosted frontend, set `VITE_API_BASE_URL` to the backend's public `/api/v1` URL **before building**, configure backend CORS for that frontend origin, and serve `index.html` at `/verify-email` as well as `/`. The existing email link configuration must point to that frontend origin. Never put secrets in `VITE_` variables. Same-origin hosting should reverse-proxy `/api` to FastAPI. The single HTML build still requires a running API for account functions.

`npm test` includes mocked auth contract tests; these do not contact MySQL or send email. Live registration/resend/verification acceptance requires separate approval and valid email delivery configuration.

## Student dashboard and lobby integration

The connected pages use only GET /api/v1/sports, GET /api/v1/games (cursor pagination, sport UUID and status), and GET /api/v1/games/{id}. They never call the write-capable slot-generation endpoint. The interface retains the Liquid Glass cards and gallery; unknown sports get a visual fallback. No venues are displayed.

Search, campus date, availability and sorting apply to loaded results; Load more retrieves the next server cursor. Times use Asia/Kolkata regardless of the browser timezone. Counts explicitly describe loaded results. The API provides authoritative is_owner but no joined-game membership or aggregate personal waitlist/schedule endpoint, so these personal summaries are unavailable rather than fabricated. My hosting lists current ownership from loaded records. Creation and joining remain gated; connected cards and direct lobby URLs open backend details, never local demo lobbies.

For a preview restricted to the existing test database, use two terminals:

~~~powershell
cd backend
.\.venv\Scripts\python.exe read_only_test_api.py
~~~

~~~powershell
# In the unisport project root
npm run dev:test
~~~

Open http://127.0.0.1:5181/. This selects the dedicated TEST_DB settings for unisport_ai_test on API port 8001, validates revision e70701000001, and leaves the existing port-8000 app untouched. The runner blocks SQL writes, registration, verification, resend, slot generation and game actions; it permits login for an existing verified test user and catalog/game reads. It creates no users or fixtures and never runs migrations. Stop each terminal with Ctrl+C. The ordinary npm run dev still uses the existing port-8000 API.

Frontend unit tests use mocked responses. Populated MySQL acceptance for dashboard/list/detail requires explicit approval to add a temporary verified student, sports/formats and games, then clean up only those records. No test fixture writes are authorized by starting the read-only preview.

## Lobby creation, waitlist and ownership integration

The Create lobby page loads the existing sport/format catalog and prepares only game_format_id, starting_slot_id, extension_minutes and target_player_count. Format player limits are validated. Booking and timetable refresh remain disabled while the backend activation gate is closed; opening the page never calls GET /games/slots, which generates database rows.

Lobby details read the game, the student's waitlist status, and ownership state. A successful student ownership-state response confirms participation; a 403 does not log the student out or pretend they are a participant. Participant rosters, arbitrary waitlist administration and direct assignment to a selected owner are not exposed by the API, so the frontend does not invent those controls.

Confirmed non-owner students can leave only more than four hours before start. Current owners use cancellation or a shared ownership offer instead. Leave, waitlist removal, cancellation and opening an ownership window require a confirmation dialog. Cancellation explains its 1/2 point penalty; ownership recovery explains the shared window and possible game closure. Mutation results are never applied optimistically; the page refreshes authoritative state and never automatically retries writes. A timeout or conflict is shown for review.

Shared seat and ownership offers show the server's exact expiry, capped by backend rules; countdowns never extend or restart a window. Eligibility and the two-game ownership limit remain server decisions. The still-closed frontend gate mirrors the backend for create, join, waitlist join/claim, ownership claim and Undo Leave. There is no browser or environment activation toggle. The client methods are wired for all contracts; disabled actions require a separately approved backend activation before use. Undo Leave retains the leave event and stable request ID in memory only.

The read-only test runner now also permits authenticated GET game ownership and personal waitlist state, but still blocks every game mutation, slot generation and email action. No backend service, migration, database configuration file or activation gate was changed for this frontend integration.

Acceptance pending approval: isolated MySQL fixtures and test-owned writes for leave/removal/cancellation/relinquishment, their participation/offer/penalty/notification records, plus timetable generation to validate the creation contract. Creation, join and claim tests must expect the existing closed gates; no activation override or email delivery is allowed. Cleanup must remove only test-owned records and verify the schema and pre-test table counts. Browser visual acceptance is also pending; npm test uses mocked API responses and performs no database writes.

## Notifications and coordinator integration

Notifications use GET /notifications with the paired before_at/before_id cursor. Opening the page, searching or viewing a lobby does not mark anything read. The explicit read/unread button PATCHes only that notification and waits for the server response. Counts are for loaded messages; no unread-count aggregate is invented. Messages render as escaped text; no HTML from notification bodies is injected.

The Sports Coordinator page reads paginated games and pending penalty waivers. Operational cancellation requires a reason and confirmation and uses the existing coordinator-cancel endpoint, which does not apply a host penalty. Waiver review requires APPROVE/REJECT plus a reason and uses the existing final-review transaction. After a successful decision, the pending queue is refreshed from offset zero so removed records do not cause a page to be skipped. Writes are never automatically retried. Student and Administrator roles do not inherit coordinator-only API access. Backend role checks remain authoritative.

Attendance, no-show report and dispute backend source is now prepared behind a closed activation gate. Its five-table migration and eight MySQL acceptance tests have completed only on the test database; public activation is still pending. The connected coordinator UI now reads attendance and case APIs; their public activation gate still returns 503, so unavailable services disable actions. It never presents browser-local demo cases as live records, auto-records an absence, or confuses penalty waivers with no-show disputes. The backend gap and proposed next milestone are documented in backend/docs/attendance-integration-plan.md. Migration e70701000001 is applied only to unisport_ai_test; the application database has not been migrated. The connected attendance/case views show a gated availability message until activation is approved.

The test-only read preview permits authenticated GET /notifications and GET /penalty-waivers in addition to the earlier reads. PATCH read/unread, coordinator cancellation/review, registration, email actions, timetable generation and every other database write remain blocked in that preview. GET /restrictions/me is deliberately excluded because it can write restriction state/events.

Mocked frontend contract tests require no database writes. Populated acceptance remains pending approval for temporary Student/Coordinator/Administrator users, notifications, games and penalty-waiver fixtures; explicit read/unread, operational cancellation and waiver review writes; their notification/penalty/restriction records; and test-owned cleanup. Keep SMTP and application DB access blocked, compare schema/table counts with baseline, and preserve every deployment gate.

## Attendance backend source prepared (not activated)

The backend now contains immutable check-in/report/statement/response/decision
models, authenticated routes, private notifications and a closed attendance gate.
The additive migration e70701000001 follows d60601000001 and is applied only to unisport_ai_test after owner approval. All eight prepared MySQL tests passed with test-owned cleanup; the application database was not migrated.
Existing booking/claim/restriction gates are unchanged. Do not run migrations
against the application database or run new MySQL write tests without approval.

Check-in uses the scheduled start and recorded end. Reports require a started
game and existing confirmed target; no prior reporter check-in is required.
Targets have the full 24-hour response window, after which disputed AND
undisputed cases require coordinator review. Involved coordinators must recuse.
No no-show points are invented; existing cancellation penalties are unchanged.
Case evidence is private and cannot be rebroadcast by the general game worker.

See backend/docs/attendance-integration-plan.md for implementation details,
rollback safety and the eight prepared MySQL acceptance cases. Isolated tests
use in-memory databases only; The approved test migration and eight MySQL acceptance tests have passed.
The public attendance gate remains closed pending a separate activation review. Administrator integration, real
SMTP acceptance, browser validation and deployment activation remain pending.

## Attendance and dispute frontend

Lobby details now read personal attendance and the permitted participant roster.
Check-in and report controls follow server can_check_in/can_report flags. My cases
and case details use authenticated case APIs with paired cursor pagination.
Coordinator Attendance, No-show reports and Disputes tabs now read the new
contracts; both disputed and undisputed reports remain in the manual review flow.

Student responses and final coordinator decisions use can_respond/can_review
from a fresh case response. The displayed deadline uses server_time plus elapsed
monotonic time, not the browser clock. Expiry disables a response but never
automatically enables review, submits a report or records a decision.

All commands require explicit confirmation and a UUID request ID. Failed requests
are never automatically retried. The pending payload is fixed in component memory
so an explicit network retry reuses the same ID and text. Permission, conflict,
missing-record and service-unavailable errors require refreshing before another
attempt. Nothing is persisted to local storage and no penalty value, actor or
client timestamp is sent. Evidence is escaped text, with only server-visible
fields rendered. Notification links navigate to cases without marking them read.

The corroboration API client is wired and existing permitted supporting statements
are displayed. Starting a new witness submission is not offered: the backend does
not expose a witness eligibility/discovery contract to a player who is not yet a
case party. Do not weaken case privacy or infer permission from roster membership
alone to add that UI; review that contract separately if needed.

The read-only test preview allows case/attendance GETs but still blocks check-in,
report, response, statement and decision writes. Its target remains exclusively
unisport_ai_test at e70701000001. No migrations or data writes were performed for
this frontend milestone. Public attendance/restriction/booking/claim gates remain
closed; successful test-database migration did not activate them.

Mocked contract and server-rendered markup tests are included in npm test. A scoped
desktop/mobile browser visual check has also passed (see the visual-check report below). One prepared test in
backend/tests/test_attendance_frontend_mysql.py checks the actual JavaScript
clients over isolated HTTP/MySQL, including check-in/report/response/review,
request-ID replay, case privacy and unchanged public gates. The owner-approved run passed: 21 checks across the response and review phases,
with test-owned attendance/case/audit/notification writes and complete cleanup. No schema change or email send is
needed. Its test-local service injection must never be used as public activation.

Attendance frontend acceptance completed on unisport_ai_test at e70701000001.
The real JavaScript clients passed 21 HTTP/MySQL checks in one scenario. The
initial attempt exposed a fixture-only reserved email-domain validation failure
at /auth/me; fixture addresses were corrected to university-format emails and
the same approved scenario passed. Authentication validation was not weakened.
All 29 table counts and schema definitions returned to baseline, with zero data
rows, no emails, no new migrations and no application database access. Public
gates remain closed; public activation is pending.

## Administrator frontend integration

Scoped administrator desktop/mobile browser validation is complete using actual
components in labeled read-only visual fixtures. It found and fixed carousel
selector conflicts that hid admin content and misplaced its section tabs.
Users/pagination, analytics, gated settings/audit and populated settings/audit
snapshots were inspected; mobile dialogs scroll to reachable disabled-confirm
controls. All 91 frontend tests and the build passed after the fixes. Read-only
test DB verification found f80801000001, 31 tables and zero data rows; no account
fixtures or MySQL writes were created for this check. This is not authenticated
browser acceptance against MySQL. Production gates remain closed. The completion
record in backend/docs/administrator-integration-plan.md supersedes earlier
statements that this scoped visual check is pending.

The owner-approved administrator HTTP/MySQL acceptance scenario has now passed:
29 real-client checks (8 public gates, 21 isolated service checks) in one test on
unisport_ai_test. Final verification restored all 31 table definitions/counts to
baseline with zero data rows at f80801000001. No migrations, application DB access,
emails or production activation occurred. Earlier prepared/pending execution
statements for this scenario are superseded by this result. Browser visual and
interaction acceptance for the new administrator panels remains pending.

The authenticated administrator route now uses AdminPanels.jsx and admin-api.mjs.
It reads backend capabilities first. Users & roles uses server-side name/email,
role and active filters with UUID keyset pagination; counts describe loaded users.
Self-access editing is disabled. Analytics uses explicit inclusive campus dates
and the server's current-status totals/definitions, not demo participation rates.
Settings and audit show unavailable states while their capabilities are false.
They do not initialize settings or submit writes when opened.

When separately activated by the backend, settings supports explicit initialization
and versioned changes; audit supports target filtering and paired timestamp/UUID
pagination with escaped, allowlisted snapshots. Access/settings changes require
reason and confirmation, refresh capabilities before submission, and send only
the expected-state/version contract. The fixed payload/request ID lives in memory
for an explicit network retry; writes never retry automatically. HTTP failures
require closing and refreshing. Success reloads authoritative server state.
There is no frontend activation flag, local demo fallback, optimistic privilege
grant, credential editing or browser-local audit/config persistence.

Validation: all 91 frontend tests passed (mocked API and static presentation),
production build passed, and 27 focused backend checks passed without MySQL writes.
Read-only verification confirmed unisport_ai_test at f80801000001, 31 tables,
zero non-version rows and no model/schema differences. The read-only test preview
is pinned to this revision and permits administrator GET routes while blocking
every administrator mutation. Use npm run dev:test with backend/read_only_test_api.py
for the isolated test target; ordinary npm run dev retains its existing API target.
No .env edits, migrations, MySQL writes or emails occurred for this integration.

Prepared, not run: backend/tests/test_admin_frontend_mysql.py is one real-client
HTTP/MySQL scenario requiring separate fixture-write approval. It uses temporary
verified administrator/student accounts, settings and audit records, checks public
gates before test-local service injection, exercises explicit role/settings writes,
replay/stale-state handling and role revocation, and restores schema/count baseline
with test-owned cleanup. It blocks application DB connections and SMTP. The
test-local injection never changes public capabilities or production service code.
Authenticated browser interaction/visual acceptance for these new administrator
panels remains pending; static markup tests do not provide that evidence.

## Scoped browser visual check — 14 December 2026

Administrator MySQL acceptance has now completed with owner approval:
f80801000001 was applied only to unisport_ai_test, and all 18 administrator tests
passed. The final baseline check found 31 tables, zero data rows and unchanged
schema definitions after scoped cleanup. Production management/settings/audit
gates remain closed. No application-database access, emails or .env edits occurred.
See backend/docs/administrator-integration-plan.md for the acceptance record;
the earlier pending-test statements below are superseded by this result.

Administrator role/access, versioned settings and audit services are now prepared
behind a closed AdministrationService activation gate. Commands use reasons,
expected state/version and stable request IDs; audit and mutation commit together.
Self-access edits and changes affecting active game commitments are blocked.
The default API capabilities remain unavailable for management/config/audit.
Twenty-seven focused isolated checks and 77 game API regression checks passed.
Eighteen MySQL acceptance cases are prepared and collected only; migration
f80801000001 and test-owned MySQL writes still require separate approval. Neither
MySQL database was written to during this service implementation step.

Administrator persistence source is now prepared in migration f80801000001 after
read-only verification of unisport_ai_test at e70701000001 (29 tables, no data rows,
no pre-change model/schema differences). It adds audit and versioned settings
tables without seeding or modifying existing records. The migration is NOT applied.
Fifteen focused offline/mock checks passed; no database write tests ran. Admin
mutation/configuration/audit capabilities remain unavailable. See
backend/docs/administrator-integration-plan.md for initialization, locking,
redaction, rollback and remaining acceptance requirements.

The real login and registration pages were inspected in Brave at desktop width
and a 400 × 641 responsive viewport without submitting forms. Populated case
evidence, student responses, coordinator attendance/roster and dispute screens
were inspected using the real components in a separate, labeled visual fixture
preview. The unavailable-service view and disabled report dialog were also checked;
the mobile dialog scrolls to reveal its controls. A squeezed Queue filter label
was corrected and rechecked at desktop and mobile widths. Liquid Glass styling
is retained. This was scoped visual acceptance, not a new authenticated browser
or live-data acceptance run. Other pages and browser/device combinations have
not been certified by this check.

For repeatable read-only visual inspection, run `node visual-preview.mjs`, then
open `http://127.0.0.1:5183/__visual/`. The separate entry in
`test/visual-preview.jsx` is excluded from the production build; it does not set
an authentication session, connect to a database, or proxy API calls. All API
write methods return 403. Its synthetic records and simulated 503 are clearly
labeled and do not activate any backend gate. Do not use this harness as evidence
of authorization, persistence, delivery or concurrency correctness.

No database writes, migrations or email sends occurred during this visual step.
The production attendance and restriction gates remain closed. Administrator
integration, SMTP delivery acceptance and the separately approved application
schema/activation rollout remain pending.

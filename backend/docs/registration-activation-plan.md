# Registration-only activation plan — review, no activation

Prepared 16 December 2026 for local/demo student signup. This review read source
and allowlisted non-secret local configuration only. It did not connect to either
database, submit registration, restart the API, modify .env, apply a source patch,
change a gate/policy, start workers, migrate or send email. Existing application
and historical records remain untouched. Current database state is not freshly
certified by this source review; the approved backend startup earlier performed
its separate read-only prerequisites.

## Intended result and boundaries

Students can create an unverified STUDENT using an approved university address,
complete single-use verification, then log in and view their own profile. Existing
password, domain, token, rate-limit and authoritative-role rules remain in force.
Lobby creation stays false; sports commitments, restriction/attendance mutations,
coordinator decisions, inbox writes and administrator HTTP mutations remain gated.
Safe inspection reads and staff login stay available. No lifecycle worker is
needed for synchronous registration/verification. This is not sports activation.

Target policy states during rollout: `(registration=false, lobby=false)` before
the approved policy command, then `(registration=true, lobby=false)` afterward.
Never run the eleven-file full sports activation patch to open signup. Its 27
passed MySQL cases certify that separate source revision, not this narrower plan.

## Verified source findings

| Finding | Consequence |
| --- | --- |
| app/services/deployment_scope.py rejects register before service execution; only login POST and exact safe GETs are admitted. | Changing only the settings row cannot enable signup. |
| app/db/session.py configures MySQL READ ONLY for all requests. | Auth writes need a separate command pool; ordinary reads must stay server-enforced read-only. |
| Current startup requires both switches false. | Flipping registration alone would cause startup rejection after restart; profile-aware startup must accept true/false while refusing lobby activation. |
| UniversityPolicyService locks the current settings singleton with a shared current read through account creation. | Retain this lock and settings-before-user ordering; do not replace it with a cached flag. |
| AuthService hardcodes STUDENT/unverified/active for new accounts. | Never accept role/verified flags from signup or auto-verify a new Student. |
| Duplicate-email lookup precedes db.flush(); the existing IntegrityError handler covers commit only. | Competing registrations may fail at flush outside that handler. Source-supported risk; not a newly reproduced database failure. Narrow duplicate-email rollback/conflict handling needs reviewed implementation and real MySQL coverage. |
| Local non-secret configuration has development environment, console delivery, university-domain allowlist and a loopback verification link on port 5173 at /verify-email. | Console delivery is suitable only for a supervised local demo; no Gmail dependency. Existing URL is supported by the frontend's /verify-email rewrite; do not rewrite URLs needlessly. |
| Console delivery logs raw tokens/links at INFO, whereas the currently launched inspection process disables logging globally. | Do not claim successful usable delivery while tokens are suppressed, and do not enable broad console token output into tool logs. Prepare a protected local delivery/capture design and dedicated launcher before signup. |

## Proposed narrow source package — prepare separately, leave unapplied

| Component | Required design |
| --- | --- |
| Registration deployment profile | Exact, source-reviewed capabilities: existing inspection set plus AUTH_WRITE. No sports, attendance, inbox or general administrator write capability on API engines. Preserve process/engine/lifespan evidence and fail-closed unknown-route handling. |
| Deployment route dependency | Normalize actual nested route templates and admit only POST /auth/register, /auth/verify-email and /auth/resend-verification to the auth command engine. Existing login and safe GETs use read engine. All other write and mutating-GET routes stay denied before dependencies/SQL. Do not use a broad /auth/* prefix allowance. |
| Database sessions/lifespan | Separate READ WRITE command engine and READ ONLY read engine, both at the existing configured database. Validate prerequisites on dedicated read-only connections before installing narrowly scoped evidence for each engine. Outside-versioned health reads stay read-only. No migration/seed/startup maintenance. |
| Startup policy rule | Require exactly one valid settings singleton, lobby_creation_enabled=false and registration a legal bool in {false,true}. Preserve schema/legacy/staff checks. A source profile authorizes routes; the current stored policy still decides whether registration is paused. |
| Registration transaction | Validate input normally, then require authoritative registration policy and hold its shared lock through user/token creation. Catch only the existing email uniqueness conflict at flush/commit, rollback and return 409; unrelated integrity/DB errors remain errors with safe diagnostics. Preserve uniqueness and concurrent-pause serialization. |
| Verification/resend | Preserve token hashes, expiry/revocation/single-use semantics, cooldown, IP/global quotas and generic enumeration-safe responses. These exact auth routes should remain available when registration is paused, so existing unverified accounts are not stranded. Pausing new signup is not token invalidation. |
| Local policy command | Separate, reviewed owner-operated helper authenticated by hidden local entry of the existing Administrator password; no passwords/JWTs in chat/logs/arguments. Use existing SettingsCommand/Admin service semantics: exclusive settings lock, current authority, expected version, reason, request ID, exact replay and SETTINGS_CHANGED audit. Preserve campus text and force lobby=false. |
| Local policy command authority | If shared admin service guards need adaptation, keep it in the review patch: SQL-free, exact-engine capability guard. The helper alone installs reviewed command authority in its own short-lived process/engine. The API never receives ADMIN_WRITE; public admin mutations stay denied. No public bypass endpoint, broad environment gate, raw unaudited UPDATE or changed policy on startup. |
| Protected console delivery | Keep normal real token generation/consumption. Prepare one local-only delivery adapter that retains new/resend raw token only in protected, expiring local storage or memory, excludes it from ordinary handlers/tool output and fails delivery if capture cannot be confirmed. No token in public API response, screenshot, analytics or URL logs; no global logger bypass. Existing staff capture helper is reference only, not a concurrent API implementation. |
| Student-facing verification | Clearly say that demo verification is completed using the locally delivered link/token; do not promise an external email in console mode. Let the owner/student enter it locally. Do not bypass verification, mutate verified flags directly or share the protected receipt with other accounts. |

Prepare the exact diff and current/proposed hashes, route inventory and concrete
acceptance runner before requesting any live source application. Existing live
source hashes must continue matching the accepted inspection manifest during
preparation. No model/Alembic change is expected. Any genuinely necessary schema
change requires a separate explanation and explicit approval; never rewrite
applied migrations or invent values for legacy accounts.

Console mode supports supervised local demonstrations, not unattended verification
of email ownership by real remote students. Open student self-service deployment
requires real approved email delivery or another separately designed ownership
proof. SMTP is optional code; choosing it later needs separate configuration and
send approval. This rollout must not claim public email acceptance.

## Proposed acceptance scope — collect exact tests before write approval

Prepare sixteen focused MySQL/HTTP scenarios against the **actual new prospective
registration source**, not service guards patched to return success:

1. Read-only preflight and real lifespan accept paused/paused and enabled/paused;
   reject missing settings, invalid prerequisites and lobby=true without repairs.
2. Engine/process capability isolation; ordinary reads reject writes, and auth
   capability cannot leak from command engine to read engine or another process.
3. Paused registration rejects before account/token/delivery writes; unchanged
   full baseline for the rejected command.
4. Enabled registration returns 201, creates exactly one active unverified STUDENT
   and hashed token, excludes credentials/tokens from public response, lobby false.
5. Domain, password, confirmation/front-end validation and forbidden extra-role/
   verified fields reject without records or capture leakage.
6. Existing email returns 409; two simultaneous same-normalized-email signups
   produce one account, one valid issuance and one conflict without HTTP 500.
7. Successful local capture produces no external SMTP call or general log token;
   missing/failed capture preserves account as unverified and reports failure.
8. Valid captured token verifies once, then login/JWT/profile succeed normally;
   invalid and missing credentials remain denied. Tokens stay local/in memory.
9. Invalid, expired, revoked and consumed-token replay reject, with safe rollback
   and no change to unrelated users or historical tokens.
10. Concurrent consumption of one token permits one success; no duplicate effects.
11. Resend revokes older tokens, issues fresh ones, enforces cooldown/rate limits
    and retains enumeration-safe unknown/already-verified behavior.
12. Inactive-account behavior and unsupported authority: Student cannot grant roles,
    access staff/admin functions or bypass current user checks using an old JWT.
13. Concurrent policy pause versus registration follows settings locks: a request
    admitted under the lock may finish before the pause commits; requests after
    pause commit reject. No promise of cancelling an already committed signup.
14. Local authenticated policy command changes false/false to true/false, preserves
    text, increments version/audit once; same-ID replay is exact, stale/changed
    replay/unauthorized actor reject. The public admin API stays write-gated.
15. Registration profile denies all unrelated operations, particularly lobby
    creation/join/claims, timetable/restriction maintenance and notifications
    writes, before side effects. No worker or email-delivery outbox transport runs.
16. Pause rollback keeps existing accounts/history and permits ordinary verify/
    resend/login, with no unsafe record deletion or hard-coded verification.

These are proposed grouped scenarios, not collected/passing tests. Final exact
count depends on implementation/parametrization. Ask for approval only after the
runner, fixtures, cleanup and counts are concrete. Use exclusively available
unisport_ai_test, scoped generated users/token/rate-limit/settings/audit fixtures,
no application access, MySQL DDL/migrations, workers or external emails. Restore
all 31 table definitions/counts/fingerprints and independently check cleanup.
SQLite can supplement validation/rollback tests but cannot certify MySQL locks.

Then run a separately approved frontend/browser scenario on the test target:
Liquid Glass registration → local token entry → verification → login/profile;
resend/error/paused states and lobby unavailable state at desktop/mobile. Never
submit a real Student registration on unisport_ai merely to test the new page.

## Approval and rollout sequence

1. **Prepare source/test artifacts:** offline diff, hashes, delivery helper/launcher,
   command and exact collection. No live gate/policy or database changes.
2. **Approve test writes:** run reviewed MySQL/HTTP and browser scenarios on
   exclusively available unisport_ai_test, including local token capture and
   scoped cleanup. Obtain approval for temporary SQLite setup if needed.
3. **Approve application readiness read:** recheck actual revision/schema/indexes,
   settings version, staff authority, historical consistency and existing account/
   token/rate-limit aggregates read-only, redacting all personal data. Do not
   assume prior schema or paused-state evidence is current. Report drift first.
4. **Prepare and approve backup/recovery freshness:** retain existing backup,
   prepare protected current export and reviewed restore verification if required.
   Do not recreate the application database or reuse test schema reset routines.
5. **Approve exact registration-only patch application and API restart** while
   policy is still false/false. Replace the suppressed-console launcher with the
   accepted protected-delivery launcher. Verify source hashes, healthy startup,
   staff inspection and paused registration/lobby responses, without signup writes.
6. **Approve exact application policy write:** locally authenticated Administrator
   command using the freshly read expected version; registration=true, lobby=false,
   original campus/announcement, reviewed reason and new request ID. Exactly one
   SETTINGS_CHANGED audit. No staff/user alterations, token issuance or workers
   included in this approval. No raw SQL shortcut or blanket gate removal.
7. **Observe operation:** verify settings/version/audit read-only. A real owner-
   requested registration, resend or verification requires explicit write scope
   for that account; do not silently reuse test acceptance approval on unisport_ai.
   Report local-demo verification limitations before broader student use.

The previously approved API start/read-only startup does not authorize steps 3–7
as a blanket operation. The user specifically requested approval before database
writes or changing gates. No action in this document grants that approval.

## Rollback without deleting students

First use the reviewed local command to pause registration with lobby=false,
expected current version and a new audited reason/request ID. Confirm read-only.
Preserve all created accounts, token history and audit rows; no database downgrade,
table recreation or account cleanup on the application. Keep the registration
profile available for existing-account verification/resend if it is healthy.

If source rollback is needed, pause first because the old inspection startup
rejects registration=true. Then separately approve restoring exact accepted
inspection source hashes/restarting. Inspection mode blocks verification/resend,
so explain that temporary limitation; never compensate by setting verified flags
or weakening login. Recovery of a specific user's token remains an approved
normal resend/consume operation, not a fake historical backfill.

## Go/no-go decision

Go only after actual registration-profile acceptance passes, protected console
delivery works without token exposure, the real schema/history and backup are
reviewed, and the two distinct source-activation/policy-write approvals arrive.
Any other capability, lobby=true, missing privacy controls, duplicate signup 500,
schema drift or failed cleanup is a no-go. Full sports activation and remaining
sports/browser/worker acceptance are separate milestones, not prerequisites to
this narrowly accepted signup-only profile.

# Student joined schedule and waitlist — source integration, 14 December 2026

## Populated HTTP/MySQL acceptance completed

The owner explicitly approved the prepared scenario and test-owned cleanup on
exclusively available unisport_ai_test. The run passed: one scenario with 25 real
JavaScript-client/HTTP/MySQL checks in 1.83 seconds, with no skips. Read-only
preflight verified f80801000001, all 31 tables, an empty data baseline and matching
models. More than a discovery page of unrelated games did not hide personal
records; joined and waitlist pages returned complete, ordered, scoped results.
Real password login/profile, private projections, role denial, legacy nulls,
offer deadlines/expiry and unchanged public capability/join gates all passed.

The HTTP phase's SQL guard permitted SELECT/SHOW only; no state maintenance or
gate override was used. Six fixture users, the catalog, 89 game records and
their participation/waitlist/offers were removed by scoped cleanup. Final
verification restored every original table definition/count, zero data rows and
the unchanged revision. No migration, schema change, external email or connection
to unisport_ai occurred. One existing Starlette/httpx deprecation warning remains.

This completes scoped source, read-only MySQL smoke, labeled desktop/mobile visual
and populated real-client acceptance for these two feeds. It does not claim a new
authenticated browser run against MySQL or production deployment approval. The
next functional item is privacy-safe witness eligibility/discovery and statement
submission. Additional database writes still require separately scoped approval.
Earlier prepared/unexecuted statements below are superseded by this result.

## Implemented scope

The authenticated Student dashboard now has independent Your joined games and
Your waitlist Liquid Glass panels. They use new private read-only endpoints:

- GET /api/v1/students/me/schedule
- GET /api/v1/students/me/waitlist

Both derive the actor solely from the authoritative active/verified Student JWT
dependency, return private/no-store responses, bound page size to 1–50 (frontend
uses 10), and use scheduled-time/game-UUID keyset pagination. Cursor kind prevents
mixing the two feeds. No client-supplied user ID selects another student's data.
Counts describe the complete matching set at the read snapshot, independently of
the loaded campus discovery page or the personal cursor. Concurrent updates and
time passage can change totals between requests; the UI labels the last refresh.

The schedule requires an existing CONFIRMED GameParticipant for this student and
a persisted CONFIRMED/IN_PROGRESS Game. Ownership or original creation alone does
not invent membership. Confirmed hosts are included once; current ownership is a
server-derived boolean, separate from original creator identity. LEFT memberships
and completed/cancelled/closed/ended games are excluded. Persisted lifecycle state
is displayed as recorded, without advancing an overdue game from a GET request.

The waitlist includes the student's recorded WAITING entries only for CONFIRMED
games whose scheduled start is still in the future. Removed/claimed/expired
entries and started/non-confirmed games are excluded. A still-WAITING row whose
offer has expired can remain in the recorded count until normal maintenance;
the view explicitly says Offer expired and exposes no claim. No queue position,
reserved seat, eligibility, penalty clearance or automatic promotion is inferred.

Offers are joined by both offer ID and matching game ID. Only OPEN offers with
opened_at <= server time < expires_at, bounded by game start and opened_at plus
10 minutes, are exposed. Stored deadlines are never rewritten, manufactured or
extended. Cross-game/missing/malformed offers are unavailable. The frontend uses
server time plus monotonic elapsed time measured conservatively from request
start; browser wall-clock changes do not restart an offer. Expiry only updates
display text. Lobby details must check current availability and all existing gates.

Explicit safe projections contain sport/format, times, game status/counts and
current-owner boolean; waitlist records add only this student's join time and
offer state/deadline. No roster, user/creator/owner identities, venue description,
password/token or internal audit fields are returned. Legacy missing end times
remain null and appear as End not recorded. No models or schema were changed.

## Read safety and frontend behavior

The service issues only SELECT queries with autoflush suppressed. It does not
lock rows, commit, seed settings, generate slots, call restriction maintenance,
advance lifecycle state, expire waitlist records, stage notifications or send
emails. Existing deployment gates and command routes are unchanged. The isolated
read-only test preview now permits these two GET routes only in addition to its
existing allowlist, with all SQL writes and external email still blocked.

Each dashboard panel has its own loading/error/empty state, manual refresh/retry,
bounded Load more and lobby links. Late responses are discarded when the account
or refresh generation changes; repeated pagination clicks are guarded. UUID-based
merge avoids duplicate cards. A failure is not presented as an empty schedule.
The dashboard Refresh button also refreshes both private panels. Other roles do
not render or request Student-only personal panels. No demo record fallback,
automatic retries, membership actions or browser persistence were introduced.
The existing hosting/discovery behavior remains separate and labels loaded counts.

## Verification completed

Read-only live preflight used only TEST_DB settings for unisport_ai_test. Revision
f80801000001 matched the Alembic source head; 31 tables had zero non-version data
rows; compare_metadata reported no differences (type comparison enabled).
Existing membership/waitlist foreign keys, unique constraints and indexes were
inspected. No schema inconsistency or migration requirement was found. Neither
database was written to, and unisport_ai was not accessed.

A subsequent SELECT-only MySQL smoke check executed both real service queries
against that verified empty test database. Each returned items=[], total=0 and
next_cursor=null with an aware server timestamp. SQL writes were blocked by an
engine guard; the final 31-table schema/count comparison exactly matched the
baseline. This validates real query execution for empty results, not populated
membership filtering, JWT authorization or browser acceptance against MySQL.

Twenty-nine new database-free service/HTTP/SQL-compilation tests passed alongside
26 policy/administrator checks (55 total). They block database connections, pool
checkout, SMTP and maintenance calls. Coverage includes role/JWT denial, scoped
queries, explicit projection, null legacy values, independent totals, pagination,
cursor validation, exact offer expiry and redacted storage failure. All 96
frontend tests passed, including personal client/countdown/markup coverage, and
the production build passed. Existing dependency/static-render warnings remain.

Brave visual checks passed using the real panel components inside a clearly
labeled, read-only fixture preview with no database/authentication connection.
Desktop checks covered populated panels, active/expired offers, loading the third
sample joined game and the 2-loaded to 3-loaded count change. At 400 × 641,
panels stacked, long sport names wrapped, countdowns stayed within cards, and
empty/error views and retry/refresh controls remained readable/reachable. Expected
simulated 503 requests appeared in the console for the error fixture; no runtime
exception appeared in the inspected populated view. Responsive mode and DevTools
were restored; the task tab and temporary server were closed. This is visual
fixture evidence, not authenticated browser/MySQL acceptance or a physical-device
audit. The visual fixtures remain excluded from the production build.

## HTTP/MySQL acceptance design (execution result above)

tests/test_student_commitments_mysql.py collects one populated real JavaScript
client/HTTP/MySQL scenario. tests/run_student_commitments_acceptance.py performs
a fresh read-only schema/count/model/revision preflight, requires exclusively
available empty unisport_ai_test at f80801000001, blocks every other database and
SMTP, and verifies the complete 31-table baseline after scoped cleanup. It has
no migration or schema-creation path. No gate/service override is used.

The scenario prepares six temporary verified users (Student/Coordinator/Admin),
one sport/format, 89 legacy-style game records, participation, and waitlist/offer
fixtures. More than a discovery page of unrelated campus games precedes the
personal records, proving the new feeds are independent of that loaded page.
It checks real password login/profile/JWT, 11 joined games over two pages with
equal timestamps, one current host, LEFT/history/owner-only exclusion, 12 personal
waiting entries over two pages, unmodified legacy nulls, active/expired/cross-game
offers, privacy and Student-only access, empty results, malformed/cross-feed
cursors, and unchanged public capabilities/join gates. All SQL during the HTTP
phase is guarded SELECT/SHOW-only, including the rejected join attempt, and
stored offer states must remain unchanged. Setup/cleanup are the only writes.

Execution requires owner approval for these temporary user/catalog/game/
participation/waitlist/offer writes and test-owned cleanup, plus exclusive test
database availability. There are no timetable, restriction, notification, audit
or email writes in this scenario. It has now run with explicit approval as recorded
above. The mocked checks remain distinct evidence from real MySQL acceptance.
Authenticated live browser acceptance would require separately scoped accounts.
Production activation and application-database work remain separate approvals.

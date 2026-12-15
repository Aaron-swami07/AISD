# Dormant startup readiness and scoped activation patch — review only

Acceptance completed: all twelve owner-approved prospective MySQL/HTTP cases
passed with full scoped cleanup and independent read-only baseline confirmation.
Initial tests found a FastAPI nested-template prefix mismatch; the dormant
normalizer and review patch were corrected, and all 113 offline checks passed.
The exact corrected patch is still unapplied. No live database access/gate/switch
change, worker, migration or email occurred. See
[the completed acceptance and remaining scope](inspection-mysql-http-acceptance.md).

Acceptance preparation update: the exact prospective-source import overlay and
twelve-case guarded MySQL/HTTP runner are prepared. All 112 offline checks,
collection, connection-blocked prospective app import and read-only test preflight
passed. No fixture case has executed. GET admin/capabilities was added to the
dormant read allowlist to match frontend reads; patch hashes were regenerated,
and no active source integration changed. See
[the precise pending fixture scope](inspection-mysql-http-acceptance.md).

Prepared 15 December 2026. **No patch was applied, API restarted, database
accessed/written, worker started or email sent in this preparation.** Existing
RestrictionService, AttendanceService and AdministrationService gates remain
unchanged unconditional raises. Both stored policy switches remain at their last
verified false values; nothing in this preparation updates them.

## Review artifacts

- [Dormant deployment module](../app/services/deployment_scope.py).
- [Patch generator](../ops/prepare_inspection_patch.py).
- [Review-only diff](../ops/inspection-activation.review.patch).
- [Before/after source hashes](../ops/inspection-activation.manifest.json).
- [Offline tests](../ops/test_dormant_deployment.py).

The new module is not imported by current API startup, routing or service guards.
Its SOURCE_APPROVED_CAPABILITIES default is empty. Importing it or generating the
diff neither connects nor grants readiness. The generated patch explicitly changes
that constant and wires startup: those changes are contained only in the review
artifact, not the live source. Do not apply it as an ordinary preparation command.

The patch modifies seven proposed files (one is new). Every prospective Python
source compiled successfully, and `git apply --check --ignore-space-change` passed
against the workspace. That command did not apply it. The manifest binds review
to exact normalized source before/after hashes; regenerate/review on drift.

## Exact proposed first rollout: inspection only

This is deliberately a scoped precursor to sports-feature launch. It does not
activate booking, joining, recovery, claims, penalties, attendance writes or
administrator mutations. It requires both policy flags false at every startup.

| Permitted prospective operation | Boundary |
| --- | --- |
| POST auth/login | Existing authentication/JWT path; no password/token persistence, normal verified/active checks. |
| GET auth/me | Existing current-user/profile authorization. |
| GET admin/users, admin/analytics | Existing verified Administrator dependencies and explicit safe projections. |
| GET admin/settings, admin/audit | Engine-bound readiness plus existing verified Administrator checks; newly scoped inspection capability. |
| GET sports and sport formats | Existing verified role restrictions. |
| GET games and game details | Existing read services, without lifecycle advancement. |
| GET personal schedule/waitlist | Existing Student privacy/dependencies, recorded state only. |
| GET notification inbox | Existing private read path; mark-read mutation is denied. |

These are exact routed templates, not an unrestricted GET allowlist. Register and
create requests are rejected as paused before handler/dependency database work.
All other API operations are denied before endpoint auth/session dependencies,
including slot-window GET generation, restriction-summary GET maintenance, waiver
routes, attendance/cases, admin commands, read/unread mutations, leave/cancellation,
waitlist/ownership actions, verify/resend tokens and unknown new routes.

Auth verification/resend is intentionally unavailable in this initial inspection
scope because those routes write tokens/rate buckets. Existing staff already
verified; supporting a later live verification flow requires a separately reviewed
capability extension. No registration/creation setting is enabled by this patch.
Denied inspection-scope requests return 503; existing role denials on admitted
routes retain their current behavior. No app response/body gains technical setup
controls or an activation button. Liquid Glass frontend source is unchanged.

Health/root/documentation routes outside the versioned API router remain unchanged.
The deployment's shared API engine becomes server-enforced read-only, protecting
health/db and admitted reads from accidental writes. Standalone offline operations
with their own separately approved engines remain outside the API capability map;
no worker is installed/launched and no CLI gains activation authority.

## Proposed seven-file changes

| File | Proposed behavior, not yet applied |
| --- | --- |
| app/main.py | Register inspection lifespan before serving requests. |
| app/services/deployment_scope.py | Change empty source-approved set to the exact proposed inspection capabilities. |
| app/db/session.py | Use read-only physical connections; disable SQL echo and hide parameters. |
| app/api/v1/router.py | Install deny-by-default scope dependency before endpoint dependencies. |
| app/api/deployment.py (new) | Read the actual routed template and translate scope failures to safe 503 responses without opening a session. |
| app/services/administration.py | Permit only approved inspection in require_activation; give execute a separate unconditional management-denial guard. No admin write is enabled. |
| app/services/university_policy.py | Require engine-bound policy evidence and fail closed on missing/unavailable readiness; remove pre-rollout fallback in the proposed active source. |

Restrictions/attendance guards are not changed even in the prospective patch.
Previously uncovered write paths are blocked centrally before handlers and by
the read-only API engine, rather than opening those service gates. Future sports
activation must review all new capabilities and required writes separately.

## Startup lifecycle and transaction discipline

Readiness is kept only in a weak, exact-engine registry protected by a lock.
Evidence is immutable and includes process identity plus an owner token. Different
engines cannot borrow it; a forked/reloaded process cannot reuse another PID's
evidence. Simultaneous lifespans on the same engine are rejected. A failed or
secondary startup cannot revoke an existing owner's evidence. Shutdown removes
only the current lifespan owner's evidence, including on exceptions.

Startup reserves a closed entry, creates a dedicated NullPool read-only engine
from the intended engine URL, and runs schema/initialization prerequisites plus
explicit paused-switch checks in a consistent read-only transaction. It closes/
disposes that physical inspection engine before granting source-approved scope.
An additional SQL guard permits only reflection/SELECT and rejects mutations,
locking reads, file output and side-effectful functions. Startup does not use
app.db.session's request Session, create slots, advance games or call a worker.

Service guards inspect registry state without SQL or transaction/session changes.
This preserves AdministrationService.execute's fresh begin boundary and
ParticipationService's lock/snapshot ordering. Request-time identity/role checks
remain authoritative; startup's presence of staff does not authorize a later
demoted or disabled user. Policy checks retain shared singleton locks on any
future approved path; inspection rollout centrally blocks both paused operations.

The module exposes no public HTTP/environment readiness control. Internal test
injection of a synthetic inspector/capability set is test-local evidence only,
not a deployed bypass. Lifecycle code must remain source-reviewed and invoked only
from approved startup. A ready report or editable university flag cannot install it.

## Completed offline validation

All **105 offline checks passed**: 20 new scope/startup/patch checks plus 85 earlier
setup/auth/settings checks. No MySQL/SQLite fixtures, database write tests or
real startup grant were executed. The Windows in-process route test requires an
asyncio loopback socketpair; every SQLAlchemy Engine.connect is blocked there.
Other new tests block socket connections and use synthetic MySQL engine objects.
The existing Starlette/httpx deprecation warning remains non-failing.

New checks cover empty defaults, pending/failing startup, exact-engine/process
isolation, concurrency, shutdown revocation, rejection of mutation capabilities,
guards that execute no SQL, exact read/login scope, paused operations, denial of
maintenance GETs and mutation endpoints, prefix handling and startup SQL safety.
Review strings were compiled in isolated module namespaces for prospective routing
tests; current runtime modules and files were not replaced. Those tests confirmed
that actual denied routes return 503 before their get_db dependency is reached.

The generator also compiled all prospective source, and read-only patch applicability
passed. Current startup/router still contain no deployment_scope integration,
app/api/deployment.py does not exist, default approved capabilities are empty and
the three current service guards still unconditionally raise. Those invariants
are asserted by offline tests. No database reinspection was needed in this step.

## Remaining acceptance before any application activation

Do not infer deployment acceptance from fake-engine tests. Next prepare an isolated
prospective-patch runner for exclusively available unisport_ai_test. It must load
the exact generated code without applying it to the active application checkout,
block every application endpoint and SMTP, and run the real lifespan with final
test schema and approved fixtures. The runner must enumerate its fixture writes
and obtain explicit approval before execution. No such writes are approved now.

Required real evidence includes:

1. Read-only startup succeeds on final populated prerequisites with both switches
   false, and rejects missing/unverified staff, missing settings/catalog, enabled
   policy, schema drift and legacy review blockers. Simulate drift without DDL
   unless schema-change approval is separately granted.
2. Actual prospective login/profile, admin directory/analytics/settings/audit and
   private student/inbox reads work through the read-only engine; role/privacy
   denials persist. Fixture setup must use an explicitly separate test-write engine.
3. Register/create, slots/maintenance GETs, all writes and future unknown routes
   reject before side effects. Assert row counts, token/rate records and audits
   remain unchanged after denied calls; do not assume GETs are harmless.
4. Database-level read-only connections reject accidental ORM inserts/updates;
   begin/rollback behavior, lifecycle ownership/reload and concurrent requests do
   not leak readiness to another engine/app instance or create transactions in guards.
5. Existing business rules remain closed/unmodified for excluded capabilities;
   full mutation activation and worker testing are explicitly deferred.
6. Exact fixture-ID cleanup restores all schema/count baselines without resets.
   After the patch's approved test acceptance, run the relevant current regression,
   frontend tests/build and actual scoped browser acceptance before rollout.

The future test count/runner will be collected and reviewed before write approval.
No fabricated MySQL pass or runtime activation result exists for this patch.

## Application rollout and rollback boundary

Applying this diff **is activation** of the limited inspection scope and changes
registration admission/read-only session behavior. It requires explicit approval
for the exact patch plus controlled API stop/restart, despite making no startup
database writes. It does not set a policy flag or enable any application writes.

Before application rollout, refresh the private backup under separate export
approval: the old backup predates staff and settings. Recheck data/source hashes,
verify no external writers and confirm both switches false. Block inbound traffic
during the controlled transition. Startup failure leaves no ready scope and must
not fall back to the old pre-rollout registration behavior.

Rollback requires maintaining the same traffic boundary while restoring source
and restarting the API. A blind reversion to the old administrator gate can restore
its registration-policy fallback, so do not serve auth traffic during that rollback.
No automatic migrations, schema restore/downgrade, audit deletion, policy enabling
or retry is part of rollback. Full sports operation still needs separately approved
worker supervision and write acceptance; current no-worker/no-email instructions
remain in effect.

Current next step: prepare the exact prospective MySQL/HTTP acceptance runner
without applying this review patch. Ask before test fixtures/writes or activation.

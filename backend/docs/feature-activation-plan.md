# Feature-activation readiness review and plan

Review date: 15 December 2026. Decision: **database prerequisites pass; do not
activate features yet**. This review created no database records, changed no API
startup/gate, ran no workers and sent no emails. Both stored policy switches remain
false. No migration is proposed. Evidence:
[read-only application review](feature-activation-readiness.json).

## Current evidence

| Area | Finding |
| --- | --- |
| Schema | f80801000001, 31 tables, verified model/type parity. |
| Staff | Existing active verified Administrator and Coordinator; previous actual-route read-only login/JWT/profile acceptance passed. |
| Catalog | Five active sports and eight formats; existing catalog checks passed. |
| University settings | ID 1, version 1, KLE TECHNOLOGICAL UNIVERSITY; registration=false and lobby creation=false; one SETTINGS_INITIALIZED audit. |
| Legacy reconciliation | Zero games, participation, game penalties or restriction states at inspection time. No historical values need invention/backfill. |
| Source guards | RestrictionService, AttendanceService and AdministrationService each still raise unconditionally. Their source hashes are in the read-only report. |
| Startup integration | Dormant readiness inspector exists but API startup does not call it. |
| Timetable/notifications | No slot, notification or delivery rows. No background worker has run on the application. |
| Email | Local console mode valid. No SMTP is required for this demo; public email verification remains separate. |

The dormant prerequisite inspector returned ready=true and no blocker codes under
a server-enforced read-only transaction. That is evidence only, not authorization
or a complete operating guarantee. It checks at least one usable format and core
legacy blockers; it does not prove a complete API route inventory, worker uptime,
browser behavior, restore freshness or all historical readiness invariants. Those
remain explicit acceptance items. Repeat inspection if data/source changes.

Historical evidence includes the 561 isolated/147 MySQL/99 frontend combined run,
the later staff/catalog and campus-settings eight-case suites, read-only staff auth
acceptance and recovery/migration rehearsal. These do not certify the as-yet
unimplemented activation/startup patch. Current readiness review made no MySQL
fixture writes or regression rerun.

## Concrete findings that must shape the patch

1. **Startup is not fail-closed on deployed schema/readiness.** `app/main.py`
   currently creates routes without the dormant prerequisite inspection. A passing
   standalone report must not be substituted for per-process startup validation.
2. **Paused values are stored, not yet the active registration/creation policy.**
   UniversityPolicyService explicitly preserves pre-rollout behavior when it sees
   AdminActivationPending. While that gate remains unchanged, the settings row
   alone does not guarantee paused registration. Creation is separately blocked
   by the restriction gate. The transition must begin enforcing the existing false
   values without changing them or treating a startup/storage failure as Pending.
3. **The three guards are not an exhaustive write boundary.** Restriction-summary
   GET `/restrictions/me` can initialize/expire restriction state and stage notices.
   Waiver routes call restriction transactions without require_activation, and
   notification read/unread routes already mutate scoped rows. Slot-window reads
   can generate timetable data. Inspect leave/cancel/ownership maintenance and
   lazy lifecycle paths too. Do not claim all writes are currently behind three
   methods or use browser GET requests as read-only evidence.
4. **Transaction boundaries must be preserved.** AdministrationService.execute
   calls its guard before `with db.begin()`. A database SELECT in that guard would
   implicitly open a transaction and break commands. Participation deliberately
   discards the auth snapshot before policy/user/game locks. Startup checks need a
   separate read-only connection, not a request session. Existing settings->users
   ->games/slots lock order, current authority and claim retries stay intact.
5. **Worker-free inspection is not a full sports launch.** Request-time maintenance
   covers some lifecycle transitions, but scheduled readiness, expiry, reminders
   and unattended recovery need the worker. With the current no-worker instruction,
   unpausing game creation or claiming unattended operation is out of scope. No
   console-delivery option may be used as an email off-switch: it writes SENT jobs.

These are source/operational blockers to the activation plan, not missing database
migrations. No table, model, historical record or policy value needs changing to
prepare the proposed source design.

## Proposed source design — not applied

Prepare a separately reviewable patch without changing the current runtime's
gate decisions while it is being developed. Keep new readiness/capability code
dormant until the exact application activation patch is approved.

| Component | Proposed responsibility |
| --- | --- |
| `app/main.py` lifespan | Before serving requests, open a dedicated server-enforced read-only MySQL connection, validate schema and prerequisites, close/rollback it, then install only the source-approved capability evidence for that process/engine. On failure, refuse activated startup. No migrations, seeds, timetable generation or SMTP. |
| Readiness module | Separate database evidence from approval. Evidence is immutable and bound to the exact configured engine/process; another engine, process, app factory or reload cannot inherit it. Revalidate on each worker process's API startup, not only module import. No user-provided global readiness flag. |
| Source capability definition | Explicit source-reviewed capabilities, initially all closed while preparing. No environment/frontend/public endpoint or campus policy switch can authorize activation. Route payloads cannot write readiness state. |
| Three service guards | After approval, consult the exact engine's installed readiness/capability state without SQL or transaction changes; retain existing service-specific unavailable exceptions. Never replace the guard with `pass` or unconditional success. |
| University policy | An active readiness failure is AdminUnavailable, not AdminActivationPending; never fall back to pre-rollout registration on an active failure. Valid active policy reads existing singleton switches with its current shared locking discipline; both stay false. |
| Additional write/maintenance paths | Inventory and check capability/readiness before the first mutation/locking query on each uncovered path. Keep public read-only paths available only where proven read-only. No implicit state/slot initialization in a readiness check. |
| Existing business rules | Retain per-operation role/verification checks, five-point/72-hour rules, waiver audit, private attendance/dispute scope, ten-minute claims, two-game quota, schedule conflict checks, idempotency, ownership/creator separation and immutable history. |

Readiness evidence does not freeze users/settings as authoritative for future
commands: current roles and switches remain transactionally checked. Revoked staff
credentials must not remain authorized because startup once saw a staff account.
Define loss-of-readiness behavior for restart/missing schema explicitly; do not add
unbounded schema reflection per request. The patch must not store a ready marker
in the database or reuse the settings singleton as a gate bypass.

Minimum intended files: dormant readiness/capability module, API lifespan,
service guards and the audited additional route/service call sites, plus
activation-specific tests. No Alembic or model change is needed. Source changes
that actually change runtime gate behavior require explicit activation approval,
not merely approval to prepare helpers or a patch artifact.

## Staged execution and approval checkpoints

### A. Prepare dormant source and an exact activation patch

Prepare startup validation, engine/process isolation and complete route inventory,
plus a reviewable capability diff. All current guards and switches stay unchanged
in the working application during preparation. Run offline tests without database
setup. Present the concrete diff and exact endpoint capabilities for approval.
No database write, activation, server restart or worker operation is included.

### B. Dedicated test acceptance — ask before writes

Prepare a runner that permits only exclusively available unisport_ai_test, blocks
application endpoints/DDL/SMTP and tests the actual prospective lifespan/guards,
not monkeypatches making guards return success. Select/collect exact tests first.
Obtain explicit fixture-write, action-write and scoped-cleanup approval before run.

Required coverage:

- Startup accepts final populated prerequisites but rejects stale/missing tables,
  model mismatch, missing/inactive/unverified staff, absent settings/catalog and
  unresolved historical metadata. Failure must not seed or migrate anything.
- Independent engines/app instances, concurrent startup and process reload cannot
  share readiness accidentally. A bypass request/environment value is ineffective.
- Guards preserve fresh transactions; a real admin command does not fail because
  guard checks opened a transaction. Authority changes still take effect.
- Both false settings reject registration/creation before hashing/token delivery,
  timetable generation or other side effects. Prove no fallback on active failure.
- Guarded writes and previously uncovered restriction/waiver/notification/slot/
  lifecycle paths behave consistently. Test every route that can mutate state,
  including GET paths, and count resulting rows rather than assuming reads are safe.
- Valid joins, leaves/recovery, waitlist/ownership claims, penalties/waivers,
  attendance/cases and admin operations retain current rules and concurrency
  guarantees in isolated active-capability tests with approved test fixtures.
- Real staff JWT roles, Student denials, privacy boundaries, replay/error paths,
  503 mappings and no automatic frontend retries remain correct.
- Full relevant source regression and build pass for the actual patch. Test
  cleanup restores schema/count baselines without schema resets/history changes.

No count or passing result is invented for this future selection. The existing
85 offline checks are historical prerequisite evidence, not the new suite. DDL
catalog tests remain excluded unless separately approved. The test scope must
list settings, users, catalog, tokens/rate buckets, timetable/game/participation,
case/penalty/audit/notification rows as needed; no blanket application writes.

### C. Application activation while both switches remain false

After B passes, request explicit approval for the exact capability diff and
controlled API stop/restart. Refresh a private backup with owner authorization,
because the earlier backup predates staff verification and settings initialization.
The successful old restore rehearsal remains useful, but that backup is not a
current recovery point. Confirm external writers are stopped; record source hashes
and before-state evidence. No backup export or API restart was performed here.

Prioritize policy enforcement and administrator inspection in a scoped rollout.
An approved capability plan must distinguish settings/audit inspection from opening
all administrator mutations: they currently share one service gate. Do not claim
read-only admin activation if the patch also permits role/settings commands.
Specify exactly which mutations become callable, even if none are exercised during
deployment. Administrator policy edits must not silently turn either switch on.

Preserve registration=false and creation=false throughout deployment. Activation
approval does not authorize new application fixtures, restriction-state creation,
slot generation, mark-read, audit/role/policy edits or other live write tests.
Approve those separately if needed. Use only proven read-only smoke checks under
a read-only connection guard. On any failure keep/reclose the affected capability.

### D. Worker operations — expressly deferred

Permanent supervision, successful-pass monitoring, restart/stop acceptance and an
approved notification bridge cutoff are required before time-driven sports launch.
Transport-disabled worker still writes slots/lifecycle/notification facts and needs
separate explicit approval. The current no-worker instruction remains binding;
this review does not install a task/service, create a monitoring automation, start
a loop or request delivery. No worker is run merely because startup is ready.

### E. Activated browser/end-to-end acceptance and later unpause

First test on the approved test target using the actual prospective deployment
with both switches paused; distinguish desktop/mobile emulation from real devices.
Any test scenario temporarily enabling creation must do so only on test fixtures
under explicit approval, not application settings. Maintain Liquid Glass, accessible
focus/reduced motion, JWT/session/logout and role/privacy behavior.

Application browser reads can trigger GET maintenance; list and approve any writes
first. Unpausing either live switch is a later explicit audited policy change,
requiring worker readiness and acceptance. With no-worker operation and both live
switches false, full sports availability is intentionally not claimed.

## Rollback and stop conditions

Stop on source/hash/revision drift, non-paused settings, incomplete backup,
unavailable prerequisites, unauthorized mutation, failed privacy/race checks or
cleanup mismatch. Do not apply migrations or edit historical rows to make a check
pass. Do not automatically set policy flags, delete audits or regenerate request IDs.

Rollback is source/capability rollback with a controlled API restart, preserving
all schema and data. Reclosing the original administrator gate alone restores its
pre-rollout policy fallback and might stop enforcing stored paused registration;
therefore a maintenance admission block must cover registration/creation during
rollback. Do not recommend blind reversion while publicly serving auth traffic.
Design and test this maintenance boundary in the source patch before deployment.

Keep both stored switches false, retain all new audit/history and prefer forward
fixes. Database restore is separately approved and may lose post-backup records;
no automatic downgrade/reset/restore is a rollback step here. Diagnose a partial
activation using safe logs and read-only evidence before any new write scope.

## Current decision and next step

Database prerequisites are clear. Remaining blockers are the unimplemented,
unaccepted startup/capability/route-coverage patch, a current backup for deployment,
and worker/browser operations for full availability. No activation is approved by
this report. The next step is preparing the dormant startup-readiness and scoped
activation patch for review, with existing gates and policy values unchanged.
Ask before any test/application database writes, API activation or worker action.

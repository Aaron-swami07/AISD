# Activation and first setup — prepared, not activated

Initializer update: the first staff/catalog writer is now prepared in source,
with offline preview as the default and separate private application/test ID
batches. All 34 combined offline checks passed. No database connection or write
occurred. The apply path remains unexecuted and needs approved MySQL acceptance
before application provisioning. Settings and verification are separate phases.
See [the initializer review](staff-catalog-initializer-review.md).

Owner-input update: campus and both staff identities are saved privately. The
owner requested both initial policy switches paused, so both are false in the
private proposal. The five-sport/eight-format starter catalog was explicitly
approved on 15 December 2026. The private review receipt now records OWNER_APPROVED
and the unchanged catalog digest; database writes and activation remain unapproved.
Full proposal validation passed. No account or database record was created or
changed. See [the approved catalog](starter-sports-catalog.md).
Staff personal details are not copied into this shared document. Older
input-pending notes below describe the original scope.

Preparation date: 15 December 2026. The application migration is already complete
at `f80801000001`. This step made no database connections or writes, ran no
migrations, changed no runtime gate, started no API/worker and sent no email.
Liquid Glass and the existing frontend remain unchanged.

## Prepared source and evidence

- [Setup proposal validator](../ops/setup_plan.py): file validation and redacted
  preview only. It has no apply mode, database imports, password input or writer.
- [Incomplete example](../ops/initial-setup.example.json): deliberately invalid
  until the owner supplies real campus/staff/catalog choices. It is not seed data.
- [Dormant readiness inspector](../app/services/activation_readiness.py): checks
  final schema, verified staff, initialized settings, active catalog and legacy
  review blockers using SELECT statements on a server-enforced read-only MySQL
  session. Storage/schema errors propagate; no activation state is changed.
- [Offline safety checks](../ops/test_activation_preparation.py): all 15 passed
  with socket connections blocked. No pytest fixtures, SQLite setup, MySQL tests
  or acceptance fixtures ran. Existing source guards and API startup are unchanged.

The inspector is not wired into the API, worker or current guards. A `ready`
result is evidence, never owner approval or a mechanism to activate a feature.
Its injectable schema validator exists for offline checks; runtime integration
must use the real schema validator and final MySQL connection.

## Owner choices needed

Supply the campus display name and announcement (which may be empty), a distinct
Administrator name/email and Sports Coordinator name/email, and the intended sport
catalog. Each sport needs a name, INDOOR/OUTDOOR category and at least one format;
each format needs a name and minimum/maximum **total players**, not players per
team. No sport list or capacity is invented from a UI illustration. Staff emails
must satisfy the configured university-domain policy at provisioning time.

The proposed initial switches are both false: registration and lobby creation
stay paused until the activated acceptance scenario passes. These are proposals,
not changes to current registration behavior; current gates remain intact. The
owner's explicit policy selection takes precedence over the example values.

Do not send passwords in chat or put them in the proposal. Later staff creation
must prompt locally with hidden input, enforce existing password validation plus
the reviewed staff-secret policy, and use existing Argon2id hashing. No default
passwords or changes to existing users are allowed.

Filled proposals contain private staff details and belong in an access-restricted,
Git-ignored `.local-ops/setup` directory. Do not commit filled files or include
them in shared reports. The example is safe to commit because it is empty.

Example proposal entries (documentation only; never automatically inserted):

```json
{"full_name":"Owner-supplied name","email":"owner-supplied university email","role":"ADMINISTRATOR"}
```

```json
{"name":"Owner-supplied sport","category":"INDOOR","formats":[{"name":"Owner-supplied format","min_players":2,"max_players":4}]}
```

Those capacity numbers illustrate syntax, not an approved format. The second
staff entry uses role `SPORTS_COORDINATOR`. The full file follows the example
structure and includes a nonblank reason. Validate a private proposal from backend:

```powershell
.\.venv\Scripts\python.exe -B -m ops.setup_plan --plan .local-ops\setup\proposal.json
```

The preview reports counts, switches and a proposal SHA-256, not staff emails or
names. A digest binds the later approval to the exact normalized proposal. Preview
validation is not a database collision check or proof of identity. Invalid errors
omit raw input values. Password fields, existing-user IDs, verification overrides,
Student roles, venue fields, unexpected fields, duplicate/colliding names and
coerced capacity/policy values are rejected. MySQL collation/existing-record
conflicts still need a target-database check before the approved writer runs.

## Provisioning sequence to implement after proposal review

The first staff/catalog writer is implemented for review but has not been
executed. Its concrete scope and limitations are in the initializer review above.
Verification, settings initialization and activation below remain separate pending
implementation/approval stages; no apply permission is implied by this source.

1. Recheck final schema and existing records read-only. Inspect proposal collisions
   by email and catalog names without exposing record details. Refuse to edit,
   promote, merge or overwrite an existing account/catalog entry. In particular,
   preserve the original Student, its password, verification state and history.
2. With explicit approval, create only the proposed new staff accounts, initially
   **unverified**, and the approved sports/formats. Hash local staff passwords;
   never persist plaintext secrets or use `is_email_verified=True` to bootstrap
   login. Assign stable batch/record identifiers before transaction execution,
   record the owner-approved plan digest and private provisioning receipt, and
   reconcile committed identifiers on retries rather than duplicating accounts.
3. With approval for verification-token/rate-limit writes, use existing resend and
   verify services in console mode for these accounts. Those services are not
   Student-role-only; normal active/unverified/token checks remain. Verify the
   returned token locally, never print it in an acceptance report, and test normal
   password/JWT/profile behavior. Unverified staff must receive the existing login
   denial. No email send is needed or authorized by this plan.
4. Authenticate the verified Administrator with the existing authentication rules.
   Under separately approved settings/audit writes, initialize singleton ID 1,
   version 1, the chosen campus fields and approved switches. Produce the real
   `SETTINGS_INITIALIZED` administrative audit using a stable request UUID and
   genuine actor/reason/time. All campus and audit writes must be atomic.
5. Validate readiness read-only, prepare the separately reviewed activation patch,
   run approved MySQL/API/browser acceptance, then obtain application activation
   approval. Permanent worker operation remains a later approval scope.

Initial staff/catalog creation has no dedicated action in the existing immutable
administrative audit schema. Do not invent an event type, claim a verified admin
created the first account, or fabricate retrospective audit records. Preserve
owner authorization and factual creation receipts privately. If university policy
requires dedicated database bootstrap/catalog audit events, propose a new schema
change separately; no such migration is approved or needed for the current preview.

The required legacy `sports.venue_description` field remains in the protected
existing schema. The proposed new records use an empty string for this field,
meaning no venue supplied. Do not invent locations, add venue controls to the
frontend, rewrite legacy locations or remove a database column.

## Activation patch design — requires separate approval

Do not replace guard exceptions with unconditional success or add an environment,
settings, browser or public API switch that bypasses them. The proposed patch is
source-controlled and changes the three guard call sites only after approval.

Startup must use a dedicated read-only connection to validate exact schema/model
parity, verified staff, initialized settings, a usable active catalog and unresolved
legacy blockers. Close/rollback that connection before serving requests. Startup
failure must prevent activation; the current production code does not yet perform
this initialization-readiness check.

The approved startup could publish a private immutable readiness result keyed to
the configured engine to the activated service factories. Guards would check that
approved startup state **without executing SQL**. No external caller can set it.
Do not implement a global environment flag or treat failed inspection as ready.
Keep per-operation current user authority, restriction checks, policy row locks,
claims, quotas, overlap checks, transactions and idempotency unchanged.

This transaction boundary matters: `AdministrationService.execute` calls its guard
before `with db.begin()`. Querying on that session inside the guard would implicitly
start a transaction and break the command. Participation also deliberately drops
the authentication snapshot before locks. Startup inspection must not reuse a
request session or consume an administrator command's transaction.

Settings must exist before administrator-policy activation because the active
policy fails closed if they are missing. Provisioning is an explicitly authorized
offline operation, not a temporary monkeypatch of the API gates. If reusable
administrator transaction code is extracted for initialization, retain verified
actor checks, existing settings/user lock order, exact audit semantics, request
idempotency and conflict behavior. The CLI must have no activation authority.

Before approving the source patch, review its startup-state lifecycle across API
reloads, multiple processes and test factories. Evidence is revalidated per process
startup; it is not a durable substitute for current transaction policy checks.
Operational readiness and dependency outages must fail closed. No code patch is
applied to the existing guards/startup by this preparation.

## MySQL and HTTP acceptance proposal — not run

Use exclusively available `unisport_ai_test` only after explicit fixture-write and
cleanup approval. No migrations or schema changes are required by this proposal.
The test runner must reject any other database connection and block SMTP.

Required scenarios:

- Final schema mismatch, missing/inactive/unverified staff, missing settings,
  absent active formats and unresolved legacy data block readiness without writes.
- Valid paused settings allow administrator readiness; registration/creation
  remain paused after activation and no public field or role bypass activates APIs.
- Newly provisioned unverified staff cannot log in. Console verification, normal
  password hashing, login/JWT/role-profile checks work without marking verification
  complete by direct fixture mutation in the provisioning acceptance path.
- Duplicate staff email/name-collation conflicts, existing Student collisions,
  catalog conflicts and mismatched batch/request IDs fail without overwriting data.
- Simultaneous initialization commits exactly one settings singleton and audit;
  conflicting proposals cannot partially create users/catalog/settings or duplicate
  immutable audit facts. Simulate failures before commit and after committed receipt
  publication, and verify retry reconciliation.
- Administrator commands still open a fresh transaction after their activated
  guard. Current authority changes, paused-policy races, two-game ownership limits,
  claim/Undo Leave restrictions, attendance privacy and last-admin protections hold.
- Source factories never inherit another database's readiness state; API reloads
  and restart rejection cannot accidentally preserve a ready global state.
- Scoped cleanup preserves original records/schema and removes only test-owned
  account, token, rate-limit, catalog, settings, audit and action fixtures. Existing
  immutable-model guards must not be weakened for cleanup; use the established
  approved test-only teardown pattern.

Approval must enumerate fixtures, verification/token/rate-limit writes, role and
settings/audit writes, action/notification rows, any timetable generation, scoped
cleanup and exclusive test availability. No write approval is requested until the
concrete writer/activation patch and acceptance runner are ready for review.

## Current next input

Owner campus/staff/catalog choices and initial switch choices are pending. Leave
the example incomplete rather than invent identities or format limits. After those
choices, finalize a private proposal and its redacted preview/digest, then prepare
the writer and activation patch for review while gates remain closed. Ask again
before executing any MySQL test, provisioning write, migration or activation.

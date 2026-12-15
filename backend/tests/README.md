# Backend Tests

The current final-schema selection is documented in
[the final regression plan](../docs/final-regression-plan.md): 561 isolated and
147 MySQL tests, all passed with owner approval and zero skips/errors/failures.
All 31 schema/count baselines were restored at f80801000001. It excludes four catalog schema-change tests,
requires exact f80801000001 schema/model parity and separate owner approval for
all fixture writes. Use tests/run_final_regression.py --collect-only or
--preflight-only for read-only preparation. Do not use the historical broad
commands below to bypass the approval or target guards. Production gates remain
closed; future runs still require owner approval for fixture writes.

## Running unit and API tests

From `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Unit and FastAPI route tests use dependency overrides and mocks so they never modify or drop the development database (`unisport_ai`).

## Running MySQL integration tests

Integration tests marked with `@pytest.mark.integration` require an explicitly configured **separate disposable MySQL test database**. They are skipped unless all database connection `TEST_DB_*` variables are set. The database name must start with `test_` or end with `_test`, and must not match `DB_NAME` or `unisport_ai`. Test connection settings never fall back to the application's database host, user, or password.

The Sports Catalog migration integration tests create and remove only the `sports` and `game_formats` tables. They also require the explicit opt-in `TEST_DB_ALLOW_SCHEMA_CHANGES=YES`; they abort if either table already exists. Use an empty, disposable test schema.

Successful game-creation concurrency tests require an already migrated disposable MySQL schema, but are skipped while the Milestone 5 restriction gate keeps creation disabled. They do not run DDL or migrations. The enabled fail-closed test only verifies rejection and absence of writes; it does not exercise the user-row lock, active-owned-game limit, or successful creation transaction.

Game cancellation concurrency integration tests also require that disposable schema to be at the current game/penalty-ledger revision. They use separate sessions to race cancellation and creation, perform no DDL or migrations, and clean up only fixture rows identified by generated UUIDs. Do not treat SQLite tests as proof of MySQL lock ordering, deadlock avoidance, or rollback behavior.

The fixed-slot reservation and generation concurrency tests also require the explicitly configured disposable MySQL database to already be migrated through the current Alembic head. They do not run migrations. They use InnoDB sessions to race duplicate five-day generation and reservation of the same slot; the slot generation test leaves any generated rolling-window rows in the disposable test catalog, and the reservation test removes only its UUID-scoped fixture rows. Do not claim these concurrency tests passed until they have run against MySQL.

The extended-reservation, booking-versus-single-slot Coordinator cancellation, whole-date Coordinator cancellation versus creator game cancellation, concurrent fail-closed creation, and second-reservation rollback scenarios are also in `tests/test_game_slots_mysql.py`. Run them only against the same already-migrated disposable MySQL database, for example:

```powershell
.\.venv\Scripts\python.exe -m pytest -m integration tests/test_game_slots_mysql.py
```

Set `TEST_DB_NAME`, `TEST_DB_HOST`, `TEST_DB_PORT`, `TEST_DB_USER`, and `TEST_DB_PASSWORD` explicitly. The name must start with `test_` or end with `_test`, and must differ from the configured `DB_NAME` and `unisport_ai`. The fixture never falls back to application connection settings and the integration tests do not run DDL or migrations. Do not execute this command against a development, production, or shared application database.

Successful complete game creation remains unavailable because `GameService.create` deliberately fails closed until Milestone 5 restriction integration. The concurrent-create MySQL test verifies only concurrent rejection and absence of partial records; it does not prove the future successful-creation transaction or slot-arbitration race. A successful full-creation MySQL concurrency test is a mandatory acceptance requirement after the restriction service and successful creation transaction are implemented. Do not bypass the gate to run it early.

MySQL tests that require successful game creation, including the active-owned-game limit race and creator-cancellation-versus-creation race in `tests/test_games_mysql.py`, are explicitly skipped while the gate is active. The fail-closed concurrent-create scenario in `tests/test_game_slots_mysql.py` remains enabled and tests only rejection/no writes.

The second-slot rollback integration scenario injects a failure on staging the second reservation through `SlotService.reserve_for_game` and verifies rollback using an independent MySQL session. Because the current game-creation service is gated, it does not exercise a successful `GameService.create` transaction end-to-end.

Slot lock acquisition is implemented as an unlocked metadata lookup followed by one primary-key `SELECT ... FOR UPDATE` per slot in campus-date, start-time, UUID order. Affected game rows in date cancellation are discovered without locks and then locked one at a time by primary key. Active reservation rows are then locked one at a time by their unique `active_slot_id`, following the chronological slot sequence. Date-window generation uses a separate same-engine session and commits/closes before the cancellation request takes user/game/slot/reservation locks. The cancellation route owns the atomic cancellation commit/rollback; lower-level SlotService methods do not commit caller transactions. This avoids relying on a multi-row `ORDER BY ... FOR UPDATE` to dictate InnoDB's physical lock order, but actual MySQL deadlock and lock behavior still requires the integration scenarios above.

Concurrency tests accept only expected unavailable-slot outcomes or MySQL duplicate-key error 1062 where a uniqueness race is an explicit alternative. MySQL deadlock 1213, lock-wait timeout 1205, and all other database errors fail the test. The date-versus-game cancellation scenario asserts that exactly one cancellation wins and verifies game state, cancellation event, penalty outcome, and released reservation state from an independent session. Its two-party `Barrier` aligns operation start but does not prove that one transaction actually waits on a contested row lock; the test validates race outcomes and final consistency, not deterministic lock overlap.

Game creation and joining both fail closed with HTTP 503 until the Milestone 5 authoritative penalty restriction service is integrated. The SQLite API regression tests verify neither operation writes a game, participant, event, or active slot reservation while this gate is unavailable. Do not enable either operation using a guessed restriction field or penalty-balance calculation.

`tests/test_games_api.py` uses a per-test temporary file-backed SQLite database with `QueuePool`. This gives concurrently open request, operation, and generation Sessions separate DBAPI connections; the earlier in-memory `StaticPool` arrangement could reuse one physical connection across those Sessions. The SQLite API tests remain isolated and do not contact the application database. SQLite does not reproduce InnoDB row-locking, gap-locking, deadlock, or lock-wait behavior, so these tests do not establish MySQL concurrency safety.

API tests that require successful game creation are marked skipped while this gate is active; their assertions remain for re-enablement after restriction integration. Before Milestone 5 enables creation or joining, review `GameRepository.lock_active_owned_games()` and `confirmed_participant_games_for_update()`: their ordered multi-row `FOR UPDATE` queries must be changed to deterministic individual primary-key lock acquisition or their MySQL lock-order behavior must be verified under the intended concurrency scenarios. Do not bypass the restriction gate to test those paths early.

Required/opt-in test environment variables:

- `TEST_DB_NAME` (required; use a dedicated database name starting `test_` or ending `_test`)
- `TEST_DB_HOST` (required; no fallback to `DB_HOST`)
- `TEST_DB_PORT` (required; no fallback to `DB_PORT`)
- `TEST_DB_USER` (required; no fallback to `DB_USER`)
- `TEST_DB_PASSWORD` (required; no fallback to `DB_PASSWORD`)
- `TEST_DB_ALLOW_SCHEMA_CHANGES=YES` (required only for catalog migration/constraint integration tests)


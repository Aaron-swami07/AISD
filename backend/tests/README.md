# Backend Tests

## Running unit and API tests

From `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Unit and FastAPI route tests use dependency overrides and mocks so they never modify or drop the development database (`unisport_ai`).

## Running MySQL integration tests

Integration tests marked with `@pytest.mark.integration` require an explicitly configured **separate disposable MySQL test database**. They are skipped unless all database connection `TEST_DB_*` variables are set. The database name must start with `test_` or end with `_test`, and must not match `DB_NAME` or `unisport_ai`. Test connection settings never fall back to the application's database host, user, or password.

The Sports Catalog migration integration tests create and remove only the `sports` and `game_formats` tables. They also require the explicit opt-in `TEST_DB_ALLOW_SCHEMA_CHANGES=YES`; they abort if either table already exists. Use an empty, disposable test schema.

The game-creation concurrency integration test requires an already migrated disposable MySQL schema containing the current game tables. It does not run DDL or migrations; it inserts uniquely identified fixture rows and removes only those rows. It exercises the InnoDB user-row lock and current locking read. SQLite tests do not verify this concurrency behavior. Before ownership transfer is implemented, add a separate current-owner representation and update the lock protocol.

Game cancellation concurrency integration tests also require that disposable schema to be at the current game/penalty-ledger revision. They use separate sessions to race cancellation and creation, perform no DDL or migrations, and clean up only fixture rows identified by generated UUIDs. Do not treat SQLite tests as proof of MySQL lock ordering, deadlock avoidance, or rollback behavior.

Required/opt-in test environment variables:

- `TEST_DB_NAME` (required; use a dedicated database name starting `test_` or ending `_test`)
- `TEST_DB_HOST` (required; no fallback to `DB_HOST`)
- `TEST_DB_PORT` (required; no fallback to `DB_PORT`)
- `TEST_DB_USER` (required; no fallback to `DB_USER`)
- `TEST_DB_PASSWORD` (required; no fallback to `DB_PASSWORD`)
- `TEST_DB_ALLOW_SCHEMA_CHANGES=YES` (required only for catalog migration/constraint integration tests)


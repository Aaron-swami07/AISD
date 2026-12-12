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

Required/opt-in test environment variables:

- `TEST_DB_NAME` (required; use a dedicated database name starting `test_` or ending `_test`)
- `TEST_DB_HOST` (required; no fallback to `DB_HOST`)
- `TEST_DB_PORT` (required; no fallback to `DB_PORT`)
- `TEST_DB_USER` (required; no fallback to `DB_USER`)
- `TEST_DB_PASSWORD` (required; no fallback to `DB_PASSWORD`)
- `TEST_DB_ALLOW_SCHEMA_CHANGES=YES` (required only for catalog migration/constraint integration tests)


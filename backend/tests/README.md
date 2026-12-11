# Backend Tests

## Running unit and API tests

From `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Unit and FastAPI route tests use dependency overrides and mocks so they never modify or drop the development database (`unisport_ai`).

## Running MySQL integration tests

Integration tests marked with `@pytest.mark.integration` require an explicitly configured **separate** test database. They are skipped automatically unless `TEST_DB_NAME` is set to a database name other than the development database (`unisport_ai`).

Optional environment variables:

- `TEST_DB_NAME` (required to run integration tests; must not equal `DB_NAME` / `unisport_ai`)
- `TEST_DB_HOST` (defaults to `DB_HOST`)
- `TEST_DB_PORT` (defaults to `DB_PORT`)
- `TEST_DB_USER` (defaults to `DB_USER`)
- `TEST_DB_PASSWORD` (defaults to `DB_PASSWORD`)


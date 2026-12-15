# Staff/catalog initializer MySQL acceptance — passed

With explicit owner approval and exclusive `unisport_ai_test` availability, all
eight MySQL cases passed on 15 December 2026: zero errors, failures or skips.
See [the actual result](initializer-mysql-acceptance-result.json). Temporary
staff/Student/catalog fixtures, role/conflict changes, flush/publication failures,
concurrent connections and scoped cleanup ran within the approved test scope.
No application-database access, schema change, migration, email or activation
occurred. No actual application staff or catalog rows were provisioned.

Each case and the final runner check restored all 31 schema definitions and row
counts. A separate read-only post-run preflight confirmed `f80801000001`, 31
model-consistent tables and zero non-version rows. All test-owned private batch,
receipt and pending files were removed. The owner's application/test planning
batches remain intact. Both initial policy flags remain false in the private
proposal and all three source deployment gates still raise.

This supersedes preparation-only/not-run statements retained below. The approved
suite exercised the actual initializer's test-target apply path, including real
MySQL rollback and advisory-lock admission behavior. It did not test console
verification, JWT issuance for verified staff, campus-settings initialization,
HTTP/browser activation or an abrupt process kill; those remain separate scopes.
Future test writes require fresh authorization, not reuse of environment opt-ins.

## Source and completed preparation

- [Guarded runner](../ops/run_initializer_acceptance.py).
- [Eight MySQL cases](../ops/initializer_mysql_cases.py).
- [Runner offline safety checks](../ops/test_initializer_acceptance_runner.py).

All 37 offline checks passed (19 initializer, 15 earlier preparation, three runner
safety checks), with network blocked in the relevant tests. Offline collection
found exactly eight MySQL cases without connecting or executing fixtures.

The runner's own read-only preflight passed on the exact configured
`unisport_ai_test`: revision `f80801000001`, 31 tables, zero non-version rows and
no model/type drift. The preflight used a server-enforced read-only session.
Actual connection credentials and raw grants were not printed. No MySQL case
has run, and these results do not establish real transaction/race correctness.

## Eight prepared tests

| Case | Evidence sought |
| --- | --- |
| 01 | Real initializer inserts exactly two unverified staff/five sports/eight formats, Argon2id verification works, unverified login is denied, original Student fixture is unchanged. |
| 02 | Existing Student email and accent-variant existing catalog conflicts cause no overwrite/promotion/merge. |
| 03 | Injected errors after parent flush and format flush roll back all batch inserts. |
| 04 | Receipt publication failure after commit leaves exactly one complete batch; retry performs no inserts or password prompts and fabricates no creation receipt. |
| 05 | Partial batch records or a changed owned role cause rejection without repair/overwrite. |
| 06 | One initializer holds its real MySQL advisory lock while another competes; exactly one batch commits. |
| 07 | A competing Student creation using a planned staff email between preflight and write is preserved; initializer's fresh collision check rejects without partial creation. |
| 08 | Wrong target, enabled initial policy, noninteractive secret input and out-of-scope UPDATE fail closed without batch inserts. |

These are eight top-level tests with some internal failure/conflict variants, not
a claim of eight distinct fixture transactions. Future successful evidence will
state actual execution and cleanup results. Passwords are random test-only values
kept in memory; hidden input is mocked only in this test process. Test emails use
UUID-suffixed local parts on the configured university domain. Real staff identities
and application batch manifests are not used as fixtures.

## Execution and cleanup boundaries

The suite requires an exclusively available, empty business-data test baseline.
It never clears a nonempty database to make that requirement true. A global engine
connection guard rejects every endpoint/database except the exact configured
test target, and cross-application SQL/schema switching is blocked. SQL DDL is
blocked; SMTP constructors are blocked. The source service activation gates are
not replaced, monkeypatched or opened. No API server or worker is started.

Each case registers and tracks UUID-owned users, sports and formats before
inserting them. Cleanup deletes only those IDs in child-before-parent order.
No DELETE is issued against unrelated rows or an entire table. Private test-owned
batch/receipt/pending files are removed individually. After each case and the
suite, all 31 SHOW CREATE TABLE definitions and row counts must equal the original
baseline. Failure stops subsequent cases, while registered cleanup still runs.
Do not reset tables or rerun after a cleanup mismatch without diagnosing it.

Test results expose only case identifiers, exception types, counts and boundary
status. They do not print traceback inputs, SQL parameters, password values,
password hashes, tokens, email addresses or captured logs. A failed result is not
reported as a pass. The result JSON is written only by an approved actual run;
there is no fabricated execution report from preparation.

## Commands

From backend, safe collection and read-only preflight:

```powershell
.\.venv\Scripts\python.exe -B -m ops.run_initializer_acceptance --collect-only
.\.venv\Scripts\python.exe -B -m ops.run_initializer_acceptance --preflight-only
```

The following execution scope was approved for the completed run only. After fresh explicit owner
approval for the eight cases and exclusive test availability, the supervised
command sets these opt-ins only in the test process environment:

```text
INITIALIZER_MYSQL_WRITE_APPROVED=YES
INITIALIZER_TEST_DB_EXCLUSIVE=YES
python -B -m ops.run_initializer_acceptance --run
```

These opt-ins authorize no production feature or application write. They must
not be added to shared `.env` as a standing authorization. The runner checks them
before constructing any write-capable test setup. Preflight repeats before writes.

## Completed approval scope; future execution still requires approval

Approve the eight prepared MySQL tests on exclusively available
`unisport_ai_test`, including temporary staff/Student/catalog fixtures, password
hash creation, test-owned conflict and role-mutation writes, flush/publication
failure injection, concurrent connections, private batch/receipt files and scoped
cleanup. No application access/writes, migrations, schema changes, verification
tokens, university settings/audits, activation, timetable generation, workers or
external emails are included.

After successful MySQL acceptance and cleanup, application provisioning still
needs separate explicit approval and local staff password entry. Verification,
settings initialization and feature activation remain subsequent scopes.

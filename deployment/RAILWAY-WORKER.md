# Dormant Railway API and worker candidate

## Topology and behavior

One Railway replica/container runs `ops.railway_runtime`, the lifecycle worker and
one Uvicorn API process. All share the same Linux PID namespace, user and private
container filesystem. Existing endpoint-bound receipts, age limits, process checks,
schema inspection, source capability gates and transactional policy checks remain
unchanged. No shared receipt volume or remote-worker PID is used.

The candidate requires Linux and production settings with DEBUG=false. It acquires
exclusive runtime and endpoint locks, writes private 0700 state directories and
atomically publishes receipts. The API starts only after the first successful
worker heartbeat. Worker output is scanned in bounded memory and discarded rather
than exported to public logs. Only redacted fatal exception categories are printed.

On worker exit or a heartbeat timeout, readiness changes to BACKOFF and the worker
is terminated/reaped before another starts. Restart backoff is bounded, with five
retries; exhaustion exits the runtime so Railway can restart the container. Existing
readiness age/PID checks continue to stop new commitments during recovery. API exit
stops the runtime. SIGTERM/SIGINT revoke readiness first, then stop the API and worker
with graceful waits and forced termination fallback. No migration or initialization
command runs. Neither SMTP outbox delivery nor simulated SENT delivery is enabled.
API registration SMTP is separate and still uses existing production configuration.

## Prepared, not activated

`backend/Dockerfile.worker` is optional and **not** selected by the existing API
Dockerfile. Its default command prints a plan and exits without configuration
imports, database connections or child processes. It is not a healthy deployment
until activation is explicitly approved and configured.

After approval only, select this Dockerfile in Railway service build settings and
set the start command to:

```sh
python -B -m ops.railway_runtime --run --since APPROVED_TIMEZONE_AWARE_ISO_CUTOFF
```

Privately set `RAILWAY_RUNTIME_START_APPROVED=YES` alongside the existing production
environment variables. This flag authorizes this launcher only; it does not change
any API capability, policy switch, schema requirement or readiness check. Do not set
it now. Choose and record the bridge cutoff explicitly, and retain it across crash
restarts; do not replace it with an automatically generated current timestamp.

Use one replica, no autoscaling/sleep, `/health` startup check, a startup window long
enough for worker preflight/first scan, and at least 120 seconds termination grace
where supported. Verify the provider's termination behavior before rollout. Do not
mount persistent state at `.local-ops` or import Windows receipts/stop markers.
Use non-overlapping deployment handoff: drain and stop the old worker before the
new replica writes. Container-local locks do not prevent two separate deployments
from overlapping. Configure Railway rollout behavior explicitly and test it.

## Evidence and pending acceptance

See `RAILWAY-ACCEPTANCE.md` for the Windows-hosted Linux container validation
commands, test-only guard contract and twelve prepared MySQL/HTTP scenarios.

Nine offline unit checks pass on the local Windows interpreter. They use temporary
receipt files, mock child processes and block network connections. They exercise:
plan-only behavior; missing approval; cutoff/port validation; actual worker/API
command arguments; split heartbeat lines and bounded buffers; graceful/forced stop;
unchanged readiness acceptance/rejection; API failure cleanup; bounded worker crash
recovery without starting the API. No real lifecycle process or DB was used.

Docker is unavailable locally. The following remain required before activation:

1. Build the clean Linux image, verify the existing dependency pins install and
   non-root execution/permissions work. Run the offline tests under Linux too.
2. Perform a synthetic-process Linux acceptance without DB access: SIGTERM during
   startup/backoff, hard supervisor/container crash, stale receipts, lock conflicts,
   process reaping, pipe pressure and forced termination. Confirm resource limits.
3. Request approval for a dedicated `unisport_ai_test` HTTP/MySQL acceptance batch,
   including fixtures, real worker writes/restarts and scoped cleanup. Production
   configuration validation must not be weakened to run the test; inject a dedicated
   test endpoint/guard harness and prevent any application database connection.
4. Exercise actual create/join, readiness loss/recovery, policy pauses, simultaneous
   requests, waitlist/ownership/lifecycle and no duplicate notification effects.
5. Verify deployment handoff, monitoring and backup/restore readiness. `/health`
   indicates API health, not continuous worker health. Alert on missing/stale private
   readiness, runtime exits and repeated restarts without exposing logs or secrets.

Do not interpret these offline results as permission to access a database, run a
worker, send email, change gates/policy or activate a cloud deployment.

## Rollback

Stop the candidate and confirm its worker has exited before starting a previously
accepted runtime. Readiness revokes immediately on controlled shutdown and fails
closed on stale/dead processes after crashes. Preserve database history and the
approved bridge cutoff. No schema rollback or record deletion is needed for this
source-only preparation. Rolling back to the API-only Dockerfile deliberately
leaves new commitments gated until a healthy approved worker is available.

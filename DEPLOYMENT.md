# Vercel and Railway deployment preparation

Status: source preparation only. No deployment, database access, writes, migrations,
email sends, worker runs or policy/gate changes were performed.

## Important blockers

- **Worker topology:** `app/services/worker_readiness.py` verifies a local receipt
  and live supervisor/worker PIDs. A separate Railway worker container cannot pass
  this existing guard. Do not deploy separate API/worker services and assume lobby
  creation/joining works. Prepare a reviewed same-container supervisor (API plus
  existing supervised worker), including graceful shutdown, fresh receipts, crash
  recovery and HTTP acceptance, or separately approve a distributed readiness design.
  The supplied Dockerfile deliberately starts the API only. New commitments remain
  blocked without valid worker evidence. Do not bypass this check.
  A dormant same-container candidate is now prepared in `backend/Dockerfile.worker`
  and `backend/ops/railway_runtime.py`; see `deployment/RAILWAY-WORKER.md`.
  It has offline coverage but is not activated or Linux/MySQL accepted yet.
- **Database:** Railway cannot connect to MySQL on your PC through `localhost`.
  Decide on an approved reachable host or a backup/restore transfer of the existing
  MySQL 8.0 database, preserving identities and history. No empty replacement or
  automatic initialization. Any cloud provisioning, restore or migration needs
  owner approval. Do not expose local port 3306 publicly as a shortcut.
- **Email:** production settings reject console delivery. Configure a verified SMTP
  provider before production startup; Gmail is optional. Ask before acceptance sends
  or token/registration database writes. Do not disguise production as development.
- **Dependencies:** clean Linux container dependency installation still needs to be
  verified. Local tests do not establish Linux image compatibility or registry
  availability of the existing pinned versions. Do not silently change pins.

## Vercel

1. Choose the directory containing this file as project Root Directory (`unisport`
   if the Git repository root is AISD). Use the committed lockfile and Node 22.
2. `vercel.json` runs `npm ci`, validates routing and builds `dist/index.html`.
   Replace only `REPLACE_WITH_RAILWAY_DOMAIN` with the approved public API hostname.
   The placeholder intentionally fails the deployment build until configured.
3. `/api/:path*` proxies to the backend with the `/api` prefix preserved; other
   frontend paths load the HTML shell. `/verify-email` therefore supports direct
   links. Existing frontend clients keep their relative API paths.
4. No database, JWT or SMTP secrets belong in frontend variables or source.
   Keep preview deployments isolated from the live database/API; previews must not
   inherit a production API rewrite without explicit approval.

## Railway API (not full application activation)

1. Set service Root Directory to `unisport/backend` (or `backend` if unisport is
   the repository root). Build using `Dockerfile`, with no start-command override.
   The image listens on Railway's `PORT`, runs as a non-root user and excludes .env.
2. Configure service settings: healthcheck `/health`, one replica, restart on
   failure, no sleeping/serverless suspension for the eventual worker topology.
   Do not configure a pre-deploy migration/seed command.
3. Enter private variables using `deployment/railway.env.example` as a checklist.
   Retain the approved database name and MySQL version. No TEST_DB variables.
   Use a dedicated least-privilege account; do not supply a root connection.
4. Configure exact frontend origins, verification URL, strong JWT secret and SMTP.
   Forwarded headers are deliberately untrusted. Review proxy IP/rate limiting
   before public traffic; do not trust arbitrary forwarded client addresses.
5. Startup performs existing read-only schema/prerequisite checks. Ask before the
   first connection to a hosted or application database. A successful `/health`
   is not evidence of functioning workers or full end-to-end acceptance.

Railway dashboard settings are documented here rather than adding a legacy
railway.toml: current Railway documentation marks config-as-code deprecated.

## Approval and rollout sequence

1. Offline: validate frontend tests/build, Vercel rewrite and clean container build.
2. Prepare and review the worker topology patch; keep existing gates intact.
3. Obtain approval for cloud resources and the database location/transfer plan.
   Take a consistent backup and verify restore/recovery on an isolated target.
4. With read-only access approval, compare hosted schema, Alembic revision,
   constraints and historical-record consistency. Propose any required migration
   separately; never run migrations on startup or overwrite applied revisions.
5. Obtain approval for isolated hosted acceptance writes, worker runs and email
   sends. Test registration/verification/login, roles, creation/joining, waitlist,
   ownership, restrictions, attendance/cases and worker restart recovery.
6. Configure backup retention, restore drill, uptime/error/worker alerts and cost
   limits. Deploy immutable revisions and retain the previous known-good image.
7. Approve live policy/worker activation and final domains. Check desktop/mobile
   and deep links through Vercel. Roll back application revisions if needed; do
   not roll back by deleting records or resetting the database.

## Reference documentation

- https://vercel.com/docs/routing/rewrites
- https://docs.railway.com/reference/config-as-code

No cloud resource has been created by this preparation.

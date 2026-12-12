# UniSport AI Backend — Authentication & Verification Guide

## Overview

The authentication subsystem uses FastAPI, SQLAlchemy 2.x, MySQL 8 (InnoDB), Argon2id password hashing, SHA-256 hashed single-use email verification tokens, and PyJWT bearer access tokens.

## Database Compatibility

MySQL **8.0.16 or newer** is required. The Sports Catalog schema relies on enforced `CHECK` constraints for sport categories and game-format player limits; MySQL versions before 8.0.16 parse but ignore `CHECK` constraints.

Public registration creates `STUDENT` accounts only and restricts email addresses to the configured university domain allowlist (`UNIVERSITY_EMAIL_DOMAINS=kletech.ac.in`).

## Timestamp Convention

- Application datetimes are timezone-aware UTC values. MySQL connections establish UTC as the session timezone.
- Existing authentication and Sports Catalog timestamp columns retain their current database precision.
- New gameplay deadline and lifecycle timestamp columns must use SQLAlchemy `UTCDateTime(fsp=6)` and matching MySQL `DATETIME(6)` migration columns.
- Any model column declared with `UTCDateTime(fsp=6)` must have the same fractional-second precision in its migration.
- Python datetime microsecond support does not mean the database column preserves microseconds; verify the mapped SQL type and migration precision together.

## Authentication Workflows

### 1. Student Registration (`POST /api/v1/auth/register`)

- Accepts `full_name`, `email`, and `password` (`extra="forbid"` rejects role/status fields).
- Normalizes email to lowercase and enforces `UNIVERSITY_EMAIL_DOMAINS` (fails closed if empty).
- Hashes passwords with Argon2id (8–128 characters, at least one letter and one digit).
- Stores the new `User` (`role=STUDENT`, `is_email_verified=False`, `is_active=True`) and a SHA-256 hash of a random single-use verification token in `email_verification_tokens`.
- Sends verification instructions via the configured `EmailService`. If email delivery fails, the user account is preserved (`verification_email_sent: false`) so the student can request another email.

### 2. University Email Verification (`POST /api/v1/auth/verify-email`)

- Accepts `{"token": "<raw-token>"}`.
- Hashes the token with SHA-256, checks existence, non-revoked status, unused status, and expiration (`EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES`).
- Atomically marks the token as consumed (`used_at`), marks `users.is_email_verified = True`, and revokes any older unused tokens for that user.

### 3. Resend Verification (`POST /api/v1/auth/resend-verification`)

- Accepts `{"email": "<university-email>"}`.
- Uses shared MySQL-backed rate limiting (`auth_rate_limits`, keyed by SHA-256 hashed IP and email identifiers with `SELECT ... FOR UPDATE` row locking and batched expired-row cleanup) to enforce:
  - Per-IP quota (`RESEND_IP_RATE_LIMIT_MAX_REQUESTS` per `RESEND_IP_RATE_LIMIT_WINDOW_MINUTES`, honoring `X-Forwarded-For` **only** when the peer IP is in `TRUSTED_PROXY_IPS`).
  - Per-email cooldown (`EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS`) and successful resend quota (`EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW` for `PENDING`/`SENT` tokens per `EMAIL_VERIFICATION_RATE_LIMIT_WINDOW_MINUTES`).
  - Bounded transient SMTP failure retry allowance (`EMAIL_VERIFICATION_MAX_FAILED_ATTEMPTS_PER_WINDOW` for `FAILED` tokens), separate from the successful resend quota.
- Prevents overlapping `PENDING` token deliveries even when `EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS=0` using a lease of `SMTP_TIMEOUT_SECONDS + EMAIL_VERIFICATION_PENDING_LEASE_BUFFER_SECONDS`; stale `PENDING` tokens past the lease are automatically recovered as `FAILED` (revoked).
- Locks the user row (`SELECT ... FOR UPDATE`), commits a `PENDING` token, sends outside DB locks, and transitions only unrevoked `PENDING` tokens (`mark_delivery_sent` / `mark_delivery_failed` ownership checks). Earlier `SENT` tokens are revoked only after delivery succeeds, and an older SMTP request finishing or failing after its lease expired cannot mark a recovered token `SENT` or erase a newer attempt's cooldown/quota.
- Uses an **approximate soft cap** (`AUTH_RATE_LIMIT_MAX_ACTIVE_RECORDS`) evaluated once per unseen identifier via a lock-free indexed probe (`is_soft_capacity_reached`) after bounded multi-batch expired cleanup (`AUTH_RATE_LIMIT_CLEANUP_BATCH_SIZE`). Deliberately avoids a global table lock on every resend so concurrent users are not serialized; bursts near the limit can briefly exceed `AUTH_RATE_LIMIT_MAX_ACTIVE_RECORDS`. When pressure reaches the soft cap, unseen nonexistent/ineligible emails fail closed (`429`) while existing active unverified students continue working under per-user DB token limits (`email_verification_tokens`).
- **Deployment recommendation**: Configure reverse-proxy / API-gateway IP rate limiting (e.g., Nginx `limit_req`) in front of `/api/v1/auth/resend-verification` as the primary flood defense, set `TRUSTED_PROXY_IPS` only to explicit reverse-proxy IPs/CIDRs, and optionally run an external cron or MySQL event to purge `auth_rate_limits WHERE expires_at <= NOW()` off-peak.
- Returns a generic `200 OK` message whether the account is unverified, already verified, or nonexistent to prevent account enumeration.

### 4. Local Development Email Testing (Console Mode)

To test registration and email verification locally without SMTP credentials, set the following in `backend/.env`:

```env
APP_ENV=development
EMAIL_DELIVERY_MODE=console
```

In console mode, `EmailService` logs `[DEV CONSOLE EMAIL]` with the verification token and link to application logs. Console mode is permitted **only** when `APP_ENV` is `development`, `dev`, `local`, or `test`, and is blocked in `production`, `prod`, `staging`, or unknown environments. When `APP_ENV` is `production` or `prod`, startup validation also requires a non-placeholder `JWT_SECRET_KEY` (32+ non-whitespace characters) and valid `SMTP_HOST`/`SMTP_FROM_EMAIL` when `EMAIL_DELIVERY_MODE=smtp`.

### 5. Login (`POST /api/v1/auth/login`)

- Accepts `email` and `password`.
- Verifies password with Argon2id (returning generic `401 Unauthorized` for invalid credentials).
- Rejects unverified accounts (`403 Forbidden`) and inactive accounts (`403 Forbidden`).
- Issues a signed JWT access token containing `sub`, `role`, `type="access"`, `iat`, `exp`, and `jti`.

### 6. Protected Endpoints (`GET /api/v1/auth/me` & RBAC)

Include the access token in the `Authorization` header:

```http
Authorization: Bearer <access_token>
```

- `get_current_user` (`app/api/deps.py`) validates the Bearer JWT signature and expiration, reloads the authoritative `User` record from the database, and rejects missing, expired, malformed, deleted, inactive, or unverified users.
- `require_roles(*roles)` (`require_student`, `require_coordinator`, `require_admin`, `require_staff`) enforces role checks against the database user's `role`.

## Required Environment Variables

See `backend/.env.example` for all supported variables and safe placeholders:

- **Database**: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- **University domain**: `UNIVERSITY_EMAIL_DOMAINS` (`kletech.ac.in`)
- **JWT**: `JWT_SECRET_KEY` (32+ random characters; required for login/protected routes), `JWT_ALGORITHM` (`HS256`), `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` (`30`)
- **Email verification**: `EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES`, `EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS`, `EMAIL_VERIFICATION_MAX_RESENDS_PER_WINDOW`, `EMAIL_VERIFICATION_RATE_LIMIT_WINDOW_MINUTES`, `EMAIL_DELIVERY_MODE` (`smtp` or dev-only `console`), `FRONTEND_VERIFY_EMAIL_URL`
- **SMTP** (when `EMAIL_DELIVERY_MODE=smtp`): `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_USE_TLS`, `SMTP_USE_SSL`


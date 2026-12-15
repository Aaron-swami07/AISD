# Email delivery scope

The local/demo setup uses console-mode verification. Gmail configuration and
SMTP credentials have been removed from the ignored local `backend/.env`.
External email delivery and its acceptance testing are deferred for this demo.
The application does not depend on a Gmail account or app password.

## Local verification

Keep these settings in `backend/.env`:

```dotenv
APP_ENV=development
EMAIL_DELIVERY_MODE=console
```

Restart an already-running backend to load environment changes. Registration
and resend requests still create verification records through the existing
authentication flow. The backend's local `[DEV CONSOLE EMAIL]` log contains the
verification link and token; use those locally to complete verification. Keep
those logs private. Login still requires a verified account; no authentication
check is bypassed. Console delivery is not evidence of an email reaching an inbox.

Configuration cleanup does not register accounts, resend tokens, or exercise
verification endpoints. Those actions require separate database-write approval
when operating under the current acceptance restrictions.

## In-app notifications

The notification inbox and read/unread behavior are unchanged and do not require
an SMTP provider. Existing API activation and worker write gates remain intact.
The worker's email transport stays disabled unless explicitly selected. Do not
enable `--console-delivery` merely to disable email: that simulation marks outbox
jobs as SENT and writes to the database. No worker was started by this change.

## Optional future external email

Provider-independent SMTP implementations for verification and notification
delivery are retained unchanged. The example environment leaves the host,
credentials and sender empty while preserving optional transport settings.
No Gmail-specific provider is required.

Before enabling external email, configure an approved provider locally, set
`EMAIL_DELIVERY_MODE=smtp`, and obtain approval for acceptance sends and any
related database writes. Worker delivery additionally requires explicit
`--send-email` selection and separately authorized worker writes. Test inbox
receipt as well as SMTP acceptance; neither is established by console mode.

Console mode remains forbidden outside the explicitly allowed development,
dev, local and test environments. Production validation, restrictions,
attendance and administrator deployment gates are unchanged. External email
must be configured and accepted before a public deployment that requires real
email verification. This demo scope does not authorize production activation.

## Change verification

The configuration cleanup is limited to email settings and documentation. It
does not modify database settings, models, migrations, application services or
historical records. Validation uses configuration-only checks with network
connections blocked; neither MySQL database is accessed.

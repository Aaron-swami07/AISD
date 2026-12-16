# UniSport AI local application

Local activation verified 16 December 2026: registration and lobby creation are
enabled at settings version 2. The API, frontend and supervised worker are healthy.

From this folder in VS Code:

```powershell
npm run dev
```

This starts the frontend on http://127.0.0.1:5173/, API on
http://127.0.0.1:8000 and the supervised lifecycle worker. Keep the terminal open.
If the same healthy stack is already running, the command reports its address.
The launcher checks the activated source and existing database prerequisites;
it never runs migrations, resets data or silently enables campus settings.

Stop all three services gracefully:

```powershell
npm run local:stop
```

`npm run dev:frontend` runs only Vite, for frontend development with an already
running API. `npm run dev:test` remains the isolated test frontend on port 5181.
The Python virtual environment is `backend/.venv`; `.env` stays private/ignored.

## Initial activation and staff

The prepared full source bundle is applied only after its combined MySQL tests
pass. Both campus switches are then enabled through the existing audited settings
service after local authentication as the existing Administrator. This retains
the current campus name, announcement, accounts and history; it does not change
staff passwords or verification flags. If the local password window is still
waiting or reports failure, registration/creation may remain paused.

Existing staff use their original locally entered passwords:

- Administrator: `unisport.admin@kletech.ac.in`
- Sports Coordinator: `unisport.coordinator@kletech.ac.in`

Open http://127.0.0.1:5173/#/login. Administrator settings show the authoritative
registration/lobby switches. User roles, settings and attendance decisions retain
their normal server authority checks; there is no public activation bypass.

## Local student verification

External email is disabled for this local demo. A new Student remains unverified
and cannot log in until the single-use verification token is consumed normally.
The local delivery service stores its short-lived receipt under owner-only
Windows permissions, without printing tokens or adding them to API responses.

After creating an account, the local demo operator runs:

```powershell
npm run verify:local
```

Enter the university email in that local terminal. The helper opens the latest
verification link in the browser without printing it. Complete verification on
that page, then log in with the registration password. Request a new link on the
verification page if the local receipt is expired; resend cooldown/quota still
apply. Never share the private receipt folder or send passwords/tokens in chat.

This is supervised local verification. Real remote student self-service needs
approved real email delivery or another reviewed email ownership mechanism.
Optional SMTP code is retained, but Gmail is not required for the local demo.

## Demo lobbies and booking

Creation and joining are enabled in the student interface. Log in with a verified
Student account, open [Lobbies](http://127.0.0.1:5173/#/lobbies), or choose Create
lobby. The campus timetable loads automatically. Select a sport, format and a
real available slot; Refresh campus timetable reloads availability if needed.
The server still enforces restrictions, capacity, schedule
conflicts and the two-game ownership limit.

New games must start **more than four hours from now**. The picker hides earlier
starts even when those slots are unreserved. Any 15/30/45-minute extension also
requires the next consecutive slot to be available. Selection is rechecked as time
passes and again on submission; concurrent reservations remain server decisions.

Explicitly labelled demo lobbies were added with owner approval on
16 December 2026, using synthetic accounts and the existing sports catalog:

| Sport / format | Start (IST) | Confirmed / target |
| --- | --- | --- |
| Badminton / Doubles | 18 December 2026, 2 PM | 2 / 4 |
| Basketball / 3v3 | 18 December 2026, 3 PM | 1 / 6 |
| Football / 5-a-side (campus) | 18 December 2026, 4 PM | 1 / 10 |
| Badminton / Singles (manual-client acceptance) | 19 December 2026, 2 PM | 1 / 2 |

Counts are the initial acceptance snapshot; the interface shows live counts.
The fourth lobby was created through the same auth, validation, catalog, booking
and discovery clients used by the manual form, with a 201 response and successful
detail/ownership/waitlist readback. Its private result receipt prevents repeat
creation. No real student account was used for that booking.
These are persisted demo games, not simulated seats. They follow the normal
readiness/cancellation lifecycle and can be joined subject to ordinary rules.
Waitlist/seat/ownership claims and Undo Leave retain their existing UI gates.

`python -B -m ops.seed_demo_lobbies` from `backend` shows a plan without accessing
the database. `--apply` is the explicitly approved write path; its protected local
receipt reuses the same accounts/games on repeat runs. It stops for review after
an ambiguous request or when fixtures age/fill, preserving history. Do not share
the ignored private receipt directory. Public demo metadata contains game IDs only.

## Lifecycle and operational limits

The worker handles game lifecycle, offers, restrictions and in-app notification
staging. Worker loss blocks new commitments until healthy again. The supervisor
uses bounded restart/backoff and private status/heartbeat receipts. Outbox email
transport is disabled; no simulated email SENT delivery is enabled.

This local launcher is not an installed Windows service or a public deployment.
Closing its terminal stops local operation; use `npm run dev` to restart. OS
reboot auto-start, centralized monitoring, log rotation and public deployment
acceptance remain separate operational work. Existing protected SQL backups and
source rollback receipts are retained under `backend/.local-ops`; do not commit
or delete that private directory casually.

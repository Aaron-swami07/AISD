# Liquid Glass design restoration

Visual reference: Git `69b7da2` / `AISD-main (2).zip`, immediately before
13 December 2026, 8:51 PM IST. Its frontend design was last changed in `48d31ed`.

The connected pages retain their current authentication, API clients, role checks,
booking validation and action handlers. `LiquidUI.jsx` supplies presentation only;
`liquid-restore.css` adapts the original photo cards, glass panels, compact forms,
navigation and responsive layouts to the current components. The original carousel
and authentication page source are unchanged. No prototype stores, simulated
participants, browser account creation or demo role switching were reintroduced.

The original static frontend files remain historical references, excluded from
the production bundle. The separate visual-preview entry uses isolated fixtures,
has no API proxy or database connection, and rejects every non-GET request. It is
not imported by the application entry or production build.

Validation: 109 frontend tests passed, including checks that the production bundle
retains all connected clients and excludes the old demo engines. The production
build passed. Browser checks cover desktop dashboard, lobby creation/details,
notifications, coordinator and administrator layouts, plus creation and
administrator views at 400 pixels.
All 369 protected backend/authentication/client/carousel files match their
pre-change SHA-256 hashes. No backend files, database settings, schema, records,
migrations, worker configuration, feature gates or email delivery were changed.

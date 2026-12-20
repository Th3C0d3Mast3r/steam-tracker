# Changelog

## [1.1.0] - 2026-12-20

### Added

- Scheduled server-side price checks every 3 hours (`SCRAPE_INTERVAL_HOURS`), deduplicated per Steam app and paced for Steam's rate limit.
- Self-ping keep-alive through `/api/cron/tick` using Render's `RENDER_EXTERNAL_URL`, so a free instance stays awake and keeps checking.
- `/api/status` for the time of the last and next check, and `POST /api/cron/refresh` (guarded by `CRON_SECRET`) to force a check.
- Per-user Telegram linking with one-time codes, plus `/list` and `/stop` bot commands.
- `POST /api/tracked-games/refresh` runs the manual price check on the server.

### Changed

- Redesigned the interface: a summary sentence, game rows with a target-distance track, inline target entry when adding a game, and a charcoal, amber and red palette.
- Added a light/dark theme toggle that follows the system setting until changed.
- Added a footer credit and a version chip that links to this changelog.
- Price history now records a point when the price changes, plus one a day while it holds.

### Removed

- The public `/api/notifications/price-drop` endpoint and the global `TELEGRAM_CHAT_ID`. Alerts are now sent only by the server, to each user's own linked chat.

## Browser extension prototype (in progress)

The final v1.1.0 release is intended to let multiple people track Steam games and receive Telegram alerts even when their browser is closed. The browser extension prototype is now started, but the public multi-user service changes below are not implemented yet.

### Implemented in the extension prototype

- Added a Manifest V3 package using the existing dashboard as a click-opened extension popup.
- Added a background service worker with a 60-minute price refresh alarm.
- Added browser notifications for genuine price decreases.
- Mirrored tracked games into `chrome.storage.local` so the worker can refresh them while the page is closed.
- Removed remote frontend runtime dependencies so the dashboard can run under extension security rules.

### Required changes

- Replace browser-only IndexedDB storage with a server-side database.
- Add users and authentication, preferably Telegram Login or a secure Telegram account-linking flow.
- Store each user's tracked games, target prices, currency, last-known price, price observations, Telegram chat ID, and notification status separately.
- Add a background worker and scheduler to poll Steam at a controlled interval without requiring an open browser.
- Trigger alerts when a price falls, when a target price is reached, and optionally when a tracked game goes on sale.
- Add notification deduplication so the same price drop is not sent repeatedly.
- Add retry and failure handling for Steam and Telegram requests, including rate limiting and timeout handling.
- Move all user-data operations from IndexedDB to authenticated backend API endpoints.
- Protect Telegram chat IDs and all bot credentials with environment variables or a production secret manager.
- Add authorization checks so users can access only their own tracked games and history.
- Add input validation, request limits, structured logging, monitoring, and audit-friendly notification records.
- Deploy the API and worker behind HTTPS with a production database, backups, migrations, and health checks.
- Add production configuration, CI/CD, automated tests, and documentation for operating the service.

### User experience target

A person visits the public website, signs in or links Telegram, selects a Steam game, sets a target price, and receives a Telegram message when the server detects a qualifying price change. The service continues checking prices while the person is offline.

## [1.0.1] - Current local web release

- Local FastAPI application serves the static frontend.
- Tracked games and price history are stored in browser IndexedDB.
- Steam search and price refresh are available through the local backend.
- Price history uses only real observations recorded when games are added or refreshed.
- Optional Telegram notifications are sent when `Refresh All` detects a lower price.
- Export and import support JSON backups of local tracking data.

## [1.0.0]

- Initial Steam Tracker application release.

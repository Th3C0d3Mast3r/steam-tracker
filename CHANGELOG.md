# Changelog

## [1.1.0] - Planned: public Telegram tracking

This release is planned to let multiple people track Steam games and receive Telegram alerts even when their browser is closed. The changes below are requirements for that release and are not implemented yet.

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

## [1.0.1] - Current local release

- Local FastAPI application serves the static frontend.
- Tracked games and price history are stored in browser IndexedDB.
- Steam search and price refresh are available through the local backend.
- Price history uses only real observations recorded when games are added or refreshed.
- Optional Telegram notifications are sent when `Refresh All` detects a lower price.
- Export and import support JSON backups of local tracking data.

## [1.0.0]

- Initial Steam Tracker application release.

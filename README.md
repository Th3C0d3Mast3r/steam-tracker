# Steam Tracker

Steam Tracker checks current Steam store prices, lets you save games with a target price, records observed prices, and displays price history. It is a FastAPI backend with a static browser frontend.

## Current version: v1.0.1

v1.0.1 is a lightweight multi-user release:

- Games and price history are stored in the server's SQLite database, isolated by an anonymous browser account token.
- Steam search and current-price requests are made through the local FastAPI server.
- The price graph contains only observations recorded when a game is added or refreshed; it does not invent historical values.
- `Refresh All` checks every tracked game and records the returned Steam price.
- Export and import provide a JSON backup of locally stored games and history.
- Optional Telegram notification support sends a message when a refresh finds a lower price.

Because the data belongs to one browser, the app does not monitor prices while that browser is closed. Telegram notifications in v1.0.1 are therefore triggered by `Refresh All`, not by an always-running online monitor.

## Requirements

- Python 3.10 or newer
- A network connection to Steam when searching or refreshing prices

## Run locally

From the repository directory, create and activate a virtual environment, install dependencies, and start Uvicorn:

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

Open http://127.0.0.1:8000 in a browser. The API documentation is available at http://127.0.0.1:8000/docs, and the health check is at http://127.0.0.1:8000/api/health.

## Render keep-alive

The server can optionally ping its public health endpoint every three minutes. In Render, add these environment variables to the web service:

```text
KEEP_ALIVE_URL=https://your-service.onrender.com/api/health
KEEP_ALIVE_INTERVAL_SECONDS=180
```

The keep-alive loop is disabled when `KEEP_ALIVE_URL` is not set, so local development is unaffected. A self-ping is only a best-effort workaround for sleeping instances; an external uptime monitor or a paid always-on Render instance is more reliable. This does not create a background price-monitoring worker.

For a public Render deployment, use a persistent database or disk. The default SQLite file is suitable for a prototype, but a free web service's local filesystem can be replaced during restarts or redeploys. Do not configure the global Telegram environment variables for a public multi-user deployment; per-user Telegram accounts and authentication are not implemented yet.

## Telegram alerts in v1.0.1

Telegram is optional. To configure it:

1. Create a bot with `@BotFather` in Telegram and copy the bot token.
2. Send the bot a message.
3. Open `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` and find the message's `chat.id`.
4. Set both values before starting the server.

```powershell
$env:TELEGRAM_BOT_TOKEN = "your-bot-token"
$env:TELEGRAM_CHAT_ID = "your-chat-id"
python -m uvicorn app:app --reload
```

Keep the token private. The browser never needs to receive it. After configuration, use `Refresh All`; a notification is sent only when the newly fetched price is lower than the previously stored price.

## Project layout

```text
app.py                 FastAPI application and API routes
backend/steam.py      Steam store requests
backend/parser.py     Steam search-result parsing
backend/models.py     Data models
backend/notifications.py Telegram notification client
static/               Browser frontend, CSS, JavaScript, and IndexedDB layer
test_steam.py         Manual Steam search smoke script
```

## Remaining production work

The current release supports separate anonymous browser accounts, but it is not yet a full authenticated SaaS service. A production release still needs:

- User identity and authentication, such as Telegram Login or email accounts.
- A production database such as PostgreSQL instead of ephemeral SQLite.
- A background scheduler or worker that polls Steam independently of browser sessions.
- Per-user Telegram chat IDs and encrypted or securely managed bot configuration; never store secrets in frontend code.
- Deduplicated alerts, retry handling, rate limits, and protection against Steam/API failures.
- Production deployment with HTTPS, environment or secret-manager configuration, database backups, logging, monitoring, and a health check.
- Frontend API changes to load and modify the authenticated user's server-side data instead of IndexedDB.

## Browser extension prototype

The repository also contains a Manifest V3 extension prototype. Clicking the Steam Tracker toolbar icon opens the existing dashboard as an extension popup. It keeps tracked games in IndexedDB, mirrors them to `chrome.storage.local`, and checks prices in a background service worker every 60 minutes. A real price decrease creates a browser notification.

The prototype currently expects the local FastAPI server to be running because it uses `http://127.0.0.1:8000` for Steam requests:

```powershell
python -m uvicorn app:app --reload
```

To load it in Chrome or Edge:

1. Open `chrome://extensions` or `edge://extensions`.
2. Enable **Developer mode**.
3. Choose **Load unpacked**.
4. Select the repository folder containing `manifest.json`.
5. Select the repository's `static` folder, not the repository root.
6. Click the Steam Tracker extension icon and add a game.

The extension prototype is intended for local development. A public release needs a hosted HTTPS API, authentication, server-side user data, a background polling service, and per-user Telegram integration as described above and in [CHANGELOG.md](CHANGELOG.md).

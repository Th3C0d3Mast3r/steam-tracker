<br />

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-dark.svg" />
    <img src="docs/brand/logo.svg" alt="Steam Tracker logo: a price line stepping down below a dashed target line" width="112" />
  </picture>
</p>

<h1 align="center">Steam Tracker</h1>

<p align="center">
  <b>Name your price for a Steam game. Get a Telegram message when it gets there.</b><br />
  A self-hosted watchlist that checks Steam every 3 hours, even with the tab closed.<br />
  FastAPI and plain JavaScript, built to run on Render's free plan.
</p>

<p align="center">
  <a href="CHANGELOG.md"><img alt="Version 1.1.0" src="https://img.shields.io/badge/version-1.1.0-FFC857?style=flat-square&labelColor=323031" /></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-6A6667?style=flat-square&labelColor=323031" /></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-6A6667?style=flat-square&labelColor=323031&logo=python&logoColor=F2F6F9" />
  <img alt="FastAPI" src="https://img.shields.io/badge/fastapi-backend-6A6667?style=flat-square&labelColor=323031&logo=fastapi&logoColor=F2F6F9" />
  <a href="#deploy-on-render"><img alt="Runs on Render" src="https://img.shields.io/badge/render-free%20plan-6A6667?style=flat-square&labelColor=323031&logo=render&logoColor=F2F6F9" /></a>
  <br />
  <a href="#how-it-works"><img alt="Prices checked every 3 hours" src="https://img.shields.io/badge/checks-every%203%20hours-FFC857?style=flat-square&labelColor=323031" /></a>
  <a href="#telegram-alerts"><img alt="Alerts on Telegram" src="https://img.shields.io/badge/alerts-telegram-DB3A34?style=flat-square&labelColor=323031&logo=telegram&logoColor=F2F6F9" /></a>
  <a href="https://github.com/Th3C0d3Mast3r/steam-tracker/commits"><img alt="Last commit" src="https://img.shields.io/github/last-commit/Th3C0d3Mast3r/steam-tracker?style=flat-square&labelColor=323031&color=6A6667" /></a>
  <a href="https://github.com/Th3C0d3Mast3r/steam-tracker/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/Th3C0d3Mast3r/steam-tracker?style=flat-square&labelColor=323031&color=6A6667" /></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#a-tour">Tour</a> ·
  <a href="#telegram-alerts">Telegram alerts</a> ·
  <a href="#deploy-on-render">Deploy</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#troubleshooting">Troubleshooting</a> ·
  <a href="#changelog">Changelog</a>
</p>

<br />

<p align="center">
  <img src="docs/screenshots/01-hero.png" alt="Steam Tracker watchlist in light mode: the headline reads '3 of 8 games are at or below your target', with Stardew Valley at ₹287 (₹43 under its ₹330 target), Cyberpunk 2077 at ₹899 and Hollow Knight at ₹345 marked in amber, and Hades and ELDEN RING still short of their targets" width="900" />
</p>

> [!IMPORTANT]
> **Steam Tracker is something you host.** Run it on your own machine or on Render. Visitors to your site each get their own watchlist, and alerts come from **your** Telegram bot. Nobody else needs a bot or a token: they press **Connect Telegram** and tap **Start**.

<br />

## Why Steam Tracker?

Steam's wishlist emails tell you a game is on sale. They don't tell you it reached the price *you* decided it was worth. Steam Tracker keeps that number for every game, checks the store on a schedule, and messages you on Telegram the moment a price drops.

| | |
|---|---|
| **Your own target per game** | Each row shows how far the price is from your number: "₹469 to go" or "₹43 under target". |
| **Checks with the tab closed** | The server re-checks every tracked game every 3 hours, whether or not anyone has the page open. |
| **Telegram alerts** | Link your chat with a one-time code. Your bot messages you when a game you track gets cheaper. |
| **Stays awake on Render's free plan** | The server pings its own public URL so the free instance doesn't sleep and miss a check. |
| **Kind to Steam** | Each game is fetched once per check however many people track it, with a 1.5 s gap and a back-off on rate limits. |
| **Honest price history** | A point when the price changes, plus one a day while it holds. Nothing is interpolated. |
| **Many users, no sign-up** | Every browser gets its own anonymous watchlist, stored on the server. |
| **Light and dark** | Follows your system theme until you pick one, and works on phones. |
| **Backups** | Download your watchlist and history as JSON and restore it in another browser. |

<p align="center">
  <img src="docs/screenshots/02-how-alerts-work.png" alt="How a price drop reaches you, in three steps: 1, name your price (Stardew Valley ₹43 under its ₹330 target); 2, Steam is checked every 3 hours; 3, your bot sends 'Stardew Valley got cheaper, ₹479.00 → ₹287.00, below your target of ₹330.00'" width="900" />
</p>

<br />

## Quick start

You need Python 3.10 or newer.

<table>
<tr><th>Linux / macOS</th><th>Windows (PowerShell)</th></tr>
<tr>
<td>

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

</td>
<td>

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

</td>
</tr>
</table>

Open **http://127.0.0.1:8000** and add a game. The API docs are at `/docs` and the health check is at `/api/health`.

To turn on Telegram alerts locally, set your bot token before starting the server (see [Telegram alerts](#telegram-alerts)):

<table>
<tr><th>Linux / macOS</th><th>Windows (PowerShell)</th></tr>
<tr>
<td>

```sh
export TELEGRAM_BOT_TOKEN="123456:ABC…"
python -m uvicorn app:app --reload
```

</td>
<td>

```powershell
$env:TELEGRAM_BOT_TOKEN = "123456:ABC…"
python -m uvicorn app:app --reload
```

</td>
</tr>
</table>

<br />

## A tour

### 1 · Add a game and name your price

Search the Steam store, press **Track**, and type the price you'd pay. The suggested price is 75% of today's. Games already on your list are marked.

<p align="center"><img src="docs/screenshots/03-add-game.png" alt="The Add a game dialog searching 'baldur's gate': Baldur's Gate 3 is marked 'On your list', and the Digital Deluxe Edition DLC (₹312) has the target field open at ₹234 with an Add button" width="680" /></p>

### 2 · See how close every game is

The headline sums up the list. Each row shows the current price, any discount, and a bar that fills as the price nears your target. Games at or under target turn amber. Sort by **Closest to target**, discount, price, name or date added.

<p align="center"><img src="docs/screenshots/07-dark.png" alt="The watchlist in dark mode, showing 3 of 8 games at or below target, with discounts of 40% on Stardew Valley, 70% on Cyberpunk 2077, 50% on Hollow Knight, 75% on Hades and 35% on ELDEN RING" width="880" /></p>

### 3 · Connect Telegram

Press **Connect Telegram** to get a one-time code. **Open Telegram** opens your bot with the code filled in; you just press **Start**. The page notices within a few seconds and switches to connected.

<p align="center"><img src="docs/screenshots/05-telegram-connect.png" alt="The Telegram section showing link code RJ468MDQ, an Open Telegram button, and 'Waiting for your message. The code works for 15 minutes.'" width="860" /></p>

<p align="center"><img src="docs/screenshots/06-telegram-connected.png" alt="The Telegram section after linking, in dark mode: 'Connected as @steam_fan', with Send a test message and Disconnect buttons" width="860" /></p>

### 4 · Look back at the price

The history chart draws prices as steps, because a price holds until it changes. Your target is the dashed line.

<p align="center"><img src="docs/screenshots/04-price-history.png" alt="Price history chart for ELDEN RING in dark mode with sample data: a ₹2,339 line dipping twice below the dashed amber target line, lowest recorded ₹1,403" width="680" /></p>

<sub>The chart in this screenshot uses sample history. The other screenshots show live Steam prices from 20 Dec 2026.</sub>

### 5 · On your phone, in either theme

<table>
<tr>
<td width="50%"><img src="docs/screenshots/08-mobile-light.png" alt="The watchlist on a phone in light mode, with Stardew Valley at ₹287, down 40% and ₹43 under target" /></td>
<td width="50%"><img src="docs/screenshots/08-mobile-dark.png" alt="The same watchlist on a phone in dark mode" /></td>
</tr>
</table>

<br />

## Telegram alerts

There's **one bot for the whole site**, and you own it. Each visitor links their own chat to it, and alerts only ever go to the person who tracks the game.

1. In Telegram, message **@BotFather**, send `/newbot`, and copy the token.
2. Set `TELEGRAM_BOT_TOKEN` on the server: in Render's **Environment** tab, or as an environment variable locally.
3. That's it. The **Price alerts on Telegram** section on the site turns on.

| Bot command | What it does |
|---|---|
| `/start <code>` | Links this chat to a watchlist. **Open Telegram** sends this for you. |
| `<code>` | Pasting the 8-character code on its own works too. |
| `/list` | Lists the games this chat gets alerts for, with prices and targets. |
| `/stop` | Stops alerts for this chat. |
| `/help` | Shows how it works. |

An alert is sent when a check finds a price **lower than the last one recorded**, and it says when that's below your target. If someone blocks the bot, their link is removed automatically.

> [!NOTE]
> The bot token never reaches a browser. It lives only in the server's environment. If it ever leaks, send `/revoke` to @BotFather and set the new token. Everyone stays linked, because their chats are with the bot, not with the token.

<br />

## Deploy on Render

1. Create a **Web Service** from this repository.
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
2. Add `TELEGRAM_BOT_TOKEN` under **Environment**.
3. As a backup, point a free uptime monitor (UptimeRobot, cron-job.org) at `https://<your-service>.onrender.com/api/cron/tick` every 10 minutes.

Render sets `RENDER_EXTERNAL_URL` automatically, so the self-ping needs no setup. One always-awake free service uses about 744 of Render's 750 free instance hours a month, so run only one service on the account this way.

> [!WARNING]
> A free Render service's disk is wiped on every deploy and restart, and the SQLite database goes with it, including every watchlist and Telegram link. Attach a persistent disk and point `DATABASE_PATH` at it, or move to a hosted database, before real users rely on it.

<br />

## How it works

```mermaid
flowchart LR
  B["Browser<br/>watchlist UI"] -- "X-User-ID" --> API["FastAPI<br/>app.py"]
  API --> DB[("SQLite<br/>games · history · links")]
  S["Scheduler thread<br/>every 10 min"] -- "GET /api/cron/tick" --> API
  API -- "due? every 3 h" --> R["refresh.py<br/>one fetch per app"]
  R --> ST["Steam store<br/>appdetails"]
  R --> DB
  R -- "price dropped" --> TG["Telegram Bot API"]
  P["Telegram poller<br/>getUpdates"] -- "/start CODE" --> DB
  TG --> U["Your chat"]
```

1. **Your browser** makes a random ID on first visit and sends it with every request. That ID is your watchlist.
2. **The scheduler** wakes every 10 minutes and calls the server's own public `/api/cron/tick`. That request is inbound traffic, so Render keeps the instance awake.
3. **The tick** starts a full refresh when the last one is older than `SCRAPE_INTERVAL_HOURS`. The last run time is stored in the database, so a restart doesn't reset the clock.
4. **The refresh** fetches each distinct Steam app once, updates every user's row for it, writes history when the price changed (or once a day), and compares against the previous price.
5. **Alerts** go to the linked chat when the price fell. The message says when it's also below that user's target.
6. **The Telegram poller** long-polls `getUpdates`, matches one-time codes, and handles `/list`, `/stop` and `/help`. No webhook is needed.

### API

| Method and path | What it does |
|---|---|
| `GET /api/search?q=` | Searches the Steam store. |
| `GET /api/game/{appid}` | Current price and details for one app. |
| `GET` · `POST /api/tracked-games` | Lists or adds the caller's games (needs the `X-User-ID` header). |
| `PATCH` · `DELETE /api/tracked-games/{appid}` | Changes a target or removes a game. |
| `POST /api/tracked-games/refresh` | Checks the caller's games now (**Check prices now**). |
| `GET /api/tracked-games/{appid}/history` | Price history for one game. |
| `GET /api/status` | Version, last and next scheduled check, and whether Telegram is on. |
| `GET /api/cron/tick` | Starts a refresh only if one is due. Safe to leave public. |
| `POST /api/cron/refresh` | Forces a refresh. Needs `X-Cron-Secret` to match `CRON_SECRET`. |
| `GET` · `DELETE /api/telegram` | Link status, or unlink. |
| `POST /api/telegram/link` | Creates a one-time link code. |
| `POST /api/telegram/test` | Sends a test message to the linked chat. |
| `POST /api/data/import` · `GET /api/price-history` | Backup restore and export. |

<br />

## Configuration

Everything is set through environment variables. Nothing is required except the bot token, if you want alerts.

| Variable | Default | Purpose |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | unset | Bot token from @BotFather. Turns on Telegram alerts. |
| `TELEGRAM_BOT_USERNAME` | looked up | Bot username for the **Open Telegram** link. Optional. |
| `SCRAPE_INTERVAL_HOURS` | `3` | How often prices are re-checked. |
| `KEEP_ALIVE_INTERVAL_SECONDS` | `600` | How often the server pings itself. Keep it under 900. |
| `KEEP_ALIVE_URL` | `RENDER_EXTERNAL_URL/api/cron/tick` | Override the self-ping target. |
| `CRON_SECRET` | unset | Allows `POST /api/cron/refresh` to force a check. |
| `STEAM_COUNTRY` | `in` | Steam store region for prices. |
| `STEAM_REQUEST_GAP_SECONDS` | `1.5` | Pause between Steam requests during a full refresh. |
| `DATABASE_PATH` | `storage/steam_tracker.db` | SQLite file location. |
| `SCHEDULER_ENABLED` | `1` | Set to `0` to switch off self-pings and scheduled checks. |

For example, to watch the scheduler work locally, run checks every ~1 minute with a real self-ping:

```powershell
$env:SCRAPE_INTERVAL_HOURS = "0.02"
$env:KEEP_ALIVE_INTERVAL_SECONDS = "60"
$env:KEEP_ALIVE_URL = "http://127.0.0.1:8000/api/cron/tick"
python -m uvicorn app:app --reload
```

<br />

## Project structure

```
steam-tracker/
├── app.py                  # FastAPI app: routes, startup of the scheduler and bot poller
├── backend/
│   ├── __init__.py         # __version__, shown in the footer chip
│   ├── database.py         # SQLite: games, history, Telegram links, app metadata
│   ├── refresh.py          # price checks, history writes, drop detection
│   ├── scheduler.py        # self-ping keep-alive and the 3-hour schedule
│   ├── telegram.py         # link codes, bot commands, alerts
│   ├── steam.py            # Steam store search and appdetails requests
│   ├── parser.py           # Steam search-result HTML parsing
│   └── models.py           # Pydantic models
├── static/
│   ├── index.html          # the single-page UI
│   ├── css/styles.css      # palette, light and dark themes
│   ├── js/app.js           # UI logic
│   ├── js/db.js            # API client, anonymous browser ID
│   ├── manifest.json       # browser-extension prototype
│   └── background.js       # extension service worker (prototype)
├── docs/                   # logo and README screenshots
├── storage/                # SQLite database (git-ignored)
├── test_steam.py           # manual Steam search smoke script
└── CHANGELOG.md
```

<br />

## Limitations: the honest version

1. **A watchlist belongs to one browser.** There's no login. Clearing site data or switching devices starts an empty list, although Telegram alerts for the old list keep coming. Use **Download backup** to move it. Signing in with Telegram would fix this properly.
2. **Free Render storage doesn't persist.** See the warning under [Deploy on Render](#deploy-on-render).
3. **One store region.** Every price comes from the `STEAM_COUNTRY` store, India by default, in ₹.
4. **Checks are every 3 hours, not live.** A price that drops and recovers between two checks is never seen.
5. **One server process per bot token.** Telegram allows one `getUpdates` poller at a time, so don't run several workers.
6. **Search depends on Steam's HTML.** The store search page is parsed, so a Steam markup change can break search until `parser.py` is updated. Price checks use Steam's JSON `appdetails` endpoint and are sturdier.
7. **The browser extension is a stale prototype.** Its popup opens the dashboard, but its background worker reads games from `chrome.storage`, which the app stopped writing when storage moved to the server. Its background checks don't run any more. The server's scheduler replaces them.

<br />

## Troubleshooting

<details>
<summary><b>The Telegram section says alerts aren't switched on</b></summary>

`TELEGRAM_BOT_TOKEN` isn't set in the server's environment. Set it and restart the server. On Render, add it under **Environment**, which restarts the service for you.
</details>

<details>
<summary><b>I pressed Start in Telegram but the page never says "Connected"</b></summary>

Either the code expired (they last 15 minutes) or the server isn't reading the bot's messages. Check the server log for `getUpdates failed`. A `Conflict` error means another process is polling the same token: stop the other one. Press **Cancel** and **Connect Telegram** again for a fresh code.
</details>

<details>
<summary><b>Every watchlist is empty after a deploy</b></summary>

The SQLite file was on Render's temporary disk. Attach a persistent disk and set `DATABASE_PATH` to a path on it. Visitors can restore their own lists from a downloaded backup.
</details>

<details>
<summary><b>Prices aren't being checked on Render</b></summary>

Open `/api/status`. If `last_run_at` is old, the instance probably slept after a restart, before its first self-ping. Add the uptime monitor on `/api/cron/tick` described in [Deploy on Render](#deploy-on-render), and make sure `SCHEDULER_ENABLED` isn't `0`.
</details>

<details>
<summary><b>Search says "Steam didn't respond"</b></summary>

The server couldn't reach the Steam store, or Steam rate-limited it. Wait a minute and try again. If it keeps failing while the store opens fine in a browser, Steam may have changed its search page markup: see limitation 6.
</details>

<details>
<summary><b>The page still looks like the old version</b></summary>

Your browser cached the old stylesheet. Press <kbd>Ctrl</kbd>+<kbd>F5</kbd> (<kbd>Cmd</kbd>+<kbd>Shift</kbd>+<kbd>R</kbd> on macOS).
</details>

<br />

## Changelog

| Version | What | Status |
|---|---|---|
| v1.0.0 | First release: Steam search, tracked games with targets, price history | Released 13 Aug 2026 |
| v1.0.1 | Local web release with JSON backup, then server-side storage per browser | Released 23 Aug 2026 |
| v1.1.0 | 3-hour server checks, Render keep-alive, per-user Telegram linking, redesign with light and dark themes | Released 20 Dec 2026 |
| Next | Sign in with Telegram so a watchlist follows you across devices | Planned |
| Next | Hosted database instead of SQLite | Planned |

The full notes are in [CHANGELOG.md](CHANGELOG.md).

<br />

## Browser extension prototype

`static/` also contains a Manifest V3 extension whose popup opens the dashboard. It expects the server to be running on `http://127.0.0.1:8000`. To load it in Chrome or Edge:

1. Open `chrome://extensions` or `edge://extensions` and turn on **Developer mode**.
2. Choose **Load unpacked** and select the repository's `static` folder, which holds `manifest.json`.
3. Click the Steam Tracker icon.

See limitation 7 for what no longer works in it.

<br />

## License

[MIT](LICENSE).

<br />

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-dark.svg" />
    <img src="docs/brand/logo.svg" alt="" width="40" />
  </picture><br />
  Designed and built by <a href="https://deveshacharya.is-a.dev"><b>Devesh Acharya</b></a>
</p>

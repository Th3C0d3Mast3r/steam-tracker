"""Telegram bot: per-user account linking and price-drop alerts.

Linking flow:
  1. The site asks the server for a one-time code (POST /api/telegram/link).
  2. The user opens t.me/<bot>?start=<code> (or sends the code to the bot).
  3. The poller below receives the message, matches the code and stores the chat id.

Updates are read with long polling (getUpdates), so the bot works locally and on
Render without a webhook. Only one server process should poll a given bot token.
"""

import html
import logging
import os
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import requests

from backend import database as db

log = logging.getLogger("steam_tracker.telegram")

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
CODE_TTL = timedelta(minutes=15)
CODE_PATTERN = re.compile(rf"^[{CODE_ALPHABET}]{{{CODE_LENGTH}}}$")

_bot_username: Optional[str] = os.getenv("TELEGRAM_BOT_USERNAME", "").lstrip("@") or None


class TelegramError(Exception):
    def __init__(self, status: int, description: str):
        super().__init__(description)
        self.status = status


def bot_token() -> str:
    return os.getenv("TELEGRAM_BOT_TOKEN", "").strip()


def is_enabled() -> bool:
    return bool(bot_token())


def call(method: str, payload: dict[str, Any] | None = None, timeout: float = 15) -> Any:
    response = requests.post(
        f"https://api.telegram.org/bot{bot_token()}/{method}",
        json=payload or {},
        timeout=timeout,
    )
    data = response.json()
    if not data.get("ok"):
        raise TelegramError(response.status_code, data.get("description", "unknown error"))
    return data["result"]


def get_bot_username() -> Optional[str]:
    global _bot_username
    if _bot_username or not is_enabled():
        return _bot_username
    try:
        _bot_username = call("getMe").get("username")
    except Exception as error:  # network hiccup; try again next time
        log.warning("getMe failed: %s", error)
    return _bot_username


def send_message(chat_id: str, text: str) -> None:
    call("sendMessage", {"chat_id": chat_id, "text": text, "parse_mode": "HTML"})


# --- Linking -------------------------------------------------------------------

def create_link_code(user_id: str) -> dict[str, Any]:
    code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
    expires_at = (datetime.now(timezone.utc) + CODE_TTL).isoformat()
    db.create_link_code(user_id, code, expires_at)
    username = get_bot_username()
    return {
        "code": code,
        "expires_at": expires_at,
        "bot_username": username,
        "deep_link": f"https://t.me/{username}?start={code}" if username else None,
    }


def link_status(user_id: str) -> dict[str, Any]:
    link = db.get_telegram_link(user_id)
    return {
        "enabled": is_enabled(),
        "bot_username": get_bot_username(),
        "linked": bool(link),
        "username": link["username"] if link else None,
        "linked_at": link["linked_at"] if link else None,
    }


# --- Outgoing alerts -------------------------------------------------------------

def format_price(price: Optional[float], currency: str) -> str:
    if price is None:
        return "N/A"
    symbol = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}.get(currency, f"{currency} ")
    return f"{symbol}{price:,.2f}"


def notify_price_drop(user_id: str, game: dict[str, Any], old_price: float, new_price: float) -> bool:
    """Send a drop alert to the user's linked chat. Returns True when sent."""
    if not is_enabled():
        return False
    link = db.get_telegram_link(user_id)
    if not link:
        return False

    currency = game.get("currency") or "INR"
    lines = [
        f"<b>{html.escape(game['name'])}</b> got cheaper",
        f"{format_price(old_price, currency)} → <b>{format_price(new_price, currency)}</b>",
    ]
    target = game.get("target_price") or 0
    if target > 0 and new_price <= target:
        lines.append(f"Below your target of {format_price(target, currency)}.")
    lines.append(game["url"])

    try:
        send_message(link["chat_id"], "\n".join(lines))
        return True
    except TelegramError as error:
        if error.status == 403:  # user blocked the bot
            db.delete_telegram_link(user_id)
        log.warning("Telegram send failed for %s: %s", user_id[:8], error)
    except Exception as error:
        log.warning("Telegram send failed for %s: %s", user_id[:8], error)
    return False


def send_test_message(user_id: str) -> bool:
    link = db.get_telegram_link(user_id)
    if not link or not is_enabled():
        return False
    send_message(link["chat_id"], "Test alert from Steam Tracker. You're all set.")
    return True


# --- Incoming messages -------------------------------------------------------------

HELP_TEXT = (
    "I send you a message when a game you track on Steam Tracker gets cheaper.\n\n"
    "To connect, open the site, choose <b>Connect Telegram</b>, and send me the code it shows.\n\n"
    "/list - games you're tracking\n"
    "/stop - stop alerts for this chat"
)


def handle_update(update: dict[str, Any]) -> None:
    message = update.get("message") or {}
    text = (message.get("text") or "").strip()
    chat = message.get("chat") or {}
    if not text or "id" not in chat:
        return
    chat_id = str(chat["id"])

    command, _, argument = text.partition(" ")
    command = command.split("@", 1)[0].lower()

    if command == "/stop":
        removed = db.delete_links_for_chat(chat_id)
        send_message(chat_id, "Alerts stopped." if removed else "This chat wasn't receiving alerts.")
        return
    if command == "/list":
        send_message(chat_id, _tracked_list(chat_id))
        return
    if command == "/help":
        send_message(chat_id, HELP_TEXT)
        return

    candidate = (argument if command == "/start" else text).strip().upper()
    if not candidate:
        send_message(chat_id, HELP_TEXT)
        return
    if not CODE_PATTERN.match(candidate):
        send_message(chat_id, "That doesn't look like a link code. " + "Codes are 8 characters, like <code>K7QM2XPA</code>.")
        return

    user_id = db.consume_link_code(candidate)
    if not user_id:
        send_message(chat_id, "That code is invalid or expired. Generate a new one on the site.")
        return

    name = chat.get("username") or chat.get("first_name") or chat.get("title")
    db.set_telegram_link(user_id, chat_id, name)
    count = len(db.list_games(user_id))
    send_message(
        chat_id,
        f"Connected. You'll hear from me when any of your {count} tracked "
        f"game{'s' if count != 1 else ''} drops in price.",
    )


def _tracked_list(chat_id: str) -> str:
    games = [game for user_id in db.list_users_for_chat(chat_id) for game in db.list_games(user_id)]
    if not games:
        return "Nothing tracked for this chat yet."
    rows = []
    for game in sorted(games, key=lambda g: g["name"].lower())[:40]:
        price = format_price(game["current_price"], game["currency"])
        target = format_price(game["target_price"], game["currency"])
        rows.append(f"• {html.escape(game['name'])} — {price} (target {target})")
    return "\n".join(rows)


def _poll_forever(stop: threading.Event) -> None:
    offset: Optional[int] = None
    try:
        call("deleteWebhook")  # getUpdates refuses to work while a webhook is set
    except Exception as error:
        log.warning("deleteWebhook failed: %s", error)
    get_bot_username()

    while not stop.is_set():
        try:
            updates = call(
                "getUpdates",
                {"timeout": 25, "offset": offset, "allowed_updates": ["message"]},
                timeout=35,
            )
        except Exception as error:
            log.warning("getUpdates failed: %s", error)
            stop.wait(10)
            continue
        for update in updates:
            offset = update["update_id"] + 1
            try:
                handle_update(update)
            except Exception:
                log.exception("Failed to handle Telegram update")


def start_polling(stop: threading.Event) -> Optional[threading.Thread]:
    if not is_enabled():
        log.info("TELEGRAM_BOT_TOKEN not set; Telegram alerts disabled")
        return None
    thread = threading.Thread(target=_poll_forever, args=(stop,), name="telegram-poller", daemon=True)
    thread.start()
    return thread

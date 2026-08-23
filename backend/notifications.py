import os
from typing import Optional

import requests


def send_telegram_price_drop(
    game_name: str,
    appid: int,
    old_price: float,
    new_price: float,
    currency: str,
    game_url: str,
) -> bool:
    """Send a Telegram alert when configured; return False when disabled."""
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not bot_token or not chat_id:
        return False

    message = (
        f"Steam price drop\n"
        f"{game_name}\n"
        f"{format_price(old_price, currency)} -> {format_price(new_price, currency)}\n"
        f"{game_url}"
    )
    response = requests.post(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        json={"chat_id": chat_id, "text": message},
        timeout=10,
    )
    response.raise_for_status()
    return True


def format_price(price: Optional[float], currency: str) -> str:
    if price is None:
        return "N/A"
    return f"{price:.2f} {currency}"

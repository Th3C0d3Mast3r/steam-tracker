"""Fetch current Steam prices for tracked games and record what changed."""

import logging
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from backend import database as db
from backend import telegram
from backend.models import PriceRecord
from backend.steam import SteamRateLimited, get_game_details

log = logging.getLogger("steam_tracker.refresh")

STEAM_COUNTRY = os.getenv("STEAM_COUNTRY", "in")
# Steam's appdetails endpoint allows roughly 200 requests per 5 minutes.
REQUEST_GAP_SECONDS = float(os.getenv("STEAM_REQUEST_GAP_SECONDS", "1.5"))
# An unchanged price is still written to history once a day, so charts keep a timeline.
HISTORY_HEARTBEAT = timedelta(hours=20)


def _fetch(appid: int):
    try:
        return get_game_details(appid, country=STEAM_COUNTRY)
    except SteamRateLimited:
        log.warning("Steam rate limit hit; pausing 60s")
        time.sleep(60)
        return get_game_details(appid, country=STEAM_COUNTRY)


def _should_log_history(user_id: str, appid: int, price: float, now: datetime) -> bool:
    last = db.get_last_history(user_id, appid)
    if not last or last["price"] is None:
        return True
    if abs(float(last["price"]) - price) > 0.001:
        return True
    try:
        last_time = datetime.fromisoformat(last["timestamp"].replace("Z", "+00:00"))
    except ValueError:
        return True
    return now - last_time >= HISTORY_HEARTBEAT


def apply_price(game: dict[str, Any], details) -> bool:
    """Store a fresh price for one user's tracked game. Returns True if an alert was sent."""
    if details is None or details.price is None:
        return False

    user_id, appid = game["user_id"], game["appid"]
    old_price = game["current_price"]
    new_price = float(details.price)
    now = datetime.now(timezone.utc)

    db.update_game_price(
        user_id, appid, new_price, details.original_price, details.discount,
        details.currency or game["currency"],
    )
    if _should_log_history(user_id, appid, new_price, now):
        db.add_history(user_id, appid, PriceRecord(
            appid=appid,
            price=new_price,
            original_price=details.original_price,
            discount=details.discount,
            timestamp=now.isoformat(),
        ))

    if old_price is not None and new_price < float(old_price) - 0.001:
        return telegram.notify_price_drop(user_id, game, float(old_price), new_price)
    return False


def refresh_user(user_id: str) -> dict[str, int]:
    """Refresh every game one user tracks (the manual Refresh button)."""
    summary = {"checked": 0, "updated": 0, "failed": 0, "alerts": 0}
    for index, game in enumerate(db.list_games(user_id)):
        if index:
            time.sleep(0.4)
        summary["checked"] += 1
        try:
            details = _fetch(game["appid"])
        except Exception as error:
            log.warning("Fetching %s failed: %s", game["appid"], error)
            details = None
        if details is None or details.price is None:
            summary["failed"] += 1
            continue
        game["user_id"] = user_id
        summary["alerts"] += int(apply_price(game, details))
        summary["updated"] += 1
    return summary


def refresh_everything() -> dict[str, int]:
    """Refresh every tracked game for every user, fetching each app from Steam once."""
    summary = {"apps": 0, "updated": 0, "failed": 0, "alerts": 0}
    for index, appid in enumerate(db.list_tracked_appids()):
        if index:
            time.sleep(REQUEST_GAP_SECONDS)
        summary["apps"] += 1
        try:
            details = _fetch(appid)
        except Exception as error:
            log.warning("Fetching %s failed: %s", appid, error)
            details = None
        if details is None or details.price is None:
            summary["failed"] += 1
            continue
        for game in db.list_trackers_for_appid(appid):
            try:
                summary["alerts"] += int(apply_price(game, details))
                summary["updated"] += 1
            except Exception:
                log.exception("Updating %s for a user failed", appid)
    return summary

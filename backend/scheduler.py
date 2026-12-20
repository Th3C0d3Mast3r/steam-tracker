"""Keep the server awake on Render and re-check Steam prices on a fixed interval.

Render's free web services sleep after ~15 minutes without inbound HTTP traffic,
which also stops any in-process background work. So the server calls its own
public URL (/api/cron/tick) every few minutes. That request counts as inbound
traffic, and the tick endpoint starts a full price refresh whenever one is due.

The last run time is stored in the database, so a restart doesn't reset the clock.
"""

import json
import logging
import os
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import requests

from backend import database as db
from backend.refresh import refresh_everything

log = logging.getLogger("steam_tracker.scheduler")

SCRAPE_INTERVAL = timedelta(hours=float(os.getenv("SCRAPE_INTERVAL_HOURS", "3")))
TICK_SECONDS = int(os.getenv("KEEP_ALIVE_INTERVAL_SECONDS", "600"))  # under Render's 15 min idle limit
FIRST_TICK_DELAY_SECONDS = 45

LAST_RUN_KEY = "scrape.last_run_at"
LAST_SUMMARY_KEY = "scrape.last_summary"

_run_lock = threading.Lock()


def public_tick_url() -> Optional[str]:
    """Where the self-ping goes. Render sets RENDER_EXTERNAL_URL automatically."""
    explicit = os.getenv("KEEP_ALIVE_URL", "").strip()
    if explicit:
        return explicit
    base = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    return f"{base}/api/cron/tick" if base else None


def _parse_time(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def status() -> dict[str, Any]:
    last_run = _parse_time(db.get_meta(LAST_RUN_KEY))
    summary = db.get_meta(LAST_SUMMARY_KEY)
    return {
        "running": _run_lock.locked(),
        "interval_hours": SCRAPE_INTERVAL.total_seconds() / 3600,
        "last_run_at": last_run.isoformat() if last_run else None,
        "next_run_at": (last_run + SCRAPE_INTERVAL).isoformat() if last_run else None,
        "last_summary": json.loads(summary) if summary else None,
    }


def is_due(now: Optional[datetime] = None) -> bool:
    last_run = _parse_time(db.get_meta(LAST_RUN_KEY))
    now = now or datetime.now(timezone.utc)
    return last_run is None or now - last_run >= SCRAPE_INTERVAL


def _run() -> None:
    started = datetime.now(timezone.utc)
    try:
        log.info("Scheduled price refresh started")
        summary = refresh_everything()
        summary["seconds"] = round((datetime.now(timezone.utc) - started).total_seconds())
        db.set_meta(LAST_SUMMARY_KEY, json.dumps(summary))
        log.info("Scheduled price refresh finished: %s", summary)
    except Exception:
        log.exception("Scheduled price refresh crashed")
    finally:
        # Record the start time even after a failure so a broken run can't loop every tick.
        db.set_meta(LAST_RUN_KEY, started.isoformat())
        _run_lock.release()


def start_refresh(force: bool = False) -> bool:
    """Start a background refresh if one is due (or forced) and none is running."""
    if not _run_lock.acquire(blocking=False):
        return False
    if not force and not is_due():
        _run_lock.release()
        return False
    threading.Thread(target=_run, name="price-refresh", daemon=True).start()
    return True


def _tick_loop(stop: threading.Event) -> None:
    url = public_tick_url()
    log.info("Scheduler on: refresh every %s, tick every %ss via %s",
             SCRAPE_INTERVAL, TICK_SECONDS, url or "in-process call")
    if stop.wait(FIRST_TICK_DELAY_SECONDS):
        return
    while True:
        if url:
            try:
                requests.get(url, timeout=20)
            except Exception as error:
                # The ping failed (DNS, cold proxy...): still make sure refreshes happen.
                log.warning("Self-ping failed: %s", error)
                start_refresh()
        else:
            start_refresh()
        if stop.wait(TICK_SECONDS):
            return


def start(stop: threading.Event) -> Optional[threading.Thread]:
    if os.getenv("SCHEDULER_ENABLED", "1") == "0":
        log.info("Scheduler disabled by SCHEDULER_ENABLED=0")
        return None
    thread = threading.Thread(target=_tick_loop, args=(stop,), name="scheduler", daemon=True)
    thread.start()
    return thread

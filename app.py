import hmac
import logging
import os
import re
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Query, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend import __version__, scheduler, telegram
from backend.refresh import refresh_user
from backend.steam import search_game, get_game_details
from backend.database import (
    add_history,
    delete_game,
    delete_telegram_link,
    get_game,
    import_data,
    list_games,
    list_all_history,
    list_history,
    upsert_game,
)
from backend.models import PriceRecord, TrackedGame


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

CRON_SECRET = os.getenv("CRON_SECRET", "").strip()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    stop = threading.Event()
    scheduler.start(stop)
    telegram.start_polling(stop)
    try:
        yield
    finally:
        stop.set()


class UserDataImport(BaseModel):
    tracked_games: list[TrackedGame]
    price_history: list[PriceRecord] = Field(default_factory=list)


def get_user_id(request: Request) -> str:
    user_id = request.headers.get("X-User-ID", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", user_id):
        raise HTTPException(status_code=401, detail="A valid browser account is required")
    return user_id

app = FastAPI(
    title="Steam Tracker API",
    description="Backend API for Steam Price Tracker",
    version=__version__,
    lifespan=lifespan,
)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def revalidate_frontend_files(request: Request, call_next):
    """Make browsers check for a newer page, CSS or JS before reusing a cached copy.

    Without a Cache-Control header, browsers guess how long to keep static files,
    so visitors kept seeing the old design for hours after a deploy. "no-cache"
    still lets them reuse the file, but only after the server confirms it hasn't
    changed (a small 304 response, using the ETag StaticFiles already sends).
    """
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response

@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "Steam Tracker API", "version": __version__}


@app.get("/api/tracked-games")
def api_list_tracked_games(request: Request):
    return list_games(get_user_id(request))


@app.post("/api/tracked-games")
def api_add_tracked_game(game: TrackedGame, request: Request):
    user_id = get_user_id(request)
    saved_game = upsert_game(user_id, game)
    if game.current_price is not None:
        add_history(
            user_id,
            game.appid,
            PriceRecord(
                appid=game.appid,
                price=game.current_price,
                original_price=game.original_price,
                discount=game.discount,
                timestamp=game.date_added or datetime.now(timezone.utc).isoformat(),
            ),
        )
    return saved_game


@app.patch("/api/tracked-games/{appid}")
def api_update_tracked_game(appid: int, game: TrackedGame, request: Request):
    user_id = get_user_id(request)
    if game.appid != appid:
        raise HTTPException(status_code=400, detail="appid does not match the URL")
    if not get_game(user_id, appid):
        raise HTTPException(status_code=404, detail="Tracked game not found")
    return upsert_game(user_id, game)


@app.delete("/api/tracked-games/{appid}")
def api_delete_tracked_game(appid: int, request: Request):
    if not delete_game(get_user_id(request), appid):
        raise HTTPException(status_code=404, detail="Tracked game not found")
    return {"deleted": True}


@app.get("/api/tracked-games/{appid}/history")
def api_get_price_history(appid: int, request: Request):
    user_id = get_user_id(request)
    if not get_game(user_id, appid):
        raise HTTPException(status_code=404, detail="Tracked game not found")
    return list_history(user_id, appid)


@app.get("/api/price-history")
def api_get_all_price_history(request: Request):
    return list_all_history(get_user_id(request))


@app.post("/api/tracked-games/{appid}/history")
def api_add_price_history(appid: int, record: PriceRecord, request: Request):
    user_id = get_user_id(request)
    if not get_game(user_id, appid) or record.appid != appid:
        raise HTTPException(status_code=404, detail="Tracked game not found")
    return add_history(user_id, appid, record)


@app.post("/api/data/import")
def api_import_data(data: UserDataImport, request: Request):
    import_data(get_user_id(request), data.tracked_games, data.price_history)
    return {"imported": True}

@app.get("/api/search")
def api_search_game(
    q: str = Query(..., min_length=1, description="Search query string"),
    country: str = Query("in", description="Country code (e.g. in, us)"),
    limit: int = Query(10, ge=1, le=50, description="Max search results")
):
    try:
        results = search_game(name=q, country=country, limit=limit)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch search results from Steam: {str(e)}")

@app.get("/api/game/{appid}")
def api_get_game_details(
    appid: int,
    country: str = Query("in", description="Country code")
):
    try:
        game = get_game_details(appid=appid, country=country)
        if not game:
            raise HTTPException(status_code=404, detail="Game not found or failed to fetch details")
        return game
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch game details: {str(e)}")


@app.post("/api/tracked-games/refresh")
def api_refresh_tracked_games(request: Request):
    """Fetch fresh Steam prices for this user's games now."""
    return refresh_user(get_user_id(request))


@app.get("/api/status")
def api_status():
    return {
        "version": __version__,
        "scheduler": scheduler.status(),
        "telegram_enabled": telegram.is_enabled(),
    }


# --- Scheduled refresh -----------------------------------------------------------
# /api/cron/tick is what the server pings on itself to stay awake. It is safe to
# expose: it only starts a refresh when one is due. An outside uptime monitor
# (UptimeRobot, cron-job.org) can hit it too, as a backup.

@app.api_route("/api/cron/tick", methods=["GET", "POST", "HEAD"])
def api_cron_tick():
    started = scheduler.start_refresh()
    return {"started": started, **scheduler.status()}


@app.post("/api/cron/refresh")
def api_cron_force_refresh(request: Request, secret: str = Query("", alias="secret")):
    provided = request.headers.get("X-Cron-Secret") or secret
    if not CRON_SECRET or not hmac.compare_digest(provided, CRON_SECRET):
        raise HTTPException(status_code=403, detail="Invalid cron secret")
    started = scheduler.start_refresh(force=True)
    return {"started": started, **scheduler.status()}


# --- Telegram ------------------------------------------------------------------------

@app.get("/api/telegram")
def api_telegram_status(request: Request):
    return telegram.link_status(get_user_id(request))


@app.post("/api/telegram/link")
def api_telegram_create_link(request: Request):
    user_id = get_user_id(request)
    if not telegram.is_enabled():
        raise HTTPException(status_code=503, detail="Telegram alerts aren't configured on this server")
    return telegram.create_link_code(user_id)


@app.post("/api/telegram/test")
def api_telegram_test(request: Request):
    try:
        sent = telegram.send_test_message(get_user_id(request))
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Telegram rejected the message: {error}")
    if not sent:
        raise HTTPException(status_code=409, detail="Telegram isn't connected")
    return {"sent": True}


@app.delete("/api/telegram")
def api_telegram_unlink(request: Request):
    return {"unlinked": delete_telegram_link(get_user_id(request))}

# Mount static files directory
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
def read_root():
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Steam Tracker API is running. Frontend static/index.html not found."}


if os.path.exists(static_dir):
    app.mount("/", StaticFiles(directory=static_dir), name="frontend")
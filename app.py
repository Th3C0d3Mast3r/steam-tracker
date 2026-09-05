import os
import asyncio
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from urllib.request import urlopen

from fastapi import FastAPI, Query, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.notifications import send_telegram_price_drop
from backend.steam import search_game, get_game_details
from backend.database import (
    add_history,
    delete_game,
    get_game,
    import_data,
    list_games,
    list_all_history,
    list_history,
    upsert_game,
)
from backend.models import PriceRecord, TrackedGame


KEEP_ALIVE_URL = os.getenv("KEEP_ALIVE_URL")
KEEP_ALIVE_INTERVAL_SECONDS = int(os.getenv("KEEP_ALIVE_INTERVAL_SECONDS", "180"))


def ping_keep_alive_url() -> None:
    with urlopen(KEEP_ALIVE_URL, timeout=10) as response:
        response.read(1)


async def keep_alive_loop() -> None:
    while True:
        await asyncio.sleep(KEEP_ALIVE_INTERVAL_SECONDS)
        try:
            await asyncio.to_thread(ping_keep_alive_url)
        except Exception as error:
            print(f"Keep-alive request failed: {error}")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    keep_alive_task = None
    if KEEP_ALIVE_URL:
        keep_alive_task = asyncio.create_task(keep_alive_loop())
    try:
        yield
    finally:
        if keep_alive_task:
            keep_alive_task.cancel()
            await asyncio.gather(keep_alive_task, return_exceptions=True)


class PriceDropNotification(BaseModel):
    game_name: str = Field(min_length=1, max_length=200)
    appid: int = Field(gt=0)
    old_price: float = Field(ge=0)
    new_price: float = Field(ge=0)
    currency: str = Field(min_length=1, max_length=10)
    game_url: str = Field(min_length=1, max_length=500)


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
    version="1.0.0",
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

@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "Steam Tracker API"}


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


@app.post("/api/notifications/price-drop")
def notify_price_drop(notification: PriceDropNotification):
    if notification.new_price >= notification.old_price:
        return {"sent": False, "reason": "price_not_lower"}

    try:
        sent = send_telegram_price_drop(
            game_name=notification.game_name,
            appid=notification.appid,
            old_price=notification.old_price,
            new_price=notification.new_price,
            currency=notification.currency,
            game_url=notification.game_url,
        )
        return {"sent": sent, "reason": "telegram_not_configured" if not sent else None}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to send Telegram notification: {str(e)}")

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
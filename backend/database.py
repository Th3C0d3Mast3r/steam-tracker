import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.models import PriceRecord, TrackedGame


DEFAULT_DATABASE_PATH = Path(__file__).resolve().parent.parent / "storage" / "steam_tracker.db"
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(DEFAULT_DATABASE_PATH)))


def get_connection() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_database() -> None:
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS tracked_games (
                user_id TEXT NOT NULL,
                appid INTEGER NOT NULL,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                image TEXT NOT NULL,
                target_price REAL NOT NULL,
                current_price REAL,
                original_price REAL,
                discount INTEGER NOT NULL DEFAULT 0,
                currency TEXT NOT NULL,
                release_date TEXT,
                review_summary TEXT,
                date_added TEXT NOT NULL,
                PRIMARY KEY (user_id, appid)
            );

            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                appid INTEGER NOT NULL,
                price REAL,
                original_price REAL,
                discount INTEGER NOT NULL DEFAULT 0,
                timestamp TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_price_history_user_game
                ON price_history (user_id, appid, timestamp);
            """
        )


def row_to_game(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def row_to_history(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def list_games(user_id: str) -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM tracked_games WHERE user_id = ? ORDER BY date_added DESC",
            (user_id,),
        ).fetchall()
    return [row_to_game(row) for row in rows]


def get_game(user_id: str, appid: int) -> dict[str, Any] | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM tracked_games WHERE user_id = ? AND appid = ?",
            (user_id, appid),
        ).fetchone()
    return row_to_game(row) if row else None


def upsert_game(user_id: str, game: TrackedGame) -> dict[str, Any]:
    values = game.model_dump()
    date_added = values.pop("date_added") or datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO tracked_games (
                user_id, appid, name, url, image, target_price, current_price,
                original_price, discount, currency, release_date, review_summary, date_added
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, appid) DO UPDATE SET
                name = excluded.name,
                url = excluded.url,
                image = excluded.image,
                target_price = excluded.target_price,
                current_price = excluded.current_price,
                original_price = excluded.original_price,
                discount = excluded.discount,
                currency = excluded.currency,
                release_date = excluded.release_date,
                review_summary = excluded.review_summary
            """,
            (
                user_id,
                values["appid"],
                values["name"],
                values["url"],
                values["image"],
                values["target_price"],
                values["current_price"],
                values["original_price"],
                values["discount"],
                values["currency"],
                values["release_date"],
                values["review_summary"],
                date_added,
            ),
        )
        row = connection.execute(
            "SELECT * FROM tracked_games WHERE user_id = ? AND appid = ?",
            (user_id, game.appid),
        ).fetchone()
    return row_to_game(row)


def delete_game(user_id: str, appid: int) -> bool:
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM price_history WHERE user_id = ? AND appid = ?",
            (user_id, appid),
        )
        result = connection.execute(
            "DELETE FROM tracked_games WHERE user_id = ? AND appid = ?",
            (user_id, appid),
        )
    return result.rowcount > 0


def list_history(user_id: str, appid: int) -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM price_history WHERE user_id = ? AND appid = ? ORDER BY timestamp",
            (user_id, appid),
        ).fetchall()
    return [row_to_history(row) for row in rows]


def list_all_history(user_id: str) -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM price_history WHERE user_id = ? ORDER BY timestamp",
            (user_id,),
        ).fetchall()
    return [row_to_history(row) for row in rows]


def add_history(user_id: str, appid: int, record: PriceRecord) -> dict[str, Any]:
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO price_history (user_id, appid, price, original_price, discount, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, appid, record.price, record.original_price, record.discount, record.timestamp),
        )
        row = connection.execute(
            "SELECT * FROM price_history WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return row_to_history(row)


def import_data(user_id: str, games: list[TrackedGame], history: list[PriceRecord]) -> None:
    with get_connection() as connection:
        for game in games:
            values = game.model_dump()
            date_added = values.pop("date_added") or datetime.now(timezone.utc).isoformat()
            connection.execute(
                """
                INSERT INTO tracked_games (
                    user_id, appid, name, url, image, target_price, current_price,
                    original_price, discount, currency, release_date, review_summary, date_added
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, appid) DO UPDATE SET
                    name = excluded.name, url = excluded.url, image = excluded.image,
                    target_price = excluded.target_price, current_price = excluded.current_price,
                    original_price = excluded.original_price, discount = excluded.discount,
                    currency = excluded.currency, release_date = excluded.release_date,
                    review_summary = excluded.review_summary
                """,
                (user_id, values["appid"], values["name"], values["url"], values["image"],
                 values["target_price"], values["current_price"], values["original_price"],
                 values["discount"], values["currency"], values["release_date"],
                 values["review_summary"], date_added),
            )
        for record in history:
            connection.execute(
                """
                INSERT INTO price_history (user_id, appid, price, original_price, discount, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, record.appid, record.price, record.original_price, record.discount, record.timestamp),
            )


init_database()

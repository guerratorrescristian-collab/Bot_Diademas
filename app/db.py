from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.utils import now_iso


BOT_STATES = {"menu", "catalogo_link", "buscando", "resultados", "detalle", "checkout", "humano"}


class Database:
    def __init__(self, database_url: str) -> None:
        self.db_path = self._extract_sqlite_path(database_url)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @staticmethod
    def _extract_sqlite_path(database_url: str) -> str:
        prefix = "sqlite:///"
        if database_url.startswith(prefix):
            return database_url[len(prefix) :]
        return database_url

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    user_id TEXT PRIMARY KEY,
                    username TEXT,
                    full_name TEXT,
                    state TEXT NOT NULL,
                    selected_product_id TEXT,
                    last_results_json TEXT,
                    checkout_json TEXT,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    message TEXT NOT NULL,
                    state TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    order_code TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    product_id TEXT NOT NULL,
                    product_name TEXT NOT NULL,
                    price INTEGER NOT NULL,
                    delivery TEXT NOT NULL,
                    commune TEXT,
                    payment TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    def get_session(self, user_id: str) -> dict[str, Any]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE user_id = ?", (user_id,)).fetchone()
            if not row:
                return {
                    "user_id": user_id,
                    "state": "menu",
                    "selected_product_id": None,
                    "last_results": [],
                    "checkout": {},
                }
            return {
                "user_id": row["user_id"],
                "username": row["username"],
                "full_name": row["full_name"],
                "state": row["state"],
                "selected_product_id": row["selected_product_id"],
                "last_results": json.loads(row["last_results_json"] or "[]"),
                "checkout": json.loads(row["checkout_json"] or "{}"),
            }

    def upsert_session(
        self,
        user_id: str,
        username: str,
        full_name: str,
        state: str,
        selected_product_id: str | None,
        last_results: list[dict[str, Any]],
        checkout: dict[str, Any],
    ) -> None:
        if state not in BOT_STATES:
            state = "menu"
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO sessions (user_id, username, full_name, state, selected_product_id, last_results_json, checkout_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username=excluded.username,
                    full_name=excluded.full_name,
                    state=excluded.state,
                    selected_product_id=excluded.selected_product_id,
                    last_results_json=excluded.last_results_json,
                    checkout_json=excluded.checkout_json,
                    updated_at=excluded.updated_at
                """,
                (
                    user_id,
                    username,
                    full_name,
                    state,
                    selected_product_id,
                    json.dumps(last_results, ensure_ascii=False),
                    json.dumps(checkout, ensure_ascii=False),
                    now_iso(),
                ),
            )

    def log_message(self, user_id: str, direction: str, message: str, state: str) -> None:
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO messages_log (user_id, direction, message, state, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, direction, message, state, now_iso()),
            )

    def create_order(
        self,
        order_code: str,
        user_id: str,
        product_id: str,
        product_name: str,
        price: int,
        delivery: str,
        commune: str,
        payment: str,
        status: str,
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO orders (
                    order_code, user_id, product_id, product_name, price, delivery, commune, payment, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (order_code, user_id, product_id, product_name, price, delivery, commune, payment, status, now_iso()),
            )

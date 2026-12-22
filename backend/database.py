"""SQLite database setup, seed data, and parameterized CRUD operations."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .auth import hash_password

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "equipment.db"

SEED_USERS = [
    ("operator", "eyerov123", "operator"),
    ("admin", "admin123", "admin"),
]

SEED_EQUIPMENT = [
    ("EyeROV TUNA #01", "ROV Unit", "In Use"),
    ("4K Subsea Camera A", "Camera", "Available"),
    ("Multibeam Sonar M750d", "Sonar", "Available"),
    ("T200 Thruster Set (Spare)", "Thruster", "Maintenance"),
    ("150m Fiber Optic Tether", "Tether", "In Use"),
    ("Li-Ion Battery Pack B2", "Power / Battery", "Faulty"),
]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_db_path() -> Path:
    return Path(os.getenv("EQUIPMENT_DB_PATH", DEFAULT_DB_PATH))


def get_connection() -> sqlite3.Connection:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    """Create tables if missing and insert sample records on first run."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'operator',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS equipment (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('Available', 'In Use', 'Maintenance', 'Faulty')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

        # Seed demo accounts if they don't exist yet
        now = _utc_now_iso()
        for username, plain_password, role in SEED_USERS:
            exists = conn.execute(
                "SELECT 1 FROM users WHERE username = ?", (username,)
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                    (username, hash_password(plain_password), role, now),
                )

        # Seed realistic ROV equipment only when the table is completely empty
        count = conn.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]
        if count == 0:
            for name, eq_type, eq_status in SEED_EQUIPMENT:
                conn.execute(
                    """
                    INSERT INTO equipment (name, type, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (name, eq_type, eq_status, now, now),
                )


def get_user_by_username(username: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, role FROM users WHERE username = ?",
            (username.strip(),),
        ).fetchone()
        return dict(row) if row else None


def list_equipment(status_filter: str | None = None, search: str | None = None) -> list[dict]:
    query = "SELECT id, name, type, status, created_at, updated_at FROM equipment"
    clauses: list[str] = []
    params: list[str] = []

    if status_filter and status_filter != "All":
        clauses.append("status = ?")
        params.append(status_filter)

    if search and search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(name LIKE ? OR type LIKE ?)")
        params.extend([like, like])

    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def get_equipment(item_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, type, status, created_at, updated_at FROM equipment WHERE id = ?",
            (item_id,),
        ).fetchone()
        return dict(row) if row else None


def create_equipment(name: str, eq_type: str, eq_status: str) -> dict:
    now = _utc_now_iso()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO equipment (name, type, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name.strip(), eq_type.strip(), eq_status, now, now),
        )
        new_id = cursor.lastrowid
        row = conn.execute(
            "SELECT id, name, type, status, created_at, updated_at FROM equipment WHERE id = ?",
            (new_id,),
        ).fetchone()
        return dict(row)


def update_equipment(item_id: int, name: str, eq_type: str, eq_status: str) -> dict | None:
    now = _utc_now_iso()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            UPDATE equipment
            SET name = ?, type = ?, status = ?, updated_at = ?
            WHERE id = ?
            """,
            (name.strip(), eq_type.strip(), eq_status, now, item_id),
        )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT id, name, type, status, created_at, updated_at FROM equipment WHERE id = ?",
            (item_id,),
        ).fetchone()
        return dict(row)


def update_equipment_status(item_id: int, eq_status: str) -> dict | None:
    now = _utc_now_iso()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            UPDATE equipment
            SET status = ?, updated_at = ?
            WHERE id = ?
            """,
            (eq_status, now, item_id),
        )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT id, name, type, status, created_at, updated_at FROM equipment WHERE id = ?",
            (item_id,),
        ).fetchone()
        return dict(row)


def delete_equipment(item_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, type, status, created_at, updated_at FROM equipment WHERE id = ?",
            (item_id,),
        ).fetchone()
        if not row:
            return None
        conn.execute("DELETE FROM equipment WHERE id = ?", (item_id,))
        return dict(row)

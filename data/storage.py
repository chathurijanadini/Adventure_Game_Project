from __future__ import annotations



import os
import sqlite3
import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple


DB_FILE = "adventure_math_quest.db"
LEADERBOARD_MAX_ENTRIES = 3




def _db_path() -> str:
    base = Path(os.path.dirname(os.path.abspath(__file__))).parent
    return str(base / "data" / DB_FILE)


def _now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


def _ensure_parent_dir(path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)


def create_connection() -> sqlite3.Connection:
    path = _db_path()
    _ensure_parent_dir(path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema() -> None:
    conn = create_connection()
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                city TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                score INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def _hash_password(password: str, salt: str) -> str:
    # Requirement: secure virtual identity storage (salted hashing).
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


def create_user(username: str, password: str, city: str = "") -> Tuple[bool, str]:
    init_schema()
    salt = secrets.token_hex(16)
    password_hash = _hash_password(password, salt)

    conn = create_connection()
    try:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO users (username, password_hash, salt, city, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username, password_hash, salt, city, _now_iso()),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            return False, "Username already exists."
    finally:
        conn.close()

    return True, "User registered successfully."


def verify_login(username: str, password: str) -> Tuple[bool, str]:
    init_schema()
    conn = create_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT password_hash, salt FROM users WHERE username = ?",
            (username,),
        )
        row = cur.fetchone()
        if row is None:
            return False, "User not found."

        expected = row["password_hash"]
        salt = row["salt"]
        if _hash_password(password, salt) != expected:
            return False, "Incorrect password."
    finally:
        conn.close()

    return True, "Login successful."


def get_user_city(username: str) -> str:
    init_schema()
    conn = create_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT city FROM users WHERE username = ?", (username,))
        row = cur.fetchone()
        return row["city"] if row and row["city"] else ""
    finally:
        conn.close()


def record_score(username: str, score: int) -> None:
    init_schema()
    conn = create_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO scores (username, score, created_at)
            VALUES (?, ?, ?)
            """,
            (username, score, _now_iso()),
        )
        conn.commit()

        # Requirement: keep leaderboard small and meaningful.
        # After inserting a new score, keep only the top N (highest scores),
        # and delete remaining lower scores automatically.
        cur.execute(
            """
            DELETE FROM scores
            WHERE id NOT IN (
                SELECT id
                FROM scores
                ORDER BY score DESC, created_at ASC
                LIMIT ?
            )
            """,
            (LEADERBOARD_MAX_ENTRIES,),
        )
        conn.commit()
    finally:
        conn.close()


@dataclass
class LeaderboardEntry:
    username: str
    score: int
    created_at: str


def get_top_scores(limit: int = 25) -> List[LeaderboardEntry]:
    init_schema()
    conn = create_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT username, score, created_at
            FROM scores
            ORDER BY score DESC, created_at ASC
            LIMIT ?
            """,
            (limit,),
        )
        rows = cur.fetchall()
        return [
            LeaderboardEntry(
                username=row["username"],
                score=int(row["score"]),
                created_at=row["created_at"],
            )
            for row in rows
        ]
    finally:
        conn.close()


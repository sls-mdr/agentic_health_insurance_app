"""Thumbs up/down per answer, in table ``feedback`` of the app's SQLite file."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

_SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback (
    thread_id TEXT NOT NULL,
    message_id TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK (rating IN (1, -1)),
    model TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (thread_id, message_id)
)
"""


def _share(positive: int, count: int) -> float | None:
    return positive / count if count else None


class FeedbackStore:
    """One rating per (thread_id, message_id); a new rating replaces the old one."""

    def __init__(self, db_path: str | Path):
        self._path = Path(db_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn, conn:
            conn.execute(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=10)

    def add(self, thread_id: str, message_id: str, rating: Literal[1, -1], model: str) -> None:
        if rating not in (1, -1):
            raise ValueError("rating must be 1 or -1")
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO feedback (thread_id, message_id, rating, model, created_at) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT (thread_id, message_id) DO UPDATE SET "
                "rating = excluded.rating, model = excluded.model, "
                "created_at = excluded.created_at",
                (thread_id, message_id, rating, model, datetime.now(UTC).isoformat()),
            )

    def summary(self) -> dict:
        """count, share_positive (None without ratings) and the same per model."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT model, COUNT(*), SUM(rating = 1) FROM feedback "
                "GROUP BY model ORDER BY model"
            ).fetchall()
        by_model = {m: {"count": n, "share_positive": _share(pos, n)} for m, n, pos in rows}
        count = sum(n for _, n, _ in rows)
        positive = sum(pos for _, _, pos in rows)
        return {"count": count, "share_positive": _share(positive, count), "by_model": by_model}

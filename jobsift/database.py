from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any


class JobDatabase:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.path)
        self._connection.row_factory = sqlite3.Row
        self.initialize()

    def initialize(self) -> None:
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS processed_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dedupe_key TEXT NOT NULL UNIQUE,
                channel TEXT NOT NULL,
                message_id INTEGER,
                message_hash TEXT NOT NULL,
                apply_link TEXT,
                company TEXT,
                role TEXT,
                priority TEXT,
                relevant INTEGER NOT NULL,
                raw_message TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()

    def seen(self, dedupe_key: str) -> bool:
        row = self._connection.execute(
            "SELECT 1 FROM processed_jobs WHERE dedupe_key = ? LIMIT 1",
            (dedupe_key,),
        ).fetchone()
        return row is not None

    def save_processed(
        self,
        *,
        dedupe_key: str,
        channel: str,
        message_id: int | None,
        raw_message: str,
        classification: dict[str, Any],
    ) -> None:
        self._connection.execute(
            """
            INSERT OR IGNORE INTO processed_jobs (
                dedupe_key,
                channel,
                message_id,
                message_hash,
                apply_link,
                company,
                role,
                priority,
                relevant,
                raw_message
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dedupe_key,
                channel,
                message_id,
                message_hash(raw_message),
                classification.get("apply_link") or None,
                classification.get("company") or None,
                classification.get("role") or None,
                classification.get("priority") or "IGNORE",
                1 if classification.get("relevant") else 0,
                raw_message,
            ),
        )
        self._connection.commit()


def message_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dedupe_key_for(text: str, apply_link: str | None = None) -> str:
    normalized_link = (apply_link or "").strip().lower()
    if normalized_link:
        return f"link:{normalized_link}"
    return f"hash:{message_hash(text)}"


from __future__ import annotations

from ..db import connect
from ...utils.time import now_iso


class SettingsRepository:
    def get(self, key: str) -> str | None:
        with connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else None

    def set(self, key: str, value: str) -> None:
        now = now_iso()
        with connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, value, now, now),
            )

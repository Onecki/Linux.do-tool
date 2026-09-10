from __future__ import annotations

from dataclasses import dataclass

from ..db import connect
from ...utils.time import now_iso


@dataclass(slots=True)
class TopicRecord:
    id: int
    topic_id: str
    title: str
    url: str
    category: str | None
    excerpt: str | None
    content: str | None
    read_at: str
    duration_seconds: int
    selected_for_draft: int


class TopicRepository:
    def create(self, *, topic_id: str, title: str, url: str, category: str | None, excerpt: str | None, content: str, duration_seconds: int) -> int:
        now = now_iso()
        with connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO topics
                (topic_id, title, url, category, excerpt, content, read_at, duration_seconds, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (topic_id, title, url, category, excerpt, content, now, duration_seconds, now, now),
            )
            return int(cursor.lastrowid)

    def has_topic(self, topic_id: str) -> bool:
        with connect() as conn:
            row = conn.execute("SELECT 1 FROM topics WHERE topic_id = ? LIMIT 1", (topic_id,)).fetchone()
        return row is not None

    def mark_selected(self, topic_id: str) -> None:
        with connect() as conn:
            conn.execute(
                "UPDATE topics SET selected_for_draft = 1, updated_at = ? WHERE topic_id = ?",
                (now_iso(), topic_id),
            )

    def find_recent_read_topics(self, limit: int) -> list[TopicRecord]:
        with connect() as conn:
            rows = conn.execute("SELECT * FROM topics ORDER BY read_at DESC, id DESC LIMIT ?", (limit,)).fetchall()
        return [self._row_to_topic(row) for row in rows]

    def find_draft_candidates(self, limit: int) -> list[TopicRecord]:
        with connect() as conn:
            rows = conn.execute(
                """
                SELECT *
                FROM topics
                WHERE selected_for_draft = 0
                ORDER BY read_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._row_to_topic(row) for row in rows]

    def _row_to_topic(self, row: object) -> TopicRecord:
        return TopicRecord(
            id=int(row["id"]),
            topic_id=str(row["topic_id"]),
            title=str(row["title"]),
            url=str(row["url"]),
            category=row["category"],
            excerpt=row["excerpt"],
            content=row["content"],
            read_at=str(row["read_at"]),
            duration_seconds=int(row["duration_seconds"]),
            selected_for_draft=int(row["selected_for_draft"]),
        )

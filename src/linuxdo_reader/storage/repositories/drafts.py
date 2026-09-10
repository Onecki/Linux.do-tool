from __future__ import annotations

from dataclasses import dataclass

from ..db import connect
from ...utils.time import now_iso


@dataclass(slots=True)
class DraftRecord:
    id: int
    topic_id: str
    topic_url: str
    draft_group_id: str
    draft_index: int
    draft_text: str
    status: str
    feishu_message_id: str | None
    created_at: str
    approved_at: str | None
    published_at: str | None
    expired_at: str | None
    failed_reason: str | None
    updated_at: str


class DraftRepository:
    def create_group(self, topic_id: str, topic_url: str, draft_group_id: str, texts: list[str]) -> list[DraftRecord]:
        now = now_iso()
        ids: list[int] = []
        with connect() as conn:
            for index, text in enumerate(texts):
                cursor = conn.execute(
                    """
                    INSERT INTO reply_drafts
                    (topic_id, topic_url, draft_group_id, draft_index, draft_text, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)
                    """,
                    (topic_id, topic_url, draft_group_id, index, text, now, now),
                )
                ids.append(int(cursor.lastrowid))
        return [draft for draft in (self.get_by_id(draft_id) for draft_id in ids) if draft is not None]

    def get_by_id(self, draft_id: int) -> DraftRecord | None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM reply_drafts WHERE id = ?", (draft_id,)).fetchone()
        return self._row_to_draft(row) if row else None

    def get_group(self, group_id: str) -> list[DraftRecord]:
        with connect() as conn:
            rows = conn.execute(
                "SELECT * FROM reply_drafts WHERE draft_group_id = ? ORDER BY draft_index ASC",
                (group_id,),
            ).fetchall()
        return [self._row_to_draft(row) for row in rows]

    def set_feishu_message(self, group_id: str, message_id: str) -> None:
        with connect() as conn:
            conn.execute(
                "UPDATE reply_drafts SET feishu_message_id = ?, updated_at = ? WHERE draft_group_id = ?",
                (message_id, now_iso(), group_id),
            )

    def update_status(self, draft_id: int, status: str, failed_reason: str | None = None) -> None:
        now = now_iso()
        timestamp_field = {
            "approved": "approved_at",
            "published": "published_at",
            "expired": "expired_at",
        }.get(status)
        with connect() as conn:
            if timestamp_field:
                conn.execute(
                    f"UPDATE reply_drafts SET status = ?, {timestamp_field} = ?, failed_reason = ?, updated_at = ? WHERE id = ?",
                    (status, now, failed_reason, now, draft_id),
                )
            else:
                conn.execute(
                    "UPDATE reply_drafts SET status = ?, failed_reason = ?, updated_at = ? WHERE id = ?",
                    (status, failed_reason, now, draft_id),
                )

    def mark_group_skipped(self, group_id: str) -> None:
        with connect() as conn:
            conn.execute(
                "UPDATE reply_drafts SET status = 'skipped', updated_at = ? WHERE draft_group_id = ? AND status = 'pending'",
                (now_iso(), group_id),
            )

    def mark_topic_pending_skipped(self, topic_id: str) -> None:
        with connect() as conn:
            conn.execute(
                "UPDATE reply_drafts SET status = 'skipped', updated_at = ? WHERE topic_id = ? AND status = 'pending'",
                (now_iso(), topic_id),
            )

    def expire_older_than(self, cutoff_iso: str) -> int:
        now = now_iso()
        with connect() as conn:
            cursor = conn.execute(
                """
                UPDATE reply_drafts
                SET status = 'expired', expired_at = ?, updated_at = ?
                WHERE status = 'pending' AND created_at < ?
                """,
                (now, now, cutoff_iso),
            )
            return cursor.rowcount

    def has_published_topic(self, topic_id: str) -> bool:
        with connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM published_topics WHERE topic_id = ? LIMIT 1",
                (topic_id,),
            ).fetchone()
        return row is not None

    def create_published_topic(self, topic_id: str, topic_url: str, draft_id: int, text: str) -> None:
        now = now_iso()
        with connect() as conn:
            conn.execute(
                """
                INSERT INTO published_topics (topic_id, topic_url, draft_id, published_text, published_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (topic_id, topic_url, draft_id, text, now, now),
            )

    def _row_to_draft(self, row: object) -> DraftRecord:
        return DraftRecord(
            id=int(row["id"]),
            topic_id=str(row["topic_id"]),
            topic_url=str(row["topic_url"]),
            draft_group_id=str(row["draft_group_id"]),
            draft_index=int(row["draft_index"]),
            draft_text=str(row["draft_text"]),
            status=str(row["status"]),
            feishu_message_id=row["feishu_message_id"],
            created_at=str(row["created_at"]),
            approved_at=row["approved_at"],
            published_at=row["published_at"],
            expired_at=row["expired_at"],
            failed_reason=row["failed_reason"],
            updated_at=str(row["updated_at"]),
        )

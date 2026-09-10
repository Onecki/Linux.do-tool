from __future__ import annotations

from dataclasses import dataclass

from ..db import connect
from ...utils.time import now_iso


@dataclass(slots=True)
class DailyRun:
    id: int
    run_date: str
    planned_read_count: int
    actual_read_count: int
    planned_draft_count: int
    actual_draft_count: int
    status: str


class RunRepository:
    def find_by_date(self, run_date: str) -> DailyRun | None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM daily_runs WHERE run_date = ?", (run_date,)).fetchone()
        return self._row_to_daily_run(row) if row else None

    def create(self, run_date: str, planned_read_count: int, planned_draft_count: int) -> int:
        now = now_iso()
        with connect() as conn:
            conn.execute(
                """
                INSERT INTO daily_runs
                (run_date, planned_read_count, planned_draft_count, status, started_at, created_at, updated_at)
                VALUES (?, ?, ?, 'running', ?, ?, ?)
                ON CONFLICT(run_date) DO UPDATE SET
                  planned_read_count=excluded.planned_read_count,
                  planned_draft_count=excluded.planned_draft_count,
                  actual_read_count=0,
                  actual_draft_count=0,
                  status='running',
                  started_at=excluded.started_at,
                  finished_at=NULL,
                  error_message=NULL,
                  updated_at=excluded.updated_at
                """,
                (run_date, planned_read_count, planned_draft_count, now, now, now),
            )
            row = conn.execute("SELECT id FROM daily_runs WHERE run_date = ?", (run_date,)).fetchone()
        return int(row["id"]) if row else 0

    def increment_read(self, run_date: str) -> None:
        with connect() as conn:
            conn.execute(
                "UPDATE daily_runs SET actual_read_count = actual_read_count + 1, updated_at = ? WHERE run_date = ?",
                (now_iso(), run_date),
            )

    def increment_draft(self, run_date: str) -> None:
        with connect() as conn:
            conn.execute(
                "UPDATE daily_runs SET actual_draft_count = actual_draft_count + 1, updated_at = ? WHERE run_date = ?",
                (now_iso(), run_date),
            )

    def finish(self, run_date: str, status: str, error_message: str | None = None) -> None:
        now = now_iso()
        with connect() as conn:
            conn.execute(
                """
                UPDATE daily_runs
                SET status = ?, finished_at = ?, error_message = ?, updated_at = ?
                WHERE run_date = ?
                """,
                (status, now, error_message, now, run_date),
            )

    def _row_to_daily_run(self, row: object) -> DailyRun:
        assert row is not None
        return DailyRun(
            id=int(row["id"]),
            run_date=str(row["run_date"]),
            planned_read_count=int(row["planned_read_count"]),
            actual_read_count=int(row["actual_read_count"]),
            planned_draft_count=int(row["planned_draft_count"]),
            actual_draft_count=int(row["actual_draft_count"]),
            status=str(row["status"]),
        )

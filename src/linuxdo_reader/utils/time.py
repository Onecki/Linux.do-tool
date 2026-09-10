from __future__ import annotations

from datetime import datetime, timedelta, timezone

BEIJING_TZ = timezone(timedelta(hours=8))


def now_iso() -> str:
    return datetime.now(BEIJING_TZ).isoformat(timespec="seconds")


def beijing_date_key() -> str:
    return datetime.now(BEIJING_TZ).strftime("%Y-%m-%d")


def is_after_beijing_clock(clock_hhmm: str) -> bool:
    now = datetime.now(BEIJING_TZ)
    hour, minute = (int(part) for part in clock_hhmm.split(":", 1))
    return (now.hour, now.minute) >= (hour, minute)


def is_older_than_hours(iso_text: str, hours: int) -> bool:
    started_at = datetime.fromisoformat(iso_text)
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=BEIJING_TZ)
    return datetime.now(BEIJING_TZ) - started_at > timedelta(hours=hours)

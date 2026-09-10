from __future__ import annotations

from datetime import datetime, timedelta

from ..config.settings import load_settings
from ..storage.repositories.drafts import DraftRepository
from ..utils.time import BEIJING_TZ


def run_expiry_job() -> int:
    settings = load_settings()
    cutoff = (datetime.now(BEIJING_TZ) - timedelta(hours=settings.draft_expire_hours)).isoformat(timespec="seconds")
    return DraftRepository().expire_older_than(cutoff)

from __future__ import annotations

from ..config.settings import load_settings
from ..integrations.linuxdo.parser import TopicSummary
from ..storage.repositories.runs import RunRepository
from ..storage.repositories.settings import SettingsRepository
from ..storage.repositories.topics import TopicRepository


class ReadingService:
    def __init__(
        self,
        topics: TopicRepository | None = None,
        runs: RunRepository | None = None,
        settings: SettingsRepository | None = None,
    ) -> None:
        self._settings = load_settings()
        self._topics = topics or TopicRepository()
        self._runs = runs or RunRepository()
        self._runtime_settings = settings or SettingsRepository()

    def record_topic(
        self,
        run_date: str,
        topic: TopicSummary,
        category: str | None,
        excerpt: str | None,
        content: str,
        duration_seconds: int,
    ) -> None:
        self._topics.create(
            topic_id=topic.topic_id,
            title=topic.title,
            url=topic.url,
            category=category,
            excerpt=excerpt,
            content=content,
            duration_seconds=duration_seconds,
        )
        self._runs.increment_read(run_date)
        self._runtime_settings.set("linuxdo_source_cursor_topic_id", topic.topic_id)

    def planned_counts(self) -> tuple[int, int]:
        return self._settings.read_min_count, self._settings.daily_draft_limit

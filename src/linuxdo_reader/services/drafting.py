from __future__ import annotations

import secrets

from ..config.settings import load_settings
from ..ai.reply_generator import ReplyGenerator
from ..integrations.feishu.cards import build_draft_card
from ..integrations.feishu.client import FeishuClient
from ..integrations.linuxdo.parser import TopicContent
from ..storage.repositories.drafts import DraftRepository
from ..storage.repositories.runs import RunRepository
from ..storage.repositories.topics import TopicRepository


class DraftService:
    def __init__(
        self,
        topics: TopicRepository | None = None,
        drafts: DraftRepository | None = None,
        runs: RunRepository | None = None,
        feishu: FeishuClient | None = None,
    ) -> None:
        self._settings = load_settings()
        self._topics = topics or TopicRepository()
        self._drafts = drafts or DraftRepository()
        self._runs = runs or RunRepository()
        self._feishu = feishu or FeishuClient()
        self._generator = ReplyGenerator()

    def generate_for_recent_topics(self, run_date: str, limit: int | None = None) -> int:
        planned = limit if limit is not None else self._settings.daily_draft_limit
        candidates = self._topics.find_draft_candidates(planned)
        created = 0
        for topic in candidates:
            texts = self._generator.generate(
                TopicContent(
                    topic_id=topic.topic_id,
                    title=topic.title,
                    url=topic.url,
                    excerpt=topic.excerpt or "",
                    category=topic.category,
                    content=topic.content or "",
                    comments="",
                )
            )
            self._topics.mark_selected(topic.topic_id)
            if not texts:
                continue

            group_id = secrets.token_hex(16)
            records = self._drafts.create_group(topic.topic_id, topic.url, group_id, texts)
            card = build_draft_card(topic.title, topic.url, topic.excerpt, records)
            message_id = self._feishu.send_interactive_card(card)
            if message_id:
                self._drafts.set_feishu_message(group_id, message_id)
            self._runs.increment_draft(run_date)
            created += 1
        return created

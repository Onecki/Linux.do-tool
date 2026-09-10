from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class TopicSummary:
    topic_id: str
    title: str
    url: str
    excerpt: str = ""


@dataclass(slots=True)
class TopicContent(TopicSummary):
    category: str | None = None
    content: str = ""
    comments: str = ""


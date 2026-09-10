from __future__ import annotations

from dataclasses import dataclass

from ..integrations.linuxdo.parser import TopicContent


@dataclass(slots=True)
class DraftGenerationResult:
    suitable: bool
    drafts: list[str]


class AiClient:
    def generate_drafts(self, input: TopicContent) -> DraftGenerationResult:  # pragma: no cover - interface
        raise NotImplementedError


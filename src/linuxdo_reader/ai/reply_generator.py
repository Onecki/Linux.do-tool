from __future__ import annotations

from ..config.settings import load_settings
from ..integrations.linuxdo.parser import TopicContent
from .gemini import GeminiClient
from .openrouter import OpenRouterClient
from .validators import validate_drafts


class ReplyGenerator:
    def __init__(self) -> None:
        self._settings = load_settings()
        self._gemini = GeminiClient()
        self._openrouter = OpenRouterClient()

    def generate(self, topic: TopicContent) -> list[str]:
        result = self._client().generate_drafts(topic)
        if not result.suitable:
            return []
        return validate_drafts(topic.title, result.drafts)

    def _client(self):
        if self._settings.ai_provider == "gemini":
            return self._gemini
        if self._settings.ai_provider == "openrouter":
            return self._openrouter
        raise RuntimeError(f"不支持的 AI_PROVIDER: {self._settings.ai_provider}")


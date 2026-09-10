from __future__ import annotations

import json
import logging

import httpx

from ..config.settings import load_settings
from ..integrations.linuxdo.parser import TopicContent
from .client import AiClient, DraftGenerationResult
from .prompt import build_reply_prompt

logger = logging.getLogger(__name__)


def _extract_json_object(text: str) -> str:
    cleaned = text.replace("```json", "").replace("```", "").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    return cleaned[start : end + 1] if start >= 0 and end > start else cleaned


class GeminiClient(AiClient):
    def __init__(self) -> None:
        self._settings = load_settings()

    def generate_drafts(self, input: TopicContent) -> DraftGenerationResult:
        if not self._settings.gemini_api_key:
            logger.warning("GEMINI_API_KEY 未配置，跳过草稿生成")
            return DraftGenerationResult(False, [])
        prompt = build_reply_prompt(input)
        last_error: Exception | None = None
        for attempt in range(self._settings.ai_max_retries + 1):
            try:
                return self._call(prompt)
            except Exception as exc:  # pragma: no cover - 网络失败时再回退
                last_error = exc
                logger.warning("Gemini 草稿生成失败，第 %s 次重试：%s", attempt + 1, exc)
        raise last_error or RuntimeError("Gemini 草稿生成失败")

    def _call(self, prompt: str) -> DraftGenerationResult:
        endpoint = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._settings.gemini_model}:generateContent?key={self._settings.gemini_api_key}"
        )
        response = httpx.post(
            endpoint,
            json={
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.6, "responseMimeType": "application/json"},
            },
            timeout=45.0,
        )
        data = response.json()
        if response.status_code >= 400:
            raise RuntimeError(data.get("error", {}).get("message") or f"Gemini HTTP {response.status_code}")
        text = "".join(part.get("text", "") for part in data.get("candidates", [{}])[0].get("content", {}).get("parts", []))
        if not text:
            raise RuntimeError("Gemini 返回空内容")
        parsed = json.loads(_extract_json_object(text))
        drafts = [str(item) for item in parsed.get("drafts", [])]
        return DraftGenerationResult(bool(parsed.get("suitable")), drafts)


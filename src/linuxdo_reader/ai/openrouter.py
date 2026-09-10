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


class OpenRouterClient(AiClient):
    def __init__(self) -> None:
        self._settings = load_settings()

    def generate_drafts(self, input: TopicContent) -> DraftGenerationResult:
        if not self._settings.openrouter_api_key:
            logger.warning("OPENROUTER_API_KEY 未配置，跳过草稿生成")
            return DraftGenerationResult(False, [])
        prompt = build_reply_prompt(input)
        last_error: Exception | None = None
        for attempt in range(self._settings.ai_max_retries + 1):
            try:
                return self._call(prompt)
            except Exception as exc:  # pragma: no cover - 网络失败时再回退
                last_error = exc
                logger.warning("OpenRouter 草稿生成失败，第 %s 次重试：%s", attempt + 1, exc)
        raise last_error or RuntimeError("OpenRouter 草稿生成失败")

    def _call(self, prompt: str) -> DraftGenerationResult:
        endpoint = f"{self._settings.openrouter_base_url.rstrip('/')}/chat/completions"
        payload: dict[str, object] = {
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.6,
            "response_format": {"type": "json_object"},
        }
        if self._settings.openrouter_model:
            payload["model"] = self._settings.openrouter_model
        headers = {
            "Authorization": f"Bearer {self._settings.openrouter_api_key}",
            "Content-Type": "application/json",
        }
        if self._settings.openrouter_http_referer:
            headers["HTTP-Referer"] = self._settings.openrouter_http_referer
        if self._settings.openrouter_title:
            headers["X-OpenRouter-Title"] = self._settings.openrouter_title
        response = httpx.post(endpoint, headers=headers, json=payload, timeout=45.0)
        data = response.json()
        if response.status_code >= 400:
            raise RuntimeError(data.get("error", {}).get("message") or f"OpenRouter HTTP {response.status_code}")
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        if isinstance(content, list):
            text = "".join(str(item.get("text", "")) for item in content)
        else:
            text = str(content)
        if not text:
            raise RuntimeError("OpenRouter 返回空内容")
        parsed = json.loads(_extract_json_object(text))
        drafts = [str(item) for item in parsed.get("drafts", [])]
        return DraftGenerationResult(bool(parsed.get("suitable")), drafts)


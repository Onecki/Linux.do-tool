from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import httpx

from ...config.settings import load_settings

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class _TokenState:
    token: str | None = None
    expires_at: float = 0.0


class FeishuClient:
    def __init__(self) -> None:
        self._settings = load_settings()
        self._token = _TokenState()

    def is_configured(self) -> bool:
        return bool(self._settings.feishu_app_id and self._settings.feishu_app_secret and self._settings.feishu_chat_id)

    def notify(self, text: str) -> None:
        if not self.is_configured():
            logger.warning("飞书未完整配置，已跳过通知：%s", text)
            return
        self._send_message("text", {"text": self._build_result_text(text)})

    def send_interactive_card(self, card: dict) -> str | None:
        if not self.is_configured():
            logger.warning("飞书未完整配置，已跳过交互卡片")
            return None
        response = self._send_message("interactive", card)
        data = response.get("data") or {}
        return data.get("message_id")

    def _build_result_text(self, message: str) -> str:
        return f"Linux.do 自动阅读助手：{message}"

    def _get_tenant_token(self) -> str:
        if self._token.token and self._token.expires_at > __import__("time").time():
            return self._token.token
        response = httpx.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": self._settings.feishu_app_id, "app_secret": self._settings.feishu_app_secret},
            timeout=15.0,
        )
        data = response.json()
        if response.status_code >= 400 or data.get("code") != 0 or not data.get("tenant_access_token"):
            raise RuntimeError(f"飞书 token 获取失败：{data.get('msg') or response.status_code}")
        self._token.token = str(data["tenant_access_token"])
        expire = int(data.get("expire") or 7200)
        self._token.expires_at = __import__("time").time() + max(60, expire - 120)
        return self._token.token

    def _send_message(self, msg_type: str, content: dict) -> dict:
        token = self._get_tenant_token()
        response = httpx.post(
            "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "receive_id": self._settings.feishu_chat_id,
                "msg_type": msg_type,
                "content": json.dumps(content, ensure_ascii=False),
            },
            timeout=20.0,
        )
        data = response.json()
        if response.status_code >= 400 or data.get("code") != 0:
            raise RuntimeError(f"飞书发送消息失败：{data.get('msg') or response.status_code}")
        return data

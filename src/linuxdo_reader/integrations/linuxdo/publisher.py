from __future__ import annotations

import time

from ...browser.login_check import detect_risk_page
from ...browser.manager import BrowserManager
from ...config.settings import load_settings

class LinuxdoPublisher:
    """Linux.do 发布接口。"""

    def __init__(self, browser: BrowserManager | None = None) -> None:
        self._settings = load_settings()
        self._browser = browser or BrowserManager()

    def publish(self, topic_url: str, text: str) -> None:
        def _publish(page: object) -> None:
            getattr(page, "get")(self._settings.linuxdo_idle_url.rstrip("/"))
            time.sleep(2)
            getattr(page, "get")(topic_url)
            time.sleep(3)
            risk = detect_risk_page(page)
            if not risk.get("ok"):
                raise RuntimeError(risk.get("message") or "发布前检测到风险页面")

            reply_button = self._find(page, [
                "button.post-action-menu__reply.reply.create",
                "button.create.reply-to-post",
                "button[title*='开始撰写'][title*='回复']",
                "button[aria-label*='回复']",
                "button[title*='Reply']",
                "button[aria-label*='Reply']",
            ])
            reply_button.click_self()
            self._wait_for_editor(page)
            editor = self._find(page, ["textarea.d-editor-input", "textarea", "div[contenteditable='true']"])
            try:
                editor.clear()
            except Exception:
                pass
            editor.input(text)
            submit = self._find(
                page,
                [
                    ".composer button.btn.btn-primary.create",
                    "button.btn.btn-primary.create[title*='Ctrl Enter']",
                    "button.btn.btn-primary.create",
                    "button[title*='Ctrl Enter']",
                ],
            )
            submit.click_self()
            self._wait_for_submit(page)
            after_risk = detect_risk_page(page)
            if not after_risk.get("ok"):
                raise RuntimeError(after_risk.get("message") or "发布后检测到风险页面")

        self._browser.with_page(_publish)

    def _find(self, page: object, selectors: list[str]):
        last_error: Exception | None = None
        for selector in selectors:
            try:
                return getattr(page, "ele")(selector)
            except Exception as exc:
                last_error = exc
        raise RuntimeError("未找到可操作元素") from last_error

    def _wait_for_editor(self, page: object, timeout_seconds: int = 15) -> None:
        deadline = time.time() + timeout_seconds
        last_message = ""
        while time.time() < deadline:
            try:
                if self._composer_has_editor(page):
                    return
            except Exception as exc:
                last_message = str(exc)
            time.sleep(0.5)
        raise RuntimeError(last_message or "未等到回复编辑器打开")

    def _wait_for_submit(self, page: object, timeout_seconds: int = 20) -> None:
        deadline = time.time() + timeout_seconds
        last_message = ""
        while time.time() < deadline:
            try:
                if not self._composer_has_editor(page):
                    return
            except Exception as exc:
                last_message = str(exc)
            time.sleep(0.5)
        raise RuntimeError(last_message or "已点击发布，但编辑器仍未关闭，疑似未真正提交")

    def _composer_has_editor(self, page: object) -> bool:
        try:
            result = getattr(page, "run_js")(
                """
() => {
  const editor = document.querySelector(
    '.d-editor-container textarea.d-editor-input, .d-editor-container textarea, .d-editor-container [contenteditable="true"]'
  );
  return Boolean(editor && editor.getClientRects().length > 0);
}
"""
            )
            return bool(result)
        except Exception:
            return False

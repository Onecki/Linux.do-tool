from __future__ import annotations

import re
import time
from dataclasses import replace

from ...browser.login_check import check_login, detect_risk_page
from ...browser.manager import BrowserManager
from ...config.settings import load_settings
from .parser import TopicContent, TopicSummary


class LinuxdoClient:
    """Linux.do 站点访问接口。"""

    def __init__(self, browser: BrowserManager | None = None) -> None:
        self._settings = load_settings()
        self._browser = browser or BrowserManager()

    def check_login(self) -> None:
        def _check(page: object) -> None:
            result = check_login(page)
            if not result.get("ok"):
                raise RuntimeError(result.get("message") or result.get("reason") or "Linux.do 登录检查失败")

        self._browser.with_page(_check)

    def fetch_source_topics(self) -> list[TopicSummary]:
        def _fetch(page: object) -> list[TopicSummary]:
            getattr(page, "get")(self._settings.linuxdo_idle_url.rstrip("/"))
            time.sleep(1.5)
            getattr(page, "get")(self._settings.linuxdo_source_url.rstrip("/"))
            links = self._wait_for_source_links(page)
            seen: set[str] = set()
            topics: list[TopicSummary] = []
            for link in links:
                try:
                    href = str(link.attr("href") or "")
                    title = str(link.text or "").strip()
                except Exception:
                    continue
                match = re.search(r"/t/(?:[^/]+/)?(\d+)", href)
                if not match:
                    continue
                topic_id = match.group(1)
                if topic_id in seen:
                    continue
                seen.add(topic_id)
                topics.append(TopicSummary(topic_id=topic_id, title=title, url=self._absolute_url(href)))
            if not topics:
                raise RuntimeError("来源页未找到任何帖子")
            return topics

        return self._browser.with_page(_fetch)

    def read_topic(self, topic: TopicSummary, dwell_seconds: int) -> TopicContent:
        def _read(page: object) -> TopicContent:
            getattr(page, "get")(self._settings.linuxdo_idle_url.rstrip("/"))
            time.sleep(1.5)
            getattr(page, "get")(topic.url)
            time.sleep(2.5)
            risk = detect_risk_page(page)
            if not risk.get("ok"):
                raise RuntimeError(risk.get("message") or "读取帖子时遇到风险页面")
            self._dwell_with_scroll(page, dwell_seconds)
            content = self._safe_text(page, "#post_1 .cooked, article .cooked, .topic-post .cooked") or topic.excerpt or topic.title
            comments = self._collect_comments(page)
            category = self._safe_text(page, "a.category-name, .badge-category__name, .category-name")
            return replace(
                TopicContent(topic_id=topic.topic_id, title=topic.title, url=topic.url),
                category=category or None,
                content=content,
                comments=comments,
            )

        return self._browser.with_page(_read)

    def _dwell_with_scroll(self, page: object, seconds: int) -> None:
        steps = max(2, min(6, seconds // 12))
        slice_seconds = max(1, seconds // steps)
        for _ in range(steps):
            time.sleep(slice_seconds)
            try:
                getattr(page, "run_js")(f"window.scrollBy(0, {300 + int(time.time()) % 500});")
            except Exception:
                pass

    def _collect_comments(self, page: object) -> str:
        try:
            comments = getattr(page, "eles")(".topic-post .cooked")
        except Exception:
            return ""
        texts: list[str] = []
        for item in comments[1:5]:
            try:
                text = str(item.text or "").strip()
            except Exception:
                text = ""
            if text:
                texts.append(text)
        return "\n".join(texts)

    def _safe_text(self, page: object, selector: str) -> str:
        try:
            ele = getattr(page, "ele")(selector)
        except Exception:
            return ""
        try:
            return str(ele.text or "").strip()
        except Exception:
            return ""

    def _absolute_url(self, href: str) -> str:
        if href.startswith("http://") or href.startswith("https://"):
            return href
        return f"{self._settings.linuxdo_base_url.rstrip('/')}/{href.lstrip('/')}"

    def _wait_for_source_links(self, page: object, timeout_seconds: int = 20):
        selectors = "a.title, a.raw-topic-link, .topic-list a[href^='/t/'], a[href^='/t/topic/']"
        deadline = time.time() + timeout_seconds
        last_risk: str | None = None
        last_body = ""
        while time.time() < deadline:
            risk = detect_risk_page(page)
            if not risk.get("ok"):
                raise RuntimeError(risk.get("message") or "加载来源页时遇到风险页面")
            try:
                links = getattr(page, "eles")(selectors)
            except Exception:
                links = []
            if links:
                return links
            try:
                last_body = str(getattr(page, "run_js")("document.body ? document.body.innerText || '' : ''"))
            except Exception as exc:
                last_risk = str(exc)
            time.sleep(1)
        message = "来源页未找到任何帖子"
        if last_body.strip():
            snippet = " ".join(last_body.split())[:180]
            message = f"{message}（页面已打开但列表未出现：{snippet}）"
        elif last_risk:
            message = f"{message}（{last_risk}）"
        raise RuntimeError(message)

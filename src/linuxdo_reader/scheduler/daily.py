from __future__ import annotations

import logging

from ..config.settings import load_settings
from ..integrations.feishu.client import FeishuClient
from ..integrations.linuxdo.client import LinuxdoClient
from ..services.drafting import DraftService
from ..services.login_helper import LoginHelperService
from ..services.reading import ReadingService
from ..storage.repositories.runs import RunRepository
from ..utils.time import beijing_date_key
from ..utils.random import random_int
from ..browser.idle_page import ensure_idle_page

logger = logging.getLogger(__name__)


class DailyJob:
    def __init__(
        self,
        runs: RunRepository | None = None,
        reading: ReadingService | None = None,
        drafting: DraftService | None = None,
        feishu: FeishuClient | None = None,
        login_helper: LoginHelperService | None = None,
    ) -> None:
        self._settings = load_settings()
        self._runs = runs or RunRepository()
        self._reading = reading or ReadingService()
        self._drafting = drafting or DraftService()
        self._feishu = feishu or FeishuClient()
        self._login_helper = login_helper or LoginHelperService()
        self._linuxdo = LinuxdoClient()
        self._running = False

    def run_once(self) -> None:
        if self._running:
            logger.warning("今日任务正在执行中，已跳过")
            return
        self._running = True
        run_date = beijing_date_key()
        planned_read_count = random_int(self._settings.read_min_count, self._settings.read_max_count)
        completed = False
        try:
            self._runs.create(run_date, planned_read_count, self._settings.daily_draft_limit)
            logger.info("今日任务开始：%s", run_date)
            self._linuxdo.check_login()
            topics = self._linuxdo.fetch_source_topics()
            selected = topics[:planned_read_count]
            for index, topic in enumerate(selected, start=1):
                dwell = random_int(self._settings.read_min_seconds, self._settings.read_max_seconds)
                content = self._linuxdo.read_topic(topic, dwell)
                self._reading.record_topic(
                    run_date,
                    topic,
                    content.category,
                    content.excerpt or content.content[:200],
                    content.content,
                    dwell,
                )
                if index < len(selected):
                    gap = random_int(self._settings.gap_min_seconds, self._settings.gap_max_seconds)
                    logger.info("帖子间隔等待：%s 秒", gap)
                    import time

                    time.sleep(gap)
            self._drafting.generate_for_recent_topics(run_date, self._settings.daily_draft_limit)
            self._runs.finish(run_date, "completed")
            completed = True
            run = self._runs.find_by_date(run_date)
            self._feishu.notify(
                f"今日任务完成：已阅读 {run.actual_read_count if run else 0} 篇帖子，已生成 {run.actual_draft_count if run else 0} 组回复草稿。"
            )
        except Exception as exc:  # pragma: no cover - 先保留宽松处理，后续再细化
            message = str(exc)
            self._runs.finish(run_date, "failed", message)
            self._login_helper.start_for_error(message)
            self._feishu.notify(f"今日任务停止：{message}")
        finally:
            if completed:
                ensure_idle_page()
            self._running = False

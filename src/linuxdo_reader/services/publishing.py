from __future__ import annotations

from ..config.settings import load_settings
from ..integrations.feishu.client import FeishuClient
from ..integrations.linuxdo.publisher import LinuxdoPublisher
from ..storage.repositories.drafts import DraftRepository, DraftRecord
from ..utils.time import is_after_beijing_clock, is_older_than_hours


class PublishService:
    def __init__(
        self,
        drafts: DraftRepository | None = None,
        feishu: FeishuClient | None = None,
    ) -> None:
        self._settings = load_settings()
        self._drafts = drafts or DraftRepository()
        self._feishu = feishu or FeishuClient()
        self._publisher = LinuxdoPublisher()

    def should_expire(self, draft: DraftRecord) -> bool:
        return is_older_than_hours(draft.created_at, self._settings.draft_expire_hours) or is_after_beijing_clock(
            self._settings.publish_cutoff_time
        )

    def mark_skipped(self, group_id: str) -> None:
        self._drafts.mark_group_skipped(group_id)
        self._feishu.notify("已跳过这组草稿")

    def handle_action(self, action: dict) -> str:
        if action.get("action") == "skip":
            group_id = str(action.get("draft_group_id") or "")
            if not group_id:
                return "缺少草稿组，无法跳过"
            self.mark_skipped(group_id)
            return "已跳过"
        draft_id = action.get("draft_id")
        if not draft_id:
            return "缺少草稿 ID"
        return self._publish_draft(int(draft_id))

    def _publish_draft(self, draft_id: int) -> str:
        draft = self._drafts.get_by_id(draft_id)
        if not draft:
            return "草稿不存在"
        if draft.status in {"published", "skipped", "expired"}:
            return f"草稿当前状态为 {draft.status}，不能发布"
        if draft.status == "publishing":
            return "草稿正在发布中，请稍后再试"
        if self.should_expire(draft):
            self._drafts.update_status(draft.id, "expired")
            return "已过期，不能发布"
        if self._drafts.has_published_topic(draft.topic_id):
            self._drafts.update_status(draft.id, "skipped")
            self._drafts.mark_topic_pending_skipped(draft.topic_id)
            return "该帖子已经发布过，剩余草稿已跳过"

        try:
            self._drafts.update_status(draft.id, "approved")
            self._drafts.update_status(draft.id, "publishing")
            self._publisher.publish(draft.topic_url, draft.draft_text)
            self._drafts.create_published_topic(draft.topic_id, draft.topic_url, draft.id, draft.draft_text)
            self._drafts.mark_topic_pending_skipped(draft.topic_id)
            self._drafts.update_status(draft.id, "published")
            self._feishu.notify("发布成功，剩余同帖草稿已跳过")
            return "发布成功，剩余同帖草稿已跳过"
        except Exception as exc:
            message = str(exc)
            self._drafts.update_status(draft.id, "failed", message)
            self._feishu.notify(f"发布失败：{message}")
            return "发布失败，请查看通知"

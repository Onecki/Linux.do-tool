from __future__ import annotations

from ...storage.repositories.drafts import DraftRecord


def build_draft_card(title: str, url: str, excerpt: str | None, drafts: list[DraftRecord]) -> dict:
    elements = [
        {"tag": "markdown", "content": f"**帖子**: [{title}]({url})"},
        {"tag": "markdown", "content": f"**摘要**: {(excerpt or '无摘要')[:500]}"},
    ]
    for draft in drafts:
        label = chr(65 + draft.draft_index)
        elements.append({"tag": "markdown", "content": f"**{label}**: {draft.draft_text}"})
    elements.append(
        {
            "tag": "action",
            "actions": [
                *[
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": f"发布 {chr(65 + draft.draft_index)}"},
                        "type": "primary",
                        "value": {"action": "publish", "draft_id": draft.id, "draft_group_id": draft.draft_group_id},
                    }
                    for draft in drafts
                ],
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "跳过"},
                    "type": "default",
                    "value": {"action": "skip", "draft_group_id": drafts[0].draft_group_id if drafts else ""},
                },
            ],
        }
    )
    return {
        "config": {"wide_screen_mode": True},
        "header": {"title": {"tag": "plain_text", "content": "Linux.do 回复草稿待审核"}, "template": "blue"},
        "elements": elements,
    }


def build_result_text(message: str) -> str:
    return f"Linux.do 自动阅读助手：{message}"


def build_action_result_card(message: str, template: str = "blue") -> dict:
    """构建飞书卡片动作的结果回执。"""
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "title": {"tag": "plain_text", "content": "Linux.do 回复处理结果"},
            "template": template,
        },
        "elements": [{"tag": "markdown", "content": f"**处理结果**: {message}"}],
    }

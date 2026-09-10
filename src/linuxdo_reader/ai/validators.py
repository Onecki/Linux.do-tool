from __future__ import annotations

import re


_BANNED = ["感谢分享", "学习了", "顶一下", "路过", "支持一下"]


def count_chinese_chars(text: str) -> int:
    return sum(1 for char in text if re.match(r"[\u3400-\u9fff]", char))


def validate_drafts(title: str, drafts: list[str]) -> list[str]:
    title_tokens = {
        token
        for token in re.split(r"[^\w\u3400-\u9fff]+", title.lower())
        if len(token) >= 2
    }
    result: list[str] = []
    for draft in drafts:
        draft = draft.strip()
        if not draft or draft in result:
            continue
        if count_chinese_chars(draft) <= 16:
            continue
        if any(word in draft for word in _BANNED):
            continue
        if title_tokens:
            lower = draft.lower()
            if not any(token in lower for token in title_tokens) and count_chinese_chars(draft) < 24:
                continue
        result.append(draft)
        if len(result) >= 3:
            break
    return result


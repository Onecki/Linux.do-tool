from __future__ import annotations

from ..integrations.linuxdo.parser import TopicContent


def build_reply_prompt(input: TopicContent) -> str:
    return f"""你是一个中文技术社区用户。请阅读下面的 Linux.do 帖子内容，生成 3 条可选回复草稿。

要求：
1. 每条回复必须超过 16 个中文字符。
2. 每条只写一到两句话。
3. 语气自然、简洁、像真人，不要像机器人。
4. 必须和帖子主题相关。
5. 不要使用万能套话，比如“感谢分享”“学习了”。
6. 不要夸大，不要编造经历。
7. 不要发布广告、引战、争议或敏感内容。
8. 公告帖、交易帖、争议帖、情绪化帖子或不适合回复的帖子，请返回空数组。
9. 只返回 JSON，不要输出 Markdown 代码块。

帖子标题：
{input.title}

帖子正文：
{input.content[:6000]}

已有回复摘要：
{input.comments[:2000]}

请返回 JSON：
{{
  "suitable": true,
  "drafts": ["回复1", "回复2", "回复3"]
}}"""


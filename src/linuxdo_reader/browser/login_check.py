from __future__ import annotations

from ..config.settings import load_settings


def _safe_text(page: object, attr: str) -> str:
    try:
        return str(getattr(page, attr))
    except Exception:
        return ""


def _visible_body_text(page: object) -> str:
    try:
        return str(getattr(page, "run_js")("document.body ? document.body.innerText || '' : ''"))
    except Exception:
        return ""


def detect_risk_page(page: object) -> dict:
    title = _safe_text(page, "title")
    url = _safe_text(page, "url")
    body_text = _visible_body_text(page)
    combined = f"{title}\n{url}\n{body_text}".lower()
    title_url = f"{title}\n{url}".lower()
    body_lower = body_text.lower()

    cloudflare_markers = [
        "just a moment",
        "attention required",
        "verify you are human",
        "checking your browser",
        "cf-browser-verification",
        "cf-challenge",
        "challenge-platform",
        "/cdn-cgi/challenge-platform",
        "challenge-form",
    ]
    if any(marker in combined for marker in cloudflare_markers):
        return {"ok": False, "reason": "cloudflare", "message": "检测到 Cloudflare 挑战页"}
    captcha_markers = [
        "captcha challenge",
        "captcha verification",
        "verify captcha",
        "human verification",
        "sitekey",
        "recaptcha",
        "hcaptcha",
        "turnstile",
        "captcha-form",
    ]
    if ("验证码" in combined) or ("captcha" in combined and any(marker in combined for marker in captcha_markers)):
        return {"ok": False, "reason": "captcha", "message": "检测到验证码"}
    if (
        "too many requests" in combined
        or "rate limited" in combined
        or "http 429" in combined
        or "429 too many requests" in combined
        or "/429" in title_url
    ):
        return {"ok": False, "reason": "rate_limited", "message": "检测到限流"}
    forbidden_markers = [
        "403 forbidden",
        "http 403",
        "access denied",
        "request forbidden",
        "访问被拒绝",
        "禁止访问",
        "没有权限访问",
    ]
    if "/403" in title_url or any(marker in body_lower for marker in forbidden_markers):
        return {"ok": False, "reason": "forbidden", "message": "检测到禁止访问页面"}
    return {"ok": True}


def check_login(page: object) -> dict:
    settings = load_settings()
    getattr(page, "get")(settings.linuxdo_base_url)
    title = _safe_text(page, "title")
    url = _safe_text(page, "url")
    body_text = _visible_body_text(page)
    combined = f"{title}\n{url}\n{body_text}".lower()
    logged_in_markers = [
        "/my/activity",
        "/my/messages",
        "/my/bookmarks",
        "我的消息",
        "我的草稿",
        "user-menu",
        "current-user",
        "logout",
        "登出",
        "new-topic",
        "新建话题",
    ]
    logged_in = any(marker in combined for marker in logged_in_markers)
    if logged_in:
        return {"ok": True}
    risk = detect_risk_page(page)
    if not risk.get("ok"):
        return risk
    return {"ok": False, "reason": "not_logged_in", "message": "未检测到 Linux.do 登录态"}

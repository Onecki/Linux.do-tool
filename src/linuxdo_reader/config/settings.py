from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import os

from dotenv import load_dotenv


def _bool_env(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """运行配置。"""
    app_name: str = "linuxdo-auto-reader"
    log_level: str = "info"
    data_dir: str = "data"
    database_url: str = "file:data/app.db"
    linuxdo_base_url: str = "https://linux.do"
    linuxdo_idle_url: str = "https://linux.do/latest"
    linuxdo_source_url: str = "https://linux.do/tag/1436-tag/1436/l/hot"
    linuxdo_fallback_topic_urls: str = ""
    browser_profile_dir: str = "/var/lib/linuxdo-reader/browser-profile"
    browser_port: int = 9222
    browser_channel: str = ""
    browser_start_url: str = "about:blank"
    browser_run_user: str = "linuxdo-browser"
    cloakbrowser_cache_dir: str = "/var/lib/linuxdo-reader/cloakbrowser-cache"
    daily_start_cron: str = "0 14 * * *"
    read_min_count: int = 3
    read_max_count: int = 3
    read_min_seconds: int = 45
    read_max_seconds: int = 75
    gap_min_seconds: int = 120
    gap_max_seconds: int = 240
    daily_draft_limit: int = 3
    draft_expire_hours: int = 12
    publish_cutoff_time: str = "22:59"
    ai_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    openrouter_api_key: str = ""
    openrouter_model: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_http_referer: str = ""
    openrouter_title: str = ""
    ai_max_retries: int = 1
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_verification_token: str = ""
    feishu_encrypt_key: str = ""
    feishu_chat_id: str = ""
    feishu_callback_port: int = 3000
    feishu_use_websocket: bool = True
    login_helper_enabled: bool = True
    login_helper_display: str = ":98"
    login_helper_vnc_port: int = 5901
    login_helper_web_port: int = 6080
    login_helper_ssh_user: str = "root"
    login_helper_ssh_host: str = ""
    login_helper_ssh_port: str = ""


@lru_cache(maxsize=1)
def load_settings() -> Settings:
    """加载环境变量并返回运行配置。"""
    load_dotenv(override=False)
    return Settings(
        app_name=os.getenv("APP_NAME", "linuxdo-auto-reader"),
        log_level=os.getenv("LOG_LEVEL", "info"),
        data_dir=os.getenv("DATA_DIR", "data"),
        database_url=os.getenv("DATABASE_URL", "file:data/app.db"),
        linuxdo_base_url=os.getenv("LINUXDO_BASE_URL", "https://linux.do"),
        linuxdo_idle_url=os.getenv("LINUXDO_IDLE_URL", "https://linux.do/latest"),
        linuxdo_source_url=os.getenv("LINUXDO_SOURCE_URL", "https://linux.do/tag/1436-tag/1436/l/hot"),
        linuxdo_fallback_topic_urls=os.getenv("LINUXDO_FALLBACK_TOPIC_URLS", ""),
        browser_profile_dir=os.getenv("LINUXDO_BROWSER_PROFILE_DIR", "/var/lib/linuxdo-reader/browser-profile"),
        browser_port=int(os.getenv("RUYI_BROWSER_PORT", "9222")),
        browser_channel=os.getenv("LINUXDO_BROWSER_CHANNEL", ""),
        browser_start_url=os.getenv("BROWSER_START_URL", "about:blank"),
        browser_run_user=os.getenv("BROWSER_RUN_USER", "linuxdo-browser"),
        cloakbrowser_cache_dir=os.getenv("CLOAKBROWSER_CACHE_DIR", "/var/lib/linuxdo-reader/cloakbrowser-cache"),
        daily_start_cron=os.getenv("DAILY_START_CRON", "0 14 * * *"),
        read_min_count=int(os.getenv("READ_MIN_COUNT", "3")),
        read_max_count=int(os.getenv("READ_MAX_COUNT", "3")),
        read_min_seconds=int(os.getenv("READ_MIN_SECONDS", "45")),
        read_max_seconds=int(os.getenv("READ_MAX_SECONDS", "75")),
        gap_min_seconds=int(os.getenv("GAP_MIN_SECONDS", "120")),
        gap_max_seconds=int(os.getenv("GAP_MAX_SECONDS", "240")),
        daily_draft_limit=int(os.getenv("DAILY_DRAFT_LIMIT", "3")),
        draft_expire_hours=int(os.getenv("DRAFT_EXPIRE_HOURS", "12")),
        publish_cutoff_time=os.getenv("PUBLISH_CUTOFF_TIME", "22:59"),
        ai_provider=os.getenv("AI_PROVIDER", "gemini"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", ""),
        openrouter_model=os.getenv("OPENROUTER_MODEL", ""),
        openrouter_base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        openrouter_http_referer=os.getenv("OPENROUTER_HTTP_REFERER", ""),
        openrouter_title=os.getenv("OPENROUTER_TITLE", ""),
        ai_max_retries=int(os.getenv("AI_MAX_RETRIES", "1")),
        feishu_app_id=os.getenv("FEISHU_APP_ID", ""),
        feishu_app_secret=os.getenv("FEISHU_APP_SECRET", ""),
        feishu_verification_token=os.getenv("FEISHU_VERIFICATION_TOKEN", ""),
        feishu_encrypt_key=os.getenv("FEISHU_ENCRYPT_KEY", ""),
        feishu_chat_id=os.getenv("FEISHU_CHAT_ID", ""),
        feishu_callback_port=int(os.getenv("FEISHU_CALLBACK_PORT", "3000")),
        feishu_use_websocket=_bool_env("FEISHU_USE_WEBSOCKET", "true"),
        login_helper_enabled=_bool_env("LOGIN_HELPER_ENABLED", "true"),
        login_helper_display=os.getenv("LOGIN_HELPER_DISPLAY", ":98"),
        login_helper_vnc_port=int(os.getenv("LOGIN_HELPER_VNC_PORT", "5901")),
        login_helper_web_port=int(os.getenv("LOGIN_HELPER_WEB_PORT", "6080")),
        login_helper_ssh_user=os.getenv("LOGIN_HELPER_SSH_USER", "root"),
        login_helper_ssh_host=os.getenv("LOGIN_HELPER_SSH_HOST", ""),
        login_helper_ssh_port=os.getenv("LOGIN_HELPER_SSH_PORT", ""),
    )

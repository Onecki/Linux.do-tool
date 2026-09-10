from __future__ import annotations

from .manager import BrowserManager


def ensure_idle_page() -> None:
    BrowserManager().ensure_idle_page()

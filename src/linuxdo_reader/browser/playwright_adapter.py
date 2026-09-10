from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PlaywrightElement:
    """对 Playwright 元素句柄的轻量中文封装。"""

    locator: object

    @property
    def text(self) -> str:
        try:
            return str(getattr(self.locator, "inner_text")(timeout=3000) or "").strip()
        except Exception:
            return ""

    def attr(self, name: str) -> str:
        try:
            return str(getattr(self.locator, "get_attribute")(name) or "")
        except Exception:
            return ""

    def click_self(self) -> None:
        getattr(self.locator, "click")()

    def input(self, text: str) -> None:
        fill = getattr(self.locator, "fill", None)
        if callable(fill):
            fill(text)
            return
        getattr(self.locator, "type")(text)

    def clear(self) -> None:
        fill = getattr(self.locator, "fill", None)
        if callable(fill):
            fill("")


class PlaywrightPageAdapter:
    """把 Playwright 页面包装成项目现有的简化接口。"""

    def __init__(self, playwright: object, browser: object, page: object) -> None:
        self._playwright = playwright
        self._browser = browser
        self._page = page

    @property
    def title(self) -> str:
        try:
            return str(getattr(self._page, "title")())
        except Exception:
            return ""

    @property
    def url(self) -> str:
        try:
            return str(getattr(self._page, "url"))
        except Exception:
            return ""

    @property
    def html(self) -> str:
        try:
            return str(getattr(self._page, "content")())
        except Exception:
            return ""

    def get(self, url: str) -> None:
        getattr(self._page, "goto")(url, wait_until="domcontentloaded")

    def ele(self, selector: str) -> PlaywrightElement:
        locator = getattr(self._page, "locator")(selector).first
        if getattr(locator, "count")() == 0:
            raise RuntimeError(f"未找到元素：{selector}")
        return PlaywrightElement(locator)

    def eles(self, selector: str) -> list[PlaywrightElement]:
        locator = getattr(self._page, "locator")(selector)
        handles = getattr(locator, "element_handles")()
        return [PlaywrightElement(handle) for handle in handles]

    def run_js(self, script: str) -> object:
        return getattr(self._page, "evaluate")(script)

    def quit(self) -> None:
        # 这里连接的是长期运行的远程浏览器，不能关闭最后一个页面；
        # 否则 noVNC 里会只剩空桌面，人工登录/验证就无从接管。
        try:
            getattr(self._playwright, "stop")()
        except Exception:
            pass

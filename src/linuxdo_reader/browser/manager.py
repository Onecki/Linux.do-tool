from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
import os
import socket
from pathlib import Path
import fcntl
import logging
import subprocess
import shlex
import time
import shutil
from collections.abc import Callable, Iterator

from ..config.settings import load_settings
from .playwright_adapter import PlaywrightPageAdapter

try:  # pragma: no cover - 运行环境未安装依赖时提示更明确
    from cloakbrowser import ensure_binary
    from playwright.sync_api import sync_playwright
except Exception as exc:  # pragma: no cover
    ensure_binary = sync_playwright = None  # type: ignore[assignment]
    _RUYI_IMPORT_ERROR = exc
else:  # pragma: no cover
    _RUYI_IMPORT_ERROR = None


@dataclass
class BrowserManager:
    """浏览器管理配置。"""
    profile_dir: str | None = None
    port: int | None = None

    def __post_init__(self) -> None:
        self._settings = load_settings()
        self.profile_dir = self.profile_dir or self._settings.browser_profile_dir
        self.port = self.port or self._settings.browser_port
        self._logger = logging.getLogger(__name__)
        self._lock_path = Path("/tmp/linuxdo-browser-operation.lock")
        self._browser_page = None

    @property
    def address(self) -> str:
        return f"127.0.0.1:{self.port}"

    def require_runtime(self) -> None:
        if _RUYI_IMPORT_ERROR is not None:  # pragma: no cover - 依赖缺失时才触发
            raise RuntimeError(f"CloakBrowser 或 Playwright 导入失败：{_RUYI_IMPORT_ERROR}") from _RUYI_IMPORT_ERROR

    def _wait_for_port(self, timeout_seconds: int = 30) -> None:
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", int(self.port)), timeout=1):
                    return
            except OSError:
                time.sleep(1)
        raise RuntimeError(f"CloakBrowser 调试端口 {self.port} 在 {timeout_seconds} 秒内未就绪")

    def _is_port_open(self) -> bool:
        try:
            with socket.create_connection(("127.0.0.1", int(self.port)), timeout=1):
                return True
        except OSError:
            return False

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock_path.open("a+") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)

    def launch_browser(self) -> None:
        self.require_runtime()
        Path(self.profile_dir).mkdir(parents=True, exist_ok=True)
        home_dir = Path("/var/lib/linuxdo-reader")
        cache_dir = Path(self._settings.cloakbrowser_cache_dir)
        xdg_cache_dir = home_dir / ".cache"
        xdg_config_dir = home_dir / ".config"
        xdg_runtime_dir = Path(f"/run/{self._settings.browser_run_user}")
        crash_dir = home_dir / "crashpad"
        cache_dir.mkdir(parents=True, exist_ok=True)
        xdg_cache_dir.mkdir(parents=True, exist_ok=True)
        xdg_config_dir.mkdir(parents=True, exist_ok=True)
        crash_dir.mkdir(parents=True, exist_ok=True)
        previous_cache_dir = os.environ.get("CLOAKBROWSER_CACHE_DIR")
        os.environ["CLOAKBROWSER_CACHE_DIR"] = str(cache_dir)
        try:
            binary_path = ensure_binary(browser_version=None)
        finally:
            if previous_cache_dir is None:
                os.environ.pop("CLOAKBROWSER_CACHE_DIR", None)
            else:
                os.environ["CLOAKBROWSER_CACHE_DIR"] = previous_cache_dir
        self._logger.info("启动 CloakBrowser", extra={"address": self.address, "profile_dir": self.profile_dir, "binary_path": binary_path})
        cmd = [
            binary_path,
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-crash-reporter",
            "--disable-breakpad",
            "--disable-background-networking",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--disable-features=Translate,MediaRouter",
            "--window-size=1366,900",
            f"--crash-dumps-dir={crash_dir}",
            f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.profile_dir}",
            self._settings.browser_start_url or "about:blank",
        ]
        launcher = shutil.which("su")
        if not launcher:
            raise RuntimeError("未找到 su，无法以非 root 用户启动浏览器")
        env = {
            "DISPLAY": os.environ.get("DISPLAY", ""),
            "XAUTHORITY": "/var/lib/linuxdo-reader/xvfb.auth",
            "HOME": str(home_dir),
            "XDG_CACHE_HOME": str(xdg_cache_dir),
            "XDG_CONFIG_HOME": str(xdg_config_dir),
            "XDG_RUNTIME_DIR": str(xdg_runtime_dir),
            "CLOAKBROWSER_CACHE_DIR": str(cache_dir),
            "PATH": os.environ.get("PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"),
            "LANG": os.environ.get("LANG", "C.UTF-8"),
        }
        shell_cmd = " ".join(
            [
                "env",
                *[f"{k}={shlex.quote(str(v))}" for k, v in env.items()],
                *[shlex.quote(part) for part in cmd],
            ]
        )
        proc = subprocess.Popen([launcher, "-s", "/bin/bash", self._settings.browser_run_user, "-c", shell_cmd])
        self._browser_page = proc
        self._wait_for_port()
        while True:
            if proc.poll() is not None and proc.returncode not in (0, None):
                raise RuntimeError(f"CloakBrowser 进程意外退出，返回码 {proc.returncode}")
            if not self._is_port_open():
                raise RuntimeError("CloakBrowser 调试端口已关闭")
            time.sleep(60)

    def connect_page(self):
        self.require_runtime()
        self._wait_for_port()
        last_error: Exception | None = None
        for _ in range(10):
            try:
                pw = sync_playwright().start()
                browser = pw.chromium.connect_over_cdp(f"http://{self.address}")
                if browser.contexts:
                    context = browser.contexts[0]
                    page = context.pages[0] if context.pages else context.new_page()
                else:
                    page = browser.new_page()
                return PlaywrightPageAdapter(pw, browser, page)
            except Exception as exc:  # pragma: no cover - 连接阶段偶发抖动
                last_error = exc
                time.sleep(2)
        raise RuntimeError(f"没有发现可接管的 CloakBrowser 浏览器：{last_error}") from last_error

    def with_page(self, handler: Callable[[object], object]):
        with self._locked():
            page = self.connect_page()
            try:
                return handler(page)
            finally:
                try:
                    page.quit()
                except Exception:
                    self._logger.debug("关闭页面失败，已忽略", exc_info=True)

    def ensure_idle_page(self) -> None:
        def _open(page: object) -> None:
            getattr(page, "get")(self._settings.linuxdo_idle_url)

        self.with_page(_open)

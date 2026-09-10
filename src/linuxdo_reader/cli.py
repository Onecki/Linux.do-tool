from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .browser.manager import BrowserManager
from .config.settings import load_settings
from .logging.setup import setup_logging
from .integrations.feishu.client import FeishuClient
from .integrations.feishu.ws_client import FeishuWsClient
from .integrations.feishu.callbacks import parse_callback
from .scheduler.daily import DailyJob
from .scheduler.expiry import run_expiry_job
from .storage.db import init_database
from .services.login_helper import LoginHelperService
from .services.publishing import PublishService


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="linuxdo-reader")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("serve", help="启动飞书回调和运行服务")
    sub.add_parser("daily", help="立即执行一次每日任务")
    sub.add_parser("expire", help="立即执行一次草稿过期清理")
    sub.add_parser("browser", help="启动 CloakBrowser 浏览器服务")
    sub.add_parser("check-login", help="检查 Linux.do 登录态")
    return parser


def _make_handler(publish_service: PublishService):
    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path not in {"/", "/health"}:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("linuxdo-reader ok".encode("utf-8"))

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/feishu/events":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                self.send_response(400)
                self.end_headers()
                return
            settings = load_settings()
            token = body.get("token") or body.get("header", {}).get("token")
            if settings.feishu_verification_token and token != settings.feishu_verification_token:
                self.send_response(403)
                self.end_headers()
                return
            if body.get("type") == "url_verification":
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"challenge": body.get("challenge")}, ensure_ascii=False).encode("utf-8"))
                return
            action = parse_callback(body)
            if not action:
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"{}")
                return
            message = publish_service.handle_action(action)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"toast": {"type": "success", "content": message}}, ensure_ascii=False).encode("utf-8"))

        def log_message(self, format: str, *args: object) -> None:  # noqa: A003
            return

    return _Handler


def _serve() -> int:
    settings = load_settings()
    init_database()
    _ = FeishuClient()
    login_helper = LoginHelperService()
    publish_service = PublishService()
    feishu_ws = FeishuWsClient(publish_service.handle_action)
    feishu_ws.start()
    _ = login_helper
    server = ThreadingHTTPServer(("0.0.0.0", settings.feishu_callback_port), _make_handler(publish_service))
    stop = threading.Event()

    def _shutdown(*_: object) -> None:
        stop.set()
        server.shutdown()
        feishu_ws.stop()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    while not stop.wait(1):
        pass
    return 0


def _daily() -> int:
    init_database()
    DailyJob().run_once()
    return 0


def _expire() -> int:
    init_database()
    return run_expiry_job()


def _browser() -> int:
    BrowserManager().launch_browser()
    return 0


def _check_login() -> int:
    from .integrations.linuxdo.client import LinuxdoClient

    init_database()
    LinuxdoClient().check_login()
    return 0


def main(argv: list[str] | None = None) -> int:
    settings = load_settings()
    setup_logging(settings.log_level)
    parser = _build_parser()
    args = parser.parse_args(argv)
    command = args.command or "serve"
    if command == "serve":
        return _serve()
    if command == "daily":
        return _daily()
    if command == "expire":
        return _expire()
    if command == "browser":
        return _browser()
    if command == "check-login":
        return _check_login()
    parser.print_help()
    return 1

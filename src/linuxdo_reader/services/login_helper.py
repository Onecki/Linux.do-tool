from __future__ import annotations

import logging
import os
import secrets
import subprocess
from pathlib import Path

from ..config.settings import load_settings
from ..integrations.feishu.client import FeishuClient

logger = logging.getLogger(__name__)


class LoginHelperService:
    def __init__(self) -> None:
        self._settings = load_settings()
        self._feishu = FeishuClient()
        self._last_started_at = 0.0

    def should_start_for_error(self, message: str) -> bool:
        lowered = message.lower()
        keywords = [
            "cloudflare",
            "403",
            "forbidden",
            "验证码",
            "captcha",
            "challenge",
            "登录态",
            "登录失败",
            "未检测到 linux.do 登录态",
            "风险页面",
            "just a moment",
            "verify you are human",
            "来源页页面已打开但列表未出现",
            "读取帖子时遇到风险页面",
            "加载来源页时遇到风险页面",
        ]
        return any(keyword.lower() in lowered for keyword in keywords)

    def start_for_error(self, message: str) -> None:
        if not self._settings.login_helper_enabled:
            return
        if not self.should_start_for_error(message):
            logger.info("错误不属于登录/Cloudflare 类，已跳过启动 VNC：%s", message)
            return
        import time

        now = time.time()
        if now - self._last_started_at < 30 * 60:
            logger.info("登录辅助最近刚启动过，跳过重复通知")
            return
        self._last_started_at = now

        password = secrets.token_urlsafe(12)
        vnc_dir = Path("/root/.vnc")
        vnc_dir.mkdir(parents=True, exist_ok=True)
        pass_file = vnc_dir / "linuxdo-login.pass"
        subprocess.run(["x11vnc", "-storepasswd", password, str(pass_file)], check=True)
        subprocess.run(["systemctl", "start", "linuxdo-vnc"], check=False)
        subprocess.run(["systemctl", "start", "linuxdo-novnc"], check=False)

        ssh_command = (
            f"ssh -N -L {self._settings.login_helper_web_port}:127.0.0.1:{self._settings.login_helper_web_port} "
            f"-p {self._settings.login_helper_ssh_port} "
            f"{self._settings.login_helper_ssh_user}@{self._settings.login_helper_ssh_host}"
        )
        url = f"http://127.0.0.1:{self._settings.login_helper_web_port}/vnc.html?autoconnect=true&resize=scale"
        text = "\n".join(
            [
                "检测到 Linux.do 登录或 Cloudflare 异常，已启动临时服务器浏览器。",
                "请先在本地电脑运行：",
                ssh_command,
                "保持 SSH 窗口打开后，在本地浏览器访问：",
                url,
                f"VNC 密码：{password}",
                "登录完成后回到 Codex 对话里告诉我，我会关闭临时桌面并检查服务。",
            ]
        )
        self._feishu.notify(text)
        logger.warning("检测到登录异常，已启动 VNC 辅助：%s", message)

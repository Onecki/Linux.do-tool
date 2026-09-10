#!/usr/bin/env bash
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Please run as root: sudo bash scripts/setup-systemd.sh" >&2
  exit 1
fi

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$APP_DIR"

if [ ! -f "$APP_DIR/.env" ]; then
  echo "$APP_DIR/.env does not exist. Copy .env.example to .env and configure it first." >&2
  exit 1
fi

set -a
. "$APP_DIR/.env"
set +a

if ! command -v Xvfb >/dev/null 2>&1; then
  echo "Xvfb is required for linuxdo-browser.service. Install xvfb first." >&2
  exit 1
fi

if [ ! -x "$APP_DIR/.venv/bin/python" ]; then
  echo "$APP_DIR/.venv/bin/python does not exist. Run scripts/install.sh first." >&2
  exit 1
fi

if ! id -u linuxdo-browser >/dev/null 2>&1; then
  useradd --system --home-dir /var/lib/linuxdo-reader --create-home --shell /usr/sbin/nologin linuxdo-browser
fi

install -d -o linuxdo-browser -g linuxdo-browser /var/lib/linuxdo-reader/browser-profile
install -d -o linuxdo-browser -g linuxdo-browser /var/lib/linuxdo-reader/cloakbrowser-cache
install -d -o linuxdo-browser -g linuxdo-browser /var/lib/linuxdo-reader/.cache
install -d -o linuxdo-browser -g linuxdo-browser /var/lib/linuxdo-reader/.config
install -d -o linuxdo-browser -g linuxdo-browser /var/lib/linuxdo-reader/crashpad
install -d -o linuxdo-browser -g linuxdo-browser -m 0700 /run/linuxdo-browser
chown -R linuxdo-browser:linuxdo-browser /var/lib/linuxdo-reader/cloakbrowser-cache

if [ -d "$APP_DIR/data/linuxdo-browser-profile-prod" ] && [ -z "$(find /var/lib/linuxdo-reader/browser-profile -mindepth 1 -maxdepth 1 2>/dev/null)" ]; then
  cp -a "$APP_DIR/data/linuxdo-browser-profile-prod"/. /var/lib/linuxdo-reader/browser-profile/ 2>/dev/null || true
  chown -R linuxdo-browser:linuxdo-browser /var/lib/linuxdo-reader/browser-profile
fi

if [ -d "$APP_DIR/data/linuxdo-firefox-profile" ] && [ -z "$(find /var/lib/linuxdo-reader/browser-profile -mindepth 1 -maxdepth 1 2>/dev/null)" ]; then
  cp -a "$APP_DIR/data/linuxdo-firefox-profile"/. /var/lib/linuxdo-reader/browser-profile/ 2>/dev/null || true
  chown -R linuxdo-browser:linuxdo-browser /var/lib/linuxdo-reader/browser-profile
fi

PYTHON="$APP_DIR/.venv/bin/python"

install_template() {
  local src="$1"
  local dest="$2"
  sed \
    -e "s#__APP_DIR__#$APP_DIR#g" \
    -e "s#__PYTHON__#$PYTHON#g" \
    -e "s#__LOGIN_HELPER_DISPLAY__#${LOGIN_HELPER_DISPLAY:-:98}#g" \
    -e "s#__LOGIN_HELPER_VNC_PORT__#${LOGIN_HELPER_VNC_PORT:-5901}#g" \
    -e "s#__LOGIN_HELPER_WEB_PORT__#${LOGIN_HELPER_WEB_PORT:-6080}#g" \
    "$src" > "$dest"
}

install_template "$APP_DIR/deploy/linuxdo-reader.service" /etc/systemd/system/linuxdo-reader.service
install_template "$APP_DIR/deploy/linuxdo-browser.service" /etc/systemd/system/linuxdo-browser.service
install_template "$APP_DIR/deploy/linuxdo-reader-daily.service" /etc/systemd/system/linuxdo-reader-daily.service
install_template "$APP_DIR/deploy/linuxdo-reader-expire.service" /etc/systemd/system/linuxdo-reader-expire.service
install_template "$APP_DIR/deploy/linuxdo-vnc.service" /etc/systemd/system/linuxdo-vnc.service
install_template "$APP_DIR/deploy/linuxdo-novnc.service" /etc/systemd/system/linuxdo-novnc.service
install_template "$APP_DIR/deploy/linuxdo-reader-daily.timer" /etc/systemd/system/linuxdo-reader-daily.timer
install_template "$APP_DIR/deploy/linuxdo-reader-expire.timer" /etc/systemd/system/linuxdo-reader-expire.timer

systemctl daemon-reload

echo "Installed systemd services:"
echo "  linuxdo-reader-daily"
echo "  linuxdo-reader-expire"
echo "  linuxdo-vnc"
echo "  linuxdo-novnc"
echo "  linuxdo-browser"
echo "  linuxdo-reader"
echo
echo "Start with:"
echo "  systemctl enable --now linuxdo-reader-daily.timer"
echo "  systemctl enable --now linuxdo-reader-expire.timer"
echo "  systemctl enable --now linuxdo-browser"
echo "  systemctl enable --now linuxdo-reader"

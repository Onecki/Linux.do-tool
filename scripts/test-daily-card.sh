#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [ "$(id -u)" -ne 0 ]; then
  echo "请用 root 运行：sudo bash scripts/test-daily-card.sh" >&2
  exit 1
fi

restore_service() {
  systemctl start linuxdo-reader >/dev/null 2>&1 || true
}
trap restore_service EXIT

systemctl stop linuxdo-reader >/dev/null 2>&1 || true

READ_MIN_COUNT="${READ_MIN_COUNT:-1}" \
READ_MAX_COUNT="${READ_MAX_COUNT:-1}" \
READ_MIN_SECONDS="${READ_MIN_SECONDS:-10}" \
READ_MAX_SECONDS="${READ_MAX_SECONDS:-10}" \
GAP_MIN_SECONDS="${GAP_MIN_SECONDS:-300}" \
GAP_MAX_SECONDS="${GAP_MAX_SECONDS:-300}" \
DAILY_DRAFT_LIMIT="${DAILY_DRAFT_LIMIT:-1}" \
./.venv/bin/python -m linuxdo_reader daily

echo "测试卡片已生成，linuxdo-reader 正在恢复。"

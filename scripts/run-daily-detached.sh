#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
LOG_FILE="${LINUXDO_DAILY_LOG:-/tmp/linuxdo-run-daily.log}"

cd "$APP_DIR"

mkdir -p "$(dirname "$LOG_FILE")"

nohup ./.venv/bin/python -m linuxdo_reader daily >>"$LOG_FILE" 2>&1 </dev/null &
echo $!

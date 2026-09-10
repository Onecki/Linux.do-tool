#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

./.venv/bin/python -m linuxdo_reader check-login
echo "Linux.do 登录态检查完成。"


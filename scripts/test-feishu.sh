#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

./.venv/bin/python -c "from linuxdo_reader.integrations.feishu.client import FeishuClient; FeishuClient().notify('飞书连通性测试：如果你看到这条消息，机器人配置正常。')"
echo "飞书测试消息已发送。"


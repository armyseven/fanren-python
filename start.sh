#!/usr/bin/env bash
# 桌面启动（开发与自动化验证用）。
# Android 上不走这个脚本 —— APK 里由 Briefcase 启动 pylearn.__main__。
set -euo pipefail
cd "$(dirname "$0")"

PORT=8770
PY=".venv/bin/python"

if [ ! -x "$PY" ]; then
  echo "❌ 找不到 $PY，先跑：uv venv --python 3.12 .venv && uv sync"
  exit 1
fi

# 端口占用检测：被占用时给出可读提示，而不是丢一个 traceback
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "⚠️  $PORT 已被占用："
  lsof -nP -iTCP:"$PORT" -sTCP:LISTEN | tail -n +2
  echo
  echo "先停掉它，或者改 pylearn/config.py 里的 PORT。"
  exit 1
fi

echo "启动 PyLearn：http://127.0.0.1:$PORT/"
exec "$PY" -m pylearn

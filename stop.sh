#!/usr/bin/env bash
# 停止 PyLearn（按端口找进程，不按脚本名 —— 脚本名可能被改成任何东西）。
set -euo pipefail
PORT=8770

PIDS=$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t 2>/dev/null || true)
if [ -z "$PIDS" ]; then
  echo "没有在监听 $PORT 的进程"
  exit 0
fi

echo "停止 PID：$PIDS"
# shellcheck disable=SC2086
kill $PIDS 2>/dev/null || true
sleep 0.5

# 还活着就强杀
LEFT=$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t 2>/dev/null || true)
if [ -n "$LEFT" ]; then
  echo "强制结束：$LEFT"
  # shellcheck disable=SC2086
  kill -9 $LEFT 2>/dev/null || true
fi
echo "已停止"

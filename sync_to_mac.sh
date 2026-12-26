#!/usr/bin/env bash
# 把代码同步到 Mac 构建机（在 CentOS aarch64 上执行）。
# 用法：./sync_to_mac.sh [user@host:]
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)/"
DST="${1:-armyseven@localhost:python-project/1-learnpyapk/}"

if ! command -v rsync >/dev/null 2>&1; then
  echo "❌ 需要 rsync"
  exit 1
fi

rsync -az --delete \
  --exclude '.venv' \
  --exclude '__pycache__' \
  --exclude '.pytest_cache' \
  --exclude 'android' \
  --exclude 'build' \
  --exclude 'dist' \
  --exclude '.git' \
  --exclude 'logs' \
  --exclude 'build_id.txt' \
  "$SRC" "$DST"

echo "已同步：$DST"

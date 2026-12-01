#!/usr/bin/env bash
# assist-keep 一键脚本（Linux / macOS）
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"

PY="${PYTHON:-python3}"
if ! "$PY" -c "import frida" >/dev/null 2>&1; then
  echo "[*] 安装依赖 frida ..."
  "$PY" -m pip install -r requirements.txt
fi

if [ $# -eq 0 ]; then
  exec "$PY" -m assist_keep doctor
fi
exec "$PY" -m assist_keep "$@"

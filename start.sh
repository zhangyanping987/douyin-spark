#!/usr/bin/env bash
# 一键启动本地 Web 控制台（Linux / macOS 入口；Windows 用 start.bat）
# 实际逻辑在跨平台 start.py 里，三个入口行为一致。
# 用法：bash start.sh [--open] [--port 8787] [--token xxx] [--setup]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
exec python3 start.py "$@"

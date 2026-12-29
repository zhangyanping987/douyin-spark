#!/usr/bin/env bash
# macOS 双击入口：直接双击本文件即可启动本地控制台
# 首次运行会自动安装依赖；运行后浏览器访问 http://127.0.0.1:8787
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
python3 start.py "$@"
STATUS=$?
if [[ "$STATUS" -ne 0 ]]; then
  echo ""
  echo "❌ 启动失败（退出码 $STATUS），可运行 python3 run.py doctor 查看原因，或看 docs/QUICKSTART.md"
fi
echo ""
read -r -p "按回车键关闭窗口…" _

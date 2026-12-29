#!/usr/bin/env bash
# 一键装依赖：venv + playwright + 无头 Chromium（约 700MB，全装在 .browsers/ 里，不污染系统）
# 零基础：只要装好 Python 3.10+，双击 start.command 或运行 bash bootstrap.sh 即可。
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PIP_DISABLE_PIP_VERSION_CHECK=1

echo "============================================"
echo "  抖音续火花 · 一键安装依赖"
echo "============================================"

# 1) 检查 Python
if ! command -v python3 >/dev/null 2>&1; then
  echo "❌ 没找到 python3。请先安装 Python 3.10 或更高版本（见 docs/QUICKSTART.md）"
  exit 1
fi
PY_VER="$(python3 -c 'import sys;print("%d.%d" % sys.version_info[:2])')"
PY_MAJOR="$(python3 -c 'import sys;print(sys.version_info[0])')"
PY_MINOR="$(python3 -c 'import sys;print(sys.version_info[1])')"
if [[ "$PY_MAJOR" -lt 3 || ( "$PY_MAJOR" -eq 3 && "$PY_MINOR" -lt 10 ) ]]; then
  echo "❌ Python $PY_VER 太旧，需要 3.10 或更高（见 docs/QUICKSTART.md）"
  exit 1
fi
echo "✅ Python $PY_VER"

# 2) venv
echo "== 1/3 创建独立运行环境（.venv）=="
if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  python3 -m venv "$ROOT/.venv" || {
    echo "❌ 创建虚拟环境失败。Ubuntu/Debian 请先跑：sudo apt install python3-venv"
    exit 1
  }
fi

# 3) Python 依赖（先官方源，失败自动换清华镜像）
echo "== 2/3 安装 Python 依赖（playwright）=="
"$ROOT/.venv/bin/pip" install -q --upgrade pip >/dev/null 2>&1 || true
"$ROOT/.venv/bin/pip" install -q -r "$ROOT/requirements.txt" \
  || {
    echo "   官方源较慢，换国内镜像重试…"
    "$ROOT/.venv/bin/pip" install -q -r "$ROOT/requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
  }

# 4) 无头 Chromium（先官方源，失败自动换 npmmirror 镜像）
echo "== 3/3 下载无头浏览器（Chromium，约 150MB）=="
export PLAYWRIGHT_BROWSERS_PATH="$ROOT/.browsers"
"$ROOT/.venv/bin/playwright" install chromium \
  || {
    echo "   官方源较慢，换国内镜像重试…"
    PLAYWRIGHT_DOWNLOAD_HOST=https://registry.npmmirror.com/-/binary/playwright \
      "$ROOT/.venv/bin/playwright" install chromium
  }

echo ""
echo "✅ 安装完成！playwright "$("$ROOT/.venv/bin/python" -c 'import importlib.metadata as m;print(m.version("playwright"))')
echo "--------------------------------------------"
echo "下一步（零基础照着做即可）："
echo "  1) 配置向导（问答生成名单，不用手写 JSON）："
echo "     $ROOT/.venv/bin/python $ROOT/run.py setup"
echo "  2) 打开网页控制台（Apple 风格界面）："
echo "     $ROOT/.venv/bin/python $ROOT/run.py web"
echo "     浏览器访问 http://127.0.0.1:8787"
echo "  3) 环境体检（有问题先看这个）："
echo "     $ROOT/.venv/bin/python $ROOT/run.py doctor"
echo ""
echo "💡 也可以直接双击 start.command（macOS）或运行 bash start.sh 一键启动控制台。"

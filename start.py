#!/usr/bin/env python3
"""跨平台一键启动器（Windows / macOS / Linux 通用，零外部依赖）。

用法：
    python start.py                    # 自动装依赖 → 需要时引导配置 → 打开控制台
    python start.py --setup            # 强制先跑一次配置向导
    python start.py --install-only     # 只装依赖，不启动控制台
    python start.py --port 8789 --open # 换端口并自动打开浏览器
    python start.py --token xxx        # 启用访问令牌
    python start.py --service          # 一键部署为后台服务：登录自启动 Web 控制台
    python start.py --uninstall-service  # 卸载后台服务

Windows 用户双击 start.bat 即可；macOS 可双击 start.command；Linux 可 bash start.sh。
所有操作都在本项目目录内，不污染系统环境。
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dspark import env as E  # noqa: E402

ROOT = Path(__file__).resolve().parent


def _run(cmd: list[str], **kw) -> int:
    """执行命令，返回退出码；Ctrl+C 返回 130。"""
    try:
        return subprocess.call(cmd, **kw)
    except KeyboardInterrupt:
        return 130


def check_python() -> bool:
    ok = sys.version_info >= (3, 10)
    if not ok:
        print(f"❌ Python {sys.version_info.major}.{sys.version_info.minor} 太旧，需要 3.10 或更高。")
        print("   请到 https://www.python.org/downloads/ 下载安装后重试。")
    return ok


def has_config() -> bool:
    """是否已有任何账号配置。"""
    if (ROOT / "config.json").exists():
        return True
    acc = ROOT / "accounts"
    return acc.exists() and any((d / "config.json").exists() for d in acc.iterdir() if d.is_dir())


def ensure_venv() -> Path:
    """没有 .venv 就创建；返回 venv 的 python 路径。"""
    py = E.venv_python(ROOT)
    if py.exists():
        return py
    print("== 1/3 创建独立运行环境（.venv）==")
    rc = _run([sys.executable, "-m", "venv", str(ROOT / ".venv")])
    if rc != 0 or not py.exists():
        raise RuntimeError("创建 .venv 失败。Linux 若缺组件请装 python3-venv（见 docs/QUICKSTART.md）")
    return py


def install_deps(py: Path) -> bool:
    """装 python 依赖 + Chromium；失败自动切换国内镜像。"""
    pip = E.venv_pip(ROOT)
    pw = E.venv_playwright(ROOT)
    pw_env = E.env_for_browsers(ROOT)

    print("== 2/3 安装 Python 依赖（playwright）==")
    rc = _run([str(pip), "install", "-q", "-r", str(ROOT / "requirements.txt")])
    if rc != 0:
        print("   官方源较慢/不通，换清华镜像重试…")
        rc = _run([str(pip), "install", "-q", "-r", str(ROOT / "requirements.txt"),
                   "-i", "https://pypi.tuna.tsinghua.edu.cn/simple"])
    if rc != 0:
        print("❌ 依赖安装失败，请检查网络后重跑 python start.py")
        return False

    print("== 3/3 下载无头浏览器（Chromium，约 150MB）==")
    rc = _run([str(pw), "install", "chromium"], env=pw_env)
    if rc != 0:
        print("   官方源较慢/不通，换国内镜像重试…")
        mirror = pw_env.copy()
        mirror["PLAYWRIGHT_DOWNLOAD_HOST"] = "https://registry.npmmirror.com/-/binary/playwright"
        rc = _run([str(pw), "install", "chromium"], env=mirror)
    if rc != 0:
        print("❌ Chromium 下载失败，请检查网络后重跑 python start.py")
        return False
    return True


def ensure_ready(force_setup: bool = False) -> bool:
    """确保依赖装好、配置存在；返回是否可继续启动控制台。"""
    if not check_python():
        return False
    print("=" * 52)
    print(f"  抖音续火花 · 一键启动（{E.platform_name()}）")
    print("=" * 52)
    py = ensure_venv()
    pw = E.venv_playwright(ROOT)
    pw_env = E.env_for_browsers(ROOT)
    # 快速判断 playwright 与 chromium 是否就绪
    probe = subprocess.run(
        [str(py), "-c",
         "import importlib.metadata as m; m.version('playwright');"
         "from playwright.sync_api import sync_playwright;"
         "p=sync_playwright().start(); import os;"
         "assert os.path.exists(p.chromium.executable_path); p.stop()"],
        env=pw_env, capture_output=True, text=True,
    )
    if probe.returncode != 0:
        if not install_deps(py):
            return False
    else:
        print("✅ 运行环境已就绪（跳过安装）")
    if force_setup or not has_config():
        if sys.stdin.isatty():
            print("\n首次使用，进入配置向导（每个问题直接回车即用推荐值）…\n")
            rc = _run([str(py), str(ROOT / "run.py"), "setup"], env=pw_env)
        else:
            # 非交互（Agent / 双击脚本无终端）：直接用推荐默认值生成，不阻塞
            print("\n首次使用，使用推荐默认配置生成（可稍后在网页控制台修改）…\n")
            rc = _run([str(py), str(ROOT / "run.py"), "setup", "--yes"], env=pw_env)
        if rc != 0:
            return False
    return True


def has_gui() -> bool:
    """是否有可用的图形桌面（决定要不要自动打开浏览器）。"""
    if sys.platform in ("win32", "darwin"):
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def open_browser(url: str) -> None:
    """尽量用系统默认浏览器打开。"""
    try:
        if sys.platform == "win32":
            os.startfile(url)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:  # noqa: BLE001
        pass


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="抖音续火花 · 跨平台一键启动")
    ap.add_argument("--setup", action="store_true", help="启动前强制跑一次配置向导")
    ap.add_argument("--install-only", action="store_true", help="只装依赖，不启动控制台")
    ap.add_argument("--open", dest="open_browser", action="store_true", default=None,
                    help="启动后用默认浏览器打开页面（有图形桌面时默认就会打开）")
    ap.add_argument("--no-open", dest="open_browser", action="store_false",
                    help="不要自动打开浏览器（服务器 / 只想看链接时）")
    ap.add_argument("--port", type=int, default=8787, help="端口（默认 8787）")
    ap.add_argument("--token", default=None, help="访问令牌（也可用环境变量 DSPARK_WEB_TOKEN）")
    ap.add_argument("--service", action="store_true",
                    help="一键部署为后台服务：登录自启动 Web 控制台（三平台）")
    ap.add_argument("--uninstall-service", action="store_true", help="卸载后台自启动服务")
    args = ap.parse_args(argv)

    if args.uninstall_service:
        from dspark import service
        res = service.uninstall()
        print(("✅ " if res["ok"] else "❌ ") + f"已卸载 {res['platform']} 自启动服务" +
              (f"：{res['detail']}" if res.get("detail") else ""))
        return 0 if res["ok"] else 1

    if args.service:
        if not ensure_ready(force_setup=args.setup):
            return 1
        from dspark import service
        res = service.install(ROOT, port=args.port, token=args.token)
        print()
        if res["ok"]:
            print(f"✅ 已部署为后台服务并启动（{res['platform']}）")
            print(f"   位置：{res['where']}")
            print(f"   {res['how']}")
            print(f"   本机访问：http://127.0.0.1:{args.port}")
            print("   卸载：python start.py --uninstall-service")
        else:
            print(f"⚠️ 服务注册未成功：{res.get('detail')}")
            print(f"   服务文件已生成：{res.get('where')}")
            print("   可手动启用，或用前台方式运行：python start.py")
        return 0 if res["ok"] else 1

    if not ensure_ready(force_setup=args.setup):
        return 1
    if args.install_only:
        print("✅ 安装完成。运行 python start.py 启动控制台。")
        return 0

    py = E.venv_python(ROOT)
    cmd = [str(py), str(ROOT / "run.py"), "web", "--host", "127.0.0.1", "--port", str(args.port)]
    if args.token:
        cmd += ["--token", args.token]
    url = f"http://127.0.0.1:{args.port}"
    print(f"\n✅ 控制台启动中：{url}")
    print("   按 Ctrl+C 停止。")
    want_open = args.open_browser if args.open_browser is not None else has_gui()
    if want_open:
        # 稍等服务起来再打开
        import threading
        threading.Thread(target=lambda: (time.sleep(2), open_browser(url)), daemon=True).start()
    return _run(cmd, env=E.env_for_browsers(ROOT))


if __name__ == "__main__":
    sys.exit(main())

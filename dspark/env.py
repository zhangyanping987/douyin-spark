"""跨平台运行环境探测：统一 venv / pip / 浏览器路径，兼容 Windows 与 Unix。

Windows 的虚拟环境布局是 ``.venv/Scripts/python.exe``，Unix 是 ``.venv/bin/python``；
本模块把差异收在一处，供启动器、向导和文档提示复用。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"


def venv_python(root: Path | None = None) -> Path:
    """返回该项目的虚拟环境 python 可执行文件（不保证已存在）。"""
    base = Path(root) if root else ROOT
    if IS_WIN:
        return base / ".venv" / "Scripts" / "python.exe"
    return base / ".venv" / "bin" / "python"


def venv_pip(root: Path | None = None) -> Path:
    base = Path(root) if root else ROOT
    if IS_WIN:
        return base / ".venv" / "Scripts" / "pip.exe"
    return base / ".venv" / "bin" / "pip"


def venv_playwright(root: Path | None = None) -> Path:
    base = Path(root) if root else ROOT
    if IS_WIN:
        return base / ".venv" / "Scripts" / "playwright.exe"
    return base / ".venv" / "bin" / "playwright"


def browsers_path(root: Path | None = None) -> Path:
    return (Path(root) if root else ROOT) / ".browsers"


def python_cmd(root: Path | None = None) -> str:
    """给用户看的「该怎么执行 python」提示（venv 装好就用 venv 的，否则用当前解释器）。"""
    py = venv_python(root)
    if py.exists():
        return f'"{py}"' if IS_WIN and " " in str(py) else str(py)
    return f'"{sys.executable}"' if " " in sys.executable else sys.executable


def py_launcher() -> str:
    """Windows 上优先用 py -3 启动器，避免装了多个 Python 时选错。"""
    return "py -3" if IS_WIN else "python3"


def env_for_browsers(root: Path | None = None) -> dict:
    """带 PLAYWRIGHT_BROWSERS_PATH 的环境变量副本。"""
    env = os.environ.copy()
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(browsers_path(root))
    return env


def platform_name() -> str:
    if IS_WIN:
        return "Windows"
    if IS_MAC:
        return "macOS"
    return "Linux"

"""把本地 Web 控制台安装为“登录自启动”后台服务（Windows / macOS / Linux）。

- Linux：systemd --user 服务（~/.config/systemd/user/douyin-spark-web.service）
- macOS：launchd 用户代理（~/Library/LaunchAgents/com.douyin-spark.web.plist）
- Windows：任务计划程序（登录时启动，schtasks）

只负责生成服务定义与调用系统命令；生成函数是纯函数，便于离线测试。
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from . import env as E

ROOT = Path(__file__).resolve().parent.parent
SERVICE_NAME = "douyin-spark-web"


def web_argv(root: Path, python: Path | None = None, port: int = 8787,
             token: str | None = None) -> list[str]:
    """后台服务启动 Web 控制台实际执行的命令。"""
    py = str(python or E.venv_python(root))
    argv = [py, str(Path(root) / "run.py"), "web", "--host", "127.0.0.1", "--port", str(port)]
    if token:
        argv += ["--token", token]
    return argv


def systemd_unit(root: Path = ROOT, python: Path | None = None, port: int = 8787,
                 token: str | None = None) -> str:
    """Linux systemd --user 单元文件内容。"""
    argv = " ".join(shlex.quote(a) for a in web_argv(root, python, port, token))
    env_line = f"Environment=PLAYWRIGHT_BROWSERS_PATH={Path(root) / '.browsers'}\n"
    return (
        "[Unit]\n"
        "Description=Douyin Spark local web console\n"
        "\n"
        "[Service]\n"
        "Type=simple\n"
        f"WorkingDirectory={Path(root)}\n"
        f"{env_line}"
        f"ExecStart={argv}\n"
        "Restart=on-failure\n"
        "RestartSec=3\n"
        "\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )


def launchd_plist(root: Path = ROOT, python: Path | None = None, port: int = 8787,
                  token: str | None = None) -> str:
    """macOS launchd 用户代理 plist（登录后常驻，崩溃自动重启）。"""
    argv = web_argv(root, python, port, token)
    args = "\n".join(f"    <string>{a}</string>" for a in argv)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.douyin-spark.web</string>
  <key>ProgramArguments</key>
  <array>
{args}
  </array>
  <key>WorkingDirectory</key><string>{Path(root)}</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PLAYWRIGHT_BROWSERS_PATH</key><string>{Path(root) / '.browsers'}</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>{Path(root) / 'logs' / 'web-service.out.log'}</string>
  <key>StandardErrorPath</key><string>{Path(root) / 'logs' / 'web-service.err.log'}</string>
</dict>
</plist>
"""


def windows_task_command(root: Path = ROOT, python: Path | None = None, port: int = 8787,
                         token: str | None = None) -> list[str]:
    """Windows 任务计划程序：登录时后台启动（用 pythonw 避免黑窗）。"""
    py = Path(python or E.venv_python(root))
    pyw = py.with_name("pythonw.exe") if py.name.lower() == "python.exe" else py
    argv = web_argv(root, pyw if pyw.exists() else py, port, token)
    tr = " ".join(f'"{a}"' if " " in a else a for a in argv)
    return ["schtasks", "/Create", "/F", "/SC", "ONLOGON", "/TN", SERVICE_NAME, "/TR", tr]


def _run(cmd: list[str]) -> tuple[bool, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True)
        return p.returncode == 0, (p.stdout or p.stderr or "").strip()
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"


def install(root: Path = ROOT, python: Path | None = None, port: int = 8787,
            token: str | None = None) -> dict:
    """按当前平台安装“登录自启动”的 Web 控制台服务。返回 {ok, platform, detail, where}。"""
    root = Path(root)
    (root / "logs").mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        cmd = windows_task_command(root, python, port, token)
        ok, detail = _run(cmd)
        return {"ok": ok, "platform": "Windows", "detail": detail,
                "where": f"任务计划程序：{SERVICE_NAME}", "how": "登录 Windows 后在后台自动启动"}
    if sys.platform == "darwin":
        plist = Path.home() / "Library" / "LaunchAgents" / "com.douyin-spark.web.plist"
        plist.parent.mkdir(parents=True, exist_ok=True)
        plist.write_text(launchd_plist(root, python, port, token), encoding="utf-8")
        _run(["launchctl", "unload", str(plist)])
        ok, detail = _run(["launchctl", "load", "-w", str(plist)])
        return {"ok": ok, "platform": "macOS", "detail": detail,
                "where": str(plist), "how": "登录后在后台自动启动"}

    unit_dir = Path.home() / ".config" / "systemd" / "user"
    unit_dir.mkdir(parents=True, exist_ok=True)
    unit = unit_dir / f"{SERVICE_NAME}.service"
    unit.write_text(systemd_unit(root, python, port, token), encoding="utf-8")
    _run(["systemctl", "--user", "daemon-reload"])
    ok, detail = _run(["systemctl", "--user", "enable", "--now", f"{SERVICE_NAME}.service"])
    return {"ok": ok, "platform": "Linux", "detail": detail,
            "where": str(unit),
            "how": "登录后在后台自动启动；想锁屏/未登录也启动：sudo loginctl enable-linger $USER"}


def uninstall() -> dict:
    """卸载自启动服务（不动项目文件与登录态）。"""
    if sys.platform == "win32":
        ok, detail = _run(["schtasks", "/Delete", "/F", "/TN", SERVICE_NAME])
        return {"ok": ok, "platform": "Windows", "detail": detail}
    if sys.platform == "darwin":
        plist = Path.home() / "Library" / "LaunchAgents" / "com.douyin-spark.web.plist"
        ok, detail = _run(["launchctl", "unload", str(plist)]) if plist.exists() else (True, "未安装")
        plist.unlink(missing_ok=True)
        return {"ok": ok, "platform": "macOS", "detail": detail}
    _run(["systemctl", "--user", "disable", "--now", f"{SERVICE_NAME}.service"])
    unit = Path.home() / ".config" / "systemd" / "user" / f"{SERVICE_NAME}.service"
    unit.unlink(missing_ok=True)
    _run(["systemctl", "--user", "daemon-reload"])
    return {"ok": True, "platform": "Linux", "detail": "已卸载"}

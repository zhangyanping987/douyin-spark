#!/usr/bin/env python3
"""Web 控制台自启动服务模板离线自测：不真的注册系统服务。

跑法：
    python tests/test_service.py
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import start as ST              # noqa: E402
from dspark import service as S  # noqa: E402


def test_web_argv():
    argv = S.web_argv(Path("/opt/app"), python=Path("/opt/app/.venv/bin/python"), port=9000)
    assert argv[:2] == ["/opt/app/.venv/bin/python", "/opt/app/run.py"]
    assert "web" in argv and "--port" in argv and "9000" in argv
    assert "127.0.0.1" in argv
    assert "--token" not in argv


def test_web_argv_token():
    argv = S.web_argv(Path("/opt/app"), python=Path("/x/py"), port=8787, token="abc")
    assert "--token" in argv and "abc" in argv


def test_systemd_unit():
    unit = S.systemd_unit(Path("/opt/app"), python=Path("/opt/app/.venv/bin/python"), port=8787)
    assert "[Service]" in unit and "[Install]" in unit
    assert "ExecStart=" in unit and "/opt/app/run.py" in unit
    assert "Restart=on-failure" in unit
    assert "PLAYWRIGHT_BROWSERS_PATH=/opt/app/.browsers" in unit


def test_launchd_plist():
    plist = S.launchd_plist(Path("/opt/app"), python=Path("/opt/app/.venv/bin/python"), port=8787)
    assert "<key>RunAtLoad</key><true/>" in plist
    assert "<key>KeepAlive</key><true/>" in plist
    assert "/opt/app/run.py" in plist
    assert "PLAYWRIGHT_BROWSERS_PATH" in plist


def test_windows_task_command():
    cmd = S.windows_task_command(Path("C:/app"), python=Path("C:/app/.venv/Scripts/python.exe"), port=8787)
    assert cmd[0] == "schtasks"
    assert "ONLOGON" in cmd and S.SERVICE_NAME in cmd
    assert any("C:/app/run.py" in c for c in cmd)


def test_launcher_helpers():
    assert isinstance(ST.has_gui(), bool)
    assert ST.ROOT == ROOT


TESTS = [
    test_web_argv,
    test_web_argv_token,
    test_systemd_unit,
    test_launchd_plist,
    test_windows_task_command,
    test_launcher_helpers,
]


def main() -> int:
    ok = 0
    for fn in TESTS:
        try:
            fn()
            print("✅", fn.__name__)
            ok += 1
        except Exception:
            print("❌", fn.__name__)
            traceback.print_exc()
    print(f"\n✅ 全部通过（{ok}/{len(TESTS)} 个测试）" if ok == len(TESTS)
          else f"\n❌ {len(TESTS) - ok} 个失败")
    return 0 if ok == len(TESTS) else 1


if __name__ == "__main__":
    sys.exit(main())

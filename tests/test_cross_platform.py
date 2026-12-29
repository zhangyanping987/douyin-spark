#!/usr/bin/env python3
"""跨平台能力自测：不联网、不启动浏览器、不装依赖。

跑法：
    python tests/test_cross_platform.py
"""

from __future__ import annotations

import random
import sys
import tempfile
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dspark import env as E          # noqa: E402
from dspark import locks             # noqa: E402
from dspark import schedule          # noqa: E402
import start                         # noqa: E402


def test_env_paths():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        assert E.venv_python(root).name in ("python", "python.exe")
        assert ".venv" in E.venv_python(root).parts
        assert E.venv_pip(root).parent == E.venv_python(root).parent
        assert E.venv_playwright(root).parent == E.venv_python(root).parent
        assert E.browsers_path(root) == root / ".browsers"
        assert ".browsers" in E.env_for_browsers(root)["PLAYWRIGHT_BROWSERS_PATH"]
        assert E.platform_name() in ("Windows", "macOS", "Linux")
        assert E.python_cmd(root)  # 非空


def test_locks_work():
    with tempfile.TemporaryDirectory() as d:
        data = Path(d)
        assert locks.is_locked(data) is False
        with locks.account_lock(data):
            assert locks.is_locked(data) is True
            busy = False
            try:
                with locks.account_lock(data):
                    pass
            except locks.LockBusy:
                busy = True
            assert busy, "同一数据目录第二次拿锁应抛 LockBusy"
        assert locks.is_locked(data) is False
        # 释放后可再次获取
        with locks.account_lock(data):
            assert locks.is_locked(data) is True


def test_schedule_parse_and_next():
    assert schedule.parse_at("08:30") == (8, 30)
    assert schedule.parse_at("00:00") == (0, 0)
    for bad in ("25:00", "08:60", "abc", "8", "08:30:00"):
        try:
            schedule.parse_at(bad)
            raise AssertionError(f"应拒绝 {bad}")
        except ValueError:
            pass
    now = datetime(2026, 12, 29, 7, 0)
    assert schedule.next_run(now, 8, 30, jitter=0) == datetime(2026, 12, 29, 8, 30)
    assert schedule.next_run(datetime(2026, 12, 29, 9, 0), 8, 30, jitter=0) == datetime(2026, 12, 30, 8, 30)
    nxt = schedule.next_run(now, 8, 30, jitter=25, rng=random.Random(1))
    assert datetime(2026, 12, 29, 8, 30) <= nxt <= datetime(2026, 12, 29, 8, 55)


def test_launcher_helpers():
    assert start.ROOT == ROOT
    assert start.check_python() is True
    # 仓库里没有真实 config.json（模板除外），has_config 应基于 accounts/
    assert isinstance(start.has_config(), bool)
    assert E.venv_python(ROOT) == start.E.venv_python(ROOT)


def test_entry_files_exist():
    for name in ("start.py", "start.bat", "start.sh", "start.command",
                 "bootstrap.sh", "install.sh", "deploy/douyin-spark.plist",
                 "docs/QUICKSTART.md", "docs/PLATFORMS.md"):
        assert (ROOT / name).is_file(), name


def test_plist_template_placeholders():
    txt = (ROOT / "deploy/douyin-spark.plist").read_text(encoding="utf-8")
    assert "__APP_DIR__" in txt and "__PYTHON__" in txt
    assert "<key>StartCalendarInterval</key>" in txt


TESTS = [
    test_env_paths,
    test_locks_work,
    test_schedule_parse_and_next,
    test_launcher_helpers,
    test_entry_files_exist,
    test_plist_template_placeholders,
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

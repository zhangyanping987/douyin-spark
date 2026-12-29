#!/usr/bin/env python3
"""通用 cookies.txt（任意浏览器导出）离线自测：不联网、不启动浏览器。

跑法：
    python tests/test_cookies_txt.py
"""

from __future__ import annotations

import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dspark import cookies as C  # noqa: E402

FUTURE = int(time.time()) + 86400 * 30
PAST = int(time.time()) - 86400


def _txt(name: str, rows: list[str]) -> Path:
    p = Path(name)
    p.write_text("# Netscape HTTP Cookie File\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return p


def test_parse_cookies_txt():
    with tempfile.TemporaryDirectory() as d:
        p = _txt(str(Path(d) / "cookies.txt"), [
            "#HttpOnly_.douyin.com\tTRUE\t/\tTRUE\t" + str(FUTURE) + "\tsessionid\tabc",
            ".douyin.com\tTRUE\t/\tFALSE\t" + str(FUTURE) + "\todin_tt\txyz",
            ".iesdouyin.com\tTRUE\t/\tFALSE\t" + str(FUTURE) + "\tsid_tt\t1",
            ".example.com\tTRUE\t/\tFALSE\t" + str(FUTURE) + "\tother\t1",
            ".douyin.com\tTRUE\t/\tFALSE\t" + str(PAST) + "\texpired\t1",
        ])
        rows = C.parse_cookies_txt(p)
        assert len(rows) == 5, rows
        pw = C._to_playwright(rows)
        got = {c["name"]: c for c in pw}
        assert set(got) == {"sessionid", "odin_tt", "sid_tt"}, got
        assert got["sessionid"]["httpOnly"] is True
        assert got["sessionid"]["domain"] == ".douyin.com"
        assert got["odin_tt"]["httpOnly"] is False


def test_load_from_explicit_txt():
    with tempfile.TemporaryDirectory() as d:
        p = _txt(str(Path(d) / "chrome-cookies.txt"), [
            "#HttpOnly_.douyin.com\tTRUE\t/\tTRUE\t" + str(FUTURE) + "\tsessionid\tabc",
        ])
        src = C.load(extra=p)
        assert src.cookies and src.cookies[0]["name"] == "sessionid"
        assert "cookies.txt" in src.note


def test_load_from_project_txt():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _txt(str(root / "cookies.txt"), [
            "#HttpOnly_.douyin.com\tTRUE\t/\tTRUE\t" + str(FUTURE) + "\tsessionid\tdef",
        ])
        src = C.load(root=root)
        assert src.cookies and src.cookies[0]["value"] == "def"


def test_no_session_returns_reason():
    with tempfile.TemporaryDirectory() as d:
        p = _txt(str(Path(d) / "cookies.txt"), [
            ".douyin.com\tTRUE\t/\tFALSE\t" + str(FUTURE) + "\tttwid\tonly",
        ])
        src = C.load(extra=p)
        assert src.cookies == []
        assert "没有" in src.note


TESTS = [
    test_parse_cookies_txt,
    test_load_from_explicit_txt,
    test_load_from_project_txt,
    test_no_session_returns_reason,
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

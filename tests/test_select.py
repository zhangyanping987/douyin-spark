#!/usr/bin/env python3
"""选人校验自测：不需要浏览器/登录。跑法：
    python tests/test_select.py
覆盖：左侧高亮滞后时以右侧头部为准；别名/备注旧名也算命中；真进错会话仍拒绝。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dspark import page as P  # noqa: E402


class FakePage:
    def __init__(self, cur, hdr):
        self.cur, self.hdr = cur, hdr

    def evaluate(self, js, *a):
        if js is P.JS_CUR_TITLE:
            return self.cur
        if js is P.JS_HEADER_TITLE:
            return self.hdr
        return None


def test_stale_cur_but_header_matches():
    logs = []
    assert P._verify_selected(FakePage("好友F", "好友G"), "好友G", logs.append) is True
    assert logs == [], logs


def test_alias_matches_remark_name():
    logs = []
    assert P._verify_selected(FakePage("王五", "王五"), "另一人", logs.append,
                              aliases=["王五"]) is True


def test_wrong_chat_still_rejected():
    logs = []
    real_time, real_sleep = P.time.time, P.time.sleep
    clock = [1000.0]

    def step():
        clock[0] += 5.0
        return clock[0]

    P.time.time = step
    P.time.sleep = lambda s: None
    try:
        ok = P._verify_selected(FakePage("甲", "乙"), "丙", logs.append)
    finally:
        P.time.time, P.time.sleep = real_time, real_sleep
    assert ok is False
    assert "甲 / 乙" in logs[-1], logs


def main() -> int:
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    bad = 0
    for name, fn in tests:
        try:
            fn()
            print(f"✅ {name}")
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print(f"❌ {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - bad}/{len(tests)} 通过")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

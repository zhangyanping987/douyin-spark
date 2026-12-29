#!/usr/bin/env python3
"""续火花通知自测：不需要浏览器、不需要登录、不推真飞书。

跑法：
    python tests/test_report.py

  1. 失败 + 跳过逐条列出，带原因，不截断；
  2. 「今天发谁/谁不发」把账本已发、--only 过滤、max_targets 溢出都算进跳过；
  3. 全跳过（0 发出、0 失败）不推飞书，避免重跑噪音；notify_always=true 才推。
"""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dspark import config as C   # noqa: E402
from dspark import notify        # noqa: E402
from dspark import send as S     # noqa: E402


def _today() -> str:
    return datetime.now(C.TZ).strftime("%Y-%m-%d")


def _cfg(tmp: Path, targets: list[str], max_targets: int = 20) -> C.Config:
    cfg = C.Config(targets=list(targets), max_targets=max_targets,
                   data_dir=tmp, log_dir=tmp / "logs")
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    return cfg


# ---- 通知文案 ---------------------------------------------------------

def test_summary_lists_failed_and_skipped_with_reasons():
    txt = notify.summary(
        "11-16", "08:49", 12,
        failed=[("好友A", "聊天输入框没就绪")],
        skipped=[("好友B", "今天已点亮（79）"), ("好友H", "没有火花记录")],
        account="主账号",
    )
    assert "🔥 抖音续火花 [主账号] 11-16 08:49" in txt
    assert "发出 12 · 失败 1 · 跳过 2" in txt
    assert "❌ 失败 1 人" in txt
    assert "· 好友A —— 聊天输入框没就绪" in txt
    assert "⏭ 跳过 2 人" in txt
    assert "· 好友B —— 今天已点亮（79）" in txt
    assert "· 好友H —— 没有火花记录" in txt


def test_summary_does_not_drop_entries():
    failed = [(f"好友{i}", f"第{i}个失败原因") for i in range(8)]
    skipped = [(f"跳过{i}", f"第{i}个跳过原因") for i in range(13)]
    txt = notify.summary("11-16", "08:49", 0, failed=failed, skipped=skipped)
    for name, why in failed + skipped:
        assert f"· {name} —— {why}" in txt, name
    assert "还有" not in txt and "…" not in txt


def test_summary_all_ok_has_no_failure_section():
    txt = notify.summary("11-16", "08:49", 5)
    assert "失败 0 · 跳过 0" in txt
    assert "❌" not in txt and "⏭" not in txt


# ---- 今天发谁 / 不发的理由 --------------------------------------------

def test_plan_today_reasons():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = _cfg(tmp, ["A", "B", "C", "D", "E"], max_targets=4)
        (tmp / "sent.json").write_text(
            '{"date": "%s", "sent": ["B"]}' % _today(), encoding="utf-8")

        todo, skipped, state = S.plan_today(cfg)
        assert todo == ["A", "C", "D"], todo
        reasons = dict(skipped)
        assert "上限" in reasons["E"], reasons
        assert "已经发过" in reasons["B"], reasons
        assert state["date"] == _today()

        todo, skipped, _ = S.plan_today(cfg, only="C")
        assert todo == ["C"], todo
        reasons = dict(skipped)
        assert "--only" in reasons["A"], reasons
        assert "--only" in reasons["D"], reasons
        assert "上限" in reasons["E"], reasons

        todo, skipped, _ = S.plan_today(cfg, force=True)
        assert todo == ["A", "B", "C", "D"], todo
        assert all("已经发过" not in why for _, why in skipped), skipped


# ---- 推送时机 ---------------------------------------------------------

def test_run_does_not_push_when_everyone_skipped():
    """0 发出、0 失败、名单全跳过 → 不推（避免重跑噪音）。"""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = _cfg(tmp, ["A", "B"])
        (tmp / "sent.json").write_text(
            '{"date": "%s", "sent": ["A", "B"]}' % _today(), encoding="utf-8")

        pushed: list[str] = []
        old = S.notify.feishu
        S.notify.feishu = lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]
        try:
            code = S.run(cfg, log=lambda *_: None)
        finally:
            S.notify.feishu = old

        assert code == 0
        assert pushed == [], pushed


def test_notify_always_pushes_when_everyone_skipped():
    """notify_always=true 时纯跳过也推一条。"""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = _cfg(tmp, ["A", "B"])
        cfg.notify_always = True
        (tmp / "sent.json").write_text(
            '{"date": "%s", "sent": ["A", "B"]}' % _today(), encoding="utf-8")

        pushed: list[str] = []
        old = S.notify.feishu
        S.notify.feishu = lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]
        try:
            assert S.run(cfg, log=lambda *_: None) == 0
        finally:
            S.notify.feishu = old
        assert len(pushed) == 1, pushed
        assert "发出 0 · 失败 0 · 跳过 2" in pushed[0]
        assert "· A —— 今天已经发过（账本已记）" in pushed[0]


def test_run_does_not_push_when_targets_empty():
    with tempfile.TemporaryDirectory() as d:
        cfg = _cfg(Path(d), [])
        pushed: list[str] = []
        old = S.notify.feishu
        S.notify.feishu = lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]
        try:
            code = S.run(cfg, log=lambda *_: None)
        finally:
            S.notify.feishu = old
        assert code == 0
        assert pushed == []


def test_plan_mode_never_pushes():
    """run.py plan 只读：全跳过时也不能推飞书。"""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = _cfg(tmp, ["A"])
        (tmp / "sent.json").write_text(
            '{"date": "%s", "sent": ["A"]}' % _today(), encoding="utf-8")

        pushed: list[str] = []
        old = S.notify.feishu
        S.notify.feishu = lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]
        try:
            code = S.run(cfg, plan_only=True, log=lambda *_: None)
        finally:
            S.notify.feishu = old
        assert code == 0
        assert pushed == [], pushed


def test_risk_abort_reports_failure_and_rest_as_skipped():
    """风控词中断：当次那人记失败，后面没轮到的记跳过，两条都进通知。"""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = _cfg(tmp, ["A", "B", "C"])
        cfg.min_delay = cfg.max_delay = 0.0
        pushed: list[str] = []

        class _Page:
            pass

        class _Sess:
            def __init__(self, **kw):
                pass

            def __enter__(self):
                return _Page()

            def __exit__(self, *exc):
                return False

        saved = (S.notify.feishu, S.browser.Session, S.P.open_chat, S.P.logged_in,
                 S.P.wait_ready, S.P.scan_streaks, S.P.needs_action, S._risk, S.send_one)
        hits = iter([None, "操作频繁"])
        S.notify.feishu = lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]
        S.browser.Session = _Sess
        S.P.open_chat = lambda page, timeout: "chat"
        S.P.logged_in = lambda page: True
        S.P.wait_ready = lambda page, timeout=20: True
        S.P.scan_streaks = lambda page, log=None: {"A": {}, "B": {}, "C": {}}
        S.P.needs_action = lambda st, expiring_days=99: (True, "火花 60 天，今天还没点亮")
        S._risk = lambda page: next(hits, None)
        S.send_one = lambda page, target, cfg, log, dry_run=False: {
            "ok": True, "dry_run": dry_run, "text": "续火花贴纸"}
        try:
            code = S.run(cfg, log=lambda *_: None)
        finally:
            (S.notify.feishu, S.browser.Session, S.P.open_chat, S.P.logged_in,
             S.P.wait_ready, S.P.scan_streaks, S.P.needs_action, S._risk,
             S.send_one) = saved

        assert code == 1, code
        assert len(pushed) == 1, pushed
        text = pushed[0]
        assert "发出 1 · 失败 1 · 跳过 1" in text, text
        assert "· B —— 风控提示：操作频繁" in text, text
        assert "· C —— 风控暂停（操作频繁），今天没再尝试" in text, text


def test_plan_mode_does_not_push_login_alert():
    """plan 只读：登录态失效也只打日志，不推飞书；正常 send 仍要告警。"""
    with tempfile.TemporaryDirectory() as d:
        cfg = _cfg(Path(d), ["A"])
        cfg.auto_relogin = False   # 这条测的是「plan 不推、send 只告警一次」，隔离自动恢复
        pushed: list[str] = []

        class _Sess:
            def __init__(self, **kw):
                pass

            def __enter__(self):
                return object()

            def __exit__(self, *exc):
                return False

        saved = (S.notify.feishu, S.browser.Session, S.P.open_chat, S.P.logged_in)
        S.notify.feishu = lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]
        S.browser.Session = _Sess
        S.P.open_chat = lambda page, timeout: "chat"
        S.P.logged_in = lambda page: False
        try:
            assert S.run(cfg, plan_only=True, log=lambda *_: None) == 3
            assert pushed == [], pushed
            assert S.run(cfg, log=lambda *_: None) == 3
            assert len(pushed) == 1 and "登录态失效" in pushed[0], pushed
        finally:
            (S.notify.feishu, S.browser.Session, S.P.open_chat, S.P.logged_in) = saved


def test_notify_always_pushes_when_targets_empty():
    """notify_always=true 时名单为空也推一条（README 承诺的行为）。"""
    with tempfile.TemporaryDirectory() as d:
        cfg = _cfg(Path(d), [])
        cfg.notify_always = True
        pushed: list[str] = []
        old = S.notify.feishu
        S.notify.feishu = lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]
        try:
            assert S.run(cfg, log=lambda *_: None) == 0
        finally:
            S.notify.feishu = old
        assert len(pushed) == 1 and "名单为空" in pushed[0], pushed




def main() -> int:
    tests = [(name, fn) for name, fn in sorted(globals().items())
             if name.startswith("test_") and callable(fn)]
    bad = 0
    for name, fn in tests:
        try:
            fn()
            print(f"✅ {name}")
        except AssertionError as exc:
            bad += 1
            print(f"❌ {name}: {exc!r}")
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print(f"❌ {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - bad}/{len(tests)} 通过")
    print("\n样例通知（人工看一眼排版）：")
    print("-" * 36)
    print(notify.summary(
        "11-16", "08:49", 12,
        failed=[("好友A", "聊天输入框没就绪"),
                ("好友G", "消息没确认发出（输入框未清空）")],
        skipped=[("好友C", "今天已点亮（232）"),
                 ("好友H", "没有火花记录"),
                 ("好友D", "风控暂停（操作频繁），今天没再尝试"),
                 ("好友E", "今天已经发过（账本已记）")],
        account="主账号",
    ))
    print("-" * 36)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

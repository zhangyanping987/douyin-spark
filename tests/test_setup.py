#!/usr/bin/env python3
"""零基础配置向导自测：不联网、不启动浏览器、不碰真实配置。

跑法：
    python tests/test_setup.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dspark import config as C      # noqa: E402
from dspark import setup            # noqa: E402


def test_parse_targets():
    text = "张三, 李四\n王五、赵六；张三\n  孙七  \n\n"
    assert setup.parse_targets(text) == ["张三", "李四", "王五", "赵六", "孙七"]
    assert setup.parse_targets("") == []
    assert setup.parse_targets("  ") == []
    assert setup.parse_targets("张三，张三") == ["张三"]


def test_build_config_defaults():
    raw = setup.build_config({"label": "主账号", "targets": "好友A, 好友B"})
    assert raw["label"] == "主账号"
    assert raw["targets"] == ["好友A", "好友B"]
    o = raw["options"]
    assert o["mode"] == "sticker"
    assert o["policy"] == "at_risk"
    assert o["notify_backend"] == "none"
    assert o["notify"] is False
    assert o["delay_sec"] == [8, 20]


def test_build_config_text_and_webhook():
    raw = setup.build_config({
        "targets": ["甲", "乙"],
        "mode": "text",
        "messages": "你好 {greet}\n今天也续火花",
        "policy": "all",
        "notify_backend": "webhook",
        "webhook_url": "https://example.com/hook",
        "max_targets": 3,
    })
    assert raw["messages"] == ["你好 {greet}", "今天也续火花"]
    o = raw["options"]
    assert o["mode"] == "text" and o["policy"] == "all"
    assert o["notify_backend"] == "webhook" and o["notify"] is True
    assert o["webhook_url"] == "https://example.com/hook"
    assert o["max_targets"] == 3


def test_build_config_rejects_bad():
    try:
        setup.build_config({"targets": ["甲", "甲"]})
        raise AssertionError("重复名单应被校验拒绝")
    except ValueError:
        pass
    try:
        setup.build_config({"policy": "invalid"})
        raise AssertionError("非法 policy 应被校验拒绝")
    except ValueError:
        pass


def test_write_config_atomic_and_no_overwrite():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "accounts" / "me" / "config.json"
        raw = setup.build_config({"targets": ["好友A"]})
        assert setup.write_config(p, raw) is True
        assert json.loads(p.read_text(encoding="utf-8"))["targets"] == ["好友A"]
        # 默认不覆盖
        raw2 = setup.build_config({"targets": ["好友B"]})
        assert setup.write_config(p, raw2) is False
        assert json.loads(p.read_text(encoding="utf-8"))["targets"] == ["好友A"]
        # force 覆盖
        assert setup.write_config(p, raw2, overwrite=True) is True
        assert json.loads(p.read_text(encoding="utf-8"))["targets"] == ["好友B"]
        assert not list(p.parent.glob(".cfg-*.tmp"))


def test_interactive_setup_end_to_end():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        answers = iter([
            "me",            # 账号名
            "我的主号",       # 中文名
            "好友A, 好友B\n好友C",  # 名单
            "1",             # 贴纸
            "2",             # 全发
            "1",             # 不要通知
        ])
        logs = []
        dest = setup.interactive_setup(
            root=root,
            input_fn=lambda: next(answers),
            print_fn=logs.append,
        )
        assert dest == root / "accounts" / "me" / "config.json"
        raw = json.loads(dest.read_text(encoding="utf-8"))
        assert raw["label"] == "我的主号"
        assert raw["targets"] == ["好友A", "好友B", "好友C"]
        assert raw["options"]["policy"] == "all"
        assert raw["options"]["notify_backend"] == "none"
        # 再跑一次不覆盖
        again = iter(["me"] * 6)
        setup.interactive_setup(
            root=root,
            input_fn=lambda: next(again),
            print_fn=logs.append,
        )
        assert json.loads(dest.read_text(encoding="utf-8"))["targets"] == ["好友A", "好友B", "好友C"]


def test_check_env_and_next_steps():
    with tempfile.TemporaryDirectory() as d:
        env = setup.check_env(Path(d))
        assert env["python_ok"] is True
        assert env["ready"] is False
        assert isinstance(env["accounts"], list)
    steps = setup.next_steps("me")
    assert "start.py" in steps and "run.py login --account me" in steps


def test_noninteractive_setup():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        dest = setup.noninteractive_setup(root=root)
        assert dest == root / "accounts" / "me" / "config.json"
        raw = json.loads(dest.read_text(encoding="utf-8"))
        assert raw["targets"] == []
        assert raw["options"]["mode"] == "sticker"
        assert raw["options"]["notify_backend"] == "none"
        # 不覆盖已有配置
        dest.write_text(json.dumps({"targets": ["X"], "options": {}}), encoding="utf-8")
        setup.noninteractive_setup(root=root)
        assert json.loads(dest.read_text(encoding="utf-8"))["targets"] == ["X"]


TESTS = [
    test_parse_targets,
    test_build_config_defaults,
    test_build_config_text_and_webhook,
    test_build_config_rejects_bad,
    test_write_config_atomic_and_no_overwrite,
    test_interactive_setup_end_to_end,
    test_check_env_and_next_steps,
    test_noninteractive_setup,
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

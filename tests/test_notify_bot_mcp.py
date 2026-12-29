#!/usr/bin/env python3
"""飞书群机器人一键配置 + 内置 MCP server 离线自测：不联网、不启动浏览器。

跑法：
    python tests/test_notify_bot_mcp.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dspark import mcp_server as M     # noqa: E402
from dspark import notify_webhook as W  # noqa: E402
from dspark import setup               # noqa: E402

BOT_URL = "https://open.feishu.cn/open-apis/bot/v2/hook/abcd-1234-xyz"


def test_feishu_bot_detection():
    assert W.is_feishu_bot(BOT_URL) is True
    assert W.is_feishu_bot("https://example.com/hook") is False
    assert W.payload_for("hi", BOT_URL) == {"msg_type": "text", "content": {"text": "hi"}}
    assert W.payload_for("hi", "https://example.com/hook") == {"text": "hi"}


def test_resolve_url_precedence(monkeypatch=None):
    with tempfile.TemporaryDirectory() as d:
        cfg = Path(d) / "notify.json"
        cfg.write_text(json.dumps({"webhook": BOT_URL}), encoding="utf-8")
        old = W.CONFIG_PATH
        W.CONFIG_PATH = cfg
        try:
            assert W.resolve_url() == BOT_URL
            assert W.resolve_url("https://other.example/hook") == "https://other.example/hook"
        finally:
            W.CONFIG_PATH = old


def test_configure_feishu_bot_writes_global(monkeypatch=None):
    with tempfile.TemporaryDirectory() as d:
        cfg = Path(d) / "notify.json"
        old = W.CONFIG_PATH
        W.CONFIG_PATH = cfg
        try:
            res = setup.configure_feishu_bot(BOT_URL, account=None, root=Path(d), send_test=False)
            assert res["ok"] is True
            assert json.loads(cfg.read_text(encoding="utf-8"))["webhook"] == BOT_URL
            # 非法链接被拒
            assert setup.configure_feishu_bot("http://insecure", send_test=False)["ok"] is False
            assert setup.configure_feishu_bot("https://example.com/hook", send_test=False)["ok"] is False
        finally:
            W.CONFIG_PATH = old


def test_mcp_protocol():
    init = M.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init["result"]["serverInfo"]["name"] == "douyin-spark"
    assert init["result"]["capabilities"]["tools"] == {}
    assert M.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert M.handle_message({"jsonrpc": "2.0", "id": 9, "method": "ping"})["result"] == {}
    lst = M.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = [t["name"] for t in lst["result"]["tools"]]
    assert "setup_feishu_bot" in names and "get_status" in names
    err = M.handle_message({"jsonrpc": "2.0", "id": 3, "method": "nope"})
    assert err["error"]["code"] == -32601


def test_mcp_account_tools():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        res = M.handle_call("create_account", {"name": "alt", "label": "备用", "targets": ["甲"]}, root=root)
        assert res["isError"] is False
        p = root / "accounts" / "alt" / "config.json"
        assert p.exists()
        lst = M.handle_call("list_accounts", {}, root=root)
        assert "alt" in lst["content"][0]["text"]
        res = M.handle_call("set_targets", {"account": "alt", "targets": ["乙", "丙"]}, root=root)
        assert res["isError"] is False
        assert json.loads(p.read_text(encoding="utf-8"))["targets"] == ["乙", "丙"]
        res = M.handle_call("configure_account", {"account": "alt", "options": {"notify": True, "max_targets": 8}}, root=root)
        assert res["isError"] is False
        assert json.loads(p.read_text(encoding="utf-8"))["options"]["max_targets"] == 8
        # 非法字段/账号名被拒
        assert M.handle_call("configure_account", {"account": "alt", "options": {"evil": 1}}, root=root)["isError"]
        assert M.handle_call("create_account", {"name": "../bad"}, root=root)["isError"]


def test_mcp_setup_feishu_bot(monkeypatch=None):
    with tempfile.TemporaryDirectory() as d:
        cfg = Path(d) / "notify.json"
        old = W.CONFIG_PATH
        W.CONFIG_PATH = cfg
        try:
            res = M.handle_call("setup_feishu_bot", {"webhook_url": BOT_URL, "send_test": False})
            assert res["isError"] is False
            assert json.loads(cfg.read_text(encoding="utf-8"))["webhook"] == BOT_URL
            bad = M.handle_call("setup_feishu_bot", {"webhook_url": "https://evil.example/x"})
            assert bad["isError"] is True
            guide = M.handle_call("get_feishu_bot_guide", {})
            assert "自定义机器人" in guide["content"][0]["text"]
        finally:
            W.CONFIG_PATH = old


TESTS = [
    test_feishu_bot_detection,
    test_resolve_url_precedence,
    test_configure_feishu_bot_writes_global,
    test_mcp_protocol,
    test_mcp_account_tools,
    test_mcp_setup_feishu_bot,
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

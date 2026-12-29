#!/usr/bin/env python3
"""好友改名/稳定身份自测：不碰浏览器、不推飞书、不写生产目录。

跑法：
    python tests/test_identity.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dspark import config as C          # noqa: E402
from dspark import identity as I        # noqa: E402
from dspark import send as S            # noqa: E402


SELF = "818479069922621"
PEER = "85138433912"


def test_parse_peer_uid_both_orders():
    assert I.parse_peer_uid(f"0:1:{PEER}:{SELF}", SELF) == PEER
    assert I.parse_peer_uid(f"0:1:{SELF}:{PEER}", SELF) == PEER
    assert I.parse_peer_uid("7697522862688666149", SELF) is None
    assert I.parse_peer_uid("", SELF) is None
    assert I.parse_peer_uid(f"0:1:{PEER}:{SELF}", "") is None


def test_identities_roundtrip_and_corrupt_file():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "identities.json"
        assert I.load(p) == {}
        data = {"旧昵称": {"sec_uid": "sec1", "uid": PEER, "title": "新昵称"}}
        I.save(p, data)
        assert I.load(p) == data
        p.write_text("{not json", encoding="utf-8")
        assert I.load(p) == {}


def test_resolve_names_uses_sec_uid_and_logs_rename():
    identities = {"旧昵称": {"sec_uid": "sec1"}}
    logs: list[str] = []
    seen: list[str] = []
    out = I.resolve_names(
        identities,
        ["旧昵称", "没绑定的人"],
        lambda sec: (seen.append(sec), "新昵称")[1],
        log=logs.append,
    )
    assert out == {"旧昵称": "新昵称"}, out
    assert seen == ["sec1"], seen
    assert any("改名检测" in line and "旧昵称" in line and "新昵称" in line
               for line in logs), logs


def test_resolve_names_falls_back_when_resolver_fails():
    identities = {"旧昵称": {"sec_uid": "sec1"}}

    def boom(_sec):
        raise RuntimeError("page closed")

    assert I.resolve_names(identities, ["旧昵称"], boom) == {}
    assert I.resolve_names(identities, ["旧昵称"], lambda sec: None) == {}


def _cfg(tmp: Path) -> C.Config:
    c = C.Config(targets=["旧昵称"], data_dir=tmp / "state", log_dir=tmp / "logs")
    c.resolve()
    return c


def test_display_name_reads_runtime_resolution():
    cfg = _cfg(Path("/tmp"))
    cfg.resolved_names = {"旧昵称": "新昵称"}
    assert S._display_name(cfg, "旧昵称") == "新昵称"
    assert S._display_name(cfg, "好友A") == "好友A"


def test_remember_identity_writes_mapping_and_updates_runtime():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = _cfg(tmp)
        logs: list[str] = []
        page = object()
        ident = {"sec_uid": "sec1", "uid": PEER,
                 "conversation_id": f"0:1:{PEER}:{SELF}", "title": "新昵称"}
        old = S.P.current_identity
        S.P.current_identity = lambda _page: ident
        try:
            S._remember_identity(page, cfg, "旧昵称", logs.append)
        finally:
            S.P.current_identity = old

        saved = S._load_identities(cfg)
        assert saved["旧昵称"]["sec_uid"] == "sec1", saved
        assert saved["旧昵称"]["uid"] == PEER, saved
        assert cfg.resolved_names["旧昵称"] == "新昵称", cfg.resolved_names
        assert any("身份" in line or "改名" in line for line in logs), logs


def test_remember_identity_ignores_missing_page_state():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = _cfg(tmp)
        old = S.P.current_identity
        S.P.current_identity = lambda _page: None
        try:
            S._remember_identity(object(), cfg, "旧昵称", lambda *_: None)
        finally:
            S.P.current_identity = old
        assert S._load_identities(cfg) == {}


def main() -> int:
    tests = [(name, fn) for name, fn in sorted(globals().items())
             if name.startswith("test_") and callable(fn)]
    bad = 0
    for name, fn in tests:
        try:
            fn()
            print(f"✅ {name}")
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print(f"❌ {name}: {type(exc).__name__}: {exc}")
            import traceback
            traceback.print_exc()
    print(f"\n{'✅ 全部通过' if not bad else f'❌ {bad} 个失败'}（{len(tests)} 个测试）")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())

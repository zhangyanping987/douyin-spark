#!/usr/bin/env python3
"""登录自动恢复自测：不碰真浏览器、不碰真飞书、不读真 Firefox cookie。

跑法：
    python tests/test_relogin.py

  1. Firefox cookie 解析：微秒 expiry 归一、非 douyin host 过滤、过期过滤、sameSite 映射与降级；
  2. 多 profile 选「含 sessionid 且最近访问」的那个；
  3. 飞书图片：先上传拿 image_key 再发 image 消息，失败不抛异常；
  4. send 未登录分支的降级顺序：Firefox cookie → 二维码 → 文字提醒，且 plan 不触发；
  5. 二维码等待遇风控词立即停手；超时返回 2；登录成功后删二维码截图。
"""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dspark import config as C          # noqa: E402
from dspark import notify_feishu        # noqa: E402
from dspark import firefox as FF       # noqa: E402
from dspark import login as relogin    # noqa: E402
from dspark import notify              # noqa: E402
from dspark import send as S           # noqa: E402


# ---- 夹具 -------------------------------------------------------------

@contextmanager
def patch(obj, **attrs):
    saved = {k: getattr(obj, k) for k in attrs}
    try:
        for k, v in attrs.items():
            setattr(obj, k, v)
        yield
    finally:
        for k, v in saved.items():
            setattr(obj, k, v)


def cfg_of(tmp: Path, targets: list[str] | None = None, **kw) -> C.Config:
    c = C.Config(targets=list(targets or []), max_targets=20,
                 data_dir=tmp / "state", log_dir=tmp / "logs")
    c.resolve()
    for k, v in kw.items():
        setattr(c, k, v)
    return c


class _Ctx:
    def __init__(self):
        self.added: list[list[dict]] = []

    def add_cookies(self, cookies):
        self.added.append(list(cookies))


class _Page:
    def __init__(self):
        self.context = _Ctx()
        self.shots: list[dict] = []

    def screenshot(self, **kw):
        self.shots.append(kw)


def make_cookie_db(profile: Path, rows: list[tuple]) -> Path:
    """按 moz_cookies 的列建一个假 cookie 库（只含本模块 SELECT 的列）。"""
    profile.mkdir(parents=True, exist_ok=True)
    db = profile / "cookies.sqlite"
    con = sqlite3.connect(str(db))
    try:
        con.execute(
            "create table moz_cookies (name text, value text, host text, path text,"
            " expiry integer, isSecure integer, isHttpOnly integer, sameSite integer,"
            " lastAccessed integer)"
        )
        con.executemany("insert into moz_cookies values (?,?,?,?,?,?,?,?,?)", rows)
        con.commit()
    finally:
        con.close()
    return db


def _png(tmp: Path) -> Path:
    p = tmp / "qr.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\nfake-png-body")
    return p


# ---- Firefox cookie ---------------------------------------------------

def test_firefox_cookie_conversion():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        prof = tmp / "abc.default"
        future = time.time() + 86400 * 30
        now_us = int(time.time() * 1_000_000)
        make_cookie_db(prof, [
            # 微秒 expiry（Firefox 新版单位）+ Lax
            ("sessionid", "sid123", ".douyin.com", "/", int(future * 1_000_000), 1, 1, 1, now_us),
            # SameSite=None 但 insecure → 必须降级，否则 Chromium 拒收
            ("sessionid_ss", "ss123", ".douyin.com", "/", int(future * 1_000_000), 0, 1, 0, now_us),
            # 秒 expiry + 子域 + Strict
            ("sid_tt", "tt123", ".iesdouyin.com", "/", int(future), 1, 1, 2, now_us),
            # 已过期：不搬
            ("old_sid", "x", ".douyin.com", "/", int(time.time() - 3600), 1, 1, 1, now_us),
            # 非抖音域：不搬
            ("ttwid", "t", ".example.com", "/", int(future), 1, 1, 1, now_us),
        ])
        src = FF.load(prof)
        assert src.profile == prof, src
        assert src.cookies, "应该解析出可用的 cookie"
        by = {c["name"]: c for c in src.cookies}
        assert "old_sid" not in by and "ttwid" not in by, by.keys()
        assert by["sessionid"]["domain"] == ".douyin.com", by
        assert abs(by["sessionid"]["expires"] - future) < 5, by["sessionid"]
        assert by["sessionid"]["sameSite"] == "Lax", by["sessionid"]
        assert by["sessionid_ss"]["sameSite"] == "Lax", "insecure + None 必须降级"
        assert by["sid_tt"]["domain"] == ".iesdouyin.com", by["sid_tt"]
        assert by["sid_tt"]["sameSite"] == "Strict", by["sid_tt"]
        assert src.note, "应当有一句人话说明 cookie 来源"


def test_firefox_picks_newest_profile_with_sessionid():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        root = tmp / "firefox"
        root.mkdir()
        future = int(time.time()) + 86400 * 30
        now_us = int(time.time() * 1_000_000)
        old = root / "old.default"
        new = root / "new.default"
        make_cookie_db(old, [
            ("ttwid", "a", ".douyin.com", "/", future, 1, 1, 1, now_us - 5_000_000_000),
        ])
        make_cookie_db(new, [
            ("sessionid", "b", ".douyin.com", "/", future, 1, 1, 1, now_us),
        ])
        with patch(FF, PROFILE_ROOTS=(root,)):
            src = FF.load()
        assert src.profile == new, src.profile
        assert [c["name"] for c in src.cookies] == ["sessionid"], src.cookies


def test_firefox_without_douyin_cookie_reports_reason():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        prof = tmp / "empty.default"
        make_cookie_db(prof, [
            ("ttwid", "t", ".example.com", "/", int(time.time()) + 999, 1, 1, 1, 0),
        ])
        src = FF.load(prof)
        assert src.cookies == [], src.cookies
        assert src.profile is None or src.profile == prof
        assert src.note and "没有" in src.note, src.note


# ---- 飞书图片 ---------------------------------------------------------

def test_feishu_image_uploads_then_sends_message():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        img = _png(tmp)
        calls: list[tuple[str, bytes | None]] = []

        def fake_open(req, timeout=30):
            calls.append((req.get_full_url(), getattr(req, "data", None)))
            url = req.get_full_url()
            if "tenant_access_token" in url:
                return {"tenant_access_token": "tok"}
            if "/im/v1/images" in url:
                return {"code": 0, "msg": "success", "data": {"image_key": "img_1"}}
            return {"code": 0, "msg": "success"}

        with patch(notify_feishu, _credentials=lambda: ("appid", "secret", "stub"),
                   _chat_id=lambda category="douyin": "chat_x", _urlopen=fake_open):
            ok, msg = notify_feishu.send_image(img)
        assert ok, msg
        urls = [u for u, _ in calls]
        assert any("/im/v1/images" in u for u in urls), urls
        assert any("/im/v1/messages" in u for u in urls), urls

        upload = [b for u, b in calls if "/im/v1/images" in u][0]
        assert upload is not None and b'image_type' in upload, "上传体缺 image_type"
        assert b"\x89PNG" in upload, "上传体缺图片内容"

        body = [b for u, b in calls if "/im/v1/messages" in u][0]
        data = json.loads(body.decode())
        assert data["msg_type"] == "image", data
        assert '"img_1"' in data["content"], data


def test_feishu_image_failure_never_raises():
    with tempfile.TemporaryDirectory() as d:
        img = _png(Path(d))

        def boom(req, timeout=30):
            raise OSError("no network")

        with patch(notify_feishu, _credentials=lambda: ("appid", "secret", "stub"),
                   _chat_id=lambda category="douyin": "chat_x", _urlopen=boom):
            ok, msg = notify_feishu.send_image(img)
        assert ok is False
        assert "OSError" in msg, msg


# ---- 恢复流程 ---------------------------------------------------------

def test_restore_uses_firefox_cookie_first():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        page = _Page()
        cfg = cfg_of(tmp, ["A"])
        src = FF.Source(profile=Path("/x/default"), cookies=[{
            "name": "sessionid", "value": "v", "domain": ".douyin.com", "path": "/",
        }], note="stub.default（1 条）")
        called: list[str] = []

        def no_push(*a, **kw):
            raise AssertionError("cookie 恢复成功时不该推飞书")

        with patch(relogin.FF, load=lambda extra=None: src), \
             patch(relogin.P, open_chat=lambda page, timeout: {"items": 1},
                   logged_in=lambda page: True,
                   wait_ready=lambda page, timeout=30: True), \
             patch(relogin.notify, send_image=no_push), \
             patch(relogin.notify, feishu=no_push):
            code, why = relogin.restore(page, cfg, lambda *_: None)
        assert code == 0, why
        assert "cookie" in why, why
        assert page.context.added, "应该把 cookie 注入浏览器上下文"
        assert len(page.context.added[0]) == 1


def test_restore_falls_back_to_feishu_qr():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        page = _Page()
        cfg = cfg_of(tmp, ["A"])
        order: list[str] = []
        src = FF.Source(profile=None, cookies=[], note="没有可用 profile")

        def fake_feishu(text, timeout=20):
            order.append("text:" + text.split("\n")[0])
            return True, "stub"

        def fake_qr(page, cfg, log, push_image=None, deadline=None, **kw):
            order.append("qr")
            return 0, "扫码恢复成功"

        with patch(relogin.FF, load=lambda extra=None: src), \
             patch(relogin.P, open_chat=lambda page, timeout: {"items": 0},
                   logged_in=lambda page: False,
                   wait_ready=lambda page, timeout=30: True), \
             patch(relogin, _qr_flow=fake_qr), \
             patch(relogin.notify, feishu=fake_feishu):
            code, why = relogin.restore(page, cfg, lambda *_: None)
        assert code == 0, why
        assert order and order[0].startswith("text:") and order[-1] == "qr", order
        assert "扫码" in why, why


def test_restore_gives_up_loudly():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        page = _Page()
        cfg = cfg_of(tmp, ["A"])
        src = FF.Source(profile=None, cookies=[], note="没有可用 profile")
        with patch(relogin.FF, load=lambda extra=None: src), \
             patch(relogin.P, open_chat=lambda page, timeout: {"items": 0},
                   logged_in=lambda page: False,
                   wait_ready=lambda page, timeout=30: False), \
             patch(relogin, _qr_flow=lambda page, cfg, log, **kw: (3, "登录超时")), \
             patch(relogin.notify, feishu=lambda text, timeout=20: (True, "stub")):
            code, why = relogin.restore(page, cfg, lambda *_: None)
        assert code == 3, (code, why)
        assert "超时" in why, why


def test_restore_respects_auto_relogin_off():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = cfg_of(tmp, ["A"])
        cfg.auto_relogin = False

        def boom(*a, **kw):
            raise AssertionError("关闭自动恢复后不该读 cookie")

        with patch(relogin.FF, load=boom):
            code, why = relogin.restore(_Page(), cfg, lambda *_: None)
        assert code == 3, (code, why)
        assert "关闭" in why, why


# ---- 二维码等待 -------------------------------------------------------

def test_qr_flow_stops_on_risk_word():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        page = _Page()
        cfg = cfg_of(tmp, ["A"])
        cfg.login_timeout = 5
        pushed: list[Path] = []
        with patch(relogin, _grab_qr=lambda page, out_dir: None), \
             patch(relogin.P, logged_in=lambda page: False,
                   risk_word=lambda page, words=None: "滑块"):
            code, why = relogin._qr_flow(
                page, cfg, lambda *_: None,
                push_image=lambda p: (pushed.append(Path(p)), (True, "ok"))[1],
                deadline=3)
        assert code == 3, (code, why)
        assert "风控" in why, why
        assert len(pushed) == 1, "截不到二维码时应推整页截图"


def test_qr_flow_reports_timeout():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        page = _Page()
        cfg = cfg_of(tmp, ["A"])
        cfg.login_timeout = 1
        with patch(relogin, _grab_qr=lambda page, out_dir: None), \
             patch(relogin.P, logged_in=lambda page: False,
                   risk_word=lambda page, words=None: None):
            code, why = relogin._qr_flow(page, cfg, lambda *_: None, deadline=0.01)
        assert code == 2, (code, why)
        assert "超时" in why, why


def test_qr_flow_deletes_qr_after_success():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        page = _Page()
        cfg = cfg_of(tmp, ["A"])
        qr = _png(tmp)
        with patch(relogin, _grab_qr=lambda page, out_dir: qr), \
             patch(relogin.P, logged_in=lambda page: True,
                   risk_word=lambda page, words=None: None):
            code, why = relogin._qr_flow(page, cfg, lambda *_: None,
                                         push_image=lambda p: (True, "ok"))
        assert code == 0, (code, why)
        assert not qr.exists(), "登录成功后二维码截图不该长期留档"


# ---- send 接线 --------------------------------------------------------

class _Sess:
    def __init__(self, **kw):
        pass

    def __enter__(self):
        return _Page()

    def __exit__(self, *exc):
        return False


def test_send_login_failure_pushes_one_alert_with_reason():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = cfg_of(tmp, ["A"])
        pushed: list[str] = []
        restored: list[int] = []

        def fake_restore(page, cfg, log, push_image="auto"):
            restored.append(1)
            return 3, "登录超时"

        with patch(S.notify, feishu=lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]), \
             patch(S, browser=type("B", (), {"Session": _Sess})), \
             patch(S.P, open_chat=lambda page, timeout: {"items": 0},
                   logged_in=lambda page: False):
            with patch(relogin, restore=fake_restore):
                code = S.run(cfg, log=lambda *_: None)
        assert code == 3, code
        assert len(restored) == 1, "失败时应且只应尝试一次自动恢复"
        assert len(pushed) == 1, pushed
        assert "登录态失效" in pushed[0], pushed
        assert "登录超时" in pushed[0], pushed


def test_send_plan_mode_never_tries_recovery():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = cfg_of(tmp, ["A"])
        pushed: list[str] = []

        def boom(*a, **kw):
            raise AssertionError("plan 只读，不该尝试自动恢复")

        with patch(S.notify, feishu=lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]), \
             patch(S, browser=type("B", (), {"Session": _Sess})), \
             patch(S.P, open_chat=lambda page, timeout: {"items": 0},
                   logged_in=lambda page: False):
            with patch(relogin, restore=boom):
                code = S.run(cfg, plan_only=True, log=lambda *_: None)
        assert code == 3, code
        assert pushed == [], pushed


def test_send_continues_after_recovery():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = cfg_of(tmp, ["A"], policy="all")
        cfg.min_delay = cfg.max_delay = 0.0
        pushed: list[str] = []

        with patch(S.notify, feishu=lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]), \
             patch(S, browser=type("B", (), {"Session": _Sess})), \
             patch(S.P, open_chat=lambda page, timeout: {"items": 1},
                   logged_in=lambda page: False,
                   wait_ready=lambda page, timeout=20: True), \
             patch(S, _risk=lambda page: None,
                   send_one=lambda page, target, cfg, log, dry_run=False: {
                       "ok": True, "text": "续火花贴纸"}):
            with patch(relogin, restore=lambda page, cfg, log, push_image="auto": (0, "cookie 恢复成功")):
                code = S.run(cfg, log=lambda *_: None)
        assert code == 0, code
        assert len(pushed) == 1, pushed
        assert "发出 1" in pushed[0], pushed


def test_login_alert_mentions_reason_and_manual_command():
    txt = notify.login_alert("12-07", "08:37", account="主账号", reason="登录超时")
    assert "登录态失效" in txt, txt
    assert "登录超时" in txt, txt
    assert "run.py login" in txt, txt


# ---- 对抗审查后补的回归：dry-run 与推码失败 --------------------------

def test_send_dry_run_never_tries_recovery():
    """演练模式不碰真实登录动作：未登录直接退出 3，不恢复、不推告警。"""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = cfg_of(tmp, ["A"], dry_run=True)
        pushed: list[str] = []

        def boom(*a, **kw):
            raise AssertionError("dry-run 不该尝试自动恢复")

        with patch(S.notify, feishu=lambda text, timeout=20: (pushed.append(text), (True, "stub"))[1]), \
             patch(S, browser=type("B", (), {"Session": _Sess})), \
             patch(S.P, open_chat=lambda page, timeout: {"items": 0},
                   logged_in=lambda page: False):
            with patch(relogin, restore=boom):
                code = S.run(cfg, dry_run=True, log=lambda *_: None)
        assert code == 3, code
        assert pushed == [], pushed


def test_qr_flow_aborts_fast_when_push_fails():
    """二维码推不出去时不能傻等：立即退出，让调用方推文字告警。"""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        page = _Page()
        cfg = cfg_of(tmp, ["A"])
        cfg.login_timeout = 30
        with patch(relogin, _grab_qr=lambda page, out_dir: None), \
             patch(relogin.P, logged_in=lambda page: False,
                   risk_word=lambda page, words=None: None):
            started = time.time()
            code, why = relogin._qr_flow(
                page, cfg, lambda *_: None,
                push_image=lambda p: (False, "缺少飞书凭证"),
                abort_on_push_fail=True)
            cost = time.time() - started
        assert code == 3, (code, why)
        assert "推送失败" in why, why
        assert cost < 5, f"推码失败应立即返回，实际耗时 {cost:.1f}s"


def test_restore_asks_qr_flow_to_abort_on_push_failure():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = cfg_of(tmp, ["A"])
        page = _Page()
        src = FF.Source(profile=None, cookies=[], note="没有可用 profile")
        seen: dict = {}

        def fake_qr(page, cfg, log, **kw):
            seen.update(kw)
            return 3, "二维码推送失败"

        with patch(relogin.FF, load=lambda extra=None: src), \
             patch(relogin.P, open_chat=lambda page, timeout: {"items": 0},
                   logged_in=lambda page: False), \
             patch(relogin, _qr_flow=fake_qr), \
             patch(relogin.notify, feishu=lambda text, timeout=20: (True, "stub")):
            code, why = relogin.restore(page, cfg, lambda *_: None)
        assert code == 3, (code, why)
        assert seen.get("abort_on_push_fail") is True, seen


# ---- 未登录留证据（页面状态 + 截图） ----------------------------------

def _fake_session(page):
    class _S:
        def __init__(self, **kw):
            pass

        def __enter__(self):
            return page

        def __exit__(self, *exc):
            return False
    return type("B", (), {"Session": _S})


def test_send_captures_evidence_on_login_failure():
    """未登录时留页面状态 + 整页截图，方便事后定位是误判还是真失效。"""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = cfg_of(tmp, ["A"])
        page = _Page()
        lines: list[str] = []

        with patch(S.notify, feishu=lambda text, timeout=20: (True, "stub")), \
             patch(S, browser=_fake_session(page)), \
             patch(S.P, open_chat=lambda page, timeout: {"items": 0},
                   logged_in=lambda page: False,
                   state=lambda page: {"url": "https://www.douyin.com/chat",
                                       "loginBox": True, "qr": True, "items": 0}), \
             patch(relogin, restore=lambda page, cfg, log: (3, "登录超时")):
            code = S.run(cfg, log=lines.append)

        text = "\n".join(lines)
        assert code == 3, code
        assert page.shots, "未登录时必须留一张证据截图"
        assert "页面状态" in text, text
        assert "loginBox" in text, text
        assert "证据截图" in text, text


def test_send_plan_mode_never_captures_evidence():
    """plan 只读：不截图、不写任何证据。"""
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        cfg = cfg_of(tmp, ["A"])
        page = _Page()

        with patch(S.notify, feishu=lambda text, timeout=20: (True, "stub")), \
             patch(S, browser=_fake_session(page)), \
             patch(S.P, open_chat=lambda page, timeout: {"items": 0},
                   logged_in=lambda page: False):
            code = S.run(cfg, plan_only=True, log=lambda *_: None)
        assert code == 3, code
        assert page.shots == [], page.shots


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

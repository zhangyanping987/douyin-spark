#!/usr/bin/env python3
"""Web 控制台自测：不需要浏览器、不联网（只起本机 127.0.0.1 临时端口的 HTTP 服务）。

跑法：
    python tests/test_webui.py
"""

from __future__ import annotations

import http.client
import json
import shutil
import sys
import tempfile
import threading
import time
import traceback
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dspark import locks            # noqa: E402
from dspark import web              # noqa: E402

UI_DIR = ROOT / "ui"


def _make_root(tmp: Path, accounts: dict | None = None) -> Path:
    root = tmp / "repo"
    root.mkdir()
    shutil.copy(ROOT / "config.example.json", root / "config.example.json")
    for name, raw in (accounts or {}).items():
        d = root / "accounts" / name
        d.mkdir(parents=True)
        (d / "config.json").write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    return root


def _acct_raw(targets=None):
    raw = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    raw["label"] = "主账号"
    raw["targets"] = targets if targets is not None else ["好友A"]
    return raw


@contextmanager
def _serve(app: web.WebApp):
    srv = web.make_server(app, "127.0.0.1", 0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    t.start()
    try:
        yield port
    finally:
        srv.shutdown()
        srv.server_close()


def _req(port, method, path, body=None, token=None, raw=False):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    conn.request(method, path, body=data, headers=headers)
    res = conn.getresponse()
    payload = res.read()
    ctype = res.getheader("Content-Type") or ""
    conn.close()
    if raw:
        return res.status, payload, ctype
    if "json" in ctype:
        return res.status, json.loads(payload.decode("utf-8")), ctype
    return res.status, payload.decode("utf-8", "replace"), ctype


def _ok_runner(job, argv):
    job.add("$ fake " + " ".join(argv))
    job.add("line-two")
    time.sleep(0.02)
    return 0


def _wait_job(port, job_id, timeout=3.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        st, data, _ = _req(port, "GET", f"/api/jobs/{job_id}")
        assert st == 200, (st, data)
        last = data
        if data["state"] != "running":
            return data
        time.sleep(0.03)
    raise AssertionError(f"任务未在 {timeout}s 内结束：{last}")


# ---- 用例 ----------------------------------------------------------------

def test_static_and_overview():
    with tempfile.TemporaryDirectory() as d:
        root = _make_root(Path(d))
        app = web.WebApp(root=root, static_dir=UI_DIR, action_runner=_ok_runner)
        with _serve(app) as port:
            st, html, ctype = _req(port, "GET", "/")
            assert st == 200 and "text/html" in ctype, (st, ctype)
            assert "Spark" in html and "/assets/app.js" in html and "/assets/app.css" in html
            st, js, ctype = _req(port, "GET", "/assets/app.js")
            assert st == 200 and "javascript" in ctype and "data-act" in js
            st, css, ctype = _req(port, "GET", "/assets/app.css")
            assert st == 200 and "text/css" in ctype and "--blue" in css
            st, data, _ = _req(port, "GET", "/api/overview")
            assert st == 200 and data["app"] == "douyin-spark" and data["accounts"] == []
            from dspark import __version__
            assert data["version"] == __version__, data["version"]
            st, sysd, _ = _req(port, "GET", "/api/system")
            assert st == 200 and "playwright" in sysd and "notify" in sysd
            st, data, _ = _req(port, "GET", "/api/nope")
            assert st == 404 and "error" in data
            st, data, _ = _req(port, "POST", "/api/overview", {})
            assert st == 405, st


def test_account_create_validation_and_detail():
    with tempfile.TemporaryDirectory() as d:
        root = _make_root(Path(d))
        app = web.WebApp(root=root, static_dir=UI_DIR, action_runner=_ok_runner)
        with _serve(app) as port:
            # 非法名字一律拒绝
            for bad in ["", "..", "../x", "a/b", "BadName", "中文", "a" * 25, "A1"]:
                st, data, _ = _req(port, "POST", "/api/accounts", {"name": bad})
                assert st == 400, (bad, st, data)
            # 重复 targets 拒绝
            st, data, _ = _req(port, "POST", "/api/accounts",
                               {"name": "me", "targets": ["好友A", " 好友A "]})
            assert st == 400 and "重复" in data["error"], (st, data)
            # 正常创建（去空白）
            st, data, _ = _req(port, "POST", "/api/accounts",
                               {"name": "me", "label": "主账号", "targets": [" 好友A ", "好友B"]})
            assert st == 201, (st, data)
            assert data["config"]["targets"] == ["好友A", "好友B"], data["config"]["targets"]
            assert data["config"]["options"]["notify"] is False
            assert (root / "accounts" / "me" / "config.json").is_file()
            # 重复创建 409
            st, data, _ = _req(port, "POST", "/api/accounts", {"name": "me"})
            assert st == 409, (st, data)
            # 列表与详情
            st, lst, _ = _req(port, "GET", "/api/accounts")
            assert st == 200 and [a["name"] for a in lst["accounts"]] == ["me"]
            st, detail, _ = _req(port, "GET", "/api/accounts/me")
            assert st == 200 and detail["account"]["label"] == "主账号"
            assert len(detail["actions"]) == 7
            assert detail["state"]["sent_today"] == []
            # 不存在的账号
            st, data, _ = _req(port, "GET", "/api/accounts/ghost")
            assert st == 404, st
            st, data, _ = _req(port, "GET", "/api/accounts/" + "a" * 30)
            assert st == 404, st


def test_config_update_validation():
    with tempfile.TemporaryDirectory() as d:
        root = _make_root(Path(d), {"me": _acct_raw()})
        app = web.WebApp(root=root, static_dir=UI_DIR, action_runner=_ok_runner)
        with _serve(app) as port:
            cfg_path = root / "accounts" / "me" / "config.json"
            before = json.loads(cfg_path.read_text(encoding="utf-8"))
            # 不支持的字段 / 选项
            for body, frag in [
                ({"hack": 1}, "不支持的字段"),
                ({"options": {"mode": "weird"}}, "mode"),
                ({"options": {"max_targets": 0}}, "max_targets"),
                ({"options": {"max_targets": True}}, "max_targets"),
                ({"options": {"delay_sec": [10, 5]}}, "delay_sec"),
                ({"options": {"notify_backend": "sms"}}, "notify_backend"),
                ({"options": {"webhook_url": "ftp://x"}}, "webhook_url"),
                ({"options": {"unknown_key": 1}}, "不支持"),
                ({"targets": "not-a-list"}, "targets"),
                ({"messages": []}, "messages"),
                ({"label": "x" * 41}, "label"),
            ]:
                st, data, _ = _req(port, "PUT", "/api/accounts/me/config", body)
                assert st == 400, (body, st, data)
                assert frag in data["error"] or "最多" in data["error"] or "至少" in data["error"], (body, data)
            # 合法更新
            body = {
                "label": "新标签",
                "targets": ["好友A", "好友B"],
                "messages": ["早", "晚"],
                "options": {"mode": "text", "delay_sec": [5, 9], "notify": True,
                            "notify_backend": "webhook", "webhook_url": "https://example.com/hook",
                            "max_targets": 8, "headless": False},
            }
            st, data, _ = _req(port, "PUT", "/api/accounts/me/config", body)
            assert st == 200, (st, data)
            assert data["config"]["label"] == "新标签"
            assert data["config"]["options"]["delay_sec"] == [5.0, 9.0]
            saved = json.loads(cfg_path.read_text(encoding="utf-8"))
            assert saved["options"]["mode"] == "text" and saved["options"]["notify"] is True
            # 内部字段被保留
            assert saved["options"].get("data_dir") == before["options"].get("data_dir")
            assert "log_dir" in saved["options"]
            assert saved["targets"] == ["好友A", "好友B"]


def test_run_whitelist_confirm_and_jobs():
    calls = []

    def runner(job, argv):
        calls.append(list(argv))
        job.add("hello"); time.sleep(0.01); return 0

    with tempfile.TemporaryDirectory() as d:
        root = _make_root(Path(d), {"me": _acct_raw()})
        app = web.WebApp(root=root, static_dir=UI_DIR, action_runner=runner)
        with _serve(app) as port:
            # 未知动作
            st, data, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "shell"})
            assert st == 400, (st, data)
            # send 需 confirm
            st, data, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "send"})
            assert st == 400 and "confirm" in data["error"], (st, data)
            # 正常 plan
            st, job, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "plan"})
            assert st == 202 and job["state"] == "running", (st, job)
            done = _wait_job(port, job["id"])
            assert done["state"] == "done" and done["returncode"] == 0, done
            assert "hello" in done["output"] and "line-two" not in done["output"]
            assert calls[-1] == ["plan", "--account", "me"], calls[-1]
            # dry-run / send + confirm / verify + only + fix_state
            st, job, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "dry-run"})
            _wait_job(port, job["id"])
            assert calls[-1] == ["send", "--dry-run", "--account", "me"], calls[-1]
            st, job, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "send", "confirm": True})
            _wait_job(port, job["id"])
            assert calls[-1] == ["send", "--account", "me"], calls[-1]
            st, job, _ = _req(port, "POST", "/api/accounts/me/run",
                              {"action": "verify", "only": " 好友A ", "fix_state": True})
            _wait_job(port, job["id"])
            assert calls[-1] == ["verify", "--account", "me", "--only", "好友A", "--fix-state"], calls[-1]
            # 非法 only
            st, data, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "plan", "only": "x" * 40})
            assert st == 400, (st, data)
            st, data, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "check", "only": "x"})
            assert st == 400, (st, data)
            # 列表 & 详情
            st, lst, _ = _req(port, "GET", "/api/jobs?account=me")
            assert st == 200 and len(lst["jobs"]) == 4, len(lst["jobs"])
            assert all("output" not in j or j["output"] == "" for j in lst["jobs"])
            st, data, _ = _req(port, "GET", "/api/jobs/deadbeef00")
            assert st == 404, st
            st, data, _ = _req(port, "GET", "/api/jobs/../../etc")
            assert st in (400, 404), st


def test_job_concurrency_cancel_and_file_lock():
    gate = threading.Event()
    started = threading.Event()

    def slow_runner(job, argv):
        started.set()
        while not gate.is_set() and not job.cancel_requested:
            time.sleep(0.01)
        if job.cancel_requested:
            return 143
        return 0

    with tempfile.TemporaryDirectory() as d:
        root = _make_root(Path(d), {"me": _acct_raw()})
        app = web.WebApp(root=root, static_dir=UI_DIR, action_runner=slow_runner)
        with _serve(app) as port:
            st, job1, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "login"})
            assert st == 202, (st, job1)
            assert started.wait(1.0)
            # 同账号并发 → 409
            st, data, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "plan"})
            assert st == 409 and "已有任务" in data["error"], (st, data)
            # 取消
            st, data, _ = _req(port, "POST", f"/api/jobs/{job1['id']}/cancel", {})
            assert st == 200 and data["cancel_requested"] is True, (st, data)
            done = _wait_job(port, job1["id"])
            assert done["state"] == "cancelled", done
            gate.set()
            # 账号文件锁占用时启动 → 409（模拟定时任务正在跑）
            data_dir = root / "accounts" / "me" / ".state"
            with locks.account_lock(data_dir):
                st, data, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "plan"})
                assert st == 409 and "其他进程" in data["error"], (st, data)
            # 释放后可以启动
            st, job2, _ = _req(port, "POST", "/api/accounts/me/run", {"action": "plan"})
            assert st == 202, (st, job2)
            assert _wait_job(port, job2["id"])["state"] == "done"


def test_logs_files_and_traversal():
    with tempfile.TemporaryDirectory() as d:
        root = _make_root(Path(d), {"me": _acct_raw()})
        logs = root / "accounts" / "me" / "logs"
        (logs / "2026-12-29").mkdir(parents=True)
        (logs / "send-20261229-084343.log").write_text("第一行\n第二行\n", encoding="utf-8")
        (logs / "login-qr.png").write_bytes(b"\x89PNG\r\n\x1a\nqr")
        (logs / "2026-12-29" / "好友A-ok.png").write_bytes(b"\x89PNG\r\n\x1a\nshot")
        (root / "accounts" / "me" / "secret.txt").write_text("secret", encoding="utf-8")
        app = web.WebApp(root=root, static_dir=UI_DIR, action_runner=_ok_runner)
        with _serve(app) as port:
            st, data, _ = _req(port, "GET", "/api/accounts/me/logs")
            paths = [f["path"] for f in data["files"]]
            assert st == 200 and "send-20261229-084343.log" in paths, paths
            assert "2026-12-29/好友A-ok.png" in paths, paths
            assert "login-qr.png" not in paths
            # 正常读取
            st, body, ctype = _req(port, "GET", "/api/accounts/me/file?path=send-20261229-084343.log", raw=True)
            assert st == 200 and "text/plain" in ctype and "第一行" in body.decode("utf-8")
            st, body, ctype = _req(port, "GET", "/api/accounts/me/file?path=2026-12-29/%E5%A5%BD%E5%8F%8BA-ok.png", raw=True)
            assert st == 200 and ctype == "image/png" and body.startswith(b"\x89PNG")
            # 二维码
            st, body, ctype = _req(port, "GET", "/api/accounts/me/qr", raw=True)
            assert st == 200 and ctype == "image/png"
            # 穿越与非法路径
            for bad in ["../config.json", "../secret.txt", "..%2Fconfig.json", "/etc/passwd",
                        "2026-12-29/../../../config.json", "send-20261229-084343.log%00.png",
                        "..\\config.json", "", "secret.txt"]:
                st, body, _ = _req(port, "GET", f"/api/accounts/me/file?path={bad}", raw=True)
                assert st in (400, 404), (bad, st, body[:80])
            st, data, _ = _req(port, "GET", "/api/accounts/me/file?path=nope.log")
            assert st == 404, st


def test_token_auth():
    with tempfile.TemporaryDirectory() as d:
        root = _make_root(Path(d), {"me": _acct_raw()})
        logs = root / "accounts" / "me" / "logs"
        logs.mkdir(parents=True)
        (logs / "login-qr.png").write_bytes(b"\x89PNG\r\n\x1a\nqr")
        app = web.WebApp(root=root, static_dir=UI_DIR, token="s3cret", action_runner=_ok_runner)
        with _serve(app) as port:
            st, html, _ = _req(port, "GET", "/")
            assert st == 200
            st, data, _ = _req(port, "GET", "/api/overview")
            assert st == 401, (st, data)
            st, data, _ = _req(port, "GET", "/api/overview", token="wrong")
            assert st == 401
            st, data, _ = _req(port, "GET", "/api/overview", token="s3cret")
            assert st == 200 and data["token_required"] is True
            st, body, ctype = _req(port, "GET", "/api/accounts/me/qr?token=s3cret", raw=True)
            assert st == 200 and ctype == "image/png"
            st, data, _ = _req(port, "GET", "/api/accounts/me/qr")
            assert st == 401


def test_robustness_bad_accounts_and_bodies():
    with tempfile.TemporaryDirectory() as d:
        root = _make_root(Path(d))
        # 坏配置的账号不能让整个列表崩
        bad = root / "accounts" / "broken"
        bad.mkdir(parents=True)
        (bad / "config.json").write_text("{not json", encoding="utf-8")
        (root / "accounts" / "ok").mkdir(parents=True)
        (root / "accounts" / "ok" / "config.json").write_text(json.dumps(_acct_raw()), encoding="utf-8")
        (root / "config.json").write_text("{}", encoding="utf-8")  # 旧版单账号布局
        app = web.WebApp(root=root, static_dir=UI_DIR, action_runner=_ok_runner)
        with _serve(app) as port:
            st, data, _ = _req(port, "GET", "/api/overview")
            assert st == 200 and data["legacy_config"] is True
            names = {a["name"]: a for a in data["accounts"]}
            assert "ok" in names and "broken" in names, names
            assert names["broken"]["error"] and names["ok"]["error"] is None
            st, data, _ = _req(port, "GET", "/api/accounts/broken")
            assert st == 500 and "无法解析" in data["error"], (st, data)
            # 坏 JSON 请求体
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("POST", "/api/accounts", body=b"{bad json", headers={"Content-Type": "application/json"})
            res = conn.getresponse(); payload = json.loads(res.read().decode()); conn.close()
            assert res.status == 400 and "JSON" in payload["error"], (res.status, payload)
            # 超大请求体
            big = json.dumps({"name": "x", "targets": ["a"] * 10}).encode()
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("POST", "/api/accounts", body=b"x" * (web.MAX_BODY + 10),
                         headers={"Content-Type": "application/json", "Content-Length": str(web.MAX_BODY + 10)})
            res = conn.getresponse(); payload = json.loads(res.read().decode()); conn.close()
            assert res.status == 413, res.status
            # state 汇总：sent.json / last-run.json
            me = root / "accounts" / "ok"
            sd = me / ".state"; sd.mkdir()
            today = app._today()
            (sd / "sent.json").write_text(json.dumps({"date": today, "sent": ["好友A"]}), encoding="utf-8")
            (sd / "last-run.json").write_text(json.dumps({
                "time": "2026-12-29T08:49:00+08:00", "dry_run": False,
                "results": [{"ok": True, "text": "续火花贴纸", "target": "好友A"}],
                "skipped": [],
            }, ensure_ascii=False), encoding="utf-8")
            st, detail, _ = _req(port, "GET", "/api/accounts/ok")
            assert st == 200 and detail["account"]["sent_today"] == 1
            assert detail["state"]["last_run"]["ok"] == 1
            assert detail["state"]["last_run"]["items"][0]["target"] == "好友A"
            # 不暴露绝对路径（结果里不应出现 root 的绝对路径）
            blob = json.dumps(detail, ensure_ascii=False)
            assert str(root) not in blob, "detail 泄漏了绝对路径"


def test_csrf_and_origin_guards():
    with tempfile.TemporaryDirectory() as d:
        root = _make_root(Path(d))
        app = web.WebApp(root=root, static_dir=UI_DIR, action_runner=_ok_runner)
        with _serve(app) as port:
            body = json.dumps({"name": "me"}).encode("utf-8")
            # 非 application/json（表单式 CSRF）→ 400
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("POST", "/api/accounts", body=body,
                         headers={"Content-Type": "text/plain", "Content-Length": str(len(body))})
            res = conn.getresponse(); payload = json.loads(res.read().decode()); conn.close()
            assert res.status == 400 and "Content-Type" in payload["error"], (res.status, payload)
            # 跨源 Origin → 403
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("POST", "/api/accounts", body=body,
                         headers={"Content-Type": "application/json", "Origin": "https://evil.example"})
            res = conn.getresponse(); payload = json.loads(res.read().decode()); conn.close()
            assert res.status == 403 and "跨源" in payload["error"], (res.status, payload)
            # 同源 Origin 放行
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("POST", "/api/accounts", body=body,
                         headers={"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"})
            res = conn.getresponse(); payload = json.loads(res.read().decode()); conn.close()
            assert res.status == 201, (res.status, payload)


def test_locks_unit():
    with tempfile.TemporaryDirectory() as d:
        data_dir = Path(d)
        assert locks.is_locked(data_dir) is False
        with locks.account_lock(data_dir):
            assert locks.is_locked(data_dir) is True
            busy = False
            try:
                with locks.account_lock(data_dir):
                    pass
            except locks.LockBusy:
                busy = True
            assert busy, "同一数据目录第二次拿锁应抛 LockBusy"
        assert locks.is_locked(data_dir) is False
        # 退出上下文后锁已释放，可再次获取
        with locks.account_lock(data_dir):
            assert locks.is_locked(data_dir) is True


TESTS = [
    test_static_and_overview,
    test_account_create_validation_and_detail,
    test_config_update_validation,
    test_run_whitelist_confirm_and_jobs,
    test_job_concurrency_cancel_and_file_lock,
    test_logs_files_and_traversal,
    test_token_auth,
    test_robustness_bad_accounts_and_bodies,
    test_csrf_and_origin_guards,
    test_locks_unit,
]


def main() -> int:
    bad = 0
    for fn in TESTS:
        try:
            fn()
            print(f"✅ {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print(f"❌ {fn.__name__}: {type(exc).__name__}: {exc}")
            traceback.print_exc()
    print(f"\n{'✅ 全部通过' if not bad else f'❌ {bad} 个失败'}（{len(TESTS)} 个测试）")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())

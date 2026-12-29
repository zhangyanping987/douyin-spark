"""本地 Web 控制台：标准库实现，零新增依赖，默认只监听 127.0.0.1。

启动：
    python run.py web                 # http://127.0.0.1:8787
    python run.py web --port 9000 --token secret

安全边界：
- 默认只绑定回环地址；--host 改成别的地址会在终端告警，请自行评估风险。
- --token / DSPARK_WEB_TOKEN 设置后，/api/* 需要 ``Authorization: Bearer <token>``（图片可用 ?token=）。
- 动作走白名单（plan / dry-run / send / verify / check / targets / login），send 必须 confirm=true。
- 账号名与文件路径严格白名单校验，拒绝路径穿越；所有文件读写限定在 accounts/<name>/ 内。
- 同一账号同一时刻只允许一个任务：进程内 job 互斥 + run.py 的账号文件锁。
"""

from __future__ import annotations

import hmac
import importlib.util
import json
import mimetypes
import os
import platform
import re
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from zoneinfo import ZoneInfo

from . import __version__
from . import config as C
from . import locks
from . import notify_feishu

TZ = ZoneInfo("Asia/Shanghai")

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,23}$")
JOB_ID_RE = r"^[a-f0-9]{6,32}$"
ACCOUNT_ROUTE_RE = re.compile(r"^/api/accounts/([a-z0-9][a-z0-9_-]{0,23})(/[a-z]+)?$")
JOB_ROUTE_RE = re.compile(r"^/api/jobs/([a-f0-9]{6,32})(/cancel)?$")

MAX_BODY = 64 * 1024
MAX_OUTPUT_LINES = 3000
MAX_JOBS_KEPT = 40
LOG_FILE_EXTS = {".log", ".png"}
MAX_LOG_BYTES = 1024 * 1024
MAX_IMAGE_BYTES = 12 * 1024 * 1024
MAX_LOG_FILES = 200
MAX_TARGETS = 200
MAX_MESSAGES = 10

ACTIONS: dict[str, dict] = {
    "plan":    {"args": ["plan"], "danger": False, "label": "只读计划",
                "desc": "看今天会发给谁，不产生任何操作"},
    "dry-run": {"args": ["send", "--dry-run"], "danger": False, "label": "演练发送",
                "desc": "真打开会话但不按发送"},
    "send":    {"args": ["send"], "danger": True, "label": "发送",
                "desc": "真实发送今天的续火花"},
    "verify":  {"args": ["verify"], "danger": False, "label": "只读核对",
                "desc": "看聊天记录核对今天到底发没发"},
    "check":   {"args": ["check"], "danger": False, "label": "检查登录态",
                "desc": "只读打开聊天页看是否登录"},
    "targets": {"args": ["targets"], "danger": False, "label": "列出好友",
                "desc": "读取会话列表，更新 contacts.txt"},
    "login":   {"args": ["login"], "danger": False, "label": "扫码登录",
                "desc": "先试本机浏览器 cookie（可选），不行就出二维码"},
}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def _int_or(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


# ---- 配置字段校验 --------------------------------------------------------

def _v_int(v, label, lo, hi) -> int:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v:
        raise ValueError(f"{label} 必须是整数")
    v = int(v)
    if not lo <= v <= hi:
        raise ValueError(f"{label} 需在 {lo}–{hi} 之间")
    return v


def _v_bool(v, label) -> bool:
    if not isinstance(v, bool):
        raise ValueError(f"{label} 必须是 true / false")
    return v


def _v_one_of(v, label, choices) -> str:
    if v not in choices:
        raise ValueError(f"{label} 只能是 {' / '.join(choices)}")
    return v


def _v_text(v, label, maxlen: int, allow_empty: bool = True) -> str:
    if not isinstance(v, str):
        raise ValueError(f"{label} 必须是字符串")
    v = v.strip()
    if not allow_empty and not v:
        raise ValueError(f"{label} 不能为空")
    if len(v) > maxlen:
        raise ValueError(f"{label} 最多 {maxlen} 字")
    return v


def _v_delay(v) -> list[float]:
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise ValueError("delay_sec 必须是 [最小, 最大] 两个数字")
    try:
        a, b = float(v[0]), float(v[1])
    except (TypeError, ValueError):
        raise ValueError("delay_sec 必须是数字") from None
    if not (0 <= a <= b <= 600):
        raise ValueError("delay_sec 需满足 0 ≤ 最小 ≤ 最大 ≤ 600")
    return [a, b]


def _v_webhook(v) -> str:
    v = _v_text(v, "webhook_url", 300)
    if v and not re.match(r"^https?://\S+$", v):
        raise ValueError("webhook_url 需以 http:// 或 https:// 开头")
    return v


OPTION_VALIDATORS = {
    "mode": lambda v: _v_one_of(v, "mode", ("sticker", "text")),
    "policy": lambda v: _v_one_of(v, "policy", ("at_risk", "all")),
    "max_targets": lambda v: _v_int(v, "max_targets", 1, 100),
    "delay_sec": _v_delay,
    "headless": lambda v: _v_bool(v, "headless"),
    "login_timeout": lambda v: _v_int(v, "login_timeout", 15, 1800),
    "nav_timeout": lambda v: _v_int(v, "nav_timeout", 10, 600),
    "expiring_days": lambda v: _v_int(v, "expiring_days", 1, 999),
    "notify": lambda v: _v_bool(v, "notify"),
    "notify_always": lambda v: _v_bool(v, "notify_always"),
    "notify_backend": lambda v: _v_one_of(v, "notify_backend", ("auto", "feishu", "webhook", "none")),
    "webhook_url": _v_webhook,
    "auto_relogin": lambda v: _v_bool(v, "auto_relogin"),
    "cookies_txt": lambda v: _v_text(v, "cookies_txt", 300),
    "firefox_profile": lambda v: _v_text(v, "firefox_profile", 300),
}


def _clean_targets(value) -> list[str]:
    if not isinstance(value, list):
        raise ApiError(400, "targets 必须是字符串数组")
    if len(value) > MAX_TARGETS:
        raise ApiError(400, f"targets 最多 {MAX_TARGETS} 人")
    out: list[str] = []
    seen: set[str] = set()
    for raw in value:
        if not isinstance(raw, str):
            raise ApiError(400, "targets 只能是字符串")
        name = raw.strip()
        if not name:
            continue
        if len(name) > 64:
            raise ApiError(400, "targets 里单个名字最多 64 字")
        if name in seen:
            raise ApiError(400, f"targets 有重复项：{name}")
        seen.add(name)
        out.append(name)
    return out


def _clean_messages(value) -> list[str]:
    if not isinstance(value, list):
        raise ApiError(400, "messages 必须是字符串数组")
    out = [m.strip() for m in value if isinstance(m, str) and m.strip()]
    if not out:
        raise ApiError(400, "messages 至少保留一条")
    if len(out) > MAX_MESSAGES:
        raise ApiError(400, f"messages 最多 {MAX_MESSAGES} 条")
    for m in out:
        if len(m) > 200:
            raise ApiError(400, "messages 单条最多 200 字")
    return out


def _editable(raw: dict) -> dict:
    """从原始 config.json 抽出前端可编辑的字段（带默认值，不含路径类内部字段）。"""
    opts = raw.get("options") if isinstance(raw.get("options"), dict) else {}
    delay = opts.get("delay_sec")
    if not (isinstance(delay, list) and len(delay) == 2):
        delay = [8, 20]
    try:
        delay = [float(delay[0]), float(delay[1])]
    except (TypeError, ValueError):
        delay = [8.0, 20.0]
    mode = "text" if opts.get("mode") == "text" else "sticker"
    policy = "all" if opts.get("policy") == "all" else "at_risk"
    backend = str(opts.get("notify_backend") or "auto")
    if backend not in ("auto", "feishu", "webhook", "none"):
        backend = "auto"
    return {
        "label": str(raw.get("label") or ""),
        "targets": [str(t) for t in (raw.get("targets") or []) if isinstance(t, str)],
        "messages": [str(m) for m in (raw.get("messages") or []) if isinstance(m, str)],
        "options": {
            "mode": mode,
            "policy": policy,
            "max_targets": _int_or(opts.get("max_targets"), 20),
            "delay_sec": delay,
            "headless": bool(opts.get("headless", True)),
            "login_timeout": _int_or(opts.get("login_timeout"), 300),
            "nav_timeout": _int_or(opts.get("nav_timeout"), 90),
            "expiring_days": _int_or(opts.get("expiring_days"), 99),
            "notify": bool(opts.get("notify", False)),
            "notify_always": bool(opts.get("notify_always", False)),
            "notify_backend": backend,
            "webhook_url": str(opts.get("webhook_url") or ""),
            "auto_relogin": bool(opts.get("auto_relogin", True)),
            "cookies_txt": str(opts.get("cookies_txt") or ""),
            "firefox_profile": str(opts.get("firefox_profile") or ""),
        },
    }


# ---- 任务 -----------------------------------------------------------------

@dataclass
class Job:
    id: str
    account: str
    action: str
    argv: list[str]
    state: str = "running"            # running / done / failed / cancelled
    started: float = field(default_factory=time.time)
    ended: float | None = None
    returncode: int | None = None
    error: str = ""
    lines: list[str] = field(default_factory=list)
    cancel_requested: bool = False
    proc: object | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, line: str) -> None:
        with self._lock:
            self.lines.append(line)
            if len(self.lines) > MAX_OUTPUT_LINES:
                del self.lines[: len(self.lines) - MAX_OUTPUT_LINES]

    def snapshot(self, tail: int = 400) -> dict:
        with self._lock:
            lines = self.lines[-tail:] if tail > 0 else []
        return {
            "id": self.id,
            "account": self.account,
            "action": self.action,
            "label": ACTIONS.get(self.action, {}).get("label", self.action),
            "state": self.state,
            "started": iso(self.started),
            "ended": iso(self.ended) if self.ended else None,
            "duration": round((self.ended or time.time()) - self.started, 1),
            "returncode": self.returncode,
            "error": self.error,
            "output": "\n".join(lines),
            "lines": len(self.lines),
            "cancel_requested": self.cancel_requested,
        }


class WebApp:
    """控制台的业务层；Handler 只做 HTTP 解析与转发，便于离线测试。"""

    def __init__(self, root: Path | None = None, static_dir: Path | None = None,
                 token: str = "", action_runner=None):
        self.root = Path(root) if root else C.ROOT
        self.static_dir = Path(static_dir) if static_dir else (self.root / "ui")
        self.token = token or ""
        self._runner = action_runner or self._default_runner
        self._jobs: dict[str, Job] = {}
        self._jobs_lock = threading.Lock()
        self._started = time.time()

    # ---- 路径与读配置 ----------------------------------------------------

    @property
    def accounts_dir(self) -> Path:
        return self.root / "accounts"

    def _today(self) -> str:
        return datetime.now(TZ).strftime("%Y-%m-%d")

    def _account_dir(self, name: str) -> Path:
        if not isinstance(name, str) or not NAME_RE.match(name):
            raise ApiError(400, "账号名不合法（小写字母/数字/-/_，1-24 位）")
        d = self.accounts_dir / name
        if not d.is_dir():
            raise ApiError(404, f"账号不存在：{name}")
        return d

    def _config_path(self, name: str) -> Path:
        return self._account_dir(name) / "config.json"

    def _read_raw(self, name: str) -> dict:
        p = self._config_path(name)
        if not p.is_file():
            raise ApiError(404, f"账号 {name} 还没有 config.json")
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ApiError(500, f"config.json 无法解析：{exc}")
        if not isinstance(data, dict):
            raise ApiError(500, "config.json 顶层必须是对象")
        return data

    @staticmethod
    def _sub_dir(acc_dir: Path, value, default: str) -> Path:
        val = value if isinstance(value, str) and value else default
        p = Path(val)
        return p if p.is_absolute() else (acc_dir / p)

    def _write_config(self, acc_dir: Path, raw: dict) -> None:
        """原子写：同目录临时文件 + os.replace，避免写一半被读到。"""
        target = acc_dir / "config.json"
        tmp = acc_dir / f".config.json.tmp-{os.getpid()}-{uuid.uuid4().hex[:6]}"
        data = json.dumps(raw, ensure_ascii=False, indent=2) + "\n"
        try:
            tmp.write_text(data, encoding="utf-8")
            os.replace(tmp, target)
        finally:
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass

    # ---- 状态汇总 --------------------------------------------------------

    def _sent_today(self, data_dir: Path) -> list[str]:
        p = data_dir / "sent.json"
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(data, dict) or data.get("date") != self._today():
            return []
        sent = data.get("sent")
        return [str(x) for x in sent] if isinstance(sent, list) else []

    def _last_run(self, data_dir: Path) -> dict | None:
        p = data_dir / "last-run.json"
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        results = data.get("results") if isinstance(data.get("results"), list) else []
        skipped = data.get("skipped") if isinstance(data.get("skipped"), list) else []
        ok = sum(1 for r in results if isinstance(r, dict) and r.get("ok"))
        return {
            "time": str(data.get("time") or ""),
            "dry_run": bool(data.get("dry_run", False)),
            "ok": ok,
            "failed": len(results) - ok,
            "skipped": len(skipped),
            "total": len(results) + len(skipped),
        }

    def _last_run_detail(self, data_dir: Path) -> dict | None:
        base = self._last_run(data_dir)
        if base is None:
            return None
        try:
            data = json.loads((data_dir / "last-run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return base
        items = []
        for r in (data.get("results") or [])[:100]:
            if isinstance(r, dict):
                items.append({"target": str(r.get("target") or ""), "ok": bool(r.get("ok")),
                              "text": str(r.get("text") or "")})
        skipped = []
        for r in (data.get("skipped") or [])[:100]:
            if isinstance(r, dict):
                skipped.append({"target": str(r.get("target") or ""), "why": str(r.get("why") or "")})
            elif isinstance(r, str):
                skipped.append({"target": r, "why": ""})
        base["items"] = items
        base["skipped_items"] = skipped
        return base

    def _identities(self, data_dir: Path, targets: list[str]) -> dict:
        p = data_dir / "identities.json"
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        out = {}
        for t in targets:
            v = data.get(t)
            if isinstance(v, dict):
                out[t] = {"bound": bool(v.get("sec_uid")), "title": str(v.get("title") or "")}
            else:
                out[t] = {"bound": False, "title": ""}
        return out

    def _log_files(self, log_dir: Path) -> list[dict]:
        if not log_dir.is_dir():
            return []
        items: list[dict] = []
        try:
            for p in log_dir.rglob("*"):
                if len(items) >= 600:
                    break
                if not p.is_file() or p.suffix.lower() not in LOG_FILE_EXTS:
                    continue
                rel = p.relative_to(log_dir).as_posix()
                if rel == "login-qr.png":
                    continue
                try:
                    st = p.stat()
                except OSError:
                    continue
                items.append({
                    "path": rel,
                    "size": st.st_size,
                    "mtime": iso(st.st_mtime),
                    "kind": "image" if p.suffix.lower() == ".png" else "text",
                })
        except OSError:
            return items
        items.sort(key=lambda x: x["mtime"], reverse=True)
        return items[:MAX_LOG_FILES]

    def _summary(self, name: str) -> dict:
        d = self.accounts_dir / name
        blank = {
            "name": name, "label": name, "error": None, "mode": "sticker", "policy": "at_risk",
            "notify": False, "notify_backend": "none", "max_targets": 0, "targets_count": 0,
            "sent_today": 0, "sent_names": [], "locked": False, "last_run": None,
            "has_qr": False, "has_profile": False,
        }
        try:
            raw = json.loads((d / "config.json").read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("顶层不是对象")
        except Exception as exc:  # noqa: BLE001
            blank["error"] = f"config.json 无法解析：{exc}"
            blank["known_files"] = (d / "config.json").is_file()
            return blank
        opts = raw.get("options") if isinstance(raw.get("options"), dict) else {}
        targets = raw.get("targets") if isinstance(raw.get("targets"), list) else []
        data_dir = self._sub_dir(d, opts.get("data_dir"), ".state")
        log_dir = self._sub_dir(d, opts.get("log_dir"), "logs")
        sent = self._sent_today(data_dir)
        backend = str(opts.get("notify_backend") or "auto")
        if backend not in ("auto", "feishu", "webhook", "none"):
            backend = "auto"
        blank.update({
            "label": str(raw.get("label") or name),
            "mode": "text" if opts.get("mode") == "text" else "sticker",
            "policy": "all" if opts.get("policy") == "all" else "at_risk",
            "notify": bool(opts.get("notify", False)),
            "notify_backend": backend,
            "max_targets": _int_or(opts.get("max_targets"), 20),
            "targets_count": len([t for t in targets if isinstance(t, str) and t.strip()]),
            "sent_today": len(sent),
            "sent_names": sent,
            "locked": locks.is_locked(data_dir),
            "last_run": self._last_run(data_dir),
            "has_qr": (log_dir / "login-qr.png").is_file(),
            "has_profile": (d / "profile").is_dir(),
        })
        return blank

    def list_accounts(self) -> list[dict]:
        if not self.accounts_dir.is_dir():
            return []
        names = []
        for d in self.accounts_dir.iterdir():
            if d.is_dir() and NAME_RE.match(d.name) and (d / "config.json").is_file():
                names.append(d.name)
        return [self._summary(n) for n in sorted(names)]

    # ---- 账号详情 / 创建 / 更新 ------------------------------------------

    def get_account(self, name: str) -> dict:
        d = self._account_dir(name)
        raw = self._read_raw(name)
        editable = _editable(raw)
        opts = raw.get("options") if isinstance(raw.get("options"), dict) else {}
        data_dir = self._sub_dir(d, opts.get("data_dir"), ".state")
        log_dir = self._sub_dir(d, opts.get("log_dir"), "logs")
        return {
            "account": self._summary(name),
            "config": editable,
            "state": {
                "sent_today": self._sent_today(data_dir),
                "last_run": self._last_run_detail(data_dir),
                "identities": self._identities(data_dir, editable["targets"]),
            },
            "logs": self._log_files(log_dir)[:10],
            "actions": [{"id": k, **v} for k, v in ACTIONS.items()],
        }

    def create_account(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise ApiError(400, "请求体必须是 JSON 对象")
        name = payload.get("name")
        if not isinstance(name, str) or not NAME_RE.match(name):
            raise ApiError(400, "账号名只能是小写字母/数字/-/_，1–24 位")
        d = self.accounts_dir / name
        if d.exists():
            raise ApiError(409, f"账号已存在：{name}")
        label = _v_text(payload.get("label") or name, "label", 40, allow_empty=False)
        targets = _clean_targets(payload.get("targets") or [])

        tpl_path = self.root / "config.example.json"
        try:
            raw = json.loads(tpl_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raw = {}
        except (OSError, ValueError):
            raw = {}
        opts = raw.get("options") if isinstance(raw.get("options"), dict) else {}
        opts.update({"notify": False, "notify_backend": "auto"})
        mode = payload.get("mode")
        if mode is not None:
            if mode not in ("sticker", "text"):
                raise ApiError(400, "mode 只能是 sticker / text")
            opts["mode"] = mode
        raw = {**raw, "label": label, "targets": targets, "options": opts}
        raw.pop("_comment", None)

        self.accounts_dir.mkdir(parents=True, exist_ok=True)
        d.mkdir(parents=False, exist_ok=False)
        self._write_config(d, raw)
        return self.get_account(name)

    def update_config(self, name: str, payload: dict) -> dict:
        d = self._account_dir(name)
        raw = self._read_raw(name)
        if not isinstance(payload, dict):
            raise ApiError(400, "请求体必须是 JSON 对象")
        unknown = set(payload) - {"label", "targets", "messages", "options"}
        if unknown:
            raise ApiError(400, f"不支持的字段：{', '.join(sorted(unknown))}")
        editable = _editable(raw)

        if "label" in payload:
            try:
                editable["label"] = _v_text(payload["label"], "label", 40)
            except ValueError as exc:
                raise ApiError(400, str(exc))
        if "targets" in payload:
            editable["targets"] = _clean_targets(payload["targets"])
        if "messages" in payload:
            editable["messages"] = _clean_messages(payload["messages"])
        if "options" in payload:
            patch = payload["options"]
            if not isinstance(patch, dict):
                raise ApiError(400, "options 必须是对象")
            for k, v in patch.items():
                if k not in OPTION_VALIDATORS:
                    raise ApiError(400, f"不支持的配置项：options.{k}")
                try:
                    editable["options"][k] = OPTION_VALIDATORS[k](v)
                except ValueError as exc:
                    raise ApiError(400, str(exc))

        merged_opts = raw.get("options") if isinstance(raw.get("options"), dict) else {}
        merged_opts = {**merged_opts, **editable["options"]}
        merged = {
            **raw,
            "label": editable["label"],
            "targets": editable["targets"],
            "messages": editable["messages"],
            "options": merged_opts,
        }
        self._write_config(d, merged)
        return self.get_account(name)

    # ---- 日志与文件 ------------------------------------------------------

    def _log_dir_of(self, name: str) -> Path:
        d = self._account_dir(name)
        raw = self._read_raw(name)
        opts = raw.get("options") if isinstance(raw.get("options"), dict) else {}
        return self._sub_dir(d, opts.get("log_dir"), "logs")

    def logs(self, name: str) -> list[dict]:
        return self._log_files(self._log_dir_of(name))

    def _safe_file(self, name: str, rel) -> Path:
        log_dir = self._log_dir_of(name).resolve()
        if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel or "\x00" in rel:
            raise ApiError(400, "文件路径不合法")
        target = (log_dir / rel).resolve()
        try:
            target.relative_to(log_dir)
        except ValueError:
            raise ApiError(400, "文件路径不合法") from None
        if target.suffix.lower() not in LOG_FILE_EXTS:
            raise ApiError(400, "只允许读取 .log / .png 文件")
        if not target.is_file():
            raise ApiError(404, "文件不存在")
        return target

    def read_file(self, name: str, rel: str) -> tuple[bytes, str]:
        p = self._safe_file(name, rel)
        size = p.stat().st_size
        if p.suffix.lower() == ".png":
            if size > MAX_IMAGE_BYTES:
                raise ApiError(413, "图片过大")
            return p.read_bytes(), "image/png"
        if size > MAX_LOG_BYTES:
            with open(p, "rb") as fh:
                data = fh.read(MAX_LOG_BYTES)
        else:
            data = p.read_bytes()
        return data, "text/plain; charset=utf-8"

    def qr(self, name: str) -> bytes | None:
        p = self._log_dir_of(name) / "login-qr.png"
        if not p.is_file():
            return None
        data = p.read_bytes()
        if len(data) > MAX_IMAGE_BYTES:
            raise ApiError(413, "二维码图片过大")
        return data

    # ---- 任务 ------------------------------------------------------------

    def _default_runner(self, job: Job, argv: list[str]) -> int:
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(self.root / ".browsers"))
        cmd = [sys.executable, str(self.root / "run.py"), *argv]
        job.add(f"$ python run.py {' '.join(argv)}")
        proc = subprocess.Popen(
            cmd, cwd=str(self.root), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1, env=env,
        )
        job.proc = proc
        if job.cancel_requested:
            try:
                proc.terminate()
            except OSError:
                pass
        assert proc.stdout is not None
        for line in proc.stdout:
            job.add(line.rstrip("\n"))
        return proc.wait()

    def _run_job(self, job: Job) -> None:
        rc: int | None = None
        try:
            rc = self._runner(job, job.argv)
        except Exception as exc:  # noqa: BLE001
            job.error = f"{type(exc).__name__}: {exc}"
            job.add(job.error)
        job.returncode = rc
        job.ended = time.time()
        if job.cancel_requested:
            job.state = "cancelled"
        elif rc == 0:
            job.state = "done"
        else:
            job.state = "failed"

    def _prune_jobs(self) -> None:
        if len(self._jobs) <= MAX_JOBS_KEPT:
            return
        done = [j for j in self._jobs.values() if j.state != "running"]
        done.sort(key=lambda j: j.started)
        for j in done[: len(self._jobs) - MAX_JOBS_KEPT]:
            self._jobs.pop(j.id, None)

    def _get_job(self, job_id: str) -> Job:
        if not isinstance(job_id, str) or not re.match(JOB_ID_RE, job_id):
            raise ApiError(400, "任务 id 不合法")
        job = self._jobs.get(job_id)
        if job is None:
            raise ApiError(404, "任务不存在（可能已过期清理）")
        return job

    def start_job(self, name: str, payload: dict) -> tuple[dict, int]:
        if not isinstance(payload, dict):
            raise ApiError(400, "请求体必须是 JSON 对象")
        action = payload.get("action")
        if not isinstance(action, str) or action not in ACTIONS:
            raise ApiError(400, f"不支持的动作：{action}")
        spec = ACTIONS[action]
        self._read_raw(name)
        if spec["danger"] and payload.get("confirm") is not True:
            raise ApiError(400, "该动作需要 confirm=true 确认")

        argv = list(spec["args"]) + ["--account", name]
        only = payload.get("only")
        if only is not None:
            if action not in ("plan", "dry-run", "send", "verify"):
                raise ApiError(400, "该动作不支持 only 过滤")
            try:
                only = _v_text(only, "only", 32, allow_empty=False)
            except ValueError as exc:
                raise ApiError(400, str(exc))
            argv += ["--only", only]
        if action == "verify" and payload.get("fix_state") is True:
            argv.append("--fix-state")

        with self._jobs_lock:
            for j in self._jobs.values():
                if j.account == name and j.state == "running":
                    raise ApiError(409, f"该账号已有任务在运行：{j.action}（{j.id}）")
            d = self._account_dir(name)
            raw = self._read_raw(name)
            opts = raw.get("options") if isinstance(raw.get("options"), dict) else {}
            data_dir = self._sub_dir(d, opts.get("data_dir"), ".state")
            if locks.is_locked(data_dir):
                raise ApiError(409, "该账号正被其他进程使用（定时任务或终端命令），请稍后再试")
            job = Job(id=uuid.uuid4().hex[:12], account=name, action=action, argv=argv)
            self._jobs[job.id] = job
            self._prune_jobs()

        threading.Thread(target=self._run_job, args=(job,), daemon=True,
                         name=f"job-{job.id}").start()
        return job.snapshot(tail=50), 202

    def list_jobs(self, account: str | None = None) -> list[dict]:
        with self._jobs_lock:
            jobs = list(self._jobs.values())
        if account:
            jobs = [j for j in jobs if j.account == account]
        jobs.sort(key=lambda j: j.started, reverse=True)
        return [j.snapshot(tail=0) for j in jobs[:MAX_JOBS_KEPT]]

    def get_job(self, job_id: str, tail: int = 400) -> dict:
        return self._get_job(job_id).snapshot(tail=tail)

    def cancel_job(self, job_id: str) -> dict:
        job = self._get_job(job_id)
        if job.state != "running":
            return job.snapshot()
        job.cancel_requested = True
        proc = job.proc
        if proc is not None:
            try:
                proc.terminate()  # type: ignore[attr-defined]
            except OSError:
                pass

            def _reap() -> None:
                try:
                    proc.wait(timeout=4)  # type: ignore[attr-defined]
                except Exception:  # noqa: BLE001
                    try:
                        proc.kill()  # type: ignore[attr-defined]
                    except Exception:  # noqa: BLE001
                        pass

            threading.Thread(target=_reap, daemon=True).start()
        return job.snapshot()

    # ---- 总览与系统 ------------------------------------------------------

    def overview(self) -> dict:
        accounts = self.list_accounts()
        return {
            "app": "douyin-spark",
            "version": __version__,
            "today": self._today(),
            "accounts": accounts,
            "jobs_running": sum(1 for j in list(self._jobs.values()) if j.state == "running"),
            "legacy_config": (self.root / "config.json").is_file(),
            "token_required": bool(self.token),
            "server_time": iso(time.time()),
        }

    def _browser_installed(self) -> bool:
        d = self.root / ".browsers"
        try:
            return d.is_dir() and any(p.name.startswith("chromium") for p in d.iterdir())
        except OSError:
            return False

    def system(self) -> dict:
        env_creds = bool(os.environ.get("FEISHU_APP_ID") and os.environ.get("FEISHU_APP_SECRET"))
        feishu_ok = notify_feishu.configured()
        return {
            "version": __version__,
            "python": platform.python_version(),
            "platform": platform.system().lower(),
            "playwright": importlib.util.find_spec("playwright") is not None,
            "browser_installed": self._browser_installed(),
            "notify": {
                "feishu_configured": feishu_ok,
                "feishu_source": "env" if env_creds else ("config" if feishu_ok else ""),
                "notify_config_file": notify_feishu.CONFIG_PATH.is_file(),
            },
            "legacy_config": (self.root / "config.json").is_file(),
            "ui_available": (self.static_dir / "index.html").is_file(),
            "token_required": bool(self.token),
            "default_backend": "auto",
        }


# ---- HTTP 层 ----------------------------------------------------------------

def _int_query(query: dict, key: str, default: int, lo: int, hi: int) -> int:
    try:
        v = int((query.get(key) or [default])[0])
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def make_handler(app: WebApp):
    class Handler(BaseHTTPRequestHandler):
        server_version = "SparkConsole/" + __version__
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # 安静；排错时再放开
            return

        # ---- 基础输出 ----
        def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            if status >= 400:
                # 出错时直接断开：避免未读完的请求体被当成下一条请求解析
                self.send_header("Connection", "close")
                self.close_connection = True
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        def _json(self, status: int, data) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

        def _read_json(self) -> dict:
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype != "application/json":
                # 浏览器跨站发 JSON 必然先过 CORS 预检；限定 Content-Type 可挡掉表单式 CSRF
                raise ApiError(400, "Content-Type 必须为 application/json")
            raw_len = self.headers.get("Content-Length")
            try:
                length = int(raw_len) if raw_len else 0
            except ValueError:
                raise ApiError(400, "Content-Length 不合法") from None
            if length > MAX_BODY:
                raise ApiError(413, "请求体过大")
            if length <= 0:
                return {}
            data = self.rfile.read(length)
            try:
                obj = json.loads(data.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                raise ApiError(400, "请求体不是合法 JSON") from None
            if not isinstance(obj, dict):
                raise ApiError(400, "请求体必须是 JSON 对象")
            return obj

        def _authorized(self, query: dict) -> bool:
            if not app.token:
                return True
            auth = self.headers.get("Authorization", "")
            if auth.startswith("Bearer ") and hmac.compare_digest(auth[7:].strip(), app.token):
                return True
            tok = (query.get("token") or [""])[0]
            return bool(tok) and hmac.compare_digest(tok, app.token)

        # ---- 静态资源 ----
        def _static(self, method: str, path: str) -> None:
            if method != "GET":
                raise ApiError(405, "method not allowed")
            if path in ("/", "/index.html"):
                fp = app.static_dir / "index.html"
            elif path.startswith("/assets/"):
                name = path[len("/assets/"):]
                if name not in ("app.css", "app.js"):
                    raise ApiError(404, "not found")
                fp = app.static_dir / name
            else:
                raise ApiError(404, "not found")
            if not fp.is_file():
                raise ApiError(404, "UI 静态资源缺失（ui/ 目录）")
            if fp.suffix == ".js":
                ctype = "text/javascript; charset=utf-8"
            elif fp.suffix == ".css":
                ctype = "text/css; charset=utf-8"
            else:
                ctype = "text/html; charset=utf-8"
            extra = None
            if fp.suffix == ".html":
                extra = {"Content-Security-Policy": (
                    "default-src 'self'; img-src 'self' data:; "
                    "style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'"
                )}
            self._send(200, fp.read_bytes(), ctype, extra)

        # ---- API 路由 ----
        def _api(self, method: str, path: str, query: dict) -> None:
            if path == "/api/overview":
                if method != "GET":
                    raise ApiError(405, "method not allowed")
                return self._json(200, app.overview())
            if path == "/api/system":
                if method != "GET":
                    raise ApiError(405, "method not allowed")
                return self._json(200, app.system())
            if path == "/api/accounts":
                if method == "GET":
                    return self._json(200, {"accounts": app.list_accounts()})
                if method == "POST":
                    return self._json(201, app.create_account(self._read_json()))
                raise ApiError(405, "method not allowed")
            if path == "/api/jobs":
                if method != "GET":
                    raise ApiError(405, "method not allowed")
                acc = (query.get("account") or [None])[0]
                return self._json(200, {"jobs": app.list_jobs(acc)})

            m = JOB_ROUTE_RE.match(path)
            if m:
                jid, sub = m.group(1), m.group(2) or ""
                if sub == "" and method == "GET":
                    tail = _int_query(query, "tail", 400, 1, 2000)
                    return self._json(200, app.get_job(jid, tail))
                if sub == "/cancel" and method == "POST":
                    return self._json(200, app.cancel_job(jid))
                raise ApiError(405, "method not allowed")

            m = ACCOUNT_ROUTE_RE.match(path)
            if m:
                name, sub = m.group(1), m.group(2) or ""
                if sub == "":
                    if method == "GET":
                        return self._json(200, app.get_account(name))
                    raise ApiError(405, "method not allowed")
                if sub == "/config":
                    if method == "PUT":
                        return self._json(200, app.update_config(name, self._read_json()))
                    raise ApiError(405, "method not allowed")
                if sub == "/run" and method == "POST":
                    snap, status = app.start_job(name, self._read_json())
                    return self._json(status, snap)
                if sub == "/logs" and method == "GET":
                    return self._json(200, {"files": app.logs(name)})
                if sub == "/file" and method == "GET":
                    rel = (query.get("path") or [""])[0]
                    data, ctype = app.read_file(name, rel)
                    return self._send(200, data, ctype)
                if sub == "/qr" and method == "GET":
                    data = app.qr(name)
                    if data is None:
                        raise ApiError(404, "还没有登录二维码")
                    return self._send(200, data, "image/png")
            raise ApiError(404, "unknown endpoint")

        def _origin_ok(self) -> bool:
            origin = self.headers.get("Origin")
            if not origin:
                return True
            host = self.headers.get("Host") or ""
            return origin.endswith("://" + host)

        def _dispatch(self, method: str) -> None:
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            query = parse_qs(parsed.query)
            try:
                if path.startswith("/api/"):
                    if not self._origin_ok():
                        raise ApiError(403, "跨源请求被拒绝")
                    if not self._authorized(query):
                        raise ApiError(401, "需要访问令牌（Authorization: Bearer <token>）")
                    self._api(method, path, query)
                else:
                    self._static(method, path)
            except ApiError as exc:
                self._json(exc.status, {"error": exc.message})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as exc:  # noqa: BLE001
                self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

        def do_GET(self):
            self._dispatch("GET")

        def do_HEAD(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_PUT(self):
            self._dispatch("PUT")

    return Handler


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(app: WebApp, host: str = "127.0.0.1", port: int = 8787) -> ThreadingHTTPServer:
    return _Server((host, port), make_handler(app))


def serve(app: WebApp, host: str = "127.0.0.1", port: int = 8787) -> int:
    server = make_server(app, host, port)
    real_port = server.server_address[1]
    shown = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    print(f"Spark 控制台：http://{shown}:{real_port}" + ("  （已启用访问令牌）" if app.token else ""))
    if host not in ("127.0.0.1", "localhost", "::1"):
        print("⚠️ 当前监听的不是本机回环地址：控制台能操作你的抖音账号，请勿暴露到公网。", file=sys.stderr)
    print("按 Ctrl+C 停止。")
    try:
        server.serve_forever(poll_interval=0.4)
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()
    return 0

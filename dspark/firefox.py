"""从本机 Firefox 搬抖音登录 cookie（只读、本机、不外传）。

续火花用的是无头 Chromium 的持久化 profile，登录态过期后要人扫码。
但本机 Firefox 通常还登着同一个抖音号——把它的 cookie 复制过来就能免扫码恢复。

只读原则：复制 cookies.sqlite（连 -wal/-shm）到临时目录再查，绝不打开、修改
Firefox 的任何文件；解析出的 cookie 只交给本进程的浏览器上下文，不落盘、不上传。
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path
HOME = Path.home()

# 本机 Firefox 可能的位置（按平台从最可能到次可能排列）
_ROOTS = [
    HOME / "snap/firefox/common/.mozilla/firefox",     # Linux snap 版
    HOME / ".mozilla/firefox",                          # Linux / macOS 桌面版
    HOME / "Library/Application Support/Firefox/Profiles",  # macOS
]
if sys.platform == "win32":
    _APPDATA = Path(os.environ.get("APPDATA") or (HOME / "AppData" / "Roaming"))
    _ROOTS.insert(0, _APPDATA / "Mozilla" / "Firefox" / "Profiles")
PROFILE_ROOTS = tuple(_ROOTS)

DOUYIN_HOSTS = ("douyin.com", "iesdouyin.com")
SESSION_COOKIES = ("sessionid", "sessionid_ss", "sid_tt")
# Firefox moz_cookies.sameSite：-1 未指定，0=None，1=Lax，2=Strict
SAME_SITE = {0: "None", 1: "Lax", 2: "Strict"}

_SELECT = (
    "select name, value, host, path, expiry, isSecure, isHttpOnly, sameSite, lastAccessed "
    "from moz_cookies where host like '%douyin%'"
)


@dataclass
class Source:
    """一次取 cookie 的结果：选中的 profile、转好的 Playwright cookie、一句人话说明。"""
    profile: Path | None = None
    cookies: list[dict] = field(default_factory=list)
    note: str = ""


def _norm_ts(value) -> float | None:
    """Firefox 新版把 expiry/lastAccessed 存成微秒，旧版是秒；统一归一到秒。"""
    if not value:
        return None
    v = float(value)
    if v > 1e14:
        v /= 1e6
    elif v > 1e11:
        v /= 1e3
    return v


def _copy_db(db: Path) -> Path:
    """复制 cookie 库到临时目录（连 WAL/SHM，避免漏掉刚写的 cookie）。"""
    tmp = Path(tempfile.mkdtemp(prefix="dspark-ff-"))
    for suffix in ("", "-wal", "-shm"):
        src = Path(str(db) + suffix)
        if src.exists():
            shutil.copy2(src, tmp / (db.name + suffix))
    return tmp


def _matches(host: str) -> bool:
    host = host.lstrip(".")
    return any(host == h or host.endswith("." + h) for h in DOUYIN_HOSTS)


def read_cookies(profile: Path) -> list[dict]:
    """读一个 profile 的 douyin cookie 原始行。profile 可指目录或其 cookies.sqlite。"""
    db = profile / "cookies.sqlite" if profile.is_dir() else profile
    if not db.exists():
        raise FileNotFoundError(str(db))
    tmp = _copy_db(db)
    try:
        con = sqlite3.connect(str(tmp / db.name))
        try:
            rows = con.execute(_SELECT).fetchall()
        finally:
            con.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    out: list[dict] = []
    for name, value, host, path, expiry, secure, http_only, same_site, last_used in rows:
        out.append({
            "name": name,
            "value": value,
            "host": host or "",
            "path": path or "/",
            "expiry": _norm_ts(expiry),
            "secure": bool(secure),
            "httpOnly": bool(http_only),
            "sameSite": same_site,
            "lastUsed": _norm_ts(last_used) or 0.0,
        })
    return out


def profile_dirs(extra: str | Path | None = None) -> list[Path]:
    """候选 profile 目录；显式指定时只用它（不再混入本机其它 profile）。"""
    if extra:
        p = Path(extra).expanduser()
        return [p if p.is_dir() else p.parent]
    out: list[Path] = []
    for root in PROFILE_ROOTS:
        if root.is_dir():
            out += [d for d in sorted(root.iterdir()) if (d / "cookies.sqlite").is_file()]
    seen: set[str] = set()
    uniq: list[Path] = []
    for p in out:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def playwright_cookies(profile: Path) -> list[dict]:
    """把 Firefox 原始行转成 Playwright add_cookies 能吃的格式。"""
    out: list[dict] = []
    for row in read_cookies(profile):
        host = (row["host"] or "").lstrip(".")
        if not _matches(host) or not row["name"]:
            continue
        expires = row["expiry"]
        if expires and expires < time.time():  # 过期的不搬
            continue
        c = {
            "name": row["name"],
            "value": row["value"],
            "domain": "." + host,
            "path": row["path"] or "/",
            "secure": row["secure"],
            "httpOnly": row["httpOnly"],
        }
        if expires:
            c["expires"] = expires
        same_site = SAME_SITE.get(row["sameSite"]) if isinstance(row["sameSite"], int) else None
        # Chromium 拒收 SameSite=None 且 insecure 的 cookie，降级成 Lax
        if same_site == "None" and not c["secure"]:
            same_site = "Lax"
        if same_site:
            c["sameSite"] = same_site
        out.append(c)
    return out


def load(extra: str | Path | None = None) -> Source:
    """选「含抖音 sessionid 且最近访问」的 profile 并转好 cookie；找不到就给原因。"""
    best: tuple[float, Path, list[dict]] | None = None
    reasons: list[str] = []
    for prof in profile_dirs(extra):
        try:
            rows = read_cookies(prof)
        except Exception as exc:  # noqa: BLE001  坏库/被占用都只是这条路不可用
            reasons.append(f"{prof.name}: {type(exc).__name__}")
            continue
        live = [r for r in rows if _matches(r["host"] or "")
                and (not r["expiry"] or r["expiry"] > time.time())]
        if not ({r["name"] for r in live} & set(SESSION_COOKIES)):
            continue
        recent = max((r["lastUsed"] or 0.0) for r in live)
        if best is None or recent > best[0]:
            best = (recent, prof, live)
    if best is None:
        if extra:
            p = Path(extra).expanduser()
            why = f"指定 profile {p.name} 里没有抖音登录 cookie"
        else:
            why = "；".join(reasons[:3]) if reasons else "没找到 Firefox profile"
        return Source(note=f"没有可用的抖音登录态（{why}）")

    recent, prof, _ = best
    cookies = playwright_cookies(prof)
    if not cookies:
        return Source(note=f"{prof.name} 里 douyin cookie 已全部过期")
    return Source(profile=prof, cookies=cookies,
                  note=f"{prof.name}（{len(cookies)} 条，最近访问 {_stamp(recent)}）")


def _stamp(ts: float) -> str:
    try:
        return datetime.fromtimestamp(ts).strftime("%m-%d %H:%M")
    except (OSError, ValueError, OverflowError):
        return "未知"

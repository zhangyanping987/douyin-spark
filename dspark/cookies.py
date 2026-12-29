"""从本机浏览器搬抖音登录 cookie（只读、本机、不外传，浏览器无关）。

登录的默认方式是**扫码**——任何浏览器、任何系统都能用。
本模块提供可选的「免扫码加速」，支持三种来源，按优先级：

1. 通用 Netscape ``cookies.txt``（Chrome / Edge / Safari / Firefox 均可导出，
   纯标准库解析，无需解密、无需碰浏览器内部数据库）——最通用；
2. Firefox ``cookies.sqlite``（明文，纯标准库可读，自动探测本机 profile）；
3. 用户显式指定的路径（``options.cookies_txt`` / ``options.firefox_profile``）。

Chromium 系（Chrome/Edge/Brave）的 cookie 在磁盘上是加密的，跨平台解密需额外
加密库；因此推荐用浏览器扩展导出 cookies.txt，或直接扫码，不读加密库。

只读原则：复制 cookie 文件到临时目录再查，绝不修改任何浏览器的文件；解析出的
cookie 只交给本进程的浏览器上下文，不落盘、不上传。
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

HOME = Path.home()

# Firefox profile 可能的位置（按平台从最可能到次可能排列）
_ROOTS = [
    HOME / "snap/firefox/common/.mozilla/firefox",          # Linux snap 版
    HOME / ".mozilla/firefox",                               # Linux / macOS 桌面版
    HOME / "Library/Application Support/Firefox/Profiles",   # macOS
]
if sys.platform == "win32":
    _APPDATA = Path(os.environ.get("APPDATA") or (HOME / "AppData" / "Roaming"))
    _ROOTS.insert(0, _APPDATA / "Mozilla" / "Firefox" / "Profiles")
PROFILE_ROOTS = tuple(_ROOTS)

# 通用 cookies.txt 默认查找位置（项目根目录 / 账号目录）
TXT_NAMES = ("cookies.txt", "douyin-cookies.txt")

DOUYIN_HOSTS = ("douyin.com", "iesdouyin.com")
SESSION_COOKIES = ("sessionid", "sessionid_ss", "sid_tt")
SAME_SITE = {0: "None", 1: "Lax", 2: "Strict"}

_SELECT = (
    "select name, value, host, path, expiry, isSecure, isHttpOnly, sameSite, lastAccessed "
    "from moz_cookies where host like '%douyin%'"
)


@dataclass
class Source:
    """一次取 cookie 的结果：来源、转好的 Playwright cookie、一句人话说明。"""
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
    tmp = Path(tempfile.mkdtemp(prefix="dspark-ck-"))
    for suffix in ("", "-wal", "-shm"):
        src = Path(str(db) + suffix)
        if src.exists():
            shutil.copy2(src, tmp / (db.name + suffix))
    return tmp


def _matches(host: str) -> bool:
    host = host.lstrip(".")
    return any(host == h or host.endswith("." + h) for h in DOUYIN_HOSTS)


def read_cookies(profile: Path) -> list[dict]:
    """读一个 Firefox profile 的 douyin cookie 原始行。profile 可指目录或其 cookies.sqlite。"""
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


def parse_cookies_txt(path: Path) -> list[dict]:
    """解析 Netscape cookies.txt（Chrome/Edge/Safari/Firefox 导出通用格式）。

    每行 7 列：domain, include_subdomains, path, secure, expiry, name, value；
    ``#HttpOnly_`` 前缀表示该条为 httpOnly；普通 ``#`` 开头是注释。
    """
    out: list[dict] = []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") and not line.startswith("#HttpOnly_"):
            continue
        http_only = line.startswith("#HttpOnly_")
        if http_only:
            line = line[len("#HttpOnly_"):]
        parts = line.split("\t")
        if len(parts) < 7:
            continue
        domain, _sub, cpath, secure, expiry, name, value = parts[:7]
        try:
            exp = float(expiry) if expiry else None
        except ValueError:
            exp = None
        out.append({
            "name": name,
            "value": value,
            "host": domain.lstrip("."),
            "path": cpath or "/",
            "expiry": exp,
            "secure": secure.upper() == "TRUE",
            "httpOnly": http_only,
            "sameSite": None,
            "lastUsed": exp or 0.0,
        })
    return out


def profile_dirs(extra: str | Path | None = None) -> list[Path]:
    """候选 Firefox profile 目录；显式指定时只用它。"""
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


def _to_playwright(rows: list[dict]) -> list[dict]:
    """把原始行转成 Playwright add_cookies 能吃的格式（过滤非抖音/过期）。"""
    out: list[dict] = []
    for row in rows:
        host = (row["host"] or "").lstrip(".")
        if not _matches(host) or not row["name"]:
            continue
        expires = row["expiry"]
        if expires and expires < time.time():
            continue
        c = {
            "name": row["name"],
            "value": row["value"],
            "domain": "." + host,
            "path": row["path"] or "/",
            "secure": bool(row["secure"]),
            "httpOnly": bool(row["httpOnly"]),
        }
        if expires:
            c["expires"] = expires
        same_site = SAME_SITE.get(row["sameSite"]) if isinstance(row["sameSite"], int) else None
        if same_site == "None" and not c["secure"]:
            same_site = "Lax"
        if same_site:
            c["sameSite"] = same_site
        out.append(c)
    return out


def playwright_cookies(profile: Path) -> list[dict]:
    """把 Firefox 原始行转成 Playwright 格式（兼容旧接口）。"""
    return _to_playwright(read_cookies(profile))


def _from_txt(path: Path) -> Source:
    try:
        rows = parse_cookies_txt(path)
    except (OSError, ValueError) as exc:
        return Source(note=f"读 {path.name} 失败：{type(exc).__name__}")
    live = [r for r in rows if _matches(r["host"] or "")
            and (not r["expiry"] or r["expiry"] > time.time())]
    cookies = _to_playwright(live)
    if not ({r["name"] for r in live} & set(SESSION_COOKIES)) or not cookies:
        return Source(note=f"{path.name} 里没有可用的抖音登录 cookie")
    return Source(profile=path, cookies=cookies,
                  note=f"{path.name}（{len(cookies)} 条，通用 cookies.txt）")


def _find_txt(root: Path) -> Path | None:
    """在项目根/账号目录找通用 cookies.txt。"""
    for base in (root, root / ".state"):
        for name in TXT_NAMES:
            p = base / name
            if p.is_file():
                return p
    return None


def load(extra: str | Path | None = None, root: Path | None = None) -> Source:
    """按优先级从通用 cookies.txt / Firefox 取抖音 cookie；找不到给原因。"""
    base = Path(root) if root else Path(__file__).resolve().parent.parent

    # 1) 显式指定的文件：按后缀分派（.txt 走通用解析，否则按 Firefox SQLite）
    if extra:
        p = Path(extra).expanduser()
        if p.is_file() and p.suffix.lower() in (".txt", ".csv"):
            return _from_txt(p)
        return _load_firefox(extra)

    # 2) 项目/账号目录里的通用 cookies.txt（任意浏览器导出）
    txt = _find_txt(base)
    if txt:
        res = _from_txt(txt)
        if res.cookies:
            return res

    # 3) Firefox 自动探测
    return _load_firefox(None)


def _load_firefox(extra: str | Path | None = None) -> Source:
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
            why = "；".join(reasons[:3]) if reasons else "没找到本机浏览器 cookie"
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

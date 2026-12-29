"""抖音续火花 —— 配置加载与消息渲染。

配置只从 config.json 读，缺字段用默认值补，坏字段直接报错（别静默跑偏）。
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
TZ = ZoneInfo("Asia/Shanghai")

DEFAULT_CONFIG_PATH = ROOT / "config.json"
ACCOUNTS_DIR = ROOT / "accounts"

# 默认话术：短、日常、不带链接，避免被当成营销内容
DEFAULT_MESSAGES = [
    "{greet}，今天也来续个火花～",
    "{greet}～ 火花不能断",
    "{greet}，例行打个卡 🔥",
    "在的，火花续上 {greet}",
]


def greet_of(hour: int) -> str:
    if 5 <= hour < 11:
        return "早"
    if 11 <= hour < 14:
        return "中午好"
    if 14 <= hour < 18:
        return "下午好"
    if 18 <= hour < 23:
        return "晚上好"
    return "夜深了"


@dataclass
class Config:
    targets: list[str] = field(default_factory=list)
    messages: list[str] = field(default_factory=lambda: list(DEFAULT_MESSAGES))
    max_targets: int = 20
    min_delay: float = 8.0
    max_delay: float = 20.0
    headless: bool = True
    login_timeout: int = 300
    nav_timeout: int = 90
    dry_run: bool = False
    policy: str = "at_risk"       # at_risk=只发快断/重燃中 ; all=名单里全发
    expiring_days: int = 99       # 「N 天后消失」且 N <= 该值才发
    mode: str = "sticker"         # sticker=官方续火花贴纸 ; text=自己写的话术
    notify: bool = True           # 跑完推一条通知
    notify_always: bool = False   # True=没人可发也推（默认只在有动作或失败时推）
    notify_backend: str = "auto"  # auto=有飞书凭据用飞书、否则 webhook；feishu / webhook / none
    webhook_url: str = ""         # notify_backend=webhook 或 auto 时使用的通用 webhook
    auto_relogin: bool = True     # 登录失效时自动恢复（本机浏览器 cookie → 二维码）
    cookies_txt: str = ""         # 通用 Netscape cookies.txt 路径（任意浏览器导出）；空=自动找
    firefox_profile: str = ""     # 兼容旧字段：指定 Firefox profile 路径

    data_dir: Path = ROOT / ".state"
    log_dir: Path = ROOT / "logs"

    account: str = ""                 # 账号名（accounts/<name>/），空=旧版单账号布局
    base: Path = ROOT                 # 该账号的根目录
    profile_dir: Path = ROOT / ".profile"   # 浏览器档案（登录态）
    label: str = ""                        # 显示名，通知里用它（如「主账号」「备用账号」）
    resolved_names: dict = field(default_factory=dict)  # 运行时：target → 当前昵称（按 sec_uid 解析）

    def resolve(self) -> "Config":
        base = Path(self.base)
        self.data_dir = base / self.data_dir if not Path(self.data_dir).is_absolute() else Path(self.data_dir)
        self.log_dir = base / self.log_dir if not Path(self.log_dir).is_absolute() else Path(self.log_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        return self

    # ---- 校验 ----------------------------------------------------------
    def validate(self) -> None:
        if not isinstance(self.targets, list) or not all(isinstance(x, str) for x in self.targets):
            raise ValueError("targets 必须是字符串数组")
        self.targets = [t.strip() for t in self.targets if t.strip()]
        # 允许先建空名单（新账号还没配好友），运行时跳过即可
        dup = {t for t in self.targets if self.targets.count(t) > 1}
        if dup:
            raise ValueError(f"targets 有重复项：{sorted(dup)}（重名好友请用备注区分）")
        if not self.messages:
            raise ValueError("messages 不能为空")
        for m in self.messages:
            if "{greet}" not in m and "{" in m.replace("{greet}", ""):
                # 仅提示，不报错：未知占位符原样保留
                pass
        if self.mode not in ("sticker", "text"):
            raise ValueError(f"mode 只能是 sticker 或 text，当前：{self.mode}")
        if self.policy not in ("at_risk", "all"):
            raise ValueError(f"policy 只能是 at_risk 或 all，当前：{self.policy}")
        if self.notify_backend not in ("auto", "feishu", "webhook", "none"):
            raise ValueError(
                f"notify_backend 只能是 auto/feishu/webhook/none，当前：{self.notify_backend}"
            )
        if self.max_targets < 1:
            raise ValueError("max_targets 必须 >= 1")
        if self.min_delay < 0 or self.max_delay < self.min_delay:
            raise ValueError("min_delay/max_delay 不合法")

    # ---- 取本次要发的人 ------------------------------------------------
    def pick_targets(self, limit: int | None = None) -> list[str]:
        cap = min(limit or self.max_targets, self.max_targets, len(self.targets))
        return self.targets[:cap]

    def render_message(self, now: datetime | None = None) -> str:
        now = now or datetime.now(TZ)
        greet = greet_of(now.hour)
        tpl = random.choice(self.messages)
        return (tpl.replace("{greet}", greet)
                   .replace("{date}", now.strftime("%m-%d"))
                   .replace("{time}", now.strftime("%H:%M"))
                   .replace("{weekday}", "周" + "一二三四五六日"[now.weekday()])).strip()

    def sleep_between(self) -> float:
        return round(random.uniform(self.min_delay, self.max_delay), 1)


def list_accounts() -> list[str]:
    """accounts/ 下所有带 config.json 的账号名。"""
    if not ACCOUNTS_DIR.exists():
        return []
    return sorted(d.name for d in ACCOUNTS_DIR.iterdir()
                  if d.is_dir() and (d / "config.json").exists())


def load(path: str | Path | None = None, account: str | None = None) -> Config:
    if account:
        base = ACCOUNTS_DIR / account
        p = Path(path) if path else base / "config.json"
        if not p.exists():
            raise SystemExit(
                f"账号「{account}」没有配置：{p}\n"
                f"先建目录并复制模板：mkdir -p {base} && cp {ROOT / 'config.example.json'} {p}"
            )
    else:
        base = ROOT
        p = Path(path) if path else DEFAULT_CONFIG_PATH
    if not p.exists():
        raise SystemExit(
            f"没有配置文件：{p}\n先复制模板：cp {ROOT / 'config.example.json'} {p}"
        )
    raw = json.loads(p.read_text(encoding="utf-8"))
    opts = raw.get("options") or {}
    delay = opts.get("delay_sec") or [8, 20]
    cfg = Config(
        account=account or "",
        base=base,
        profile_dir=(base / "profile") if account else (ROOT / ".profile"),
        label=str(raw.get("label") or account or ""),
        targets=raw.get("targets") or [],
        messages=raw.get("messages") or list(DEFAULT_MESSAGES),
        max_targets=int(opts.get("max_targets", 20)),
        min_delay=float(delay[0]),
        max_delay=float(delay[1]),
        headless=bool(opts.get("headless", True)),
        login_timeout=int(opts.get("login_timeout", 300)),
        nav_timeout=int(opts.get("nav_timeout", 90)),
        dry_run=bool(raw.get("dry_run", False)),
        mode=str(opts.get("mode", "sticker")),
        policy=str(opts.get("policy", "at_risk")),
        expiring_days=int(opts.get("expiring_days", 99)),
        notify=bool(opts.get("notify", True)),
        notify_always=bool(opts.get("notify_always", False)),
        notify_backend=str(opts.get("notify_backend", "auto") or "auto"),
        webhook_url=str(opts.get("webhook_url") or ""),
        auto_relogin=bool(opts.get("auto_relogin", True)),
        cookies_txt=str(opts.get("cookies_txt") or ""),
        firefox_profile=str(opts.get("firefox_profile") or ""),
        data_dir=Path(opts.get("data_dir", ".state")),
        log_dir=Path(opts.get("log_dir", "logs")),
    ).resolve()
    cfg.validate()
    return cfg

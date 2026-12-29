"""跨平台每日定时调度（纯 Python，无需 systemd / launchd / 任务计划程序）。

每天在指定时间附近触发一次 `run.py send`，并复用账号锁与风控默认值。
适合不想折腾系统定时器的用户，以及 Windows / macOS 开箱即用。
"""

from __future__ import annotations

import json
import random
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from . import env as E

ROOT = Path(__file__).resolve().parent.parent
MARKER = ROOT / ".state" / "schedule-last.json"


def parse_at(text: str) -> tuple[int, int]:
    """解析 HH:MM，返回 (hour, minute)。"""
    parts = (text or "08:30").strip().split(":")
    if len(parts) != 2:
        raise ValueError("--at 格式应为 HH:MM，如 08:30")
    h, m = int(parts[0]), int(parts[1])
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ValueError("--at 时间越界，应为 00:00 ~ 23:59")
    return h, m


def next_run(now: datetime, hour: int, minute: int, jitter: int = 0,
             rng: random.Random | None = None) -> datetime:
    """计算下一次触发时刻：今天该点若已过则顺延到明天；jitter 为随机延迟分钟上限。"""
    r = rng or random
    base = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if base <= now:
        base += timedelta(days=1)
    if jitter > 0:
        base += timedelta(minutes=r.randint(0, jitter))
    return base


def _already_today(today: str) -> bool:
    try:
        return json.loads(MARKER.read_text(encoding="utf-8")).get("date") == today
    except Exception:  # noqa: BLE001
        return False


def _mark_today(today: str) -> None:
    MARKER.parent.mkdir(parents=True, exist_ok=True)
    MARKER.write_text(json.dumps({"date": today, "at": datetime.now().isoformat(timespec="seconds")},
                                 ensure_ascii=False), encoding="utf-8")


def run_once(account: str | None = None, dry_run: bool = False, log=print) -> int:
    """立即执行一次 send（不写当天标记，避免影响正常调度）。"""
    cmd = [E.python_cmd(ROOT), str(ROOT / "run.py"), "send"]
    if account:
        cmd += ["--account", account]
    if dry_run:
        cmd += ["--dry-run"]
    log(f"▶ 执行：{' '.join(cmd)}")
    return subprocess.call(cmd, env=E.env_for_browsers(ROOT))


def loop(at: str = "08:30", jitter: int = 25, account: str | None = None,
         dry_run: bool = False, log=print) -> int:
    """常驻循环：每天到点触发一次 send；Ctrl+C 退出。"""
    hour, minute = parse_at(at)
    log("=" * 52)
    log("  抖音续火花 · 每日定时调度（三平台通用）")
    log("=" * 52)
    log(f"触发时间：每天 {hour:02d}:{minute:02d}" + (f" ± {jitter} 分钟（随机错峰）" if jitter else ""))
    log("说明：同一账号同一时刻只允许一个任务，若已有任务在跑会自动跳过。")
    log("按 Ctrl+C 停止。")

    while True:
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        target = next_run(now, hour, minute, jitter)
        wait = (target - now).total_seconds()
        log(f"⏳ 下次触发：{target.strftime('%Y-%m-%d %H:%M:%S')}（约 {int(wait // 60)} 分钟后）")
        # 分段 sleep 以便及时响应 Ctrl+C
        end = time.monotonic() + wait
        while time.monotonic() < end:
            time.sleep(min(30, max(0, end - time.monotonic())))
        now2 = datetime.now()
        today2 = now2.strftime("%Y-%m-%d")
        if _already_today(today2):
            log("✅ 今天已由本调度器触发过，跳过。")
            continue
        rc = run_once(account=account, dry_run=dry_run, log=log)
        if rc == 0:
            _mark_today(today2)
        log(f"本轮结束（退出码 {rc}）")

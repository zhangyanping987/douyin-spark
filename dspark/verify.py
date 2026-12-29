"""只读核对：名单里的人今天到底发没发续火花贴纸。

不发送任何东西。判据（2026-10-30 实测的 DOM 结构）：
消息列表 `.messageMessageListlist` 是 column-reverse 的「时间组」列表，第 0 组最新；
每个组带一个时间戳（刚刚 / 09:51 / 昨天 09:55 / 前天 …），组内是消息行。
对每个人看最新 3 个组，两条同时成立才算「今天已发」：
  1. 组时间戳是「今天」样式；
  2. 组里有我发的表情消息，且贴纸资源 id 和当前表情面板「续火花」那一格一致。
"""

from __future__ import annotations

import re
import time

from . import browser
from . import page as P
from . import send as S
from .config import Config

# 「今天」样式：刚刚 / 09:51 / 33分钟前 / 1小时前。
# 注意「N 小时前」在跨零点时会误判成今天，核对是跑完立刻看，实际不会碰到。
TODAY_TS = re.compile(r"^(刚刚|\d{1,2}:\d{2}|\d+分钟前|\d+小时前)$")


def _is_today(ts: str | None) -> bool:
    return bool(ts) and bool(TODAY_TS.match(str(ts).replace(" ", "")))


def _judge(groups: list[dict], spark_res: str | None) -> tuple[bool | None, str, str | None]:
    """返回 (今天已发?, 说明, 最近一条时间)。"""
    newest_ts = groups[0].get("ts") if groups else None
    today_groups = [g for g in groups if _is_today(g.get("ts"))]
    mine = [r for g in today_groups for r in (g.get("rows") or [])
            if r.get("fromMe") and r.get("hasEmoji")]
    if spark_res:
        hit = [r for r in mine if r.get("res") == spark_res]
    else:
        hit = mine
    if hit:
        return True, f"今天已发（最近一条：{newest_ts}）", newest_ts
    if not today_groups:
        return False, f"今天没发（最近一条：{newest_ts}）", newest_ts
    return None, f"今天有消息但没看到续火花贴纸（最近一条：{newest_ts}）", newest_ts


def run(cfg: Config, only: str | None = None, fix_state: bool = False,
        log=print) -> int:
    targets = list(cfg.targets)
    if only:
        targets = [t for t in targets if only in t]
    if not targets:
        log("名单为空，没什么可核对的")
        return 0

    state = S._load_state(cfg)
    results: list[dict] = []
    spark_res: str | None = None

    with browser.Session(headless=cfg.headless, profile_dir=cfg.profile_dir) as page:
        P.open_chat(page, cfg.nav_timeout)
        if not P.logged_in(page):
            log("❌ 未登录：先跑一次  python run.py login --account " + (cfg.account or "me"))
            return 3
        if not P.wait_ready(page, timeout=20):
            log("❌ 会话列表没加载出来（登录态可能已失效）")
            return 3

        S._resolve_identities(page, cfg, targets, log)
        for i, target in enumerate(targets, 1):
            log(f"[{i}/{len(targets)}] → {target}")
            display = S._display_name(cfg, target)
            aliases = S._name_aliases(cfg, target)
            if not P.select_target(page, display, log=log, aliases=aliases):
                results.append({"target": target, "sent_today": None, "why": "没打开会话"})
                log("  ? 没打开这个人的会话，跳过")
                continue
            time.sleep(1.2)
            if spark_res is None:
                spark_res = P.spark_sticker_res(page)
                time.sleep(0.8)
                log(f"  表情面板「续火花」资源 id：{spark_res}")
            groups = P.latest_groups(page, 3)
            sent, why, newest_ts = _judge(groups, spark_res)
            recorded = target in state["sent"]
            results.append({"target": target, "sent_today": sent, "why": why,
                            "newest_ts": newest_ts, "recorded": recorded,
                            "groups": groups})
            mark = "✓" if sent else ("?" if sent is None else "·")
            log(f"  {mark} {why}" +
                ("" if recorded == bool(sent) else
                 f"；账本记录：{'已记已发' if recorded else '没记'}"))

    ok_n = sum(1 for r in results if r["sent_today"] is True)
    no_n = sum(1 for r in results if r["sent_today"] is False)
    maybe_n = len(results) - ok_n - no_n
    log(f"核对完成：今天已发 {ok_n} / 未发 {no_n} / 不确定 {maybe_n}")
    for r in results:
        if r["sent_today"] is not True:
            continue
        if r["target"] in state["sent"]:
            continue
        log(f"  ! 账本没记但实际已发：{r['target']}（{r['newest_ts']}）")
    for r in results:
        if r["sent_today"] is False and r["target"] in state["sent"]:
            log(f"  ! 账本记了已发但聊天里没找到：{r['target']}（{r['newest_ts']}）")

    if fix_state:
        add = [r["target"] for r in results
               if r["sent_today"] is True and r["target"] not in state["sent"]]
        for name in add:
            state["sent"].append(name)
        if add:
            S._save_state(cfg, state)
            log(f"已补记 .state/sent.json：{add}")
        else:
            log("sent.json 无需补记")
    return 0

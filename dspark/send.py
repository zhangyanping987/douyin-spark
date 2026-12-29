"""主流程：进聊天页 → 逐个好友发一条 → 确认发出 → 截图取证 → 记账。"""

from __future__ import annotations

import json
import random
import re
import time
from datetime import datetime
from pathlib import Path

from . import browser
from . import identity
from . import notify
from . import page as P
from .config import TZ, Config

def _safe(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "_", name).strip("_")[:40] or "friend"


def _state_path(cfg: Config) -> Path:
    return cfg.data_dir / "sent.json"


def _load_state(cfg: Config) -> dict:
    p = _state_path(cfg)
    today = datetime.now(TZ).strftime("%Y-%m-%d")
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if data.get("date") == today:
                return data
        except Exception:
            pass
    return {"date": today, "sent": []}


def _save_state(cfg: Config, data: dict) -> None:
    _state_path(cfg).write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _stamp() -> tuple[str, str]:
    now = datetime.now(TZ)
    return now.strftime("%m-%d"), now.strftime("%H:%M")


def _push(cfg: Config, log, text: str, active: bool) -> None:
    """推一条通知（飞书/Webhook，由 notify_backend 决定）。没开关就静默；
    active=False（名单里一个人都没处理）且没开 always 才不推。"""
    if not cfg.notify:
        return
    if not active and not cfg.notify_always:
        log("（本次没有动作，按配置不推送通知）")
        return
    notify.configure(cfg)
    ok, msg = notify.feishu(text)
    log("📨 通知已推送" if ok else f"📨 通知推送失败：{msg}")


def _risk(page) -> str | None:
    """风控词检测（口径在 page.py 里定义一次）。"""
    return P.risk_word(page)


def _wait_editor(page, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if P.editor_text(page) is not None:
            return True
        time.sleep(0.5)
    return False


def _identities_path(cfg: Config) -> Path:
    return cfg.data_dir / "identities.json"


def _load_identities(cfg: Config) -> dict:
    return identity.load(_identities_path(cfg))


def _save_identities(cfg: Config, data: dict) -> None:
    identity.save(_identities_path(cfg), data)


def _display_name(cfg: Config, target: str) -> str:
    """名单名 → 当前昵称（按稳定身份解析过才不同，否则还是原名）。"""
    return (getattr(cfg, "resolved_names", None) or {}).get(target, target)


def _name_aliases(cfg: Config, target: str) -> list[str]:
    """找会话/火花时的候选名：解析后的当前昵称 + 名单原名（也可能是备注名）。

    改名后若好友被设了备注，会话列表显示的是备注（旧名），只认新昵称会漏人。
    """
    out = [target]
    display = _display_name(cfg, target)
    if display and display not in out:
        out.insert(0, display)
    return out


def _remember_identity(page, cfg: Config, target: str, log) -> None:
    """选中好友后记录 sec_uid/uid/title，下次改名靠它找回。写失败不影响发送。"""
    try:
        ident = P.current_identity(page)
        if not ident or not ident.get("uid"):
            return
        if not ident.get("sec_uid"):
            return                       # 没有 sec_uid 不能当稳定锚点，不记
        data = _load_identities(cfg)
        old = data.get(target) or {}
        new = {
            "sec_uid": ident.get("sec_uid"),
            "uid": str(ident.get("uid")),
            "conversation_id": ident.get("conversation_id") or "",
            "title": ident.get("title") or target,
        }
        title = new["title"]
        if title != target:
            log(f"  · 身份绑定：{target} → {title}")
            if not getattr(cfg, "resolved_names", None):
                cfg.resolved_names = {}
            cfg.resolved_names[target] = title
        if old.get("sec_uid") != new["sec_uid"] or old.get("title") != new["title"]:
            data[target] = new
            _save_identities(cfg, data)
    except Exception as exc:  # noqa: BLE001  身份记录失败不能影响发送
        log(f"  ! 记录身份失败：{type(exc).__name__}: {exc}")


def _resolve_identities(page, cfg: Config, targets: list[str], log) -> None:
    """按已验证的 sec_uid 取当前昵称；失败/没有记录就回退旧名。"""
    if not getattr(cfg, "resolved_names", None):
        cfg.resolved_names = {}
    identities = _load_identities(cfg)
    if not identities:
        return
    resolved = identity.resolve_names(
        identities, targets,
        lambda sec: P.resolve_name_by_sec(page, sec),
        log=log,
    )
    for target, name in resolved.items():
        cfg.resolved_names[target] = name


def send_one(page, target: str, cfg: Config, log, dry_run: bool = False) -> dict:
    display = _display_name(cfg, target)
    if display != target:
        log(f"→ 好友「{display}」（名单名：{target}）")
    else:
        log(f"→ 好友「{target}」")
    if not P.select_target(page, display, log=log, aliases=_name_aliases(cfg, target)):
        return {"ok": False, "reason": "会话列表里没找到该好友（昵称/备注对不上？）"}
    if not dry_run:
        _remember_identity(page, cfg, target, log)

    if not _wait_editor(page):
        return {"ok": False, "reason": "聊天输入框没就绪"}

    # ---- 官方「续火花」贴纸：点一下直接发出，不进输入框 ----
    if cfg.mode == "sticker":
        if dry_run:
            try:
                page.locator(P.SEL_EMOJI_BTN).first.click(timeout=6000)
                time.sleep(1.2)
                labels = [c.get("label") for c in (page.evaluate(P.JS_EMOJI_CELLS) or [])][:6]
                log(f"  [dry-run] 表情面板：{labels}（没有点击）")
            except Exception:
                pass
            shot = _shot(page, cfg, target, "dryrun")
            page.keyboard.press("Escape")
            return {"ok": True, "dry_run": True, "text": "续火花贴纸", "shot": str(shot)}
        ok, how = P.send_spark_sticker(
            page, expect=display, aliases=_name_aliases(cfg, target), log=log)
        if not ok:
            shot = _shot(page, cfg, target, "failed")
            return {"ok": False, "reason": how, "text": "续火花贴纸", "shot": str(shot)}
        shot = _shot(page, cfg, target, "ok")
        log(f"  ✅ 已发送官方续火花贴纸（{how}）  截图：{shot.name}")
        return {"ok": True, "text": "续火花贴纸", "shot": str(shot)}

    P.clear_editor(page)
    time.sleep(0.3)

    text = cfg.render_message()
    typed = P.type_text(page, text, log=log)
    if P.norm(typed) != P.norm(text):
        log(f"  ! 输入内容不一致：期望「{text}」实际「{typed}」")
        P.clear_editor(page)
        return {"ok": False, "reason": "输入框内容与预期不一致"}

    time.sleep(random.uniform(0.8, 2.0))  # 输完停一下再发，别像机器

    if dry_run:
        log(f"  [dry-run] 已输入「{text}」，不发送")
        shot = _shot(page, cfg, target, "dryrun")
        P.clear_editor(page)
        return {"ok": True, "dry_run": True, "text": text, "shot": str(shot)}

    P.press_send(page)                       # 先回车
    how = "enter"
    ok = P.wait_sent(page, timeout=10)
    if not ok:
        # 只有输入框里确实还留着字，才补点发送按钮；否则可能已经发出去了，不能重发
        cur = P.editor_text(page)
        if cur is None or not P.norm(cur):
            ok = True
        else:
            log("  ! 回车没生效，改点发送按钮")
            how = "button"
            try:
                page.locator(P.SEL_SEND_BTN).first.click(timeout=5000)
            except Exception:
                try:
                    page.evaluate(P.JS_CLICK_SEND)
                except Exception:
                    pass
            ok = P.wait_sent(page, timeout=10)
    if not ok:
        shot = _shot(page, cfg, target, "failed")
        return {"ok": False, "reason": "消息没确认发出（输入框未清空）", "text": text, "shot": str(shot)}

    shot = _shot(page, cfg, target, "ok")
    log(f"  ✅ 已发送「{text}」（{how}）  截图：{shot.name}")
    return {"ok": True, "text": text, "shot": str(shot)}


def _shot(page, cfg: Config, target: str, tag: str) -> Path:
    day = datetime.now(TZ).strftime("%Y-%m-%d")
    out = cfg.log_dir / day
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{_safe(target)}-{tag}.png"
    try:
        page.screenshot(path=str(path))
    except Exception:
        pass
    return path


def _login_evidence(page, cfg: Config, log, tag: str = "login-fail") -> Path | None:
    """未登录时留证据：页面状态 + 整页截图，事后能分清是误判还是真失效。

    只写本地日志目录，不点页面、不推送；失败也只记一行日志，不影响恢复/告警。
    """
    try:
        log(f"🧪 页面状态：{P.state(page)}")
    except Exception as exc:  # noqa: BLE001
        log(f"🧪 页面状态读取失败：{type(exc).__name__}: {exc}")
    now = datetime.now(TZ)
    path = cfg.log_dir / now.strftime("%Y-%m-%d") / f"{tag}-{now.strftime('%H%M%S')}.png"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(path))
    except Exception as exc:  # noqa: BLE001
        log(f"📷 证据截图失败：{type(exc).__name__}: {exc}")
        return None
    log(f"📷 证据截图：{path}")
    return path


def _write_last_run(cfg: Config, dry: bool, results: list,
                    skipped: list[tuple[str, str]]) -> None:
    """记录本次结果，供 WorkBuddy 巡检读取（plan 只读不写）。"""
    (cfg.data_dir / "last-run.json").write_text(
        json.dumps({"time": datetime.now(TZ).isoformat(timespec="seconds"),
                    "dry_run": dry, "results": results,
                    "skipped": [{"target": n, "reason": w} for n, w in skipped]},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def plan_today(cfg: Config, only: str | None = None, limit: int | None = None,
               force: bool = False) -> tuple[list[str], list[tuple[str, str]], dict]:
    """算今天要发谁、谁不发（纯逻辑，不碰浏览器，可单测）。

    返回 (todo, skipped, state)：
      todo    —— 今天要发的人
      skipped —— [(名字, 原因)]，名单里今天不会发的人；原因要能直接写进通知。
                 范围过滤（--only / max_targets 上限）也算进来，
                 否则「名单里没发出去的人」就漏了。
    """
    cap = min(limit or cfg.max_targets, cfg.max_targets, len(cfg.targets))
    picked = cfg.targets[:cap]
    skipped: list[tuple[str, str]] = [
        (t, f"超出单次上限（本次最多 {cap} 人），没排进今天")
        for t in cfg.targets[cap:]
    ]
    if only:
        skipped += [(t, f"不匹配本次 --only「{only}」") for t in picked if only not in t]
        picked = [t for t in picked if only in t]

    state = _load_state(cfg)
    if force:
        return list(picked), skipped, state
    todo: list[str] = []
    for t in picked:
        if t in state["sent"]:
            skipped.append((t, "今天已经发过（账本已记）"))
        else:
            todo.append(t)
    return todo, skipped, state


def run(cfg: Config, only: str | None = None, limit: int | None = None,
        force: bool = False, dry_run: bool | None = None, log=print,
        plan_only: bool = False) -> int:
    dry = cfg.dry_run if dry_run is None else dry_run
    if not cfg.targets:
        log("名单为空（config.json 的 targets 还没填），跳过")
        if cfg.notify_always and not dry and not plan_only:
            day, clock = _stamp()
            _push(cfg, log,
                  notify.summary(day, clock, 0) + "\n（名单为空：config.json 的 targets 还没填）",
                  active=True)
        return 0

    todo, skipped, state = plan_today(cfg, only=only, limit=limit, force=force)
    log(f"今天（{state['date']}）要发 {len(todo)} 人 {todo or ''}；跳过 {len(skipped)} 人")
    for name, why in skipped:
        log(f"  · 跳过 {name} —— {why}")
    if not todo:
        log("没有要发的人，结束")
        if not plan_only:
            _write_last_run(cfg, dry, [], skipped)
        if not dry and not plan_only:      # plan 是只读命令，任何情况下都不推飞书
            day, clock = _stamp()
            _push(cfg, log,
                  notify.summary(day, clock, 0, [], skipped, dry=False, account=cfg.label),
                  active=False)                # 纯跳过不推（除非 notify_always）
        return 0

    with browser.Session(headless=cfg.headless, profile_dir=cfg.profile_dir) as page:
        st = P.open_chat(page, cfg.nav_timeout)
        if not P.logged_in(page):
            # 唯一一处登录判定：失效时先自动恢复（Firefox cookie → 飞书二维码），
            # 恢复成功就在同一轮继续发；失败才推带原因的告警，绝不静默漏发。
            log("❌ 未登录")
            if plan_only:                        # plan 只读，任何情况下都不截图不推飞书
                return 3
            _login_evidence(page, cfg, log)      # 先留证据，方便下次定位误判/真失效
            if dry:                              # 演练模式不做真实登录/推送动作
                log("（演练模式：不尝试自动恢复）")
                return 3
            from . import login as L
            rc, why = L.restore(page, cfg, log)
            if rc != 0:
                day, clock = _stamp()
                _push(cfg, log,
                      notify.login_alert(day, clock, account=cfg.label, reason=why),
                      active=True)
                return 3
            log(f"✅ 登录已恢复（{why}），继续今天的发送")
        if not P.wait_ready(page, timeout=20):
            log("❌ 会话列表没加载出来（登录态可能已失效）")
            if not plan_only:
                _login_evidence(page, cfg, log, tag="list-not-ready")
                day, clock = _stamp()
                _push(cfg, log,
                      notify.login_alert(day, clock, account=cfg.label,
                                          reason="登录态恢复后会话列表仍未就绪"),
                      active=True)
            return 3

        # ---- 好友改名：按已记录的稳定身份解析当前昵称，再选人 ----
        _resolve_identities(page, cfg, list(todo), log)

        # ---- 选人策略：只看该续的，健康的跳过（更少动作 = 更低风控）----
        if cfg.policy == "at_risk":
            streaks = P.scan_streaks(page, log=log)
            keep: list[str] = []
            log("  火花状态判定：")
            for t in todo:
                need, why = P.needs_action(
                    P.find_streak_any(streaks, _name_aliases(cfg, t)),
                    cfg.expiring_days)
                log(f"    {'✓ 发' if need else '· 跳过'} {t} —— {why}")
                if need:
                    keep.append(t)
                else:
                    skipped.append((t, why))
            todo = keep
            if not todo:
                log("今天没有人需要续火花，结束")
                if not plan_only:
                    _write_last_run(cfg, dry, [], skipped)
                if not dry and not plan_only:   # plan 只读，不推
                    day, clock = _stamp()
                    _push(cfg, log,
                          notify.summary(day, clock, 0, [], skipped, dry=False, account=cfg.label),
                          active=False)             # 纯跳过不推（除非 notify_always）
                return 0

        if plan_only:
            log(f"[plan] 今天会发给：{todo}（未做任何操作）")
            return 0

        results = []
        for i, target in enumerate(todo, 1):
            hit = _risk(page)
            if hit:
                log(f"⛔ 页面出现「{hit}」，立即停止，今天不再发")
                results.append({"target": target, "ok": False, "reason": f"风控提示：{hit}"})
                for rest in todo[i:]:      # 后面没轮到的人也要交代，不能悄悄消失
                    skipped.append((rest, f"风控暂停（{hit}），今天没再尝试"))
                break

            log(f"[{i}/{len(todo)}]")
            try:
                res = send_one(page, target, cfg, log, dry_run=dry)
            except Exception as exc:  # noqa: BLE001
                log(f"  ! 异常：{type(exc).__name__}: {exc}")
                res = {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}
            res["target"] = target
            results.append(res)
            if res.get("ok") and not res.get("dry_run"):
                if target not in state["sent"]:      # force 重发时不重复记
                    state["sent"].append(target)
                _save_state(cfg, state)

            if i < len(todo):
                wait = 2.0 if dry else cfg.sleep_between()
                log(f"  … 等待 {wait}s")
                time.sleep(wait)

    ok_n = sum(1 for r in results if r.get("ok"))
    failed = [(r["target"], r.get("reason") or "没给出原因")
              for r in results if not r.get("ok")]
    log(f"结束：成功 {ok_n}/{len(results)}；失败 {len(failed)}；跳过 {len(skipped)}")
    for name, why in failed:
        log(f"  ✗ {name}：{why}")
    for name, why in skipped:
        log(f"  · 跳过 {name}：{why}")

    _write_last_run(cfg, dry, results, skipped)

    if dry:
        log("（演练模式，不推送飞书）")
    else:
        day, clock = _stamp()
        _push(cfg, log,
              notify.summary(day, clock, ok_n, failed, skipped, dry=False, account=cfg.label),
              active=bool(ok_n or failed))      # 有发出或失败才推；纯跳过不推
    return 0 if ok_n == len(results) else 1

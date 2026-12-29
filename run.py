#!/usr/bin/env python3
"""抖音续火花 CLI（支持多账号）。

  单账号：python run.py send --account me
  全部账号：python run.py send            # 遍历 accounts/*/，逐个跑

  python run.py login --account me        # 给某个账号扫码/短信登录
  python run.py targets --account me      # 只读：列出该账号的好友名
  python run.py check                     # 只读：各账号登录态
  python run.py plan                      # 只读：今天会发给谁
  python run.py verify                    # 只读：核对今天到底发没发
  python run.py notify                    # 推一条测试消息到通知后端
  python run.py web                       # 本地 Web 控制台（127.0.0.1:8787）
  python run.py setup                     # 零基础配置向导（问答生成 config.json）
  python run.py setup-notify              # 飞书群机器人一键配置（只需 1 个链接）
  python run.py doctor                    # 环境体检（看还缺什么）
  python run.py schedule                  # 每日定时调度（三平台通用，无需系统定时器）
  python run.py mcp                       # 启动 MCP server（供 AI Agent 调用完成配置）
"""

from __future__ import annotations

import argparse
import os
import sys
import time

from dspark import config as C
from dspark import locks
from dspark.log import Log

LOCK_BUSY_EXIT = 5           # 该账号已有任务在运行（定时任务 / 控制台）


def _targets(args) -> list[str | None]:
    """要操作的账号列表：指定了就用指定的，否则遍历 accounts/。"""
    if args.account:
        return [args.account]
    names = C.list_accounts()
    return names or [None]          # 没有 accounts/ 时回落到旧版单账号布局


def _cfg(args, account: str | None = None) -> C.Config:
    return C.load(args.config if args.config and len(_targets(args)) == 1 else None,
                  account=account)


def _run_locked(cfg: C.Config, log, fn) -> int:
    """在账号锁内执行 fn(cfg, log)；同一账号此刻有别的任务在跑就跳过并返回 5。"""
    try:
        with locks.account_lock(cfg.data_dir):
            return fn(cfg, log)
    except locks.LockBusy:
        log("⏳ 该账号已有任务在运行（定时任务或控制台），本次跳过")
        return LOCK_BUSY_EXIT


def cmd_login(args) -> int:
    from dspark import login as L

    names = _targets(args)
    if len(names) > 1:
        print("登录必须指定账号：run.py login --account <名字>")
        return 2
    cfg = _cfg(args, names[0])
    log = Log(cfg.log_dir, "login")
    print(f"账号：{cfg.label or cfg.account or '默认'}")
    try:
        return _run_locked(
            cfg, log,
            lambda c, l: L.login(c, l, display=args.show,
                                 from_firefox=not args.no_firefox,
                                 push_qr=args.push_qr),
        )
    finally:
        log.close()


def _do_check(cfg: C.Config, log) -> int:
    from dspark import browser, page as P
    with browser.Session(headless=cfg.headless, profile_dir=cfg.profile_dir) as page:
        st = P.open_chat(page, cfg.nav_timeout)
        log(f"页面状态：{st}")
        if not P.logged_in(page):
            log("❌ 未登录（run.py login --account " + str(cfg.account or "me") + "）")
            return 3
        ready = P.wait_ready(page, timeout=20)
        log(f"会话列表就绪：{ready}；会话项 {P.state(page)['items']} 个")
        log(f"名单 {len(cfg.targets)} 人")
        return 0 if ready else 4


def cmd_check(args) -> int:
    worst = 0
    for name in _targets(args):
        cfg = _cfg(args, name)
        log = Log(cfg.log_dir, "check")
        try:
            log(f"=== 账号 {cfg.label or name or '默认'} ===")
            worst = max(worst, _run_locked(cfg, log, _do_check))
        finally:
            log.close()
    return worst


def _do_targets(cfg: C.Config, log) -> int:
    """只读：列出会话列表里的好友名 + 火花状态（用来填 config.json）。"""
    from dspark import browser, page as P
    with browser.Session(headless=cfg.headless, profile_dir=cfg.profile_dir) as page:
        P.open_chat(page, cfg.nav_timeout)
        if not P.logged_in(page):
            log("❌ 未登录")
            return 3
        P.wait_ready(page, timeout=20)
        streaks = P.scan_streaks(page, log=log)
        log(f"看到 {len(streaks)} 个会话（昵称/备注以这里为准）：")
        for i, (title, st) in enumerate(streaks.items(), 1):
            tag = st.get("text") or ("没火花" if st.get("kind") == "none" else "")
            log(f"  {i:02d}. {title}  [{tag}]")
        out = cfg.log_dir / "contacts.txt"
        out.write_text("\n".join(streaks.keys()) + "\n", encoding="utf-8")
        log(f"全名单已存：{out}")
    return 0


def cmd_targets(args) -> int:
    worst = 0
    for name in _targets(args):
        cfg = _cfg(args, name)
        log = Log(cfg.log_dir, "targets")
        try:
            log(f"=== 账号 {cfg.label or name or '默认'} ===")
            worst = max(worst, _run_locked(cfg, log, _do_targets))
        finally:
            log.close()
    return worst


def cmd_notify(args) -> int:
    """推一条测试消息到当前通知后端（飞书 / Webhook），验证通知链路。"""
    from dspark import notify

    text = args.text or "🔥 抖音续火花 · 通知链路自测（收到说明配置正常）"
    ok, msg = notify.feishu(text)
    print(("✅ 已推送：" if ok else "❌ 推送失败：") + msg)
    return 0 if ok else 1


def cmd_web(args) -> int:
    """启动本地 Web 控制台（默认只监听 127.0.0.1）。"""
    from dspark import web as W

    token = args.token or os.environ.get("DSPARK_WEB_TOKEN", "")
    app = W.WebApp(token=token)
    return W.serve(app, host=args.host, port=args.port)


def cmd_setup(args) -> int:
    """零基础配置向导：问答生成 config.json，不用手写 JSON。"""
    from dspark import setup

    if getattr(args, "yes", False) or not sys.stdin.isatty():
        # 非交互（Agent / 管道）：全部用推荐默认值，不阻塞等待输入
        dest = setup.noninteractive_setup(root=C.ROOT, overwrite=args.force)
        print(f"✅ 已用默认配置生成：{dest}")
        print(setup.next_steps("me", C.ROOT))
        return 0
    setup.interactive_setup(root=C.ROOT, overwrite=args.force)
    return 0


def cmd_setup_notify(args) -> int:
    """飞书群机器人一键配置。"""
    from dspark import setup

    res = setup.setup_notify_flow()
    return 0 if res.get("ok") else 1


def cmd_mcp(args) -> int:
    """启动 MCP server（stdio JSON-RPC，供 AI Agent 调用完成配置）。"""
    from dspark import mcp_server

    return mcp_server.serve()


def cmd_doctor(args) -> int:
    """环境体检：一眼看清 Python / 依赖 / 浏览器 / 账号是否就绪。"""
    from dspark import setup

    env = setup.check_env(C.ROOT)
    print("=" * 52)
    print("  环境体检")
    print("=" * 52)
    print(f"Python         : {env['python']}  " + ("✅" if env["python_ok"] else "❌ 需要 ≥3.10"))
    print(f"虚拟环境(.venv): " + ("✅ 已安装" if env["venv_ok"] else "❌ 未安装"))
    print(f"playwright     : " + (f"✅ {env['playwright_version']}" if env["playwright_ok"] else "❌ 未安装"))
    print(f"Chromium       : " + ("✅ 已安装" if env["browser_ok"] else "❌ 未安装"))
    print(f"已配置账号     : " + ("、".join(env["accounts"]) if env["accounts"] else "（还没有）"))
    print("-" * 52)
    if not env["python_ok"]:
        print("➡️  请先安装 Python 3.10 或更高版本（见 docs/QUICKSTART.md）")
        return 1
    if not env["ready"]:
        print("➡️  运行 python start.py（或 bash bootstrap.sh）安装依赖，再回来跑 python run.py doctor")
        return 1
    if not env["accounts"]:
        print("➡️  运行 python run.py setup 做一次配置，或直接打开网页控制台：python run.py web")
        return 1
    print("✅ 一切就绪！运行 python run.py web 打开控制台即可开始。")
    return 0


def cmd_schedule(args) -> int:
    """跨平台每日定时调度（纯 Python，常驻前台，Ctrl+C 停止）。"""
    from dspark import schedule

    try:
        schedule.parse_at(args.at)
    except ValueError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 2
    if args.once:
        return schedule.run_once(account=args.account, dry_run=bool(args.dry_run))
    return schedule.loop(
        at=args.at, jitter=args.jitter,
        account=args.account, dry_run=bool(args.dry_run),
    )


def _run_each(args, fn, tag: str) -> int:
    worst = 0
    for name in _targets(args):
        cfg = _cfg(args, name)
        log = Log(cfg.log_dir, tag)
        try:
            log(f"=== 账号 {cfg.label or name or '默认'} ===")
            worst = max(worst, _run_locked(cfg, log, fn))
        finally:
            log.close()
        if name:
            time.sleep(5)          # 账号之间歇一下，别让两个号同一秒动作
    return worst


def cmd_plan(args) -> int:
    """只读：打印今天会发给谁、为什么（不发送、不输入）。"""
    from dspark import send as S

    return _run_each(
        args,
        lambda cfg, log: S.run(cfg, only=args.only, limit=args.limit,
                               force=args.force, log=log, plan_only=True),
        "plan",
    )


def cmd_send(args) -> int:
    from dspark import send as S

    return _run_each(
        args,
        lambda cfg, log: S.run(cfg, only=args.only, limit=args.limit,
                               force=args.force, dry_run=args.dry_run, log=log),
        "send",
    )


def cmd_verify(args) -> int:
    """只读：核对今天到底发没发（看聊天记录，不看账本）；--fix-state 顺手补账本。"""
    from dspark import verify as V

    return _run_each(
        args,
        lambda cfg, log: V.run(cfg, only=args.only, fix_state=args.fix_state, log=log),
        "verify",
    )


def main(argv=None) -> int:
    # -a/-c 放在公共父解析器里，子命令前后都能写（SUPPRESS 防止子命令把主解析器的值覆盖成 None）
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-a", "--account", default=argparse.SUPPRESS,
                        help="账号名（accounts/<名字>/），不传=全部")
    common.add_argument("-c", "--config", default=argparse.SUPPRESS,
                        help="配置文件路径（覆盖默认）")

    ap = argparse.ArgumentParser(description="抖音续火花", parents=[common])
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp_l = sub.add_parser("login", parents=[common], help="扫码登录")
    sp_l.add_argument("--show", nargs="?", const=":1", default=None,
                      help="在你桌面上开可见窗口扫码（默认 DISPLAY=:1）")
    sp_l.add_argument("--no-cookie", "--no-firefox", dest="no_firefox", action="store_true",
                      help="跳过本机浏览器 cookie 加速，直接扫码（扫码对任何浏览器都通用）")
    grp = sp_l.add_mutually_exclusive_group()
    grp.add_argument("--push-qr", dest="push_qr", action="store_true", default=None,
                     help="把二维码推到通知后端（默认：无头且开了 notify 时自动推；图片仅 feishu 后端支持）")
    grp.add_argument("--no-push-qr", dest="push_qr", action="store_false",
                     help="不推二维码，只在本地窗口/日志里看")
    sp_l.set_defaults(func=cmd_login)

    sub.add_parser("check", parents=[common], help="检查登录态").set_defaults(func=cmd_check)
    sub.add_parser("targets", parents=[common], help="列出好友名").set_defaults(func=cmd_targets)

    nn = sub.add_parser("notify", parents=[common],
                        help="推一条测试消息到通知后端（飞书 / Webhook）")
    nn.add_argument("text", nargs="?", default=None, help="要推的内容，默认是自测文案")
    nn.set_defaults(func=cmd_notify)

    wp = sub.add_parser("web", parents=[common],
                        help="本地 Web 控制台（Apple 风格 UI，默认 127.0.0.1:8787）")
    wp.add_argument("--host", default="127.0.0.1",
                    help="监听地址（默认只监听本机回环；改成非回环地址等于把账号权限暴露到网络）")
    wp.add_argument("--port", type=int, default=8787, help="端口（默认 8787；0=自动挑一个空闲端口）")
    wp.add_argument("--token", default=None,
                    help="访问令牌；设置后 /api/* 需要 Bearer token（也可用环境变量 DSPARK_WEB_TOKEN）")
    wp.set_defaults(func=cmd_web)

    stp = sub.add_parser("setup", parents=[common],
                         help="零基础配置向导（问答生成 config.json，不用手写）")
    stp.add_argument("--force", action="store_true", help="覆盖已有配置文件")
    stp.add_argument("--yes", action="store_true",
                     help="不问答，直接用推荐默认值生成配置（Agent/自动化用）")
    stp.set_defaults(func=cmd_setup)

    sub.add_parser("setup-notify", parents=[common],
                   help="飞书群机器人一键配置（只需 1 个链接，所有账号通用）"
                   ).set_defaults(func=cmd_setup_notify)

    sub.add_parser("doctor", parents=[common],
                   help="环境体检（检查 Python / 依赖 / 浏览器 / 账号）").set_defaults(func=cmd_doctor)

    sch = sub.add_parser("schedule", parents=[common],
                         help="每日定时调度（三平台通用，无需系统定时器）")
    sch.add_argument("--at", default="08:30", help="每天触发时间 HH:MM（默认 08:30）")
    sch.add_argument("--jitter", type=int, default=25,
                     help="随机错峰分钟上限（默认 25，降低风控；设 0 表示准点）")
    sch.add_argument("--once", action="store_true", help="立即执行一次 send 后退出（不常驻）")
    sch.add_argument("--dry-run", dest="dry_run", action="store_true", default=None,
                     help="配合 --once 演练，不真发")
    sch.set_defaults(func=cmd_schedule)

    sub.add_parser("mcp", parents=[common],
                   help="启动 MCP server（stdio，供 AI Agent 调用完成配置）"
                   ).set_defaults(func=cmd_mcp)

    pp = sub.add_parser("plan", parents=[common], help="只读：今天会发给谁")
    pp.add_argument("--only", default=None)
    pp.add_argument("--limit", type=int, default=None)
    pp.add_argument("--force", action="store_true", help="忽略今天已发的记录")
    pp.set_defaults(func=cmd_plan)

    sp = sub.add_parser("send", parents=[common], help="发送消息")
    sp.add_argument("--only", default=None, help="只发给名字包含该关键字的人")
    sp.add_argument("--limit", type=int, default=None, help="最多发几个人")
    sp.add_argument("--force", action="store_true", help="忽略今天已发过的记录")
    sp.add_argument("--dry-run", dest="dry_run", action="store_true", default=None,
                    help="演示：不发送")
    sp.set_defaults(func=cmd_send)

    vp = sub.add_parser("verify", parents=[common],
                        help="只读：核对聊天记录里今天到底发没发")
    vp.add_argument("--only", default=None, help="只核对名字包含该关键字的人")
    vp.add_argument("--fix-state", dest="fix_state", action="store_true",
                    help="把核对到「今天已发」但账本没记的人补进 .state/sent.json")
    vp.set_defaults(func=cmd_verify)

    args = ap.parse_args(argv)
    args.account = getattr(args, "account", None)
    args.config = getattr(args, "config", None)
    try:
        return args.func(args)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"[FATAL] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

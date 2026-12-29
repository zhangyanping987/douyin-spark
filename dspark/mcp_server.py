"""内置 MCP server（stdio JSON-RPC 2.0，纯标准库，零外部依赖）。

让支持 MCP 的 AI Agent 直接完成 douyin-spark 的配置，无需用户手动填 JSON
或记命令。启动：python run.py mcp（在 MCP 客户端里配置为该命令）。

安全边界：
- 只暴露「配置类」工具：环境体检、飞书/通知配置、账号与名单、测试通知、配置指引。
- 不暴露任意文件读写、登录态、发送真实消息等高危操作。
- 账号名白名单 [A-Za-z0-9_-]，Webhook 链接必须 https://，不打印任何凭据。
- 所有 stdout 只输出 JSON-RPC 消息；诊断信息一律走 stderr。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from . import __version__
from . import config as C
from . import env as E
from . import notify as N
from . import notify_feishu as F
from . import notify_webhook as W
from . import setup

ROOT = Path(__file__).resolve().parent.parent
PROTOCOL_VERSION = "2024-11-05"
NAME_RE = re.compile(r"[A-Za-z0-9_-]{1,32}")

TOOLS: list[dict] = [
    {
        "name": "get_status",
        "description": "查看运行环境（Python/依赖/浏览器）、已配置账号、通知后端状态；用于排查配置问题。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_feishu_bot_guide",
        "description": "获取飞书群机器人配置指引（只需 1 个 Webhook 链接，约 1 分钟，无需自建应用与权限）。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "setup_feishu_bot",
        "description": "一键配置飞书群机器人通知：把 Webhook 链接写入全局配置，所有账号通用，并发送一条测试消息验证。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "webhook_url": {"type": "string", "description": "飞书群自定义机器人的 Webhook 地址（https://open.feishu.cn/open-apis/bot/v2/hook/...）"},
                "account": {"type": "string", "description": "可选：同时打开该账号的通知开关（账号名，如 me）"},
                "send_test": {"type": "boolean", "description": "是否发一条测试消息确认接通，默认 true"},
            },
            "required": ["webhook_url"],
        },
    },
    {
        "name": "configure_notify",
        "description": "配置通知后端。backend 可选 none / auto / feishu_bot / feishu / webhook；backend=feishu_bot 时必填 webhook_url。account 省略则写入全局（对所有账号生效）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "backend": {"type": "string", "enum": ["none", "auto", "feishu_bot", "feishu", "webhook"]},
                "webhook_url": {"type": "string", "description": "飞书群机器人或通用 Webhook 地址"},
                "notify": {"type": "boolean", "description": "是否开启运行结果通知"},
                "account": {"type": "string", "description": "可选：只作用于该账号；省略则写入全局配置"},
            },
            "required": ["backend"],
        },
    },
    {
        "name": "test_notify",
        "description": "向当前通知后端发一条测试消息，验证配置是否接通。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "测试文案，默认自测文案"},
                "account": {"type": "string", "description": "可选：用该账号的通知配置测试"},
            },
        },
    },
    {
        "name": "list_accounts",
        "description": "列出所有已配置的抖音账号及其名单人数、通知开关。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "create_account",
        "description": "创建一个新账号配置（登录态需之后扫码获得）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "账号名，英文/数字，如 alt"},
                "label": {"type": "string", "description": "中文备注名，如 备用账号"},
                "targets": {"type": "array", "items": {"type": "string"}, "description": "好友名单"},
                "mode": {"type": "string", "enum": ["sticker", "text"], "description": "贴纸或文字，默认 sticker"},
                "policy": {"type": "string", "enum": ["at_risk", "all"], "description": "默认 at_risk"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "set_targets",
        "description": "设置某个账号的好友名单（会覆盖原名单，其它配置不变）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "account": {"type": "string", "description": "账号名，如 me"},
                "targets": {"type": "array", "items": {"type": "string"}, "description": "好友名单"},
            },
            "required": ["account", "targets"],
        },
    },
    {
        "name": "configure_account",
        "description": "修改某账号的安全配置项（模式、策略、通知开关、单次上限、间隔等），不动名单与风控底线。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "account": {"type": "string", "description": "账号名"},
                "options": {
                    "type": "object",
                    "description": "要修改的 options 字段，如 mode/policy/notify/notify_backend/webhook_url/max_targets/delay_sec",
                },
            },
            "required": ["account", "options"],
        },
    },
]

_ALLOWED_OPTS = {
    "mode": lambda v: v if v in ("sticker", "text") else _bad("mode 只能 sticker/text"),
    "policy": lambda v: v if v in ("at_risk", "all") else _bad("policy 只能 at_risk/all"),
    "notify": lambda v: bool(v),
    "notify_always": lambda v: bool(v),
    "notify_backend": lambda v: v if v in ("auto", "feishu", "webhook", "none") else _bad("backend 不合法"),
    "webhook_url": lambda v: str(v) if not str(v) or str(v).startswith("https://") else _bad("webhook_url 需 https://"),
    "max_targets": lambda v: int(v) if 1 <= int(v) <= 200 else _bad("max_targets 超出范围"),
    "delay_sec": lambda v: list(v) if isinstance(v, list) and len(v) == 2 and 0 <= float(v[0]) <= float(v[1]) else _bad("delay_sec 不合法"),
}


def _bad(msg: str):
    raise ValueError(msg)


def _account_path(name: str, root: Path = ROOT) -> Path:
    if not NAME_RE.fullmatch(name or ""):
        raise ValueError("账号名只能用英文/数字/下划线/短横线，且不超过 32 字符")
    return root / "accounts" / name / "config.json"


def _read_raw(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_raw(path: Path, raw: dict) -> None:
    setup.write_config(path, raw, overwrite=True)


def _status() -> dict:
    env = setup.check_env(ROOT)
    N.configure(None)
    return {
        "platform": E.platform_name(),
        "version": __version__,
        "python": env["python"],
        "python_ok": env["python_ok"],
        "ready": env["ready"],
        "accounts": env["accounts"],
        "notify": {
            "backend": N._resolved_backend(),
            "feishu_app_configured": F.configured(),
            "feishu_bot_or_webhook_configured": bool(W.resolve_url()),
            "config_file": str(W.CONFIG_PATH),
        },
        "next_step": (
            "运行 python run.py setup-notify 或调用 setup_feishu_bot 配好飞书群机器人"
            if not env["ready"] or not W.resolve_url() and not F.configured()
            else "运行 python run.py web 打开控制台，或 python run.py login 扫码登录"
        ),
    }


def handle_call(name: str, arguments: dict | None = None, root: Path = ROOT) -> dict:
    """执行一个工具，返回 MCP 的 tool result 结构（纯函数，便于测试）。"""
    args = arguments or {}
    try:
        if name == "get_status":
            data = _status()
        elif name == "get_feishu_bot_guide":
            data = {"guide": setup.FEISHU_BOT_GUIDE}
        elif name == "setup_feishu_bot":
            data = setup.configure_feishu_bot(
                args.get("webhook_url", ""),
                account=args.get("account"),
                root=root,
                send_test=bool(args.get("send_test", True)),
            )
        elif name == "configure_notify":
            backend = args.get("backend", "auto")
            if backend not in ("none", "auto", "feishu_bot", "feishu", "webhook"):
                raise ValueError("backend 不合法")
            url = str(args.get("webhook_url") or "")
            if backend == "feishu_bot":
                res = setup.configure_feishu_bot(url, account=args.get("account"), root=root,
                                                 send_test=False)
                if not res["ok"]:
                    raise ValueError(res.get("error", "配置失败"))
                data = res
            elif args.get("account"):
                p = _account_path(args["account"], root)
                if not p.exists():
                    raise ValueError(f"账号不存在：{args['account']}")
                raw = _read_raw(p)
                opts = raw.setdefault("options", {})
                opts["notify_backend"] = "auto" if backend == "feishu_bot" else backend
                if "notify" in args:
                    opts["notify"] = bool(args["notify"])
                if url:
                    if not url.startswith("https://"):
                        raise ValueError("webhook_url 需 https://")
                    opts["webhook_url"] = url
                _write_raw(p, raw)
                data = {"ok": True, "account": args["account"], "options": opts}
            else:
                # 写入全局 notify.json（webhook），backend 由 config 模板/账号控制
                cfg = W._load_config()
                if url:
                    if not url.startswith("https://"):
                        raise ValueError("webhook_url 需 https://")
                    cfg["webhook"] = url
                if backend == "none":
                    cfg["disabled"] = True
                else:
                    cfg.pop("disabled", None)
                W.CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
                W.CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
                data = {"ok": True, "config_path": str(W.CONFIG_PATH), "backend": backend,
                        "note": "全局 webhook 已保存；如需关闭通知请在账号 options 设 notify=false 或 notify_backend=none"}
        elif name == "test_notify":
            N.configure(None)
            ok, msg = N.feishu(str(args.get("text") or "🔥 抖音续火花 · MCP 通知自测"))
            data = {"ok": ok, "message": msg}
        elif name == "list_accounts":
            acc_dir = Path(root) / "accounts"
            items = []
            if acc_dir.exists():
                for d in sorted(acc_dir.iterdir()):
                    p = d / "config.json"
                    if d.is_dir() and p.exists():
                        try:
                            raw = _read_raw(p)
                            opts = raw.get("options") or {}
                            items.append({
                                "name": d.name,
                                "label": raw.get("label", ""),
                                "targets": raw.get("targets", []),
                                "notify": bool(opts.get("notify", False)),
                                "notify_backend": opts.get("notify_backend", "auto"),
                            })
                        except (OSError, ValueError):
                            items.append({"name": d.name, "error": "配置损坏"})
            data = {"accounts": items}
        elif name == "create_account":
            nm = args.get("name", "")
            p = _account_path(nm, root)
            raw = setup.build_config({
                "label": args.get("label") or nm,
                "targets": args.get("targets") or [],
                "mode": args.get("mode") or "sticker",
                "policy": args.get("policy") or "at_risk",
                "notify_backend": "auto",
            })
            if p.exists():
                raise ValueError(f"账号已存在：{nm}")
            setup.write_config(p, raw)
            data = {"ok": True, "name": nm, "config_path": str(p),
                    "next_step": f"运行 python run.py login --account {nm} 扫码登录"}
        elif name == "set_targets":
            p = _account_path(args.get("account", ""), root)
            if not p.exists():
                raise ValueError("账号不存在")
            targets = args.get("targets") or []
            if not isinstance(targets, list) or not all(isinstance(t, str) for t in targets):
                raise ValueError("targets 必须是字符串数组")
            raw = _read_raw(p)
            raw["targets"] = [t.strip() for t in targets if t.strip()]
            setup.write_config(p, raw, overwrite=True)
            data = {"ok": True, "account": args["account"], "targets": raw["targets"]}
        elif name == "configure_account":
            p = _account_path(args.get("account", ""), root)
            if not p.exists():
                raise ValueError("账号不存在")
            opts_in = args.get("options") or {}
            if not isinstance(opts_in, dict):
                raise ValueError("options 必须是对象")
            raw = _read_raw(p)
            opts = raw.setdefault("options", {})
            for k, v in opts_in.items():
                if k not in _ALLOWED_OPTS:
                    raise ValueError(f"不允许修改的字段：{k}")
                opts[k] = _ALLOWED_OPTS[k](v)
            setup.write_config(p, raw, overwrite=True)
            data = {"ok": True, "account": args["account"], "options": opts}
        else:
            return {"content": [{"type": "text", "text": f"未知工具：{name}"}], "isError": True}
        return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                "isError": bool(data.get("ok") is False) and name != "get_status"}
    except Exception as exc:  # noqa: BLE001
        return {"content": [{"type": "text", "text": f"错误：{type(exc).__name__}: {exc}"}],
                "isError": True}


def handle_message(msg: dict, root: Path = ROOT) -> dict | None:
    """处理一条 JSON-RPC 消息，返回响应 dict（通知类消息返回 None）。"""
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": mid,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "douyin-spark", "version": __version__},
            },
        }
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = msg.get("params") or {}
        result = handle_call(params.get("name", ""), params.get("arguments") or {}, root=root)
        return {"jsonrpc": "2.0", "id": mid, "result": result}
    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid,
            "error": {"code": -32601, "message": f"Method not found: {method}"}}


def serve() -> int:
    """stdio 主循环：逐行读 JSON-RPC，逐行写响应。"""
    print(f"douyin-spark MCP v{__version__} ready on stdio", file=sys.stderr)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            out = {"jsonrpc": "2.0", "id": None,
                   "error": {"code": -32700, "message": "Parse error"}}
            print(json.dumps(out, ensure_ascii=False), flush=True)
            continue
        if isinstance(msg, list):
            for m in msg:
                res = handle_message(m)
                if res is not None:
                    print(json.dumps(res, ensure_ascii=False), flush=True)
        else:
            res = handle_message(msg)
            if res is not None:
                print(json.dumps(res, ensure_ascii=False), flush=True)
    return 0

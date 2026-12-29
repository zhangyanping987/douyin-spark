"""零基础配置向导：不用手写 JSON，一步步问答生成 config.json。

核心逻辑（parse_targets / build_config / write_config）都是纯函数，
交互层 interactive_setup 只负责问答与打印，方便离线测试。
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

from . import config as C
from . import env as E
from . import notify as N
from . import notify_webhook as W

ROOT = Path(__file__).resolve().parent.parent


def parse_targets(text: str) -> list[str]:
    """把用户输入的名单解析成去重、保序的列表。

    支持换行、中英文逗号、顿号、分号分隔；忽略空格与空行。
    """
    parts = re.split(r"[\r\n,，、;；]+", text or "")
    out: list[str] = []
    seen: set[str] = set()
    for p in parts:
        name = re.sub(r"\s+", "", p).strip()
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out


def build_config(answers: dict) -> dict:
    """把问答结果组装成 config.json 内容，并做一次完整校验。

    answers 支持：
      label / targets(list 或 str) / mode / messages / policy /
      notify_backend / webhook_url / max_targets / delay_sec /
      notify / notify_always / headless
    """
    raw = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    raw.pop("_comment", None)

    targets = answers.get("targets")
    if isinstance(targets, str):
        targets = parse_targets(targets)
    raw["targets"] = list(targets) if targets is not None else []

    label = str(answers.get("label") or "").strip()
    if label:
        raw["label"] = label

    opts = raw["options"]
    mode = str(answers.get("mode") or "sticker").strip()
    if mode == "text":
        msgs = answers.get("messages")
        if isinstance(msgs, str):
            msgs = [m.strip() for m in re.split(r"[\r\n]+", msgs) if m.strip()]
        raw["messages"] = list(msgs) if msgs else list(C.DEFAULT_MESSAGES)
    opts["mode"] = mode

    policy = str(answers.get("policy") or "at_risk").strip()
    opts["policy"] = policy

    backend = str(answers.get("notify_backend") or "none").strip()
    opts["notify_backend"] = backend
    opts["notify"] = bool(answers.get("notify", backend != "none"))
    if backend == "webhook":
        opts["webhook_url"] = str(answers.get("webhook_url") or "").strip()

    if "max_targets" in answers and answers["max_targets"] is not None:
        opts["max_targets"] = int(answers["max_targets"])
    if "delay_sec" in answers and answers["delay_sec"]:
        opts["delay_sec"] = list(answers["delay_sec"])
    if "headless" in answers and answers["headless"] is not None:
        opts["headless"] = bool(answers["headless"])
    if "notify_always" in answers and answers["notify_always"] is not None:
        opts["notify_always"] = bool(answers["notify_always"])

    # 用项目自己的校验器兜底，保证生成的文件一定能被 load() 读回
    cfg = C.Config(
        targets=raw["targets"],
        messages=raw.get("messages") or list(C.DEFAULT_MESSAGES),
        max_targets=int(opts["max_targets"]),
        min_delay=float(opts["delay_sec"][0]),
        max_delay=float(opts["delay_sec"][1]),
        headless=bool(opts["headless"]),
        login_timeout=int(opts["login_timeout"]),
        nav_timeout=int(opts["nav_timeout"]),
        dry_run=bool(raw["dry_run"]),
        mode=opts["mode"],
        policy=opts["policy"],
        expiring_days=int(opts["expiring_days"]),
        notify=bool(opts["notify"]),
        notify_always=bool(opts["notify_always"]),
        notify_backend=opts["notify_backend"],
        webhook_url=str(opts["webhook_url"]),
        label=label,
    )
    cfg.validate()
    return raw


def write_config(path: Path, raw: dict, overwrite: bool = False) -> bool:
    """原子写入 config.json；默认不覆盖已有文件，返回是否写入。"""
    path = Path(path)
    if path.exists() and not overwrite:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".cfg-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(raw, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return True


def check_env(root: Path = ROOT) -> dict:
    """环境体检：给零基础用户一眼看清还缺什么。"""
    root = Path(root)
    py = sys.version_info
    venv_py = E.venv_python(root)
    has_venv = venv_py.exists()
    playwright_ok = False
    browser_ok = False
    pw_version = ""
    if has_venv:
        try:
            import subprocess
            out = subprocess.run(
                [str(venv_py), "-c",
                 "import importlib.metadata as m;print(m.version('playwright'))"],
                capture_output=True, text=True, timeout=10,
            )
            if out.returncode == 0:
                playwright_ok = True
                pw_version = out.stdout.strip()
        except Exception:  # noqa: BLE001
            pass
        try:
            env = E.env_for_browsers(root)
            probe = subprocess.run(
                [str(venv_py), "-c",
                 "from playwright.sync_api import sync_playwright;"
                 "p=sync_playwright().start();"
                 "print(p.chromium.executable_path);p.stop()"],
                capture_output=True, text=True, timeout=15, env=env,
            )
            browser_ok = probe.returncode == 0 and Path(probe.stdout.strip()).exists()
        except Exception:  # noqa: BLE001
            pass
    return {
        "python": f"{py.major}.{py.minor}.{py.micro}",
        "python_ok": py >= (3, 10),
        "venv_ok": has_venv,
        "playwright_ok": playwright_ok,
        "playwright_version": pw_version,
        "browser_ok": browser_ok,
        "ready": has_venv and playwright_ok and browser_ok,
        "accounts": sorted(d.name for d in (root / "accounts").iterdir()
                          if d.is_dir() and (d / "config.json").exists())
        if (root / "accounts").exists() else [],
    }


def next_steps(account: str | None, root: Path = ROOT) -> str:
    """生成配置后给用户的下一步指引（按推荐顺序，跨平台）。"""
    acc = f" --account {account}" if account else ""
    py = E.python_cmd(root)
    return "\n".join([
        "",
        "✅ 配置已就绪！接下来按顺序做 4 步：",
        "",
        "  1) 打开网页控制台（推荐，后面都在界面里点）：python start.py",
        "     然后用浏览器打开 http://127.0.0.1:8787",
        f"  2) 扫码登录抖音：{py} run.py login{acc}",
        f"  3) 看看好友在页面里叫什么、核对名单：{py} run.py targets{acc}",
        f"  4) 只读预演 + 演练（不真发）：{py} run.py plan{acc}  →  {py} run.py send --dry-run{acc}",
        f"     确认无误后再正式发：{py} run.py send{acc}",
        "",
        "  想让它每天自动跑：run.py schedule（三平台通用，详见 docs/QUICKSTART.md）",
        "",
    ])


def _ask(prompt: str, default: str, input_fn, print_fn) -> str:
    print_fn(f"{prompt}（直接回车用默认：{default}）")
    try:
        val = input_fn().strip()
    except (EOFError, KeyboardInterrupt):
        return default
    return val or default


def interactive_setup(root: Path = ROOT, input_fn=input, print_fn=print,
                      overwrite: bool = False) -> Path:
    """交互式配置向导。返回生成的 config.json 路径。"""
    root = Path(root)
    print_fn("=" * 52)
    print_fn("  抖音续火花 · 零基础配置向导")
    print_fn("=" * 52)

    env = check_env(root)
    print_fn(f"Python {env['python']}：" + ("✅ 符合 ≥3.10" if env["python_ok"] else "❌ 需要 3.10 或更高"))
    print_fn("运行环境：" + ("✅ 已安装" if env["ready"] else "⚠️ 还没装好，先运行 bash bootstrap.sh"))
    if not env["ready"]:
        print_fn("  装好后再回来跑本向导；也可以先配置，稍后再装。")
        print_fn("")

    name = _ask("第 1 步：给这个抖音号起个名字（英文/数字，如 me）", "me", input_fn, print_fn)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        print_fn("❌ 名字只能用英文字母、数字、下划线或短横线，已改用 me")
        name = "me"
    label = _ask("第 2 步：给它起个好记的中文名（通知里显示）", "主账号", input_fn, print_fn)

    print_fn("第 3 步：要续火花的好友名单（一行一个，或用逗号隔开；可先留空）")
    print_fn("  提示：写抖音里显示的名字或你给的备注，不知道的话可以先留空，登录后用 targets 命令查看")
    try:
        raw_targets = input_fn()
    except (EOFError, KeyboardInterrupt):
        raw_targets = ""
    targets = parse_targets(raw_targets)
    print_fn(f"  已录入 {len(targets)} 位：" + ("、".join(targets) if targets else "（暂时留空）"))

    mode = _ask("第 4 步：发什么？1=官方续火花贴纸（推荐） / 2=自己写的话术", "1", input_fn, print_fn)
    answers = {"label": label, "targets": targets, "mode": "sticker" if mode != "2" else "text"}
    if answers["mode"] == "text":
        print_fn("  输入话术（一行一条，可用 {greet} 代表早/中午好/晚上好）：")
        try:
            msgs = input_fn()
        except (EOFError, KeyboardInterrupt):
            msgs = ""
        if msgs.strip():
            answers["messages"] = [m.strip() for m in re.split(r"[\r\n]+", msgs) if m.strip()]

    policy = _ask("第 5 步：发给哪些人？1=只发快断的（推荐，省动作） / 2=名单里全发", "1", input_fn, print_fn)
    answers["policy"] = "at_risk" if policy != "2" else "all"

    backend = _ask(
        "第 6 步：要不要运行通知？1=不要（推荐新手） / 2=飞书群机器人（只需 1 个链接） / "
        "3=飞书自建应用（可推二维码图片） / 4=通用 Webhook / 5=自动",
        "1", input_fn, print_fn,
    )
    mapping = {"1": "none", "2": "auto", "3": "feishu", "4": "webhook", "5": "auto"}
    answers["notify_backend"] = mapping.get(backend.strip(), "none")
    if backend.strip() == "2":
        # 飞书群机器人：只要一个链接，写入全局 notify.json，所有账号通用
        print_fn("  飞书群 → 设置 → 群机器人 → 添加自定义机器人 → 复制 Webhook 链接")
        try:
            url = input_fn().strip()
        except (EOFError, KeyboardInterrupt):
            url = ""
        if url:
            res = configure_feishu_bot(url, account=None, root=root, send_test=False)
            if res["ok"]:
                print_fn(f"  ✅ 飞书群机器人已配置（{res['config_path']}），所有账号通用")
            else:
                print_fn(f"  ⚠️ 链接保存失败：{res.get('error')}")
        answers["notify"] = True
    elif answers["notify_backend"] == "webhook":
        try:
            answers["webhook_url"] = input_fn().strip()
        except (EOFError, KeyboardInterrupt):
            answers["webhook_url"] = ""
    if answers["notify_backend"] in ("feishu", "auto") and backend.strip() != "2":
        print_fn("  飞书自建应用凭据请设 FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_CHAT_ID")
        print_fn("  或写进 ~/.config/douyin-spark/notify.json（详见 docs/QUICKSTART.md）")

    raw = build_config(answers)
    # 统一放 accounts/<名字>/，单号多号一致，以后加第二个号不用搬家
    dest = root / "accounts" / name / "config.json"
    ok = write_config(dest, raw, overwrite=overwrite)
    if not ok:
        print_fn(f"⚠️ 已有配置文件，未覆盖：{dest}")
        print_fn("  想重配请加 --force，或直接去网页控制台改。")
        return dest
    print_fn(f"✅ 已生成：{dest}")
    print_fn(next_steps(name, root))
    return dest


def noninteractive_setup(root: Path = ROOT, overwrite: bool = False) -> Path:
    """无人值守配置：用推荐默认值生成 accounts/me/config.json（Agent / 管道场景）。"""
    raw = build_config({
        "label": "主账号",
        "targets": [],
        "mode": "sticker",
        "policy": "at_risk",
        "notify_backend": "none",
    })
    dest = Path(root) / "accounts" / "me" / "config.json"
    write_config(dest, raw, overwrite=overwrite)
    return dest


def configure_feishu_bot(webhook_url: str, account: str | None = None,
                         root: Path = ROOT, send_test: bool = True) -> dict:
    """一键配置飞书群机器人（供向导 / CLI / MCP 共用）。

    只把链接写进全局 ~/.config/douyin-spark/notify.json 的 webhook 字段，
    所有账号自动生效（notify_backend=auto 会自动识别），不用改每个账号的 config.json。
    若指定了 account，还会把该账号 options.notify 设为 true、notify_backend 设为 auto。
    返回 {"ok": bool, "config_path": str, "test": (bool, str) | None, ...}。
    """
    url = (webhook_url or "").strip()
    if not url.startswith("https://"):
        return {"ok": False, "error": "Webhook 链接需以 https:// 开头"}
    if not W.is_feishu_bot(url):
        return {"ok": False, "error": "这不是飞书群机器人链接（应包含 open.feishu.cn/open-apis/bot/v2/hook/）"}

    path = W.CONFIG_PATH
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = W._load_config()
        data["webhook"] = url
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        return {"ok": False, "error": f"写入配置失败：{exc}"}

    # 可选：打开某个账号的 notify 开关（不改名单/风控其它字段）
    if account:
        cfg_path = Path(root) / "accounts" / account / "config.json"
        if cfg_path.exists():
            try:
                raw = json.loads(cfg_path.read_text(encoding="utf-8"))
                opts = raw.setdefault("options", {})
                opts["notify"] = True
                opts["notify_backend"] = "auto"
                write_config(cfg_path, raw, overwrite=True)
            except (OSError, ValueError) as exc:
                return {"ok": False, "error": f"账号配置更新失败：{exc}", "config_path": str(path)}

    res = {"ok": True, "config_path": str(path), "feishu_bot": True, "test": None}
    if send_test:
        N.configure(None)  # 恢复 auto，让全局 webhook 生效
        res["test"] = N.feishu("🔥 抖音续火花 · 飞书群机器人配置成功（收到这条说明已接通）")
        res["ok"] = bool(res["test"][0])
    return res


FEISHU_BOT_GUIDE = """飞书群机器人配置（只需 1 个链接，约 1 分钟）：

1) 在飞书里打开一个群 → 右上角「设置」→「群机器人」→「添加机器人」→「自定义机器人」
2) 取个名字（如「续火花」），复制生成的 Webhook 地址
   （形如 https://open.feishu.cn/open-apis/bot/v2/hook/xxxxxxxx）
3) 粘贴给我，或运行：python run.py setup-notify
   也可以直接对支持 MCP 的 Agent 说「帮我配飞书」，让它调用 setup_feishu_bot 工具

说明：不需要创建自建应用、不需要 app_id / app_secret / chat_id、不需要申请权限。
群机器人只支持文字通知；登录二维码仍保留在本地 logs/login-qr.png 与控制台任务卡片里。
若希望二维码直接推到飞书，请用「飞书自建应用」后端（见 README）。"""


def setup_notify_flow(input_fn=input, print_fn=print) -> dict:
    """交互式一键配置飞书群机器人。"""
    print_fn("=" * 52)
    print_fn("  飞书群机器人 · 一键配置")
    print_fn("=" * 52)
    print_fn(FEISHU_BOT_GUIDE)
    print_fn("")
    try:
        url = input_fn("请粘贴 Webhook 链接（直接回车取消）：").strip()
    except (EOFError, KeyboardInterrupt):
        url = ""
    if not url:
        print_fn("已取消。")
        return {"ok": False, "error": "cancelled"}
    res = configure_feishu_bot(url, send_test=True)
    if res["ok"]:
        print_fn(f"✅ 已保存到 {res['config_path']}，所有账号通用")
        print_fn("✅ 测试消息已发送，去飞书群看看是否收到")
    else:
        print_fn(f"❌ 配置失败：{res.get('error')}")
        if res.get("test"):
            print_fn(f"   测试消息未送达：{res['test'][1]}")
    return res

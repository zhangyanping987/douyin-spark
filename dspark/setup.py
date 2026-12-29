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
        "第 6 步：要不要运行通知？1=不要（推荐新手） / 2=飞书 / 3=Webhook / 4=自动",
        "1", input_fn, print_fn,
    )
    mapping = {"1": "none", "2": "feishu", "3": "webhook", "4": "auto"}
    answers["notify_backend"] = mapping.get(backend.strip(), "none")
    if answers["notify_backend"] == "webhook":
        try:
            answers["webhook_url"] = input_fn().strip()
        except (EOFError, KeyboardInterrupt):
            answers["webhook_url"] = ""
    if answers["notify_backend"] in ("feishu", "auto"):
        print_fn("  飞书凭据请设环境变量 FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_CHAT_ID")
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

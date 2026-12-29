"""通知门面：按 notify_backend 分发到飞书 / 通用 Webhook / 关闭。

设计要点：
- `feishu(text, timeout=20)` 是历史入口名，保留函数名和签名（调用方与测试都依赖它），
  实际走哪个后端由 `configure(cfg)` 决定：
    auto    —— 配了飞书凭据走飞书；否则配了 webhook_url 走 webhook；否则视为未配置
    feishu  —— 只走飞书
    webhook —— 只走 webhook
    none    —— 显式关闭通知
- 凭据只从环境变量 / ~/.config/douyin-spark/notify.json 读取，仓库内不存任何 secret。
- 所有发送函数永不抛异常：失败返回 (False, 原因)。
"""

from __future__ import annotations

from . import notify_feishu
from . import notify_webhook

_BACKEND = "auto"
_WEBHOOK_URL = ""


def configure(cfg=None) -> None:
    """按配置切换通知后端；传 None 恢复默认（auto + 无 webhook）。"""
    global _BACKEND, _WEBHOOK_URL
    if cfg is None:
        _BACKEND, _WEBHOOK_URL = "auto", ""
        return
    _BACKEND = str(getattr(cfg, "notify_backend", "auto") or "auto")
    _WEBHOOK_URL = str(getattr(cfg, "webhook_url", "") or "")


def _resolved_backend() -> str | None:
    """返回实际后端名；None 表示未配置。"""
    backend = _BACKEND
    if backend == "none":
        return "none"
    if backend == "feishu":
        return "feishu"
    if backend == "webhook":
        return "webhook"
    # auto：飞书自建应用（可推二维码图片）优先，其次任何可用 webhook（含飞书群机器人）
    if notify_feishu.configured():
        return "feishu"
    if notify_webhook.resolve_url(_WEBHOOK_URL):
        return "webhook"
    return None


def feishu(text: str, timeout: int = 20, category: str = "douyin") -> tuple[bool, str]:
    """发一条文本通知（名字为历史兼容；实际按 notify_backend 分发，永不抛异常）。"""
    backend = _resolved_backend()
    if backend is None:
        return False, "未配置通知后端（设置 notify_backend 或对应凭据）"
    if backend == "none":
        return False, "通知已关闭（notify_backend=none）"
    if backend == "webhook":
        return notify_webhook.send_text(text, url=_WEBHOOK_URL, timeout=timeout)
    return notify_feishu.send_text(text, timeout=timeout, category=category)


def send_image(path, timeout: int = 30, category: str = "douyin") -> tuple[bool, str]:
    """发一张图片通知（登录二维码）。只有飞书后端支持，永不抛异常。"""
    backend = _resolved_backend()
    if backend is None:
        return False, "未配置通知后端（设置 notify_backend 或对应凭据）"
    if backend == "none":
        return False, "通知已关闭（notify_backend=none）"
    if backend == "webhook":
        return notify_webhook.send_image(str(path), url=_WEBHOOK_URL, timeout=timeout)
    return notify_feishu.send_image(path, timeout=timeout, category=category)


def summary(day: str, clock: str, sent: int,
            failed: list[tuple[str, str]] | None = None,
            skipped: list[tuple[str, str]] | None = None,
            dry: bool = False, account: str = "") -> str:
    """一眼能看懂的运行小结：没成功的一个不漏，逐条写明原因。

    failed / skipped 都是 [(名字, 原因)]：failed = 试过但没发出去，
    skipped = 名单里今天没发的人（按规则跳过的、账本已记的、风控没轮到的）。
    **不做截断**——名单最多几十人，一人一行也就几十行；截断只会让人去翻日志猜。
    """
    failed = list(failed or [])
    skipped = list(skipped or [])
    who = f"[{account}] " if account else ""
    head = f"🔥 抖音续火花 {who}{day} {clock}" + ("（演练）" if dry else "")
    body = [head, f"发出 {sent} · 失败 {len(failed)} · 跳过 {len(skipped)}"]
    if failed:
        body += ["", f"❌ 失败 {len(failed)} 人（试过了但没发出去）"]
        body += [f"· {name} —— {why}" for name, why in failed]
    if skipped:
        body += ["", f"⏭ 跳过 {len(skipped)} 人（今天按规则没发）"]
        body += [f"· {name} —— {why}" for name, why in skipped]
    return "\n".join(body)


def login_alert(day: str, clock: str, account: str = "", reason: str = "") -> str:
    """登录失效告警：带上自动恢复失败的原因，别让人猜。"""
    who = f"[{account}] " if account else ""
    lines = [f"⚠️ 抖音续火花 {who}{day} {clock}",
             "登录态失效，今天一条都没发。"]
    if reason:
        lines.append(f"自动恢复失败：{reason}")
    lines.append(
        "处理：在项目目录执行 python run.py login --account " + (account or "me")
    )
    return "\n".join(lines)

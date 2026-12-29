"""Webhook 通知后端：自动识别「飞书自定义机器人」与通用 Webhook。

飞书群机器人（最省事，1 个链接即可）：
  在飞书群「设置 → 群机器人 → 添加机器人 → 自定义机器人」，复制 Webhook 地址。
  形如 https://open.feishu.cn/open-apis/bot/v2/hook/xxxx
  本模块会自动改用飞书消息格式 {"msg_type":"text","content":{"text":...}}，
  无需 app_id / app_secret / chat_id / 权限审核。

通用 Webhook：POST {"text": "..."}。

地址来源（按优先级）：config.json 的 options.webhook_url >
  环境变量 FEISHU_WEBHOOK / DSPARK_WEBHOOK_URL >
  ~/.config/douyin-spark/notify.json 的 webhook 字段。
全局地址配一次，所有账号通用，不用每个账号都填。

图片（登录二维码）不支持：群机器人没有上传图片接口，二维码仍保留在本地
logs/login-qr.png 与控制台任务卡片里。需要远程推二维码图片请改用飞书自建应用后端。
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "douyin-spark" / "notify.json"
FEISHU_BOT_MARK = "open.feishu.cn/open-apis/bot/v2/hook/"


def _load_config() -> dict:
    try:
        d = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def is_feishu_bot(url: str) -> bool:
    """是不是飞书自定义机器人 Webhook 地址。"""
    return FEISHU_BOT_MARK in (url or "")


def resolve_url(url: str = "") -> str:
    """按优先级解析出实际 Webhook 地址；没有就返回空串。"""
    cand = (url or "").strip()
    if cand:
        return cand
    for key in ("FEISHU_WEBHOOK", "DSPARK_WEBHOOK_URL"):
        env = (os.environ.get(key) or "").strip()
        if env:
            return env
    return str(_load_config().get("webhook") or "").strip()


def payload_for(text: str, url: str) -> dict:
    """按地址类型生成请求体（单独一层，方便测试）。"""
    if is_feishu_bot(url):
        return {"msg_type": "text", "content": {"text": text}}
    return {"text": text}


def send_text(text: str, url: str = "", timeout: int = 20) -> tuple[bool, str]:
    """POST 文本到 Webhook。永不抛异常。"""
    try:
        url = resolve_url(url)
        if not url:
            return False, "未配置 webhook_url（飞书群机器人可跑 python run.py setup-notify）"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload_for(text, url), ensure_ascii=False).encode(),
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            # 飞书群机器人成功时 HTTP 200 且 body 里 code=0
            body = r.read().decode("utf-8", errors="replace")
            status = getattr(r, "status", 200)
        ok = 200 <= int(status) < 300
        if ok and is_feishu_bot(url):
            try:
                res = json.loads(body)
                ok = res.get("code", 0) == 0
                if not ok:
                    return False, f"飞书返回：{res.get('msg') or res}"
            except ValueError:
                pass
        return ok, ("ok" if ok else f"HTTP {status}: {body[:200]}")
    except Exception as exc:  # noqa: BLE001  通知失败不影响主流程
        return False, f"{type(exc).__name__}: {exc}"


def send_image(path: str = "", url: str = "", timeout: int = 30) -> tuple[bool, str]:
    """Webhook 后端不支持图片推送；二维码仍保存在本地日志目录。"""
    return False, "webhook / 飞书群机器人不支持图片推送（二维码已保留在本地 logs/login-qr.png 与控制台任务卡片）"

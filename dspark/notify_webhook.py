"""通用 Webhook 通知后端：POST JSON {"text": "..."}。

只做文本推送；图片（登录二维码）不支持，返回原因且不抛异常。
"""

from __future__ import annotations

import json
import urllib.request


def send_text(text: str, url: str = "", timeout: int = 20) -> tuple[bool, str]:
    """POST JSON 到 webhook_url。永不抛异常。"""
    try:
        if not url:
            return False, "未配置 webhook_url"
        req = urllib.request.Request(
            url,
            data=json.dumps({"text": text}, ensure_ascii=False).encode(),
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status = getattr(r, "status", 200)
        ok = 200 <= int(status) < 300
        return ok, ("ok" if ok else f"HTTP {status}")
    except Exception as exc:  # noqa: BLE001  通知失败不影响主流程
        return False, f"{type(exc).__name__}: {exc}"


def send_image(path: str = "", url: str = "", timeout: int = 30) -> tuple[bool, str]:
    """Webhook 后端不支持图片推送；二维码仍保存在本地日志目录。"""
    return False, "webhook 后端不支持图片推送（二维码已保留在本地 logs/login-qr.png）"

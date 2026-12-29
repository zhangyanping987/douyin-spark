"""飞书通知后端：文本 + 图片，纯标准库。

凭据解析顺序（不再依赖任何私有脚本或目录）：
  1) 环境变量 FEISHU_APP_ID / FEISHU_APP_SECRET，chat_id 用 FEISHU_CHAT_ID；
  2) ~/.config/douyin-spark/notify.json：
     {"feishu": {"app_id": "...", "app_secret": "...", "chat_id": "..."}}

永不抛异常：失败只返回 (False, 原因)，通知链路坏了不能拖垮主流程。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE = "https://open.feishu.cn/open-apis"
CONFIG_PATH = Path.home() / ".config" / "douyin-spark" / "notify.json"


def _load_config() -> dict:
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _credentials() -> tuple[str | None, str | None, str]:
    """返回 (app_id, app_secret, 来源说明)。"""
    app_id = os.environ.get("FEISHU_APP_ID")
    app_secret = os.environ.get("FEISHU_APP_SECRET")
    if app_id and app_secret:
        return app_id, app_secret, "env"
    feishu = _load_config().get("feishu") or {}
    app_id, app_secret = feishu.get("app_id"), feishu.get("app_secret")
    if app_id and app_secret:
        return app_id, app_secret, str(CONFIG_PATH)
    return None, None, (
        "未配置（设 FEISHU_APP_ID/FEISHU_APP_SECRET，或写入 "
        f"{CONFIG_PATH} 的 feishu.app_id / feishu.app_secret）"
    )


def configured() -> bool:
    app_id, app_secret, _ = _credentials()
    return bool(app_id and app_secret)


def _chat_id(category: str = "douyin") -> str | None:
    """按通知类别取会话 chat_id：环境变量 > feishu.chats[category] > feishu.chat_id。"""
    env = os.environ.get("FEISHU_CHAT_ID")
    if env:
        return env
    feishu = _load_config().get("feishu") or {}
    chats = feishu.get("chats")
    if isinstance(chats, dict):
        cid = chats.get(category) or chats.get("default")
        if cid:
            return str(cid)
    cid = feishu.get("chat_id")
    return str(cid) if cid else None


def _urlopen(req, timeout: int = 30) -> dict:
    """单独一层，测试里好打桩；不跟主逻辑混在一起。"""
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _token(app_id: str, app_secret: str, timeout: int = 20) -> str | None:
    payload = json.dumps(
        {"app_id": app_id, "app_secret": app_secret}, ensure_ascii=False
    ).encode()
    req = urllib.request.Request(
        BASE + "/auth/v3/tenant_access_token/internal",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    res = _urlopen(req, timeout)
    return res.get("tenant_access_token")


def send_text(text: str, timeout: int = 20, category: str = "douyin") -> tuple[bool, str]:
    """发一条文本到飞书会话。永不抛异常。"""
    try:
        app_id, app_secret, src = _credentials()
        if not app_id or not app_secret:
            return False, f"缺少飞书凭证（{src}）"
        chat_id = _chat_id(category)
        if not chat_id:
            return False, "缺少飞书 chat_id（设 FEISHU_CHAT_ID，或写 notify.json 的 feishu.chat_id）"
        token = _token(app_id, app_secret, timeout)
        if not token:
            return False, "取 tenant_access_token 失败"
        payload = {
            "receive_id": chat_id,
            "msg_type": "text",
            "content": json.dumps({"text": text}, ensure_ascii=False),
        }
        req = urllib.request.Request(
            BASE + "/im/v1/messages?receive_id_type=chat_id",
            data=json.dumps(payload, ensure_ascii=False).encode(),
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Authorization": f"Bearer {token}",
            },
        )
        res = _urlopen(req, timeout)
        ok = res.get("code") == 0
        return ok, str(res.get("msg") or ("ok" if ok else res))
    except Exception as exc:  # noqa: BLE001  通知失败不影响主流程
        return False, f"{type(exc).__name__}: {exc}"


def _multipart(image: Path) -> tuple[bytes, str]:
    """拼 image_type=message + image 文件的 multipart 请求体。"""
    boundary = "----dspark" + uuid.uuid4().hex
    chunks: list[bytes] = []

    def field(name: str, value: str) -> None:
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{value}\r\n".encode()
        )

    field("image_type", "message")
    chunks.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="image"; '
        f'filename="{image.name}"\r\nContent-Type: image/png\r\n\r\n'.encode()
    )
    chunks.append(image.read_bytes())
    chunks.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(chunks), boundary


def upload(path: str | Path, timeout: int = 30) -> tuple[bool, str, str | None]:
    """上传图片拿 image_key。返回 (成功?, 说明, image_key)。"""
    try:
        app_id, app_secret, src = _credentials()
        if not app_id or not app_secret:
            return False, f"缺少飞书凭证（{src}）", None
        token = _token(app_id, app_secret, timeout)
        if not token:
            return False, "取 tenant_access_token 失败", None
        body, boundary = _multipart(Path(path))
        req = urllib.request.Request(
            BASE + "/im/v1/images",
            data=body,
            headers={
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "Authorization": f"Bearer {token}",
            },
        )
        res = _urlopen(req, timeout)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return False, f"{type(exc).__name__}: {exc}", None
    if res.get("code") != 0:
        return False, str(res.get("msg") or res), None
    key = (res.get("data") or {}).get("image_key")
    return bool(key), ("ok" if key else "响应里没有 image_key"), key


def send_image(path: str | Path, timeout: int = 30, category: str = "douyin") -> tuple[bool, str]:
    """上传并发送一张图到飞书会话。永不抛异常。"""
    try:
        ok, msg, key = upload(path, timeout=timeout)
        if not ok or not key:
            return False, msg
        app_id, app_secret, src = _credentials()
        if not app_id or not app_secret:
            return False, f"缺少飞书凭证（{src}）"
        chat_id = _chat_id(category)
        if not chat_id:
            return False, "缺少飞书 chat_id（设 FEISHU_CHAT_ID，或写 notify.json 的 feishu.chat_id）"
        token = _token(app_id, app_secret, timeout)
        if not token:
            return False, "取 tenant_access_token 失败"
        payload = {
            "receive_id": chat_id,
            "msg_type": "image",
            "content": json.dumps({"image_key": key}, ensure_ascii=False),
        }
        req = urllib.request.Request(
            BASE + "/im/v1/messages?receive_id_type=chat_id",
            data=json.dumps(payload, ensure_ascii=False).encode(),
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Authorization": f"Bearer {token}",
            },
        )
        res = _urlopen(req, timeout)
        ok = res.get("code") == 0
        return ok, str(res.get("msg") or ("ok" if ok else res))
    except Exception as exc:  # noqa: BLE001  通知失败不影响主流程
        return False, f"{type(exc).__name__}: {exc}"

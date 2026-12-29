"""稳定身份：把名单里的 target 绑定到抖音 sec_uid/uid，好友改名后仍能找回。

抖音聊天页的会话项 DOM 只暴露昵称，不暴露用户 ID；但页面的内部状态里有：
  - `conversationStore.curConversationId`：一对一形如 `0:1:<对方uid>:<我的uid>`
  - `conversationStore.conversationMap.get(cid).toParticipantSecUserId`：对方 sec_uid
  - `userInfoStore.getUserBySecUidAsync(sec_uid)`：按 sec_uid 取当前资料（含 nickname）

本模块只放纯逻辑（不依赖 Playwright）：conversationId 解析、identities.json 读写、
把「旧 target 名 + 已存 sec_uid」解析成「当前昵称」。浏览器交互在 page.py 里。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def parse_peer_uid(conversation_id: str | None, self_uid: str | None) -> str | None:
    """从一对一 conversationId `0:1:<uidA>:<uidB>` 里取出对方 uid。

    群聊/未知格式返回 None。uidA/uidB 谁先谁后不固定，用 self_uid 排除自己。
    """
    if not conversation_id or not self_uid:
        return None
    parts = str(conversation_id).split(":")
    if len(parts) != 4 or parts[1] != "1":
        return None
    a, b = parts[2], parts[3]
    if a == self_uid:
        return b
    if b == self_uid:
        return a
    return None


def load(path: str | Path) -> dict[str, dict]:
    """读取 identities.json；文件不存在/损坏/结构不对都当作空映射。"""
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, dict] = {}
    for k, v in data.items():
        if isinstance(k, str) and isinstance(v, dict):
            out[k] = v
    return out


def save(path: str | Path, data: dict[str, dict]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_names(identities: dict[str, dict], targets: list[str], resolver,
                  log=None) -> dict[str, str]:
    """用已存 sec_uid 解析每个 target 的当前昵称。

    resolver(sec_uid) -> 当前昵称或 None；抛异常也当作解析失败。
    返回 {target: 当前昵称}；解析失败的目标不出现在结果里（调用方回退旧名）。
    改名时写一行日志 `改名检测：旧名 → 新名`。
    """
    say = log or (lambda *_: None)
    out: dict[str, str] = {}
    for target in targets:
        ident = identities.get(target) or {}
        sec = ident.get("sec_uid")
        if not sec:
            continue
        try:
            name = resolver(sec)
        except Exception as exc:  # noqa: BLE001  页面内部接口失败不能拖垮发送
            say(f"  ! 身份解析失败：{target}（{type(exc).__name__}: {exc}）")
            continue
        if not name:
            continue
        out[target] = name
        if name != target:
            say(f"  · 改名检测：{target} → {name}")
    return out

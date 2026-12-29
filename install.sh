#!/usr/bin/env bash
# 装 systemd --user 定时任务。必须由你本人在自己终端跑（会话沙箱写不了 ~/.config）。
# 卸载：bash install.sh --uninstall
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNIT_DIR="$HOME/.config/systemd/user"
UNIT="douyin-spark"

if [[ "${1:-}" == "--uninstall" ]]; then
  systemctl --user disable --now "${UNIT}.timer" 2>/dev/null || true
  rm -f "$UNIT_DIR/${UNIT}.service" "$UNIT_DIR/${UNIT}.timer"
  systemctl --user daemon-reload
  echo "已卸载定时任务（登录态和代码没动）"
  exit 0
fi

[[ -x "$ROOT/.venv/bin/python" ]] || { echo "❌ 先装依赖：bash $ROOT/bootstrap.sh"; exit 1; }
if [[ ! -f "$ROOT/config.json" ]] && ! compgen -G "$ROOT/accounts/*/config.json" >/dev/null; then
  echo "❌ 先配置：cp $ROOT/config.example.json $ROOT/config.json（或 accounts/me/config.json）然后填 targets"
  exit 1
fi

mkdir -p "$UNIT_DIR"
# 模板里的 __APP_DIR__ 换成实际项目路径（仓库里不写死任何人的家目录）
sed "s|__APP_DIR__|$ROOT|g" "$ROOT/deploy/${UNIT}.service" > "$UNIT_DIR/${UNIT}.service"
cp "$ROOT/deploy/${UNIT}.timer" "$UNIT_DIR/${UNIT}.timer"
systemctl --user daemon-reload
systemctl --user enable --now "${UNIT}.timer"

echo "✅ 已启用：$(systemctl --user is-enabled ${UNIT}.timer)"
systemctl --user list-timers "${UNIT}.timer" --no-pager || true
echo
echo "提示：想让电脑锁屏/未登录时也照常跑，需要执行一次（要 sudo）："
echo "  sudo loginctl enable-linger $USER"
echo "看日志：journalctl --user -u ${UNIT} -n 50 --no-pager"

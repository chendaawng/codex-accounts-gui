#!/bin/bash
# One-line installer:
#   curl -fsSL https://raw.githubusercontent.com/chendaawng/codex-accounts-gui/main/scripts/install.sh | bash
set -euo pipefail

REPO="https://github.com/chendaawng/codex-accounts-gui.git"
DEST="${CODEX_ACCOUNTS_GUI_DIR:-$HOME/.local/share/codex-accounts-gui}"

say() { printf '\033[1m==> %s\033[0m\n' "$1"; }

command -v python3 >/dev/null 2>&1 || { echo "需要 Python 3.9+，先装 python3"; exit 1; }
command -v git >/dev/null 2>&1 || { echo "需要 git"; exit 1; }

if ! command -v codex-accounts >/dev/null 2>&1; then
  echo "缺少 codex-accounts，请先运行："
  echo "    pipx install codex-accounts"
  echo "（没有 pipx 的话：brew install pipx && pipx ensurepath）"
  exit 1
fi

if [ -d "$DEST/.git" ]; then
  say "更新已有安装：$DEST"
  git -C "$DEST" pull --ff-only
else
  say "克隆到 $DEST"
  mkdir -p "$(dirname "$DEST")"
  git clone --depth 1 "$REPO" "$DEST"
fi

say "构建 App"
"$DEST/scripts/build-app.sh"

say "完成"
echo "    打开：open \"$HOME/Applications/Codex Accounts.app\""

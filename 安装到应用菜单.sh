#!/usr/bin/env bash
# 把本程序注册到桌面应用菜单（之后就能像普通软件一样点图标启动）
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
TARGET="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$TARGET"
sed "s|@DIR@|$DIR|g" "$DIR/stouch-web-flow.desktop.in" > "$TARGET/stouch-web-flow.desktop"
chmod +x "$TARGET/stouch-web-flow.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$TARGET" || true
echo "已安装：$TARGET/stouch-web-flow.desktop"
echo "之后从应用菜单搜索「视塔数据后处理」即可启动。"

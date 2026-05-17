#!/usr/bin/env bash
# Remove Claude Status Bar files and stop the running indicator.
set -euo pipefail

APP_ID="claude-status-bar"
BIN_PATH="$HOME/.local/bin/$APP_ID"
DESKTOP_PATH="$HOME/.local/share/applications/$APP_ID.desktop"
AUTOSTART_PATH="$HOME/.config/autostart/$APP_ID.desktop"
ICON_PATH="$HOME/.local/share/icons/hicolor/scalable/apps/$APP_ID.svg"
CONFIG_DIR="$HOME/.config/$APP_ID"

say() { printf '\033[1;36m==>\033[0m %s\n' "$*"; }

if pgrep -f "$BIN_PATH" >/dev/null; then
  say "Stopping running indicator…"
  pkill -f "$BIN_PATH" || true
fi

for f in "$BIN_PATH" "$DESKTOP_PATH" "$AUTOSTART_PATH" "$ICON_PATH"; do
  if [[ -e "$f" ]]; then
    rm -f "$f"
    say "Removed $f"
  fi
done

if [[ -d "$CONFIG_DIR" ]]; then
  read -r -p "Also delete config dir $CONFIG_DIR? [y/N] " ans
  case "${ans:-n}" in
    y|Y|yes|YES) rm -rf "$CONFIG_DIR"; say "Removed $CONFIG_DIR" ;;
    *)           say "Kept $CONFIG_DIR" ;;
  esac
fi

say "Uninstalled."

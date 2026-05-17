#!/usr/bin/env bash
# Claude Status Bar installer for Ubuntu / Debian-based systems.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SCRIPT_DIR/claude_status_bar.py"

BIN_DIR="$HOME/.local/bin"
APPS_DIR="$HOME/.local/share/applications"
ICONS_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
AUTOSTART_DIR="$HOME/.config/autostart"
APP_ID="claude-status-bar"
BIN_PATH="$BIN_DIR/$APP_ID"
DESKTOP_PATH="$APPS_DIR/$APP_ID.desktop"
AUTOSTART_PATH="$AUTOSTART_DIR/$APP_ID.desktop"
ICON_PATH="$ICONS_DIR/$APP_ID.svg"

say() { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m  %s\n' "$*" >&2; }
die() { printf '\033[1;31mxx\033[0m  %s\n' "$*" >&2; exit 1; }

[[ -f "$SRC" ]] || die "Cannot find $SRC. Run install.sh from the repo dir."

# ---- 1. System packages -----------------------------------------------------
need_apt_install=()

if ! python3 -c "import gi" 2>/dev/null; then
  need_apt_install+=("python3-gi")
fi
if ! python3 -c "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk" 2>/dev/null; then
  need_apt_install+=("gir1.2-gtk-3.0")
fi
if ! python3 -c "import requests" 2>/dev/null; then
  need_apt_install+=("python3-requests")
fi

# AppIndicator: prefer Ayatana, fall back to legacy.
have_indicator=0
if python3 -c "import gi; gi.require_version('AyatanaAppIndicator3','0.1'); from gi.repository import AyatanaAppIndicator3" 2>/dev/null; then
  have_indicator=1
elif python3 -c "import gi; gi.require_version('AppIndicator3','0.1'); from gi.repository import AppIndicator3" 2>/dev/null; then
  have_indicator=1
fi
if [[ $have_indicator -eq 0 ]]; then
  need_apt_install+=("gir1.2-ayatanaappindicator3-0.1")
fi

run_root() {
  # Try sudo first; if no TTY, fall back to pkexec (GUI password dialog).
  if sudo -n true 2>/dev/null; then
    sudo "$@"
  elif [[ -t 0 ]] && command -v sudo >/dev/null; then
    sudo "$@"
  elif command -v pkexec >/dev/null; then
    say "No terminal for sudo; using pkexec (a graphical password dialog will appear)."
    pkexec "$@"
  elif command -v sudo >/dev/null; then
    sudo "$@"
  else
    die "Neither sudo nor pkexec is available."
  fi
}

if [[ ${#need_apt_install[@]} -gt 0 ]]; then
  if ! command -v apt-get >/dev/null; then
    die "Missing system packages: ${need_apt_install[*]} — and apt-get is not on PATH. Install them with your package manager and re-run."
  fi
  say "Installing system packages: ${need_apt_install[*]}"
  run_root apt-get update -qq || warn "apt-get update had errors; trying install anyway"
  run_root apt-get install -y "${need_apt_install[@]}"
else
  say "All system dependencies already present."
fi

# GNOME needs the AppIndicator extension to render tray icons.
if [[ "${XDG_CURRENT_DESKTOP:-}" == *GNOME* ]]; then
  if ! dpkg -s gnome-shell-extension-appindicator >/dev/null 2>&1; then
    warn "GNOME detected but gnome-shell-extension-appindicator is missing."
    warn "Install it with:  sudo apt install gnome-shell-extension-appindicator"
    warn "Then enable it via gnome-extensions or the Extensions app, and log out/in."
  fi
fi

# ---- 2. Install files -------------------------------------------------------
say "Installing launcher to $BIN_PATH"
mkdir -p "$BIN_DIR" "$APPS_DIR" "$ICONS_DIR"
install -m 0755 "$SRC" "$BIN_PATH"

cat > "$ICON_PATH" <<'SVG'
<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="22" height="22">
  <circle cx="12" cy="12" r="10" fill="#D97757"/>
  <text x="12" y="16.5" text-anchor="middle" font-family="sans-serif"
        font-size="14" font-weight="bold" fill="#ffffff">C</text>
</svg>
SVG

say "Writing desktop launcher to $DESKTOP_PATH"
cat > "$DESKTOP_PATH" <<EOF
[Desktop Entry]
Type=Application
Name=Claude Status Bar
Comment=Tray indicator for Claude Code 5h / 7d usage
Exec=$BIN_PATH
Icon=$APP_ID
Terminal=false
Categories=Utility;
StartupNotify=false
EOF

# ---- 3. Autostart (interactive, default yes) --------------------------------
enable_autostart="${CLAUDE_STATUS_BAR_AUTOSTART:-}"
if [[ -z "$enable_autostart" ]]; then
  if [[ -t 0 ]]; then
    read -r -p "Start on login? [Y/n] " ans
    case "${ans:-y}" in
      n|N|no|NO) enable_autostart=0 ;;
      *)         enable_autostart=1 ;;
    esac
  else
    enable_autostart=1
  fi
fi
if [[ "$enable_autostart" == "1" ]]; then
  mkdir -p "$AUTOSTART_DIR"
  cp "$DESKTOP_PATH" "$AUTOSTART_PATH"
  say "Autostart enabled ($AUTOSTART_PATH)."
else
  rm -f "$AUTOSTART_PATH"
  say "Autostart not enabled. Re-run with CLAUDE_STATUS_BAR_AUTOSTART=1 to enable."
fi

# ---- 4. Launch now ----------------------------------------------------------
if pgrep -f "$BIN_PATH" >/dev/null; then
  say "Indicator already running — skipping launch."
else
  say "Launching indicator…"
  nohup "$BIN_PATH" >/dev/null 2>&1 &
  disown || true
fi

say "Done. Look for the orange 'C' icon in your top bar."
say "Uninstall with: bash $SCRIPT_DIR/uninstall.sh"

#!/usr/bin/env python3
"""Ubuntu tray indicator showing Claude Code 5h / 7d usage and Anthropic status."""
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import gi
import requests

try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AppIndicator3
except (ValueError, ImportError):
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

APP_ID = "claude-status-bar"
CONFIG_DIR = Path.home() / ".config" / APP_ID
CONFIG_FILE = CONFIG_DIR / "config.json"
ICON_FILE = CONFIG_DIR / "claude-status.svg"
AUTOSTART_FILE = Path.home() / ".config" / "autostart" / f"{APP_ID}.desktop"
DEFAULT_CREDS = Path.home() / ".claude" / ".credentials.json"
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
STATUS_URL = "https://status.anthropic.com/api/v2/status.json"
STATUS_PAGE_URL = "https://status.anthropic.com/"
OAUTH_BETA = "oauth-2025-04-20"

DEFAULTS = {
    "refresh_seconds": 300,
    "credentials_path": str(DEFAULT_CREDS),
    "show_label": True,
}

ICON_SVG = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="22" height="22">
  <circle cx="12" cy="12" r="10" fill="#D97757"/>
  <text x="12" y="16.5" text-anchor="middle" font-family="sans-serif"
        font-size="14" font-weight="bold" fill="#ffffff">C</text>
</svg>
"""

SESSION = requests.Session()


def load_config() -> dict:
    cfg = DEFAULTS.copy()
    if CONFIG_FILE.exists():
        try:
            cfg.update(json.loads(CONFIG_FILE.read_text()))
        except Exception as e:
            print(f"warning: bad config ({e}); using defaults", file=sys.stderr)
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2) + "\n")


def ensure_assets() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not ICON_FILE.exists():
        ICON_FILE.write_text(ICON_SVG)
    if not CONFIG_FILE.exists():
        save_config(DEFAULTS)


def read_access_token(creds_path: str) -> str:
    return json.loads(Path(creds_path).read_text())["claudeAiOauth"]["accessToken"]


def fetch_usage(creds_path: str) -> dict:
    token = read_access_token(creds_path)
    r = SESSION.get(
        USAGE_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "anthropic-beta": OAUTH_BETA,
        },
        timeout=15,
    )
    r.raise_for_status()
    return r.json()


def fetch_status() -> dict:
    r = SESSION.get(STATUS_URL, timeout=15)
    r.raise_for_status()
    return r.json()


def parse_iso(s):
    if not s:
        return None
    return datetime.fromisoformat(s)


def humanize_until(then) -> str:
    if then is None:
        return "unknown"
    delta = then - datetime.now(timezone.utc)
    secs = int(delta.total_seconds())
    if secs <= 0:
        return "now"
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins = rem // 60
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {mins}m"
    return f"{mins}m"


def local_time(then) -> str:
    if then is None:
        return "n/a"
    return then.astimezone().strftime("%a %H:%M")


def open_uri(uri: str) -> None:
    subprocess.Popen(
        ["xdg-open", uri],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


class Indicator:
    def __init__(self):
        ensure_assets()
        self.config = load_config()
        self.last_usage = None
        self.last_status = None
        self._timeout_id = None

        self.ind = AppIndicator3.Indicator.new(
            APP_ID,
            str(ICON_FILE),
            AppIndicator3.IndicatorCategory.APPLICATION_STATUS,
        )
        self.ind.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self.ind.set_title("Claude Code usage")

        self.menu = Gtk.Menu()
        self.item_5h = Gtk.MenuItem(label="5h session: …")
        self.item_5h_reset = Gtk.MenuItem(label="  resets …")
        self.item_7d = Gtk.MenuItem(label="7d weekly: …")
        self.item_7d_reset = Gtk.MenuItem(label="  resets …")
        self.item_status = Gtk.MenuItem(label="status.anthropic.com: …")
        self.item_status.connect("activate", lambda _: open_uri(STATUS_PAGE_URL))
        self.item_updated = Gtk.MenuItem(label="Updated: never")

        item_refresh = Gtk.MenuItem(label="Refresh now")
        item_refresh.connect("activate", lambda _: self.refresh_async())

        self.item_autostart = Gtk.CheckMenuItem(label="Start on login")
        self.item_autostart.set_active(AUTOSTART_FILE.exists())
        self.item_autostart.connect("toggled", self._on_autostart_toggled)

        item_config = Gtk.MenuItem(label="Open config…")
        item_config.connect("activate", self._on_open_config)

        item_quit = Gtk.MenuItem(label="Quit")
        item_quit.connect("activate", lambda _: Gtk.main_quit())

        for it in (
            self.item_5h, self.item_5h_reset,
            self.item_7d, self.item_7d_reset,
            Gtk.SeparatorMenuItem(),
            self.item_status,
            Gtk.SeparatorMenuItem(),
            self.item_updated,
            Gtk.SeparatorMenuItem(),
            item_refresh,
            self.item_autostart,
            item_config,
            Gtk.SeparatorMenuItem(),
            item_quit,
        ):
            self.menu.append(it)
        self.menu.show_all()
        self.ind.set_menu(self.menu)

        self.refresh_async()
        self._schedule_refresh()

    def _schedule_refresh(self) -> None:
        interval = max(30, int(self.config.get("refresh_seconds", 300)))
        if self._timeout_id:
            GLib.source_remove(self._timeout_id)
        self._timeout_id = GLib.timeout_add_seconds(interval, self._tick)

    def _tick(self) -> bool:
        self.config = load_config()
        self.refresh_async()
        self._schedule_refresh()
        return True

    def refresh_async(self) -> None:
        threading.Thread(target=self._refresh_worker, daemon=True).start()

    def _refresh_worker(self) -> None:
        creds = self.config["credentials_path"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_usage = pool.submit(fetch_usage, creds)
            f_status = pool.submit(fetch_status)
            usage, status, err = None, None, None
            try:
                usage = f_usage.result()
            except Exception as e:
                err = f"usage: {e}"
            try:
                status = f_status.result()
            except Exception as e:
                err = (err + " | " if err else "") + f"status: {e}"
        GLib.idle_add(self._apply, usage, status, err)

    def _render_window(self, data, item, reset_item, label) -> None:
        pct = float(data["utilization"])
        reset = parse_iso(data.get("resets_at"))
        item.set_label(f"{label}: {pct:.0f}%")
        reset_item.set_label(
            f"  resets in {humanize_until(reset)} ({local_time(reset)})"
        )

    def _apply(self, usage, status, err) -> bool:
        if usage is not None:
            self.last_usage = usage
        if status is not None:
            self.last_status = status

        five = self.last_usage["five_hour"] if self.last_usage else None
        seven = self.last_usage["seven_day"] if self.last_usage else None

        if five:
            pct = float(five["utilization"])
            tray = f"{pct:.0f}%" if self.config.get("show_label", True) else ""
            self.ind.set_label(tray, "100%")
            self._render_window(five, self.item_5h, self.item_5h_reset, "5h session")
        elif err:
            self.ind.set_label("?", "?")
            self.item_5h.set_label("5h session: unavailable")
            self.item_5h_reset.set_label(f"  {err}")

        if seven:
            self._render_window(seven, self.item_7d, self.item_7d_reset, "7d weekly")

        if self.last_status:
            st = self.last_status.get("status", {})
            desc = st.get("description", "Unknown")
            ok = st.get("indicator") == "none"
            mark = "✓" if ok else "⚠"
            self.item_status.set_label(f"status.anthropic.com: {mark} {desc}")
        elif err and "status:" in err:
            self.item_status.set_label("status.anthropic.com: unavailable")

        self.item_updated.set_label(
            f"Updated: {datetime.now().astimezone().strftime('%H:%M:%S')}"
        )
        return False

    def _on_autostart_toggled(self, item) -> None:
        if item.get_active():
            self._install_autostart()
        else:
            self._remove_autostart()

    def _install_autostart(self) -> None:
        AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
        script = str(Path(sys.argv[0]).resolve())
        AUTOSTART_FILE.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Claude Status Bar\n"
            f"Exec={sys.executable} {script}\n"
            "X-GNOME-Autostart-enabled=true\n"
            "NoDisplay=false\n"
        )

    def _remove_autostart(self) -> None:
        try:
            AUTOSTART_FILE.unlink()
        except FileNotFoundError:
            pass

    def _on_open_config(self, _) -> None:
        ensure_assets()
        open_uri(str(CONFIG_FILE))


def main() -> None:
    Indicator()
    Gtk.main()


if __name__ == "__main__":
    main()

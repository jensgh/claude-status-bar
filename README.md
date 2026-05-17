# Claude Status Bar

Ubuntu tray indicator for [Claude Code](https://claude.com/claude-code)
subscription usage. The icon shows your **current 5-hour session
percentage**; click it for a menu with weekly usage, both reset times, and
Anthropic service status.

```
┌─────────────────────────────────────────┐
│ 5h session: 42%                         │
│   resets in 2h 17m (Sun 14:50)          │
│ 7d weekly: 18%                          │
│   resets in 2d 16h (Wed 02:00)          │
│ ─────────────────────────────────────── │
│ status.anthropic.com: ✓ All Systems …   │   ← click opens status page
│ ─────────────────────────────────────── │
│ Updated: 10:31:04                       │
│ ─────────────────────────────────────── │
│ Refresh now                             │
│ ☑ Start on login                        │
│ Open config…                            │
│ Quit                                    │
└─────────────────────────────────────────┘
```

## What it does

- Polls the OAuth usage endpoint
  (`api.anthropic.com/api/oauth/usage`) using the access token already on
  your machine at `~/.claude/.credentials.json`.
- Polls the public Anthropic status JSON
  (`status.anthropic.com/api/v2/status.json`).
- Renders the result as a GTK / AppIndicator3 tray icon.
- Nothing leaves your machine besides those two HTTPS calls. No analytics,
  no third-party services.

## Install (Ubuntu / Debian)

```bash
git clone https://github.com/jensgh/claude-status-bar.git
cd claude-status-bar
bash install.sh
```

The installer:

1. `sudo`/`pkexec`-installs missing system packages (`python3-gi`,
   `gir1.2-gtk-3.0`, `gir1.2-ayatanaappindicator3-0.1`, `python3-requests`).
2. Copies the script to `~/.local/bin/claude-status-bar`.
3. Adds a launcher to `~/.local/share/applications/`.
4. Asks whether to start on login (default yes).
5. Launches the indicator.

Non-interactive install (for scripted rollout to teammates):

```bash
CLAUDE_STATUS_BAR_AUTOSTART=1 bash install.sh   # enable autostart, no prompt
CLAUDE_STATUS_BAR_AUTOSTART=0 bash install.sh   # skip autostart, no prompt
```

### GNOME users — one extra step

GNOME Shell doesn't show tray icons by default. On Ubuntu the AppIndicator
extension is usually pre-installed; if not:

```bash
sudo apt install gnome-shell-extension-appindicator
# enable it from the Extensions app, then log out / in
```

KDE Plasma, Cinnamon, MATE, XFCE, Unity, and Budgie work out of the box.

## Use

Look for the **orange "C"** in your top bar. The number next to it is your
current 5-hour session percentage. Click for the full menu — click the
`status.anthropic.com:` row to open the live status page in your browser.

## Configuration

`~/.config/claude-status-bar/config.json`:

```json
{
  "refresh_seconds": 300,
  "credentials_path": "/home/you/.claude/.credentials.json",
  "show_label": true
}
```

| Key | Default | Notes |
| --- | --- | --- |
| `refresh_seconds` | `300` | How often to poll. Minimum 30. Picked up on the next tick — no restart needed. |
| `credentials_path` | `~/.claude/.credentials.json` | Where to read the Claude OAuth token from. |
| `show_label` | `true` | Show the percentage next to the icon. Set `false` for icon-only. Requires restart. |

Open it from the tray menu (**Open config…**).

## Uninstall

```bash
bash uninstall.sh
```

Removes the binary, launcher, autostart entry, and icon. Asks before
deleting the config directory.

## Run from source (no install)

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 python3-requests
python3 claude_status_bar.py
```

## Troubleshooting

- **No icon appears on GNOME** — install + enable
  `gnome-shell-extension-appindicator`, then log out / in.
- **5h shows "unavailable" with a 401** — your token in
  `~/.claude/.credentials.json` expired. Run any Claude Code command to
  refresh it.
- **5h shows "unavailable" with a credentials error** — point
  `credentials_path` at the correct file in `config.json`.
- **Percentage doesn't update** — click **Refresh now**. If the API call
  fails the menu surfaces the error under the 5h row.

## Privacy

The only network calls are:

- `GET https://api.anthropic.com/api/oauth/usage` with your existing Claude
  Code OAuth token (returns your usage percentages and reset timestamps).
- `GET https://status.anthropic.com/api/v2/status.json` (no auth, public).

No data is sent anywhere else. The token is read from disk on each refresh;
it's never copied or logged.

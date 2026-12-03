# Codex Accounts GUI

A macOS window for [`codex-accounts`](https://github.com/wikty/codex-accounts):
see the 5-hour and weekly quota of every OpenAI Codex account, switch between them,
and browse local usage stats.

`codex-accounts` is a CLI. This project only adds a GUI — all account logic still
comes from that CLI.

[中文说明](README.md)

![screenshot](screenshot.png)

## Features

- **Account list** — email, plan, token expiry
- **Live quota** — 5-hour and weekly windows, bars colored by pressure (green / amber / red)
- **One-click switch** — swaps the `~/.codex` login state
- **Pick the roomiest** — automatically switch to the account with the most 5-hour quota left
- **Usage stats** — sessions, total tokens, per-model breakdown, recent sessions
- **Save current login** — snapshot the account that is logged in right now

## Requirements

1. **codex-accounts** (required)

   ```bash
   pipx install codex-accounts
   # or: pip install --user codex-accounts
   ```

2. **Python 3.9+ and pywebview**

   The UI is rendered with pywebview's WKWebView — no Electron, no Node.

## Install

**One-liner** (clones, creates a venv, builds `~/Applications/Codex Accounts.app`):

```bash
curl -fsSL https://raw.githubusercontent.com/chendaawng/codex-accounts-gui/main/scripts/install.sh | bash
```

**Manual**:

```bash
git clone https://github.com/chendaawng/codex-accounts-gui.git
cd codex-accounts-gui
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt

# run directly
./.venv/bin/python app.py

# or build a .app into ~/Applications
./scripts/build-app.sh
```

## Usage

1. Log in to account A in the Codex desktop app → open this app → **Save current login** → name it `work`
2. Log in to account B → **Save current login** → name it `personal`
3. Click **Switch** on a card to move between them

> ⚠️ Switching replaces the `~/.codex` login state. Make sure Codex is not running
> a task before you switch.

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `CODEX_ACCOUNTS_BIN` | `codex-accounts` (from `PATH`) | Path to the CLI |
| `CODEX_ACCOUNTS_HOME` | `~/.codex-accounts` | Account snapshot directory |

## Notes

- Not affiliated with OpenAI or with the author of `codex-accounts`.
- Everything stays local: the app reads `~/.codex-accounts/<name>/auth.json` and only
  decodes the email and plan fields from the JWT. Nothing is uploaded.
- Quota lookups go through `codex-accounts quota` and need network access.

## License

MIT

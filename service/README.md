# tokengrill

The Python service behind the Token Grill GNOME Shell extension. It reads the
sign-ins of your AI coding tools, gets the usage limits of Codex, Claude, Kiro,
Antigravity, GitHub Copilot, OpenCode Go, Kimi Code, Cursor, and Mistral accounts and the
DeepSeek balance, and serves them over D-Bus. The extension shows them in the
GNOME top bar.

## Install

You need Python 3.11 or later and a D-Bus session (a GNOME desktop has both).

```sh
pipx install tokengrill && ~/.local/bin/tokengrill setup
```

If you do not have pipx, run `sudo apt install pipx` (Ubuntu, Debian) or
`sudo dnf install pipx` (Fedora) first. With uv, run
`uv tool install tokengrill && ~/.local/bin/tokengrill setup`.

`setup` writes one D-Bus service file. After that, the session bus starts the
service when the extension calls it. You do not start it yourself. To update, run
`pipx upgrade tokengrill`.

## Commands

| Command | What it does |
| ------- | ------------ |
| `tokengrill setup` | Writes the D-Bus service file and asks the session bus to read it. |
| `tokengrill uninstall [--purge]` | Removes the service file. With `--purge`, it asks if it should also delete the accounts, the history, and the pasted API keys; it stops the running service first. |
| `tokengrill status [--json] [--refresh]` | Starts the service if needed and prints the accounts and their limits. `--refresh` refreshes all accounts first and waits. `--json` prints the raw state. |
| `tokengrill version` | Prints the package version and the D-Bus API version. |
| `tokengrill run` | Serves the D-Bus interface. The D-Bus service file runs this. |

## D-Bus

- Bus name: `io.github.sh02sahil.TokenGrill` on the session bus.
- Object path: `/io/github/sh02sahil/TokenGrill`.
- Interface: `io.github.sh02sahil.TokenGrill1`. Its full text is
  [`src/tokengrill/dbus/interface.xml`](https://github.com/sh02sahil/token-grill/blob/main/service/src/tokengrill/dbus/interface.xml).

Structured data crosses as JSON strings with `"schema": 1`. No method or signal
returns a token, a key, or the content of a file.

The scheduler, the history scans, and the notification decisions run only
while the Token Grill extension is connected. The service exits 60 seconds
after the last extension or preferences client has left.

## Files

| File | Content |
| ---- | ------- |
| `$XDG_DATA_HOME/dbus-1/services/io.github.sh02sahil.TokenGrill.service` | The D-Bus service file (`setup` writes it). |
| `$XDG_CONFIG_HOME/token-grill/config.json` | The accounts and the settings (mode 0600). |
| `$XDG_CONFIG_HOME/token-grill/imported-0.4.json` | A backup of the accounts that the service imported once from Token Grill 0.4. |
| `$XDG_DATA_HOME/token-grill/history-v1.json` | The daily token totals. |
| `$XDG_STATE_HOME/token-grill/*-v1.json` | The balances, the history checkpoints, the diagnostics, the notification state, and the last readings. |

These files hold no credentials, prompts, or responses. A pasted DeepSeek key
is in the GNOME keyring.

## Privacy

The service reads the credentials that the tools of each service stored on this
computer, read-only. It never unlocks a keyring, and it never uses a Codex or
a Claude or a Kiro refresh token itself.

The account field `renewSignIn` is off by default. Turn it on for an account
in the extension: **Renew Expired Sign-In**, in the account's preferences or in
the popup. It applies to Claude Code, Codex CLI, agy, and kiro-cli accounts. When the
sign-in of such an account has expired, the service starts the installed CLI of
the account, and the CLI renews and saves its own sign-in:

- Claude Code: `claude mcp get tokengrill-none`, with `CLAUDE_CONFIG_DIR` set
  to the folder of the credentials file. No MCP server has that name, so none
  starts. Each Claude Code version that was tested, from 2.1.250, saves the
  renewed sign-in before this command ends. The service discards the output.
- Codex: `codex app-server`, with `CODEX_HOME` set to the folder of the
  `auth.json` file. The service sends the requests `initialize` and
  `account/read` with `refreshToken`.
- agy: `agy acp`, without a display. The service sends the Agent Client
  Protocol requests `initialize` and `authenticate`, and agy saves the sign-in
  in the keyring.
- Kiro: `kiro-cli whoami`, only for the kiro-cli database in its default
  folder. The service discards the output.

The service stops the CLI after 30 seconds and reads the sign-in again. After
a failure, the next attempt for that sign-in waits 5 minutes, and the wait
doubles after each further failure, up to 1 hour. A config file of service
0.1.3 with the setting `claudeRenewal` turned on turns the switch on for each
Claude Code account.

Only one sign-in file or database renews at a time. No CLI runs a prompt or
opens a conversation; agy starts the MCP servers that you set up in it. For
Claude Code, the service turns off the automatic updates and the other
nonessential traffic of the CLI. For Codex, it removes `OPENAI_API_KEY` and
`CODEX_API_KEY`, so they cannot select another sign-in. For agy, it removes
`DISPLAY` and `WAYLAND_DISPLAY` and makes `BROWSER` do nothing, so a sign-in
that cannot be renewed opens no window. A revoked sign-in still needs **Sign
In Again in a Terminal**.

### Sign-ins that the service reads

Each account has a home folder; an account can also name its own credential
file and sessions folder.

| App | What the service reads |
| --- | ---------------------- |
| Codex CLI | `<home>/auth.json` (default `~/.codex`); with local history, `<home>/sessions/` and `<home>/archived_sessions/` |
| Claude Code | `<home>/.credentials.json` (default `~/.claude`); with local history, `<home>/projects/` |
| Kiro CLI | `<home>/data.sqlite3` (default `$XDG_DATA_HOME/kiro-cli`), read-only with the SQLite `query_only` guard, again only after its size or time changes |
| Antigravity | The first of `acp_token.json`, `oauth_creds.json`, and `credentials.json` in the home (default `~/.gemini/antigravity-cli`), else the keyring item of agy (`service=gemini`, `username=antigravity`) |
| OpenCode | `$XDG_DATA_HOME/opencode/auth.json` |
| GitHub CLI | `~/.config/gh/hosts.yml` and the keyring item `service=gh:github.com` |
| Copilot CLI | The keyring item `service=copilot-cli` |
| Kimi CLI | `~/.kimi-code/credentials/kimi-code.json` and `~/.kimi-code/config.toml` |
| Cursor | `<home>/User/globalStorage/state.vscdb` (default `$XDG_CONFIG_HOME/Cursor`), the `cursorAuth/accessToken` and `cursorAuth/cachedEmail` rows, read-only as for Kiro |
| Cursor CLI | `~/.config/cursor/auth.json` |
| DeepSeek | The `env` of the Claude Code `settings.json`, or a pasted key in the Token Grill keyring item |
| Mistral Vibe | `MISTRAL_API_KEY` in `<home>/.env` (default `~/.vibe`), then the generic keyring item with `service=ai.mistral.vibe`, `username=MISTRAL_API_KEY`; discovery also checks `VIBE_HOME` |

Mistral accounts use the API key saved by Vibe or the `mistral` API key in
OpenCode. The service reads literal dotenv values, including quoted values;
it does not execute the file, expand variables, or use an environment API key
in place of an account's file. If the file is absent or has no literal key,
the service reads Vibe's API-key item from the OS keyring without unlocking
it. This item is shared across Vibe homes; a home's file takes precedence.
Use **Another Home Folder** for other Vibe homes. Vibe's browser sign-in,
now its default sign-in method, is not supported; use Vibe's API-key setup.

The public Mistral endpoints `/v1/billing/budget` and
`/v1/billing/subscription` receive the key in `x-api-key`. They supply the
plan name, monthly API and Vibe allowances, and five-hour and weekly Vibe limits when
reported. Percentages are the reported usage, not prepaid credits or local
token totals. A key without billing usage permission receives a permission
error; the last successful reading stays visible as stale. A failed
subscription lookup leaves fresh usage visible without a plan name.

A Cursor database without its `-wal` and `-shm` files is read from a private
copy in `$XDG_RUNTIME_DIR/token-grill/`, removed at once, because SQLite would
otherwise create files beside it. Newer Cursor versions can encrypt the
sign-in with a key from the keyring; the service does not decrypt the secrets
of other apps, so it shows that the sign-in is encrypted. An expired
Antigravity file token is refreshed with Google and kept only in memory. The
Kiro usage response and the Cursor database carry the e-mail address of the
account; the popup shows it so that you can see which account the app uses,
and the service writes it to no file.

The service's HTTP client sends a credential only to its own service, over HTTPS,
with no redirects, and only to the hosts in the table in the
[main README](https://github.com/sh02sahil/token-grill/blob/main/README.md#privacy-and-network-access). It has no telemetry.

## Diagnostics

The service writes its messages to the journal:

```sh
journalctl --user -t io.github.sh02sahil.TokenGrill -t tokengrill
```

To also write each refresh step there, turn on the `journalDiagnostics`
setting (and set it to `false` to stop):

```sh
busctl --user call io.github.sh02sahil.TokenGrill /io/github/sh02sahil/TokenGrill \
    io.github.sh02sahil.TokenGrill1 SetSettings s '{"journalDiagnostics":true}'
```

The diagnostics keep the latest 200 refresh steps: the host and path of each
request, the field names and types of each response, and the error codes. The
service removes tokens, keys, e-mail addresses, and your home folder before it
writes a step.

## Uninstall

```sh
tokengrill uninstall
pipx uninstall tokengrill
```

Add `--purge` to the first command to also delete the accounts, the history,
and the pasted API keys in the keyring. It stops the running service before
it deletes them. The keyring can ask to be unlocked.

## Develop

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/ruff check . && .venv/bin/mypy src
```

To test Claude usage with a real sign-in, set `TOKENGRILL_LIVE_CLAUDE_HOME`
to the Claude Code config directory and run
`.venv/bin/pytest -q -m integration tests/providers/test_claude.py`.
The test does not run the Claude CLI, and it does not print tokens, account
details, or usage figures.

To test Mistral with a real Vibe API key, set `TOKENGRILL_LIVE_VIBE_HOME` to
the Vibe home folder and run
`.venv/bin/pytest -q -m integration tests/providers/test_mistral.py`.
The test reads the file without changing it and checks the live response
without printing credentials, account details, or usage figures.

Refer to [CONTRIBUTING.md](https://github.com/sh02sahil/token-grill/blob/main/CONTRIBUTING.md). The license is GPL-3.0-or-later.

# Token Grill

Token Grill shows the usage limits of your AI accounts in the GNOME top bar:
Codex, Claude, Kiro, Antigravity, GitHub Copilot, OpenCode Go, Kimi Code, Cursor,
and Mistral, and the DeepSeek balance. It monitors more than one account of each
service at the same time.

![The Token Grill popup open on a Codex account, with the five-hour and weekly limits, their usage pace, and the top bar with rings](docs/screenshots/usage-dashboard.png)

## Functions

- The top bar shows the limits that you check in the popup, as text, rings, or
  bars. The popup shows every limit of each account and its reset time.
- If a refresh fails, the popup keeps the last good values and shows the error.
- **Usage Pace** shows whether a limit is used faster or slower than its period
  passes: a flame, a check mark, or a snowflake.
- Notifications when a limit that the top bar shows passes a usage step.
- Local token totals from the Codex and Claude session history. Token Grill
  keeps no prompts or responses.
- **Sign In Again in a Terminal** opens the login command of an expired
  account in your terminal, with the home folder of that account.
- **Renew Expired Sign-In** (off by default) lets the CLI of a Claude Code,
  Codex CLI, agy, or kiro-cli account renew its own expired sign-in. Refer to
  [Sign-ins](#sign-ins).

<p>
  <img src="docs/screenshots/panel-indicator.png" width="49%" alt="The top bar with three accounts shown as one, two, and three rings, each with a usage pace mark">
  <img src="docs/screenshots/popup-antigravity.png" width="49%" alt="The popup on an Antigravity account with its five-hour, weekly, and Gemini limits">
</p>

<p>
  <img src="docs/screenshots/notification.png" width="49%" alt="A Token Grill notification that names the account, the limit, and its reset time">
  <img src="docs/screenshots/prefs-accounts.png" width="49%" alt="The Accounts page of the preferences, with accounts grouped by service">
</p>

## Install

Token Grill operates with GNOME Shell 48, 49, 50, and 51. It has two parts:
the extension, which shows the results, and the free service `tokengrill`
(Python 3.11 or later), which reads your sign-ins and gets the limits.

1. Install **Token Grill** from [GNOME Shell Extensions](https://extensions.gnome.org/)
   or with [Extension Manager](https://mattjakeman.com/apps/extension-manager).
   To install a release archive, run this command, then log out and in, and
   enable Token Grill:

    ```sh
    gnome-extensions install --force tokengrill@sh02sahil.github.io.shell-extension.zip
    ```

2. Install the service and register it:

    ```sh
    pipx install tokengrill && ~/.local/bin/tokengrill setup
    ```

    With uv: `uv tool install tokengrill && ~/.local/bin/tokengrill setup`.

The popup shows the same commands, with a **Copy** button, when the service is
missing.

- Update: `pipx upgrade tokengrill`
- Show the limits in a terminal: `tokengrill status` (`--refresh`, `--json`)
- Remove: `tokengrill uninstall` (`--purge` also deletes the accounts, the
  history, and the pasted keys), then `pipx uninstall tokengrill`

## Add an account

Sign in with the app of the service first: Token Grill does not sign in for
you. Then open Preferences, go to **Accounts**, select **Add Account...**, and
select the app. **Discover...** finds the accounts of all the apps at once.
For an account in another folder, such as `~/.codex-work`, use **Another Home
Folder**. Each home folder is a different account.

| Service        | Apps                                                    |
| -------------- | ------------------------------------------------------- |
| Codex          | Codex CLI, OpenCode                                     |
| Claude         | Claude Code, OpenCode                                   |
| Kiro           | Kiro CLI                                                |
| Antigravity    | Antigravity, Antigravity CLI (agy)                      |
| GitHub Copilot | GitHub CLI, Copilot CLI, OpenCode                       |
| OpenCode Go    | OpenCode                                                |
| DeepSeek       | OpenCode, Claude Code settings, or a key that you paste |
| Kimi Code      | Kimi CLI, OpenCode                                      |
| Cursor         | Cursor, Cursor CLI                                      |
| Mistral        | Vibe, OpenCode                                          |

Mistral support reads `MISTRAL_API_KEY` from Vibe's `~/.vibe/.env`, then
Vibe's API-key item in an unlocked OS keyring, or the Mistral API key in
OpenCode. It shows the separate Vibe and API allowances, including five-hour
and weekly Vibe limits when reported. Vibe's browser sign-in, now its default
sign-in method, is not supported; use Vibe's API-key setup instead.

## Sign-ins

Token Grill reads the sign-ins that each app stored, read-only. It never
writes the files or keyring items of another app, and never unlocks a keyring.

Codex and Claude refresh tokens can be used only once, so a renewal by Token
Grill would sign the CLI out. Thus, Token Grill never renews a Codex, Claude,
or Kiro sign-in itself. Instead:

- **Sign In Again in a Terminal** opens the login of that account, for example
  `codex login` with `CODEX_HOME` set to the account's folder. It runs only
  when you click it.
- **Renew Expired Sign-In** is a switch of each account, in its preferences and
  in the popup. When it is on and the sign-in has expired, the service starts
  the installed CLI: `claude mcp get tokengrill-none`, `codex app-server`,
  `agy acp`, or `kiro-cli whoami`. The CLI renews and saves its own sign-in. No
  CLI runs a prompt or opens a conversation. A failure makes the next try wait
  longer, from 5 minutes up to 1 hour. The details are in [service/README.md](service/README.md).

![The preferences of one account, with Usage Pace, Renew Expired Sign-In, the account color, and its home folder](docs/screenshots/prefs-account.png)

## Privacy and network access

The extension makes no network request. The service sends each credential
only to its own service, over HTTPS, to these hosts only. It accepts no
redirects, rejects a response over 1 MiB, and stops a request after 30
seconds.

| Service     | Hosts                                                          | Purpose                        |
| ----------- | -------------------------------------------------------------- | ------------------------------ |
| Codex       | `chatgpt.com`                                                  | Usage limits and reset credits |
| Claude      | `api.anthropic.com`                                            | Usage limits                   |
| Kiro        | `codewhisperer.us-east-1.amazonaws.com`, `q.eu-central-1.amazonaws.com` | Usage limits          |
| Kiro        | `q.us-gov-east-1.amazonaws.com`, `q.us-gov-west-1.amazonaws.com` (GovCloud) | Usage limits      |
| Kiro        | `q.us-iso-east-1.c2s.ic.gov`, `q.us-isob-east-1.sc2s.sgov.gov`, `q.us-isof-south-1.csp.hci.ic.gov`, `q.us-isof-east-1.csp.hci.ic.gov` (ISO) | Usage limits |
| Antigravity | `daily-cloudcode-pa.googleapis.com`                            | Plan and usage limits          |
| Antigravity | `oauth2.googleapis.com`                                        | A new token for an expired sign-in |
| Copilot     | `api.github.com`                                               | Monthly allowances             |
| OpenCode Go | `opencode.ai`                                                  | Usage limits                   |
| DeepSeek    | `api.deepseek.com`                                             | Prepaid balance                |
| Kimi Code   | `api.kimi.com` or `api.kimi.ai`                                | Usage limits                   |
| Cursor      | `api2.cursor.sh`                                               | Plan and usage limits          |
| Mistral     | `api.mistral.ai`                                               | Plan and usage allowances      |

Every request has this User-Agent. The Antigravity service answers only when
it contains "Antigravity", so it names every service that Token Grill
monitors:

```text
TokenGrill (+https://github.com/sh02sahil/token-grill; usage monitor for Codex, Claude, Kiro, Antigravity, Copilot, OpenCode Go, DeepSeek, Kimi Code, Cursor and Mistral)
```

Token Grill collects no telemetry. Its own files hold no credentials, prompts,
or responses:

- `~/.config/token-grill/`: the accounts and settings
- `~/.local/share/token-grill/`: the usage totals
- `~/.local/state/token-grill/`: the last readings, checkpoints, and
  diagnostics (tokens, keys, e-mail addresses, and your home folder removed)

A key that you paste is in the GNOME keyring, in an item of Token Grill. The
file list of each app that Token Grill reads is in
[service/README.md](service/README.md).

## Troubleshooting

- **Sign-in required:** click **Sign In Again in a Terminal**. If no terminal
  opens, install GNOME Console or GNOME Terminal.
- **The popup asks for the service:** run the commands in [Install](#install),
  then `tokengrill status`.
- **Keyring locked:** unlock it. Token Grill does not.
- **Changes do not show:** on Wayland, log out and in after an update.
- **A bug report:** in Preferences, **Data**, select **Save Diagnostics
  Report...** It contains no tokens, keys, e-mail addresses, account names, or
  home folder. The service log: `journalctl --user -t io.github.sh02sahil.TokenGrill -t tokengrill`.
  Do not attach credentials or session logs.

## Contributing

Bug reports and small pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md)
has the development setup, the nested-shell test, and what to remove from logs
before you share them.

## Why this exists

Token Grill started as a personal tool. I wanted one GNOME extension that
shows more than one account of each service I code with, in a small top bar
display, with clear reset times and private local history. None had all of
that, so I made one and share it.

## AI development declaration

AI played a substantial role in Token Grill's development: **OpenAI GPT-5.6
Sol** at the start and **Claude Opus 5.5** since, in **T3 Code**. It covered
design, implementation, tests, security review, and documentation. I directed
that work, tested the extension, review what is published, and remain
responsible for maintaining and explaining the code.

## Independence and license

Token Grill is an independent project. The owners of these services do not
endorse or sponsor it, and the service names only identify each service. The
icons are original drawings. Refer to [NOTICE.md](NOTICE.md).

License: GPL-3.0-or-later. Refer to [LICENSE](LICENSE).

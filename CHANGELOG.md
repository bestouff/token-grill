# Changelog

## Unreleased

- Discover Mistral accounts from Vibe's saved API key or OpenCode. Show the
  Vibe monthly, weekly, and five-hour allowances and the separate API monthly
  allowance, with reset times and usage pace. Vibe API keys can be read from
  its .env file or the unlocked OS keyring. Update both the extension and the service;
  Mistral support requires D-Bus API 6.

## tokengrill 0.1.8

- Renew Expired Sign-In works for Claude Code 2.1.300 and older. Those versions
  ended the command that the service ran before they saved the renewed sign-in.
  The service runs a different command now. Run `pipx upgrade tokengrill`. The
  extension does not change.

## 0.5.2

- Show local reset dates and times in the popup and align reset-credit expiry
  with quota reset text.
- Refresh quota readings shortly after each reset and show what to do when a
  new reading is unavailable. The refresh after a reset needs tokengrill
  0.1.7: run `pipx upgrade tokengrill`.

## 0.5.1

- Sign In Again in a Terminal: the service opens the login in your terminal
  now, not the extension. The extension starts no program. This needs
  tokengrill 0.1.6: run `pipx upgrade tokengrill`.

## 0.5.0

- Token Grill has two parts now: the extension and a small service,
  `tokengrill`, from PyPI. The service reads the sign-ins and gets the usage
  limits. The extension shows them. The sign-ins, the hosts, and the privacy
  rules do not change.
- One-time setup: run `pipx install tokengrill && ~/.local/bin/tokengrill
  setup`. Until you do, the popup and the preferences show this command with a
  **Copy** button. Without pipx, use `uv tool install tokengrill` or install
  pipx first (`sudo apt install pipx`, `sudo dnf install pipx`).
- `tokengrill status` shows the accounts and the limits in a terminal.
  `tokengrill uninstall` removes the service registration.
- The first time that the service starts, it imports your accounts once from
  the 0.4 settings. It keeps a backup in
  `~/.config/token-grill/imported-0.4.json`. The accounts now live in
  `~/.config/token-grill/config.json`.
- After you update, log out and log in once. Until then, the Shell runs 0.4
  and keeps its accounts and totals. Preferences already show the accounts in
  the service, but they do not change the 0.4 settings. After the login, the
  Shell empties the 0.4 account list.
- If you go back to 0.4.1, it shows no accounts, because the accounts are in
  the new file. Add them again, or run this command to restore the accounts
  that the service imported:

  ```sh
  gsettings --schemadir ~/.local/share/gnome-shell/extensions/tokengrill@sh02sahil.github.io/schemas \
      set org.gnome.shell.extensions.tokengrill provider-instances-json \
      "$(python3 -c 'import json, pathlib; print(json.loads((pathlib.Path.home() / ".config/token-grill/imported-0.4.json").read_text())["providerInstancesJson"])')"
  ```

  The service imports only once. If you change the accounts in 0.4.1 and
  update again, add the changes again in 0.5. The 0.4 settings keep them.
- The journal diagnostics switch is no longer in the extension. The setting
  (`journalDiagnostics`) now belongs to the service. The README shows the
  command that sets it.
- Renew Expired Sign-In: a switch of each Claude Code, Codex CLI, agy, and
  kiro-cli account, in the account's preferences and in the popup. It is off
  by default. When you turn it on and the sign-in of that account has expired,
  the service starts the installed CLI of the account in the background:
  `claude auth status`, the Codex app server, `agy acp`, or `kiro-cli whoami`. The CLI renews
  the sign-in and saves it, and the service reads it again. This keeps the
  readings current when you mostly use a service on another computer, and you
  no longer need to open agy in a terminal to renew its sign-in. No CLI opens
  a conversation or runs a prompt; agy starts the MCP servers that you set up
  in it. After a failure, the next attempt waits 5 minutes, and the wait
  doubles up to 1 hour. A revoked sign-in still needs Sign In Again in a
  Terminal.
- Kimi Code: Sign In Again in a Terminal runs `kimi login`, with
  `KIMI_CODE_HOME` set for an account outside `~/.kimi-code`. Before, the popup
  only told you to start kimi and run /login.
- Kiro and Cursor no longer need the Gda library. The extension no longer
  needs libsecret.
- A history scan that stops in the middle of a file, for example at a screen
  lock, no longer counts the lines of that file two times.
- With a 12-hour clock, the popup no longer shows a wide gap before a
  one-digit hour, as in "Updated 9:29 AM".
- In the top bar, the color dot of an account sits beside its bars, or beside
  its rings when three limits are shown. Before, it sat below them and moved
  the reading out of line with the rest of the top bar.
- Preferences name each limit that the top bar shows as the popup does, for
  example "Weekly - Fable", not the internal name of the limit.
- OpenCode Go: the rolling limit shows no usage pace. The service does not
  report the length of that window, and Token Grill no longer assumes five
  hours.
- `tokengrill uninstall --purge` names each folder that it could not delete
  and exits with an error, instead of reporting that everything is deleted.
- Kiro: Token Grill no longer renews an expired `kiro-cli` sign-in itself.
  AWS can replace the refresh token at a renewal, so a renewal by Token Grill
  could sign `kiro-cli` out. Turn on Renew Expired Sign-In to let `kiro-cli`
  renew it, or use `kiro-cli`, or sign in again with `kiro-cli login`.
- Antigravity: the usage service now sends a limit for each model instead of
  the five-hour and weekly limits. Token Grill shows each model as its own
  limit. Before, the refresh failed with "The service response did not
  contain any usage limits". The usage service can leave out the Gemini
  models, so Token Grill also reads the model list of Antigravity and shows a
  Gemini limit when the usage service leaves them out (a Gemini Pro and a
  Gemini Flash limit if the account has separate ones).
- Antigravity: Token Grill now reads the limits from
  `daily-cloudcode-pa.googleapis.com`, the host that agy and the Antigravity
  app use. On `cloudcode-pa.googleapis.com`, the Gemini models showed as unused
  even while agy used them.
- Security fixes from an audit of 0.5.0:
  - Sign In Again in a Terminal: a `%` in the name of an account folder can
    no longer change the command that the terminal runs.
  - Preferences show account names, limit names and folder names as plain
    text. Before, a name with `&` or `<` showed as an empty row, and a limit
    name from a service could add a link.
  - `tokengrill status` prints a control character from a service, such as a
    terminal escape sequence, as `?`. `tokengrill status --json` writes such
    characters as JSON escapes.
  - A service response with very large numbers or very long lists can no
    longer stop the service at start, make the state of all accounts
    unreadable, or slow down the top bar. The service cuts such values when
    it reads them.
  - The Diagnostics Report names only the kind of place that a sign-in came
    from, such as "other folder", and no longer the folder or file.
  - When you remove or disable an account, or turn off Live Quota, during a
    refresh, the service no longer reads that account once more.
  - A session log line that the service cannot read is skipped, and the
    refresh of the account continues. This now includes a time near year 1
    or year 9999.

Contributors:

- Xavier Bestel (@bestouff) reported that Claude Code kept asking for a new
  sign-in (#16) and wrote its fix, the renewal through the Claude Code CLI
  (#17). The per-account Renew Expired Sign-In switch grew from it.
- Par Eriksson (@parherman) added GNOME Shell 51 support (#11) and proposed
  the usage pace (#14) in 0.4.1.

Credits:

- Just Perfection, extensions.gnome.org reviewer, whose review of 0.4.0 moved
  the sign-in reading into the separate tokengrill service.
- The security audits used the Cloudflare security-audit skill.
- Static review with Shexli.

## 0.4.1

- Token Grill also operates with GNOME Shell 48, 49, and 51.
- Preferences -> General -> Position puts Token Grill on the left or the right
  side of the top bar.
- The popup and the top bar keep the last reading of each account after a
  lock, a restart, or an update. They show its time until a refresh works.
- Sign In Again in a Terminal: when a sign-in is missing or expired, the popup
  opens your terminal with the login command of that account and its home.
  The hint names the home variable for accounts outside the default home.
- Usage Pace for every service with limits: a line in the popup and an icon in
  the top bar show whether a limit is used faster or slower than its period
  passes. Turn it on for each account in Preferences.
- Add Account accepts a home folder that Token Grill did not find, such as a
  new or signed-out account. Before, only found accounts could be added.
- Cursor: the monthly total and the two pools, Cursor models and other models.
  Its icon is a hexagon with a pointer.
  Token Grill reads the sign-in of the Cursor CLI (`agent login`) or of the
  Cursor app. The Cursor app sign-in needs the Gda 5.0 SQLite library, as Kiro
  does. If the Cursor app encrypts its sign-in, Token Grill does not read it;
  use the Cursor CLI sign-in.
- Texts use plain characters: " - " separates parts, such as "Weekly - Fable",
  and "..." ends a button that opens a dialog. If you showed a Claude model
  limit such as "Weekly - Fable" in the top bar, check it again in the popup.

## 0.4.0

New services:

- GitHub Copilot: the monthly allowance. Token Grill reads the GitHub sign-in
  of the GitHub CLI, the Copilot CLI, or OpenCode. On plans with AI Credits, the
  popup shows the credits used and the credits in the plan.
- OpenCode Go: the 5-hour, weekly, and monthly limits.
- DeepSeek: the prepaid balance. The top bar shows the balance as a meter. The
  meter is full after each top-up.
- Kimi Code: the 5-hour, weekly, and monthly limits.
- OpenCode is an app that you can add accounts from. A Codex or Claude sign-in
  in OpenCode joins the Codex or Claude service as an account "via OpenCode".

Top bar and popup:

- The top bar shows one entry for each service. Each entry shows all the
  accounts of the service that you selected for the top bar.
- Each account can show more than one limit. In the ring style, the rings of
  one account are inside each other.
- To select the limits for the top bar, check them in the popup. Use "Pick
  Automatically" to let Token Grill show the limit with the most usage.
- Click a service in the top bar to open the popup on that service.
- The popup can show the accounts of a service as buttons or as a list.
- Rings and bars use the text color of the top bar and the popup, so they are
  easy to read with all accent colors. A limit with less than 20% remaining
  turns yellow (amber in the light style). A limit with less than 5% remaining
  turns red. All the colors have a contrast of at least 4.5:1 in the light
  style and in the dark style.

Notifications:

- Only the limits that the top bar shows send alerts. Each limit has its own
  alert steps.
- An alert shows the service, the account, the limit, the remaining or used
  percentage, and the reset time.
- A DeepSeek account sends one alert when its balance drops below the warning
  amount that you set.

Preferences:

- **Add Account** starts with the app that you sign in with. Token Grill finds
  the signed-in accounts of that app.
- **Discover** finds the accounts of all the supported apps. You select the
  accounts to add and show in the top bar.
- If you add an account that you added before from a different app, Token
  Grill shows a warning.
- Each account has its own page. Changes apply immediately.
- You can select a custom color for an account.
- You can paste a DeepSeek API key. Token Grill keeps the key in the GNOME
  keyring, not in the settings.
- **Save Diagnostics Report** on the **Data** page saves a report for a bug
  report. The report does not contain tokens, keys, e-mail addresses, account
  names, or your home folder.

Changes in behavior:

- If you select an account in the popup, the top bar does not change. To change
  the top bar, check the limits in the popup.
- When you upgrade from 0.3, the account that the top bar showed keeps its
  limit in the top bar. If the service does not report that limit, the account
  uses Pick Automatically. The other accounts are not in the top bar until you
  check their limits.

Bug fixes:

- Claude alerts operate again. Before this fix, each refresh started the alert
  steps of a Claude limit again.

If you go back to 0.3, Token Grill 0.3 removes the accounts of the new
services. All the other accounts show in the top bar again.

## 0.3.2

Bug fixes:

- Claude accounts show their model-scoped weekly limit, such as the Fable
  limit, as a limit of its own.
- The Claude sign-in hint names `claude auth login`.
- The Live Quota and Local History switches are directly below the identity
  fields of the account dialog.
- The Antigravity keyring check never asks to unlock a locked keyring. A
  locked keyring counts as unavailable.
- The popup no longer keeps the replaced account mark in memory after each
  refresh.

## 0.3.1

Bug fixes:

- The Antigravity keyring check removes its timer as soon as Token Grill is disabled or the
  preferences window closes.

## 0.3.0

- The popup and the preferences window use the standard GNOME interface. They
  obey the light style, the dark style, and high contrast.
- New original symbolic icons replace the logos of the services.
- Notifications have a new layout.

Bug fixes:

- Antigravity accounts with an agy sign-in show their usage limits again.
- Kiro accounts in regions other than us-east-1 use the correct region.
- Token Grill does not cause delays to the desktop when it reads files.
- The history scan keeps a line that the service writes at the same time.
- Refresh All Accounts operates correctly when automatic updates are off.
- Rate limits show as a normal error.
- The expiry times of reset credits obey the 12-hour or 24-hour clock
  preference.

## 0.2.0

- Token Grill monitors Antigravity accounts.

# Hermes Discord i18n

**English** · [한국어](README.ko.md)

Add translated descriptions to the global slash commands and options that Hermes Agent has already registered on Discord. Users see descriptions in their Discord language and keep typing the same commands. No Hermes source changes, translation API, or background service required.

| Command | Default description | Korean |
| --- | --- | --- |
| `/model` | Show or change the model | 현재 AI 모델 확인 또는 변경 |
| `/new` | Start a new conversation | 새 대화 시작 |
| `/stop` | Stop the running Hermes agent | 실행 중인 Hermes 에이전트 중지 |

This independent CLI uses [Discord's localization fields](https://docs.discord.com/developers/interactions/application-commands#localization). It leaves command names, argument values, permissions, and bot replies alone. Guild-specific commands are outside its scope.

## Interactive setup

Run as your Hermes user on Linux with Python 3.11+. The wizard uses the bot token in `~/.hermes/.env` unless `DISCORD_BOT_TOKEN` is exported. No sudo or package installation is required.

```sh
git clone https://github.com/Dakae/hermes-discord-i18n.git
cd hermes-discord-i18n
./install.sh
```

1. Check the displayed Hermes home, Discord application name and ID. Cancel with Ctrl+C if the bot is wrong.
2. Enter a language number or code such as `ko`. The counts show translated fields versus the full catalog.
3. Enter `y` to opt into automatic repair. The default leaves any existing timer unchanged.
4. Review the preview and confirm with `y`. Changes apply across all servers. The wizard checks live Discord coverage, which depends on the commands registered by your bot.

| Task | Run from the checkout |
| --- | --- |
| Repair missing managed translations | `./install.sh --repair` |
| Stop automatic repair and keep translations | `./install.sh --disable-auto` |
| Remove all managed languages and stop the default profile timer | `./uninstall.sh` |
| Manual install for another profile | `./install.sh --hermes-home /path/to/profile` |

The timer requires the default home, the same bot token in its `.env`, a systemd user manager and /usr/bin/python3 3.11+. Otherwise the wizard offers manual installation. Read the [automatic repair requirements](#optional-automatic-repair-on-linux) first. It covers all installed languages. Registration failures and timeouts defer automatic writes. Once Hermes has stopped registering commands, you can use `--repair` manually.

Exit code 1 indicates review warnings. Retired commands can cause warnings even at full live coverage. Uninstall keeps local history, source, shared runtime files and unit templates. Edited templates are protected. To refresh the runtime, review upstream changes and choose automatic repair again in `./install.sh`.

## Try it offline

Use **Linux and Python 3.11+**. The CLI uses only the Python standard library. The following example needs no bot token and makes no Discord requests.

```sh
git clone https://github.com/Dakae/hermes-discord-i18n.git
cd hermes-discord-i18n
python3 i18n.py list
python3 i18n.py preview ko ja --output preview.json
python3 i18n.py preview ko ja --input preview.json
```

The [sample](examples/commands.json) produces **2 changed commands and 4 translated fields** on the first pass, then **0 changes**. The existing French translation and the custom `/qwen` command stay intact. Use a new output filename each time.

| Pack | Coverage of the bundled catalog |
| --- | --- |
| [English](locales/en.json) | Reference text for 68 commands and 48 options |
| [Korean](locales/ko.json) | 116/116 descriptions |
| [Japanese](locales/ja.json) | 1/116 descriptions, a starter example for `/model` |

`list` counts the whole catalog. `status` counts only matching command and option paths on the selected bot or in the input file. Hermes versions and enabled commands vary.

## Apply Korean to a bot

**Changes affect everyone using the bot's global commands.** Start with a test bot. Wait for Hermes to finish registering commands and avoid running other command sync tools during a write.

### 1. Check the target without making changes

The CLI reads `DISCORD_BOT_TOKEN` from the environment first, then from the Hermes home's `.env`. The default home is `$HERMES_HOME` or `~/.hermes`. For another profile, put `--hermes-home /path/to/profile` before the subcommand on every call. An exported token still takes precedence. Keep tokens out of shell arguments, logs, and issues.

```sh
python3 i18n.py status ko --live
python3 i18n.py install ko --dry-run
```

Check the application name and ID against the intended Discord application. Review the proposed changes and warnings. Without `--live` or `--input`, `status` reads the offline sample.

### 2. Apply and verify

Enter the **numeric application ID** when prompted by the shell. Keep the same shell and Hermes home for the remaining commands.

```sh
printf 'Discord application ID: '
read -r APP_ID
```

Then run the installation and checks.

```sh
python3 i18n.py install ko --app-id "$APP_ID"
python3 i18n.py status ko --live
python3 i18n.py sync --dry-run
```

For a fully translated bot, `matching` equals `eligible` and the sync preview shows zero changes. `pending` means a translation can be added. `untranslated` means the pack lacks an entry. Check `conflicts` and `drift` for existing translations and changed source text. To check the UI, select Korean in Discord and type `/model`.

One live API test covered **67 commands and 47 options**. Install, removal, and reinstall were verified against Discord's responses. One catalog command was absent on that bot. Client display and other Hermes versions still need separate verification.

## Update or undo

Keep `<Hermes home>/discord-i18n/<application-id>.json` private and backed up. It records which translations the tool owns and what to restore. **Preserve this file even if you replace the project folder.**

| Action | Preview | Apply after review |
| --- | --- | --- |
| Refresh installed packs | `python3 i18n.py sync --dry-run` | `python3 i18n.py sync --app-id "$APP_ID"` |
| Remove Korean | `python3 i18n.py remove ko --dry-run` | `python3 i18n.py remove ko --app-id "$APP_ID"` |
| Remove all managed translations | `python3 i18n.py uninstall --dry-run` | `python3 i18n.py uninstall --app-id "$APP_ID"` |

- Existing manual translations are preserved. A changed English description causes that field to be skipped. Removing a pack preserves edits made after installation.
- Discord rate limits can make a full run take several minutes. Writes happen one command at a time. After an interruption or warning, preview the same action again, inspect the result, then retry with the same home and application ID. If a tracked command is missing, preserve the state file and investigate before retrying.
- `uninstall` leaves the program files and local history in place.

## Repair missing translations

Use the verified application ID from the live preview. Ordinary sync still treats a cleared managed field as a conflict. **Repair also restores intentional deletions.** Preview before opting in.

```sh
python3 i18n.py sync --repair-missing --dry-run --app-id "$APP_ID"
python3 i18n.py sync --repair-missing --app-id "$APP_ID"
python3 i18n.py status ko --live
```

Repair covers installed packs and only missing fields with prior ownership and matching English text. Older state lacks a source snapshot, so the bundled English catalog is the reference. For recreated commands, one retired ID must match by name, locale and full option path. Existing translations are never replaced in repair mode. Review source changes, untracked fields, missing packs and retired paths in the output. Run ordinary sync separately to preview new translations and pack updates.

### Optional automatic repair on Linux

Use the default Hermes home, a bot token in `~/.hermes/.env`, Hermes **safe** registration and a systemd user manager. Install from a reviewed checkout. Repeat the copy steps after updates. The timer is optional and does not restart Hermes.

```sh
: "${APP_ID:?Set APP_ID to the verified numeric Discord application ID}"
dest="$HOME/.local/share/hermes-discord-i18n"
install -d -m 700 "$dest/locales" "$HOME/.config/systemd/user"
install -m 600 i18n.py live.py discord_api.py merge.py "$dest/"
install -m 600 locales/*.json "$dest/locales/"
install -m 600 systemd/hermes-discord-i18n@.* "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now "hermes-discord-i18n@$APP_ID.timer"
journalctl --user -u "hermes-discord-i18n@$APP_ID.service" -n 30
```

Every five minutes the timer checks the app entry in `~/.hermes/gateway/discord_command_sync_state.json`. It waits for a successful registration at least 60 seconds old. Missing markers, timeouts, active registration or rate limits defer the run. Bulk and disabled sync policies do not produce fresh safe markers. The first run may process an existing success. Each marker is checked once, including runs with review warnings (exit 1). Inspect the journal and use the manual preview above to retry. Keep the timer off on versions without this state format. Stop future checks before uninstalling or doing manual maintenance.


```sh
systemctl --user disable --now "hermes-discord-i18n@$APP_ID.timer"
```

## Contribute a language

Create `locales/<code>.json` using a [Discord locale code](https://docs.discord.com/developers/reference#locales) supported by the CLI. Match keys from [the English catalog](locales/en.json). For example, a partial `locales/fr.json` can start with one command.

```json
{
  "locale": "fr",
  "language": "Français",
  "commands": {
    "new": { "description": "Démarrer une nouvelle conversation" }
  }
}
```

Omit untranslated keys. Use 1–100 characters per description and slash-separated paths for nested options. Run these checks from the repository root. Missing entries are expected for partial packs.

```sh
python3 i18n.py check
python3 -m unittest discover
```

Keep bot exports, credentials, and state files out of commits. Preview files retain metadata from their input.

## License

[MIT](LICENSE) © 2026 Dakae. See [NOTICE](NOTICE) for the Hermes Agent command descriptions.

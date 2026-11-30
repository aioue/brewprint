# brewprint

Collects the software installed on a Mac into a Brewfile, and restores it on a new one.

I should always check this repo prior to reinstalling macOS.

This repo attempts to capture the software and config of my machine before I reinstall macOS.

Homebrew 7 or later is assumed: `brew bundle dump` describes entries by default
(the old `--describe` switch is now an error) and also records go, cargo, uv, npm
and krew entries.

# Current state

## dotfiles

`home/` holds the iTerm2 dropdown profile and shell integration, installed by
`setup-scripts/setup-system-settings.py`. No dotfile manager is used.

## Current software

Collected via the scripts in the `scripts` directory, into `output/<hostname>/`.

## Current config

I use the built-in sync inside applications like VSCode and Cursor.

`scripts/capture-config.sh` saves Alfred, BetterTouchTool and iStat Menus settings
into `config/`, and `scripts/restore-config.sh` puts them back (both take `--dry-run`;
restore refuses to touch a running app unless `--force`). Licences, device identifiers,
usage history and window state are excluded, so two captures in a row are identical
and the files are safe to commit. Licences, macOS permissions and the iStat calendar
widget still have to be redone by hand. See `config/README.md`.

### iTerm2

`setup-scripts/setup-system-settings.py`'s `configure_iterm2()` installs:

- A Guake-style dropdown hotkey profile ("Dropdown") from
  `home/.config/iterm2/DynamicProfiles/guake-dropdown.json` — top-of-screen
  window, all Spaces, timestamps visible by default, hotkey bound to the
  Section key (`§`, key code 10). The binding is baked into the JSON
  (`Has Hotkey` / `HotKey Characters` / `HotKey Key Code`), captured
  straight from iTerm2's own live profile after setting it once via the
  GUI, so a restore doesn't need it re-entered by hand.
- `AllowClipboardAccess` and `SelectionCopiesText` defaults (clipboard
  access for terminal apps over ssh, and copy-on-select).
- Shell integration (`home/.iterm2_shell_integration.zsh`, sourced from
  `~/.zshrc`).

## TODO

- [ ] Configure iStat Menus' calendar widget (paid feature) as the always-visible
      Google Calendar view in the menu bar. Capture the config here once set up
      so a reinstall doesn't lose it.

# Usage

## Complete Software Collection (Recommended)

```bash
./collect-software.sh            # add --verbose to see which rule covered each item
```

This will:
1. Dump the Brewfile and scan installed apps, packages and casks into `output/<hostname>/`
2. Write `Brewfile_bootstrappable` and `SUMMARY.md` next to them

There are no prompts. Running it again overwrites the files.

## Output layout

One directory per host, no dates:

```
output/<hostname>/
  Brewfile                  brew bundle dump, verbatim
  installed.json            apps, packages and casks with their ids
  Brewfile_bootstrappable   the Brewfile plus comment sections for what must be installed by hand
  SUMMARY.md                counts per source and per matching rule
```

`Brewfile_bootstrappable` and `SUMMARY.md` contain no timestamps, command line or
absolute paths, and list things in a fixed order. Two runs on an unchanged Mac give
identical bytes, so a `git diff` of them shows exactly what was installed or removed
since the last run.

## Where the output lives

`output/` is gitignored in this repo. An inventory names every app, VPN client and
security tool on a machine, which is not something to publish. To keep its history,
make `output/` a clone of a private repo of your own:

```bash
git clone git@github.com:YOU/brewprint-history.git output
```

That repo tracks `<hostname>/Brewfile_bootstrappable` and `<hostname>/SUMMARY.md`.
Give it a `.gitignore` with `*/Brewfile` and `*/installed.json`: those two are the
raw inputs and are regenerated on every run. Without a clone there, collecting and
restoring work the same and the files simply stay local.

`tests/fixtures/` holds two invented inventories, one in the current format and one
in the format written before the identifier-matching rewrite.

`Brewfile_bootstrappable` sections, in order: the Brewfile lines; `App Store Apps Not
Reported By mas` (real `mas` lines for App Store apps that `mas list` omits, such as
Xcode); `VS Code Extensions` (comments only); `Manual Installation Required`;
`Build From Source`; `Third-Party Package Installations Required`. Packages from one
vendor (first two id components) are grouped under one `# org.vendor.* (N packages)`
line when two or more are listed.

## How matching works

Apps, packages and casks are matched by identifiers, never by name similarity.
`scripts/scan_installed.py` records each app's App Store id (from Spotlight metadata,
or the wrapper's `itemId` for iOS apps), each package's receipt id and the apps it
installed, and each installed cask's app names and `pkgutil` ids. An app is covered
when an installed cask lists it, when a package it came from matches a cask's
`pkgutil` id, or when its App Store id is a `mas` line in the Brewfile. A package is
covered when a cask's `pkgutil` id matches it, or when every app it installed is in
the scan (the app's own entry stands for it). The first matching rule wins and
`--verbose` prints which one. Anything unmatched stays listed. `APP_BREWFILE_ALIASES`
in `scripts/app_sources.py` is a last-resort escape hatch for a pair no id links.

## Manual Step-by-Step

```bash
./scripts/collect-all-software.sh                                # Brewfile + installed.json
python3 scripts/create-bootstrappable-brewfile.py output/$(hostname -s) --verbose
```

Removed: the `--prefer-app-store` and `--skip-enhancement` flags, the `--section`
option, the overwrite prompt, the interactive Homebrew/App Store alternatives search,
the dated `output/YYYY-MM-DD_host` directories and the `third-party-packages` and
`unmanaged-apps` files. `jq` is no longer needed.

## Weekly Collection

`scripts/scheduled-collect.sh` is for an unattended launchd job. It sets a PATH that
includes Homebrew (launchd starts jobs with a minimal one), runs `collect-software.sh`,
and commits and pushes only `<host>/Brewfile_bootstrappable` and `SUMMARY.md` in the
repo cloned at `output/` when they changed, with the message `Update <host> software
collection`. Anything else staged there is left alone. It exits non-zero on any
failure so the caller can alert, including when `output/` is not its own git repo.

```bash
scripts/scheduled-collect.sh --dry-run   # collect and show git status, change nothing in git
scripts/scheduled-collect.sh --no-push   # commit but do not push
```

## Restore on New Machine

```bash
# Install homebrew
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install core essential software first
brew bundle install --file='Brewfile_core-software'

# Then install collected software from your source machine
brew bundle install --file='output/HOSTNAME/Brewfile_bootstrappable'
```

Alternatively, use the restore script which also prints a summary of manual
installations required (manual apps, build-from-source apps, third-party packages,
VS Code extensions):

```bash
python3 restore-software.py output/HOSTNAME/Brewfile_bootstrappable
# Add --dry-run to preview without installing anything
```

## Core Software

The `Brewfile_core-software` file contains essential software that I want on every machine, regardless if it was found on the source machine. This is kept separate from the collected software to allow for independent curation of must-have tools versus machine-specific installations.

## VS Code Extensions

VS Code extension entries are automatically filtered out from the bootstrappable file since VS Code's built-in sync handles extensions automatically when you sign into your account. This reduces clutter and eliminates the need to manage extensions manually via Homebrew.

## Improving App Source Data with Cursor

The `scripts/app_sources.py` file contains mappings of application names to their download sources and categories (`APP_SOURCES`), and a separate `LOCAL_BUILD_APPS` table for apps built from source or by this repo, where the value is where the source lives. To improve this data using Cursor AI, you can use this prompt:

### Cursor Prompt for App Sources

```
Look at the "manual-download-required" entries in my latest Brewfile_bootstrappable output file. For each application that shows "Category Unknown, manual-download-required", research and add an entry to scripts/app_sources.py with the format:

"App Name": "Category, download-url-or-description",

For an app that is built from source or by this repo, add it to LOCAL_BUILD_APPS instead, with the location of its source as the value.

Guidelines:
- Categories: Browser, Communication, Development, Office Suite, Utility, Gaming, etc.
- For well-known apps, use the main website (e.g., "brave.com", "discord.com")
- For enterprise/niche apps, use descriptive text (e.g., "VPN Client, f5.com")
- For system drivers, include manufacturer (e.g., "USB Driver, silabs.com")
- Skip apps that are already in app_sources.py
- Focus on apps that appear frequently across different machines

Please update the APP_SOURCES dictionary with new entries and maintain alphabetical order within logical groupings.
```

Push the changes when complete.

This helps build a comprehensive database of application sources over time, reducing "manual-download-required" entries in future collections.

## Personal Configuration

The `setup-scripts/setup-system-settings.py` script contains entirely personal system preferences and dock organization that's probably of no value to anyone else. It's included for completeness of my personal setup automation but should be heavily modified or ignored for other users.

Hostname configuration only runs when asked, so the script never renames a Mac by accident:

```bash
python3 setup-scripts/setup-system-settings.py --hostname NAME [--computer-name "Display Name"]
```

`--hostname` sets LocalHostName; `--computer-name` defaults to the same value.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests need no network and never call brew, mas or pkgutil.

`.github/workflows/ci.yml` runs them, shellcheck, a real `./collect-software.sh` and a
`restore-software.py --dry-run` on a macOS runner for every push and on manual
dispatch. It has no schedule because GitHub disables scheduled workflows after 60
days without a commit; the weekly launchd run covers that. It exists because a Homebrew
change once broke collection for months unnoticed.

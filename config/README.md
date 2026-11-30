# config

Application settings that a macOS reinstall would otherwise lose. The Brewfile
brings the apps back; this directory brings their settings back.

    scripts/capture-config.sh      # write the current settings into config/
    scripts/restore-config.sh      # put them back

Both take `--dry-run`. `restore-config.sh` also takes `--force` and an optional
list of apps (`alfred`, `bettertouchtool`, `istat-menus`). It refuses to touch an
app that is running unless `--force` is given, because a running app rewrites its
preferences when it quits. Capture reads only; restore merges into the live
defaults, so keys the capture leaves out (licences, device identifiers) are kept
if the app already has them.

Run capture twice in a row and the files do not change, because volatile keys
are stripped. Review `git diff config/` before committing.

## What is captured

Alfred
- `alfred/preferences/`: the `Alfred.alfredpreferences` bundle, as XML plists.
  Right now it holds only the general and default-results settings. Workflows,
  snippets and themes would appear here once created. The per-Mac settings
  folder (named by a hash of this Mac) is stored as `preferences/local/`, and
  restore maps it to the new Mac's hash.
- `alfred/com.runningwithcrayons.Alfred.plist`: one onboarding flag.

BetterTouchTool
- `bettertouchtool/com.hegenberg.BetterTouchTool.plist`: a handful of settings
  such as the double-tap delays.
- The trigger store (`btt_data_store.*`, SQLite) is captured with
  `sqlite3 .backup` only when it contains user triggers, gestures or shortcuts.
  On this Mac it holds only the default app groups, so nothing is captured.

iStat Menus
- `istat-menus/com.bjango.istatmenus.menubar.7.plist`: menu bar layout, profiles,
  sensors, network and battery menus, notification rules, fan curves.
- `istat-menus/com.bjango.istatmenus.status.plist`: which items are shown.
- iStat Menus only offers export through its UI, so this uses `defaults export`.

## Deliberately not captured

- Licences and device identity: the iStat `License` and `Device` keys, the
  `~/Library/Application Support/iStat Menus/*.padl` licence file, BetterTouchTool
  install identifiers and paired remote devices.
- History: Alfred's `Databases/` (clipboard, URL and file history) and
  `usage.data`, iStat's `history/` folder, BetterTouchTool's `BTTUsageData`.
- Machine and run state: window frames, menu bar item positions, last-used panes,
  launch counters, update-check state, one-off "did show X" markers,
  notification authorisation state, cached weather providers and satellite data.
- Alfred's `prefs.json`: it only records the bundle location and the per-Mac hash.
- BetterTouchTool preset export (`export_preset` over AppleScript): not used,
  because it needs the app running and could not be verified here.
- The exact key lists are in the exclusion tables at the top of
  `scripts/capture-config.sh`, each with a reason.

## Status of the restore

Verified on this Mac: capture (twice, identical output), `restore-config.sh
--dry-run`, and the merge-and-import step on a scratch defaults domain.
Not verified: a real restore on a clean Mac, and restoring a BetterTouchTool
store (none exists yet to capture). Treat the first real restore as a test.

## Still done by hand

- Licences: iStat Menus, Alfred Powerpack, BetterTouchTool. Keep them in the
  password manager.
- Permissions: Accessibility, Input Monitoring and Screen Recording for Alfred
  and BetterTouchTool; Full Disk Access and Accessibility for iStat Menus;
  notification permission for iStat Menus. System Settings, Privacy & Security.
- Launch each app once before restoring, so Alfred creates its per-Mac hash and
  BetterTouchTool creates its store.
- Alfred sync folder, if you set one: it is recorded in `prefs.json`, which is not captured.
- The iStat Menus calendar widget and weather locations: nothing for them is in
  the export on this Mac (no calendar items exist in its settings), and calendar
  access is a macOS permission. Set them up in the app after restoring.
- Login items for the three apps, if they do not start automatically.

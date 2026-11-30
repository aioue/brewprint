#!/usr/bin/env bash
# restore-config.sh: put back what capture-config.sh saved in config/, after a
# macOS reinstall or on a new Mac.
#
# Why this exists: the Brewfile reinstalls Alfred, BetterTouchTool and iStat
# Menus, but their settings live in defaults domains and Application Support,
# which a reinstall does not bring back.
#
# What it does:
#   - merges each config/<app>/<domain>.plist into the live defaults domain. A
#     merge, not a replace, so keys that capture-config.sh deliberately leaves
#     out (licence keys, device identifiers) survive if the app already has them.
#   - copies the Alfred preferences bundle into place without deleting anything
#     already there, and maps the saved per-Mac settings onto this Mac's hash.
#   - copies the BetterTouchTool store back, if one was captured.
#
# It refuses to touch an app that is running, because a running app rewrites its
# preferences on quit and would undo the restore. Quit the app, or pass --force.
# Run each app once before restoring so that its folders and Alfred's per-Mac
# hash exist.
#
# Usage: scripts/restore-config.sh [--dry-run] [--force] [alfred|bettertouchtool|istat-menus ...]

set -euo pipefail

DRY_RUN=0
FORCE=0
APPS=()
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --force) FORCE=1 ;;
    alfred | bettertouchtool | istat-menus) APPS+=("$arg") ;;
    -h | --help)
      sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "usage: $0 [--dry-run] [--force] [alfred|bettertouchtool|istat-menus ...]" >&2
      exit 2
      ;;
  esac
done
[ "${#APPS[@]}" -gt 0 ] || APPS=(alfred bettertouchtool istat-menus)

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG="$ROOT/config"
SUPPORT="$HOME/Library/Application Support"

say() { printf '%s\n' "$*"; }
run() {
  if [ "$DRY_RUN" = 1 ]; then say "would: $*"; else "$@"; fi
}

# Process name pattern for pgrep -f, per app.
running_pattern() {
  case "$1" in
    alfred) echo '/Alfred.*\.app/Contents/MacOS/Alfred$' ;;
    bettertouchtool) echo '/BetterTouchTool\.app/Contents/MacOS/BetterTouchTool$' ;;
    istat-menus) echo 'iStat Menus.*\.app/Contents/MacOS/' ;;
  esac
}

# Returns 0 when it is safe to restore the app.
check_not_running() {
  local app="$1"
  if pgrep -f "$(running_pattern "$app")" >/dev/null 2>&1; then
    if [ "$FORCE" = 1 ]; then
      say "warning: $app is running, continuing because of --force"
    else
      say "skip $app: it is running; quit it or use --force"
      return 1
    fi
  fi
}

# Merge a captured plist into a live defaults domain, keeping live keys the
# capture does not mention.
import_domain() {
  local file="$1" domain tmp
  domain="$(basename "$file" .plist)"
  say "restore defaults $domain"
  if [ "$DRY_RUN" = 1 ]; then
    say "would: merge $file into defaults domain $domain"
    return
  fi
  tmp="$(mktemp -t restore-config)"
  defaults export "$domain" "$tmp" >/dev/null 2>&1 || true
  # An absent domain exports an empty file; python starts from an empty dict then.
  python3 -I - "$file" "$tmp" <<'PY'
import plistlib, sys
captured = plistlib.load(open(sys.argv[1], "rb"))
try:
    live = plistlib.load(open(sys.argv[2], "rb"))
except Exception:
    live = {}
live.update(captured)
plistlib.dump(live, open(sys.argv[2], "wb"))
PY
  defaults import "$domain" "$tmp"
  rm -f "$tmp"
}

import_app_domains() {
  local app="$1" file found=0
  for file in "$CONFIG/$app"/*.plist; do
    [ -f "$file" ] || continue
    found=1
    import_domain "$file"
  done
  [ "$found" = 1 ] || say "no captured defaults for $app"
}

restore_alfred() {
  local src="$CONFIG/alfred/preferences" dest="$SUPPORT/Alfred/Alfred.alfredpreferences"
  local local_hash=""
  import_app_domains alfred
  if [ ! -d "$src" ]; then
    say "no captured Alfred preferences bundle"
    return
  fi
  say "restore Alfred preferences bundle"
  run mkdir -p "$dest"
  # No --delete: workflows already present are left alone.
  run rsync -a --exclude 'local/' "$src/" "$dest/"
  if [ -f "$SUPPORT/Alfred/prefs.json" ]; then
    local_hash="$(plutil -extract localhash raw -o - "$SUPPORT/Alfred/prefs.json" 2>/dev/null || true)"
  fi
  if [ -z "$local_hash" ]; then
    say "note: Alfred has no localhash yet, so per-Mac settings were not restored."
    say "      Launch Alfred once, quit it, then run: scripts/restore-config.sh alfred"
  elif [ -d "$src/preferences/local" ]; then
    run mkdir -p "$dest/preferences/local/$local_hash"
    run rsync -a "$src/preferences/local/" "$dest/preferences/local/$local_hash/"
  fi
}

restore_bettertouchtool() {
  local saved="$CONFIG/bettertouchtool/btt_data_store.sqlite" store
  import_app_domains bettertouchtool
  [ -f "$saved" ] || { say "no captured BetterTouchTool store"; return; }
  store="$(find "$SUPPORT/BetterTouchTool" -maxdepth 1 -name 'btt_data_store.version_*' ! -name '*-wal' ! -name '*-shm' 2>/dev/null | sort | tail -1)"
  if [ -z "$store" ]; then
    say "note: no BetterTouchTool store yet; launch BetterTouchTool once, quit it, then re-run"
    return
  fi
  say "restore BetterTouchTool store (the current one is kept as .bak)"
  run cp "$store" "$store.bak"
  # Stale -wal and -shm files would be replayed over the restored store.
  run rm -f "$store-wal" "$store-shm"
  run cp "$saved" "$store"
}

restore_istat_menus() {
  import_app_domains istat-menus
}

for app in "${APPS[@]}"; do
  check_not_running "$app" || continue
  case "$app" in
    alfred) restore_alfred ;;
    bettertouchtool) restore_bettertouchtool ;;
    istat-menus) restore_istat_menus ;;
  esac
done
say "done"

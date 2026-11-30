#!/usr/bin/env bash
# capture-config.sh: save the settings of Alfred, BetterTouchTool and iStat Menus
# into config/<app>/ so a macOS reinstall does not lose them.
#
# Why this exists: the Brewfile restores the apps, but their settings live in
# defaults domains and Application Support, which nothing else backs up.
#
# What it writes (see config/README.md for the reasoning):
#   config/alfred/preferences/       the Alfred.alfredpreferences bundle (XML plists)
#   config/alfred/*.plist            Alfred defaults domains that hold real settings
#   config/bettertouchtool/*.plist   BetterTouchTool defaults domain
#   config/bettertouchtool/btt_data_store.sqlite   only if it holds user triggers
#   config/istat-menus/*.plist       iStat Menus defaults domains
#
# Every defaults export is converted to XML (readable diffs) and then stripped of
# the keys listed in the EXCLUDE tables below: licences, device identifiers,
# usage history, window positions, timestamps and update-check state. The
# stripping is what makes two captures in a row byte-identical.
#
# Never prints a preference value. Safe to re-run: it rewrites config/ in place.
#
# Usage: scripts/capture-config.sh [--dry-run]

# The exclusion tables are read by name through indirect expansion in
# strip_plist, which the linter cannot follow.
# shellcheck disable=SC2034
set -euo pipefail

DRY_RUN=0
case "${1:-}" in
  "") ;;
  --dry-run) DRY_RUN=1 ;;
  -h | --help)
    sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
  *)
    echo "usage: $0 [--dry-run]" >&2
    exit 2
    ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/config"
SUPPORT="$HOME/Library/Application Support"
PLISTBUDDY=/usr/libexec/PlistBuddy

say() { printf '%s\n' "$*"; }
run() {
  if [ "$DRY_RUN" = 1 ]; then say "would: $*"; else "$@"; fi
}

# ---------------------------------------------------------------------------
# Exclusion tables. Each entry is a PlistBuddy key path (":" separates nested
# levels) or, in the PREFIX tables, a top-level key prefix. Keys listed here are
# deleted from the export. When unsure whether a key is sensitive, it is listed.
# ---------------------------------------------------------------------------

# shellcheck disable=SC2034
:

# Alfred: the real settings live in the preferences bundle, not in defaults.
KEYS_ALFRED=(
  catalinaCacheChecked # one-off macOS cache check marker
  lastBuildNumber      # last app build seen, changes on every update
)
PREFIXES_ALFRED=(NS) # window frames and menu bar item positions

# Alfred preferences window: only last-viewed UI state, nothing worth restoring.
KEYS_ALFREDPREFS=(
  catalinaCacheChecked
  lastFeature lastFeatureTS lastTab lastTabBuild # last-viewed pane and its timestamp
  themeEditorBackground                          # theme editor UI state
  workflowpalette.expansion                      # which palette sections are expanded
)
PREFIXES_ALFREDPREFS=(NS) # window frames, open-panel last directory (a path history)

# BetterTouchTool: triggers live in the SQLite store, defaults hold app state.
KEYS_BTT=(
  BTTAbnormalTerminationCount BTTNormalTermination # crash and exit counters
  BTTNumberOfStarts BTTStartTime                   # launch counters and timestamps
  BTTUsageData                                     # usage history
  BTTHashes BTTIdentifierX uuidl                   # install and device identifiers
  BTTRemoteDeviceDictionary BTTConvertedDevices    # paired remote devices
  BTTPreviousVersion version v054DefaultsChanged   # version bookkeeping
  BTTMigratedToSQLLite BTTUpdatedToBTRCapable      # one-off migration markers
  BTTPrefsWindowFrame savedWindowInformation       # window geometry
  BTTOriginalDefaultBrowser                        # recorded machine state
  BTTForcedHidden "TB Is Shown"                    # transient UI state
  showPrefsAtNextLaunch checkForCrashreports       # per-run flags
  BTTSecureInputWarningShown                       # one-off warning marker
  BTTDSVGO dValues                                 # unsure: consent flag and opaque values, excluded
  alreadyAskedForInitialWindowSnappingSettings     # one-off prompt marker
)
# BTTDid*: one-off "did check/show X" markers. BTTLast*: last-used UI state.
# SU*: Sparkle update-check state. btt_data_store.*: store migration marker.
# 20*: a date-named counter key. NS*: window frames and status item positions.
PREFIXES_BTT=(BTTDid BTTLast SU btt_data_store. 20 NS)

# iStat Menus main app: onboarding flags and window frames only.
KEYS_ISTAT=(Helper.Skipped Setup.Shown kTempMessage)
PREFIXES_ISTAT=(NS)

# iStat Menus 7 menu bar settings: this is the real configuration.
KEYS_ISTATMENUBAR=(
  License                  # licence key and its validation signature
  Device                   # device identifier and authorisation identifier
  Migration                # one-off migration markers
  Status                   # last build and version seen
  Updates                  # update attempt counters
  Weather                  # cached weather provider list
)
PREFIXES_ISTATMENUBAR=(NS)

# iStat Menus status items: keep Item.Visibility, drop the rest.
KEYS_ISTATSTATUS=(
  Notifications.State # macOS notification authorisation state, re-requested on demand
  Zarya-TLE           # cached satellite orbit data with a timestamp
)
PREFIXES_ISTATSTATUS=(NS) # menu bar item positions

KEYS_ISTATAGENT=(Notifications.State) # notification authorisation state
PREFIXES_ISTATAGENT=(NS)

# ---------------------------------------------------------------------------

# Print top-level key names of a plist (names only, never values).
top_keys() {
  plutil -p "$1" | sed -n 's/^  "\(.*\)" => .*/\1/p'
}

# strip_plist <file> <table suffix>: applies KEYS_<suffix> and PREFIXES_<suffix>.
strip_plist() {
  local file="$1" keys_ref="KEYS_$2[@]" prefixes_ref="PREFIXES_$2[@]"
  local -a keys prefixes
  keys=("${!keys_ref}")
  prefixes=("${!prefixes_ref}")
  local key prefix top
  # BetterTouchTool writes one key with an empty name and a boolean value. Its
  # meaning is unknown, so drop it (PlistBuddy and plutil cannot address it).
  # The XML has the empty key and its one-line value on adjacent lines.
  sed '/^[[:space:]]*<key><\/key>$/{N;d;}' "$file" >"$file.new" && mv "$file.new" "$file"
  for key in "${keys[@]}"; do
    "$PLISTBUDDY" -c "Delete ':$key'" "$file" >/dev/null 2>&1 || true
  done
  while IFS= read -r top; do
    for prefix in "${prefixes[@]}"; do
      case "$top" in
        "$prefix"*)
          "$PLISTBUDDY" -c "Delete ':$top'" "$file" >/dev/null 2>&1 || true
          break
          ;;
      esac
    done
  done < <(top_keys "$file")
}

# export_domain <app dir> <domain> <table suffix>
export_domain() {
  local app="$1" domain="$2" table="$3"
  local dest="$OUT/$app/$domain.plist" tmp remaining
  tmp="$(mktemp -t capture-config)"
  defaults export "$domain" "$tmp" >/dev/null 2>&1 || true
  if [ ! -s "$tmp" ]; then
    say "skip $domain: no preferences"
    rm -f "$tmp"
    return
  fi
  plutil -convert xml1 "$tmp"
  strip_plist "$tmp" "$table"
  remaining="$(top_keys "$tmp" | wc -l | tr -d ' ')"
  if [ "$remaining" = 0 ]; then
    say "skip $domain: nothing left after exclusions"
    run rm -f "$dest"
  else
    say "capture $domain: $remaining top-level keys"
    run mkdir -p "$OUT/$app"
    run cp "$tmp" "$dest"
  fi
  rm -f "$tmp"
}

capture_alfred() {
  local bundle="$SUPPORT/Alfred/Alfred.alfredpreferences" local_hash=""
  export_domain alfred com.runningwithcrayons.Alfred ALFRED
  export_domain alfred com.runningwithcrayons.Alfred-Preferences ALFREDPREFS
  if [ ! -d "$bundle" ]; then
    say "skip Alfred bundle: $bundle not found"
    return
  fi
  # preferences/local/<hash> holds per-Mac settings keyed by a hash that Alfred
  # derives from the machine. Store it as preferences/local so the capture does
  # not depend on this Mac's hash; restore-config.sh maps it to the new hash.
  if [ -f "$SUPPORT/Alfred/prefs.json" ]; then
    local_hash="$(plutil -extract localhash raw -o - "$SUPPORT/Alfred/prefs.json" 2>/dev/null || true)"
  fi
  say "capture Alfred preferences bundle"
  run rm -rf "$OUT/alfred/preferences"
  run mkdir -p "$OUT/alfred/preferences"
  # Skip Alfred's databases and caches: they are not in the bundle, but a
  # workflow folder could hold them in future, and clipboard history must not leak.
  run rsync -a --exclude '.DS_Store' --exclude 'clipboard*' --exclude '*.alfdb' \
    --exclude 'local/' "$bundle/" "$OUT/alfred/preferences/"
  if [ -n "$local_hash" ] && [ -d "$bundle/preferences/local/$local_hash" ]; then
    run mkdir -p "$OUT/alfred/preferences/preferences/local"
    run rsync -a --exclude '.DS_Store' "$bundle/preferences/local/$local_hash/" \
      "$OUT/alfred/preferences/preferences/local/"
  else
    say "note: no local settings directory matched Alfred's localhash"
  fi
  if [ "$DRY_RUN" = 0 ]; then
    # XML plists so git diffs are readable; the content is unchanged.
    find "$OUT/alfred/preferences" -name '*.plist' -exec plutil -convert xml1 {} +
  fi
}

capture_btt() {
  local store tmp rows
  export_domain bettertouchtool com.hegenberg.BetterTouchTool BTT
  # The store holds triggers, gestures and keyboard shortcuts. A fresh install has
  # only the default app groups, so capture it only when user triggers exist.
  # Entities Gesture, Key, KeySequence and Shortcut are the user-created ones.
  store="$(find "$SUPPORT/BetterTouchTool" -maxdepth 1 -name 'btt_data_store.version_*' ! -name '*-wal' ! -name '*-shm' | sort | tail -1)"
  if [ -z "$store" ]; then
    say "skip BetterTouchTool store: not found"
    return
  fi
  rows="$(sqlite3 "$store" "select count(*) from ZBTTBASEENTITY where Z_ENT in (select Z_ENT from Z_PRIMARYKEY where Z_NAME in ('Gesture','Key','KeySequence','Shortcut'))")"
  if [ "$rows" = 0 ]; then
    say "skip BetterTouchTool store: no user triggers (default groups only)"
    run rm -f "$OUT/bettertouchtool/btt_data_store.sqlite"
    return
  fi
  say "capture BetterTouchTool store: $rows trigger rows"
  run mkdir -p "$OUT/bettertouchtool"
  tmp="$(mktemp -t capture-config).sqlite"
  rm -f "$tmp"
  # .backup is safe on a live WAL database, unlike copying the three files.
  sqlite3 "$store" ".backup '$tmp'"
  run cp "$tmp" "$OUT/bettertouchtool/btt_data_store.sqlite"
  rm -f "$tmp"
}

capture_istat() {
  export_domain istat-menus com.bjango.istatmenus ISTAT
  export_domain istat-menus com.bjango.istatmenus.menubar.7 ISTATMENUBAR
  export_domain istat-menus com.bjango.istatmenus.status ISTATSTATUS
  export_domain istat-menus com.bjango.istatmenus.agent ISTATAGENT
}

capture_alfred
capture_btt
capture_istat
say "done: $OUT"

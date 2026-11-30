#!/bin/bash

# Collect what is installed on this Mac into output/<host>/:
#   Brewfile        brew bundle dump, verbatim
#   installed.json  apps, packages and casks with their identifiers
# create-bootstrappable-brewfile.py turns those two into Brewfile_bootstrappable and
# SUMMARY.md.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
HOST="$(hostname -s)"
OUTPUT_DIR="$REPO_DIR/output/$HOST"

case "${1:-}" in
    -h|--help)
        echo "Usage: $0"
        echo ""
        echo "Writes Brewfile and installed.json to output/<hostname>/."
        echo "No options. Normally run through ../collect-software.sh."
        exit 0
        ;;
    "") ;;
    *)
        echo "Unknown option: $1" >&2
        exit 1
        ;;
esac

# Collecting only reads the system; an automatic brew update would just slow it down.
export HOMEBREW_NO_AUTO_UPDATE="${HOMEBREW_NO_AUTO_UPDATE:-1}"

# mas is required: without it `brew bundle dump` silently leaves every App Store
# app out of the Brewfile.
for tool in brew mas python3; do
    if ! command -v "$tool" > /dev/null 2>&1; then
        echo "$tool is required but not installed." >&2
        [[ "$tool" == "mas" ]] && echo "Install it with: brew install mas" >&2
        exit 1
    fi
done

mkdir -p "$OUTPUT_DIR"

echo "Dumping Brewfile..."
# Homebrew 7 describes entries by default and the old --describe switch is now a
# hard error, so it must not be passed. No header is added: the file is read back
# verbatim into Brewfile_bootstrappable, and a timestamp would change every run.
brew bundle dump --force --file="$OUTPUT_DIR/Brewfile"

echo "Scanning apps, packages and casks..."
python3 "$SCRIPT_DIR/scan_installed.py" "$OUTPUT_DIR/installed.json"

echo "Collected into: output/$HOST/"

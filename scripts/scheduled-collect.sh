#!/bin/bash

# Unattended collection for a weekly launchd job: collect, then commit and push only
# this host's Brewfile_bootstrappable and SUMMARY.md, and only when they changed.
# Any failure exits non-zero so the caller (launchd wrapper, cron mail) can alert.
# It never commits anything else.
#
# The commit goes to the git repo checked out at output/, not to this one. An
# inventory names every app, VPN client and security tool on a machine, so it is
# kept in a separate private repo and output/ is gitignored here.

set -euo pipefail

# launchd starts jobs with a minimal PATH (/usr/bin:/bin:/usr/sbin:/sbin), so brew,
# mas and the tools they call are not found without this.
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export HOMEBREW_NO_AUTO_UPDATE=1

PUSH=1
DRY_RUN=0
while [[ $# -gt 0 ]]; do
    case $1 in
        --no-push)
            PUSH=0
            shift
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [--no-push] [--dry-run]"
            echo ""
            echo "Collect, then commit and push <host>/Brewfile_bootstrappable and SUMMARY.md"
            echo "in the git repo checked out at output/, if they changed."
            echo ""
            echo "  --no-push   Commit but do not push"
            echo "  --dry-run   Collect and show 'git status --short' of output/, then stop"
            echo "              without staging or committing anything"
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
HOST="$(hostname -s)"
OUTPUT_REPO="$REPO_DIR/output"
TRACKED=("$HOST/Brewfile_bootstrappable" "$HOST/SUMMARY.md")

# Checked before collecting, and against output/ itself: from a plain directory git
# would walk up and commit the inventory into this (possibly public) repo instead.
if [[ "$(git -C "$OUTPUT_REPO" rev-parse --show-toplevel 2> /dev/null)" != "$(cd "$OUTPUT_REPO" 2> /dev/null && pwd -P)" ]]; then
    echo "output/ is not its own git repo, so there is nowhere to commit to." >&2
    echo "Clone your private inventory repo there: git clone <url> '$OUTPUT_REPO'" >&2
    exit 1
fi

"$REPO_DIR/collect-software.sh"

cd "$OUTPUT_REPO"

if [[ $DRY_RUN -eq 1 ]]; then
    git status --short
    exit 0
fi

git add -- "${TRACKED[@]}"
if git diff --cached --quiet -- "${TRACKED[@]}"; then
    echo "no change"
    exit 0
fi

# --only commits just these paths, whatever else happens to be staged in the repo,
# so unrelated work is never swept into the weekly commit.
git commit --only -m "Update $HOST software collection" -- "${TRACKED[@]}"

if [[ $PUSH -eq 1 ]]; then
    git push origin HEAD
fi

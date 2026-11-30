#!/bin/bash

# Collect the software installed on this Mac into output/<hostname>/.
#
# 1. scripts/collect-all-software.sh writes Brewfile and installed.json (raw inputs)
# 2. scripts/create-bootstrappable-brewfile.py writes Brewfile_bootstrappable and
#    SUMMARY.md (the two files worth keeping)
#
# output/ is gitignored here; it is meant to be a clone of a private repo (README,
# "Where the output lives"). Re-running overwrites the files without asking: the two
# kept files are byte-identical when nothing changed, so a `git diff` in that repo
# shows exactly what was installed or removed since the last run, and git is the undo.

set -euo pipefail

VERBOSE=""
while [[ $# -gt 0 ]]; do
    case $1 in
        --verbose)
            VERBOSE="--verbose"
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --verbose    Print every covered or skipped item with the rule that matched it"
            echo "  -h, --help   Show this help message"
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            echo "Use -h or --help for usage information." >&2
            exit 1
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_DIR="$SCRIPT_DIR/output/$(hostname -s)"

echo "=== Software collection ==="
"$SCRIPT_DIR/scripts/collect-all-software.sh"

echo "=== Creating Brewfile_bootstrappable ==="
# ${VERBOSE:+...} expands to nothing when unset, so no empty argument is passed
python3 "$SCRIPT_DIR/scripts/create-bootstrappable-brewfile.py" "$OUTPUT_DIR" ${VERBOSE:+"$VERBOSE"}

if [[ ! -f "$OUTPUT_DIR/Brewfile_bootstrappable" ]]; then
    echo "Bootstrappable Brewfile was not created: $OUTPUT_DIR/Brewfile_bootstrappable" >&2
    exit 1
fi

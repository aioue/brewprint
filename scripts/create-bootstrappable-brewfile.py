#!/usr/bin/env python3

"""
Create Brewfile_bootstrappable and SUMMARY.md from one machine's collected data.

Inputs, in the given directory: `Brewfile` (brew bundle dump) and `installed.json`
(scripts/scan_installed.py). The output is the Brewfile verbatim, plus comment
sections for software that has to be installed another way.

Everything is matched by exact identifiers: cask artifact names, package ids and App
Store ids. Nothing is guessed from name similarity and nothing calls brew or mas.
When unsure whether something is covered, it stays listed, so a reinstall forgets
nothing.

The two output files are byte-identical when nothing changed: no timestamps, no
command line, no absolute paths, stable ordering. That is deliberate: `git diff` then
shows exactly what was installed or removed since the last run.

Never prompts and never reads stdin.
"""

import argparse
import json
import os
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app_sources import (
    APP_BREWFILE_ALIASES,
    APP_SOURCES,
    IGNORED_APPS,
    IGNORED_PACKAGE_IDS,
    IGNORED_PACKAGE_PREFIXES,
    LOCAL_BUILD_APPS,
    PACKAGE_DESCRIPTIONS,
    PACKAGE_VENDOR_DESCRIPTIONS,
)

# restore-software.py parses these two titles; keep them exactly.
MANUAL_TITLE = "### 📦 Manual Installation Required"
PACKAGES_TITLE = "### ⚙️ Third-Party Package Installations Required"
BUILD_TITLE = "### 🛠 Build From Source"
MAS_TITLE = "### 🍏 App Store Apps Not Reported By mas"
VSCODE_TITLE = "### 🔌 VS Code Extensions"

BREWFILE_LABELS = {
    "brew": "Brew formulae (CLI tools)",
    "tap": "Taps (repositories)",
    "cask": "Cask applications",
    "mas": "Mac App Store apps",
    "vscode": "VS Code extensions",
}


def normalize(name: str) -> str:
    """Lowercase letters and digits only. Used for the alias lookup and nothing else."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def pkg_id_matches(pattern: str, pkg_id: str) -> bool:
    """Homebrew matches a cask's pkgutil value as a regex against the whole package id.

    A pattern that does not compile is compared as a plain string instead.
    """
    try:
        return re.fullmatch(pattern, pkg_id) is not None
    except re.error:
        return pattern == pkg_id


# --- Brewfile ------------------------------------------------------------------------


def parse_brewfile(text: str) -> dict:
    """Cask tokens, mas entries, entry counts per kind and the vscode lines of a Brewfile.

    Kinds are counted generically (first word of any `kind "..."` line) because newer
    Homebrew dumps more than brew/cask/mas/vscode/tap: go, cargo, uv, npm, krew, ...
    Tap lines may carry attributes; the first word still works.
    """
    casks = set()
    mas_ids: Dict[int, str] = {}
    mas_names = set()
    counts: Dict[str, int] = defaultdict(int)
    for raw in text.splitlines():
        line = raw.strip()
        kind = re.match(r'^([a-z]+) "', line)
        if kind:
            counts[kind.group(1)] += 1
        cask = re.match(r'^cask\s+"([^"]+)"', line)
        if cask:
            casks.add(cask.group(1))
        mas = re.match(r'^mas\s+"((?:[^"\\]|\\.)*)"\s*,\s*id:\s*(\d+)', line)
        if mas:
            mas_ids[int(mas.group(2))] = mas.group(1)
            mas_names.add(mas.group(1))
    return {"casks": casks, "mas_ids": mas_ids, "mas_names": mas_names, "counts": dict(counts)}


# --- Classification ------------------------------------------------------------------


def classify_apps(scan: dict, brewfile: dict) -> dict:
    """Sort every scanned app into covered / mas lines / ios / local builds / manual.

    First matching rule wins (letters refer to the rule order in the README). Returns
    lists of (name, rule, detail) for `covered` and `skipped`, the mas lines to emit,
    and the manual and build-from-source entries as already formatted `Name, source` text.
    """
    cask_apps: Dict[str, str] = {}  # app name -> cask token
    cask_pkg_patterns: List[Tuple[str, str]] = []  # (pattern, cask token)
    for cask in scan.get("casks", []):
        for app in cask.get("apps", []):
            cask_apps.setdefault(app, cask["token"])
        for pattern in cask.get("pkg_ids", []):
            cask_pkg_patterns.append((pattern, cask["token"]))

    # app name -> package ids that installed it
    packages_of_app: Dict[str, List[str]] = defaultdict(list)
    for pkg in scan.get("packages", []):
        for app in pkg.get("apps", []):
            packages_of_app[app].append(pkg["id"])

    result = {"skipped": [], "covered": [], "mas_lines": {}, "manual": set(), "build": set()}

    def cask_for_package(pkg_id: str) -> Optional[str]:
        for pattern, token in cask_pkg_patterns:
            if pkg_id_matches(pattern, pkg_id):
                return token
        return None

    for app in scan.get("apps", []):
        name, mas_id = app["name"], app.get("mas_id")

        if name in IGNORED_APPS:  # a
            result["skipped"].append((name, "a: ignored app", ""))
            continue
        if name in cask_apps:  # b
            result["covered"].append((name, "b: cask app artifact", cask_apps[name]))
            continue
        via_pkg = next(((p, t) for p, t in ((p, cask_for_package(p)) for p in packages_of_app.get(name, [])) if t), None)
        if via_pkg:  # c
            result["covered"].append((name, "c: cask pkgutil id", f"{via_pkg[1]} ({via_pkg[0]})"))
            continue
        if mas_id is not None and mas_id in brewfile["mas_ids"]:  # d
            result["covered"].append((name, "d: mas id in Brewfile", str(mas_id)))
            continue
        if mas_id is not None and not app.get("ios"):  # e
            result["mas_lines"].setdefault(mas_id, name)
            continue
        if app.get("ios"):  # f
            store = f"https://apps.apple.com/app/id{mas_id}" if mas_id is not None else "App Store id unknown"
            result["manual"].add(f"{name}, App Store iOS app, {store}")
            continue
        alias = APP_BREWFILE_ALIASES.get(normalize(name))  # g
        if alias is not None and (alias in brewfile["casks"] or alias in brewfile["mas_names"]):
            result["covered"].append((name, "g: alias", alias))
            continue
        if name in LOCAL_BUILD_APPS:  # h
            result["build"].add(f"{name}, {LOCAL_BUILD_APPS[name]}")
            continue
        # i
        result["manual"].add(f"{name}, {APP_SOURCES.get(name, 'Category Unknown, manual-download-required')}")
    return result


def classify_packages(scan: dict) -> dict:
    """Sort every scanned package into skipped / covered / listed (first rule wins)."""
    cask_pkg_patterns = [(pattern, cask["token"]) for cask in scan.get("casks", []) for pattern in cask.get("pkg_ids", [])]
    app_names = {app["name"] for app in scan.get("apps", [])}

    result = {"skipped": [], "covered": [], "listed": []}
    for pkg in scan.get("packages", []):
        pkg_id = pkg["id"]
        if pkg_id in IGNORED_PACKAGE_IDS or pkg_id.startswith(tuple(IGNORED_PACKAGE_PREFIXES)):
            result["skipped"].append((pkg_id, "ignored package", ""))
            continue
        token = next((t for pattern, t in cask_pkg_patterns if pkg_id_matches(pattern, pkg_id)), None)
        if token:
            result["covered"].append((pkg_id, "cask pkgutil id", token))
            continue
        apps = pkg.get("apps", [])
        # The installed app's own entry (cask, mas or manual list) represents the package.
        if apps and all(a in app_names for a in apps):
            result["covered"].append((pkg_id, "installed apps are in the scan", ", ".join(apps)))
            continue
        result["listed"].append(pkg_id)
    return result


def describe_package(pkg_id: str) -> str:
    """Curated description, else a "Company Product" title derived from the id."""
    if pkg_id in PACKAGE_DESCRIPTIONS:
        return PACKAGE_DESCRIPTIONS[pkg_id]
    parts = pkg_id.split(".")
    if len(parts) >= 3:
        return f"{parts[1].title()} {parts[-1].replace('-', ' ').title()}"
    return "System package"


def package_prefix(pkg_id: str) -> str:
    return ".".join(pkg_id.split(".")[:2])


def format_package_lines(pkg_ids: List[str]) -> List[str]:
    """One line per package, except vendors with 2+ listed packages get a group:
    a `# prefix.* (N packages) - description` header and one `#   <id>` line per member.
    """
    by_prefix: Dict[str, List[str]] = defaultdict(list)
    for pkg_id in sorted(set(pkg_ids)):
        by_prefix[package_prefix(pkg_id)].append(pkg_id)

    entries = []  # (sort key, lines)
    for prefix, members in by_prefix.items():
        if len(members) >= 2:
            desc = PACKAGE_VENDOR_DESCRIPTIONS.get(prefix) or prefix.split(".")[-1].title()
            lines = [f"# {prefix}.* ({len(members)} packages) - {desc}"] + [f"#   {m}" for m in members]
            entries.append((prefix, lines))
        else:
            entries.append((members[0], [f"# {members[0]} - {describe_package(members[0])}"]))
    return [line for _, lines in sorted(entries) for line in lines]


# --- Output --------------------------------------------------------------------------


def entry_order(entry: str) -> Tuple[str, str]:
    """Sort `Name, source` entries by app name, so "Claude" does not sort after "Claude Code ..."."""
    return entry.split(", ", 1)[0], entry


def quote(name: str) -> str:
    return name.replace("\\", "\\\\").replace('"', '\\"')


def render_bootstrappable(brewfile_text: str, apps: dict, package_lines: List[str]) -> str:
    out = [
        "# ============================================================================",
        "# BOOTSTRAPPABLE BREWFILE",
        "# ============================================================================",
        "# Generated by scripts/create-bootstrappable-brewfile.py from one machine's",
        "# `brew bundle dump` and installed-software scan. It holds no dates, so",
        "# `git diff` shows exactly what was installed or removed since the last run.",
        "#",
        "# Usage:",
        "#   brew bundle install --file='path/to/this/file'",
        "# ============================================================================",
        "# vim: set filetype=brewfile:",
        "",
        "### 🍺 Homebrew",
        "### Software installed via formulae, casks, or Mac App Store ('mas')",
        "",
    ]

    vscode = []
    body = []
    for line in brewfile_text.splitlines():
        # VS Code's built-in settings sync handles extensions, so they are not installed from here.
        if line.strip().startswith("vscode "):
            vscode.append(line.strip())
        else:
            body.append(line)
    while body and not body[-1].strip():
        body.pop()
    out += body

    if apps["mas_lines"]:
        out += ["", MAS_TITLE, "### Installed from the App Store, but missing from `mas list` and so from the Brewfile dump", ""]
        out += [f'mas "{quote(name)}", id: {mas_id}' for mas_id, name in sorted(apps["mas_lines"].items())]

    if vscode:
        out += ["", VSCODE_TITLE, f"### Note: {len(vscode)} VS Code extensions excluded (handled by VS Code sync)", ""]
        out += [f"# {ext}" for ext in sorted(vscode)]

    if apps["manual"]:
        out += ["", MANUAL_TITLE, "### Software found in Applications, but not installed via Homebrew or the App Store", ""]
        out += [f"# {entry}" for entry in sorted(apps["manual"], key=entry_order)]

    if apps["build"]:
        out += ["", BUILD_TITLE, "### Built from source or by this repo's own tooling, so there is nothing to download", ""]
        out += [f"# {entry}" for entry in sorted(apps["build"], key=entry_order)]

    if package_lines:
        out += ["", PACKAGES_TITLE,
                "### System packages not installed by Homebrew, the App Store, and not matched to anything found in Applications",
                "### Installed via .pkg installers", ""]
        out += package_lines

    return "\n".join(out) + "\n"


def render_summary(host: str, brewfile: dict, scan: dict, apps: dict, pkgs: dict) -> str:
    counts = brewfile["counts"]
    ordered = [k for k in BREWFILE_LABELS if k in counts] + sorted(k for k in counts if k not in BREWFILE_LABELS)
    per_vendor: Dict[str, int] = defaultdict(int)
    for pkg_id in pkgs["listed"]:
        per_vendor[package_prefix(pkg_id)] += 1
    groups = sum(1 for n in per_vendor.values() if n >= 2)
    singles = sum(1 for n in per_vendor.values() if n < 2)

    rows = [(BREWFILE_LABELS.get(k, f"{k} entries"), counts[k]) for k in ordered]
    rows += [("Apps in /Applications and ~/Applications", len(scan.get("apps", []))),
             ("Third-party packages (.pkg receipts)", len(scan.get("packages", []))),
             ("Installed casks", len(scan.get("casks", [])))]
    lines = ["# Software Collection Summary", "", f"- **Machine:** {host}", "",
             "## Discovery", "", "| Source | Count |", "|--------|-------|"]
    lines += [f"| {label} | {n} |" for label, n in rows]

    by_rule: Dict[str, int] = defaultdict(int)
    for _, rule, _ in apps["covered"]:
        by_rule[rule] += 1
    lines += ["", "## Matching", "", "| Result | Count |", "|--------|-------|",
              f"| Apps skipped (ignore list) | {len(apps['skipped'])} |"]
    lines += [f"| Apps covered, rule {rule} | {n} |" for rule, n in sorted(by_rule.items())]
    lines += [f"| Packages skipped (ignore list) | {len(pkgs['skipped'])} |",
              f"| Packages covered | {len(pkgs['covered'])} |",
              "", "## Final Results", "",
              f"- **{len(apps['mas_lines'])}** App Store apps added as `mas` lines",
              f"- **{len(apps['manual'])}** apps require manual installation",
              f"- **{len(apps['build'])}** apps are built from source",
              f"- **{len(pkgs['listed'])}** third-party packages remain ({groups} grouped by vendor, {singles} listed singly)",
              "", "## Next Steps", "",
              "Preview a restore, then run it on the new machine:", "",
              "```", f"python3 restore-software.py output/{host}/Brewfile_bootstrappable --dry-run",
              f"python3 restore-software.py output/{host}/Brewfile_bootstrappable", "```"]
    return "\n".join(lines) + "\n"


def write_atomic(path: Path, text: str) -> None:
    """Write via a temp file in the same directory and rename it over `path`, so a crash
    never leaves a half-written file or clobbers a good one."""
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp_name, 0o644)  # mkstemp creates 0600; keep the usual file mode
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def build(brewfile_text: str, scan: dict, host: str, verbose: bool = False) -> Tuple[str, str]:
    """Return (Brewfile_bootstrappable text, SUMMARY.md text). Pure: no I/O."""
    brewfile = parse_brewfile(brewfile_text)
    apps = classify_apps(scan, brewfile)
    pkgs = classify_packages(scan)
    package_lines = format_package_lines(pkgs["listed"])

    if verbose:
        for name, rule, detail in apps["skipped"] + apps["covered"]:
            print(f"   app     {name}: {rule} {detail}".rstrip())
        for pkg_id, rule, detail in pkgs["skipped"] + pkgs["covered"]:
            print(f"   package {pkg_id}: {rule} {detail}".rstrip())

    return (render_bootstrappable(brewfile_text, apps, package_lines),
            render_summary(host, brewfile, scan, apps, pkgs))


def generate(output_dir: Path, verbose: bool = False) -> None:
    brewfile_path = output_dir / "Brewfile"
    scan_path = output_dir / "installed.json"
    for path in (brewfile_path, scan_path):
        if not path.is_file():
            raise SystemExit(f"Error: {path} not found. Run collect-software.sh first.")

    scan = json.loads(scan_path.read_text(encoding="utf-8"))
    bootstrap, summary = build(brewfile_path.read_text(encoding="utf-8"), scan, output_dir.name, verbose)

    write_atomic(output_dir / "Brewfile_bootstrappable", bootstrap)
    write_atomic(output_dir / "SUMMARY.md", summary)

    print(f"Wrote {output_dir.name}/Brewfile_bootstrappable and SUMMARY.md")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create Brewfile_bootstrappable and SUMMARY.md from a collection directory")
    parser.add_argument("output_dir", type=Path, help="Directory holding Brewfile and installed.json")
    parser.add_argument("--verbose", action="store_true", help="Print every covered or skipped item with the rule that matched it")
    args = parser.parse_args()

    if not args.output_dir.is_dir():
        sys.exit(f"Error: output directory does not exist: {args.output_dir}")
    generate(args.output_dir, args.verbose)


if __name__ == "__main__":
    main()

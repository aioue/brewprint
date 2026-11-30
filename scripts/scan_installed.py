#!/usr/bin/env python3

"""
Scan this Mac for installed software and write one JSON file.

The file holds identifiers only (bundle ids, App Store ids, package ids, cask
artifact names), so create-bootstrappable-brewfile.py can match apps, packages and
casks exactly instead of guessing from names:

  apps      every *.app in /Applications and ~/Applications (depth <= 2)
  packages  every non-Apple pkgutil receipt, with the apps it installed
  casks     every installed Homebrew cask, with its app names and package ids

Output is sorted and holds no absolute paths, timestamps or user names, so two scans
of the same machine are byte-identical.

A failing lookup for one item is reported on stderr and leaves that item's fields
empty; the scan carries on. A failing global lookup (brew or pkgutil unavailable)
aborts without writing anything: an empty cask or package list would make the next
Brewfile_bootstrappable list everything as manual.
"""

import argparse
import json
import os
import plistlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional


def warn(message: str) -> None:
    print(f"scan_installed: {message}", file=sys.stderr)


# --- Pure parsing helpers (unit-tested with literal inputs) ---------------------------


def app_names_from_pkg_files(paths: List[str]) -> List[str]:
    """App names (without .app) that a package installed, from `pkgutil --files` output.

    A path names an installed app when its last component ends in .app and no earlier
    component does: "Mullvad VPN.app" and "Applications/Arq.app" count, but the helper
    apps nested in "Mullvad VPN.app/Contents/Frameworks/" do not.
    """
    names = set()
    for path in paths:
        parts = [p for p in path.strip().split("/") if p]
        if not parts or not parts[-1].endswith(".app"):
            continue
        if any(p.endswith(".app") for p in parts[:-1]):
            continue
        names.add(parts[-1][: -len(".app")])
    return sorted(names)


def _app_stem(path: str) -> Optional[str]:
    base = os.path.basename(path.rstrip("/"))
    return base[: -len(".app")] if base.endswith(".app") else None


def parse_cask(cask: dict) -> dict:
    """Reduce one `brew info --cask --json=v2` cask to {token, apps, pkg_ids}.

    apps: basenames (without .app) of the `app` artifacts. The first element is the
    source path inside the cask and may carry a subpath; a `target` renames the
    installed bundle, so both names are kept (an extra name only widens coverage by an
    exact name the cask really installs).
    pkg_ids: every `uninstall` -> `pkgutil` value (a string or a list). Each is a
    regular expression that Homebrew matches against the whole package id.
    """
    apps = set()
    pkg_ids = set()
    for artifact in cask.get("artifacts") or []:
        if not isinstance(artifact, dict):
            continue
        app_entry = artifact.get("app")
        if isinstance(app_entry, list):
            for item in app_entry:
                if isinstance(item, str) and _app_stem(item):
                    apps.add(_app_stem(item))
                elif isinstance(item, dict) and isinstance(item.get("target"), str) and _app_stem(item["target"]):
                    apps.add(_app_stem(item["target"]))
        target = artifact.get("target")
        if app_entry is not None and isinstance(target, str) and _app_stem(target):
            apps.add(_app_stem(target))

        uninstall = artifact.get("uninstall")
        for block in uninstall if isinstance(uninstall, list) else [uninstall]:
            if not isinstance(block, dict):
                continue
            value = block.get("pkgutil")
            for pkg_id in [value] if isinstance(value, str) else (value or []):
                if isinstance(pkg_id, str):
                    pkg_ids.add(pkg_id)
    return {"token": cask["token"], "apps": sorted(apps), "pkg_ids": sorted(pkg_ids)}


def parse_mdls_adam_id(text: str) -> Optional[int]:
    """The App Store id from `mdls -raw -name kMDItemAppStoreAdamID`; None for "(null)"."""
    text = text.strip()
    return int(text) if text.isdigit() else None


# --- System lookups ------------------------------------------------------------------


def run(cmd: List[str], timeout: int = 60) -> str:
    env = dict(os.environ)
    # Collecting is read-only; never let brew spend minutes on an auto-update first.
    env.setdefault("HOMEBREW_NO_AUTO_UPDATE", "1")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])} exited {result.returncode}: {result.stderr.strip()[:200]}")
    return result.stdout


def read_plist(path: Path) -> dict:
    with open(path, "rb") as f:
        return plistlib.load(f)


def scan_app(path: Path) -> dict:
    """Identify one .app bundle. Each field is looked up on its own so one bad plist
    does not discard the others."""
    entry = {"name": path.name[: -len(".app")], "bundle_id": None, "mas_id": None, "ios": False}

    if os.path.lexists(path / "WrappedBundle"):
        # An iOS app from the App Store: a wrapper with no Contents/. The bundle id is
        # in the wrapped bundle, the store id (itemId) in the wrapper's iTunesMetadata.
        entry["ios"] = True
        try:
            entry["bundle_id"] = read_plist(path / "WrappedBundle" / "Info.plist").get("CFBundleIdentifier")
        except Exception as e:
            warn(f"{entry['name']}: no bundle id ({e})")
        try:
            item_id = read_plist(path / "Wrapper" / "iTunesMetadata.plist").get("itemId")
            entry["mas_id"] = int(item_id) if item_id is not None else None
        except Exception as e:
            warn(f"{entry['name']}: no App Store id ({e})")
        return entry

    try:
        entry["bundle_id"] = read_plist(path / "Contents" / "Info.plist").get("CFBundleIdentifier")
    except Exception as e:
        warn(f"{entry['name']}: no bundle id ({e})")

    # Only bundles with a receipt came from the App Store; skip mdls for the rest.
    if (path / "Contents" / "_MASReceipt").is_dir():
        try:
            entry["mas_id"] = parse_mdls_adam_id(run(["mdls", "-raw", "-name", "kMDItemAppStoreAdamID", str(path)], 10))
        except Exception as e:
            warn(f"{entry['name']}: no App Store id ({e})")
    return entry


def find_app_bundles(roots: List[Path]) -> List[Path]:
    """*.app bundles directly in each root or one folder below it (depth <= 2).

    Never looks inside a bundle: nested helper apps are part of their parent.
    """
    found = []
    for root in roots:
        if not root.is_dir():
            continue  # ~/Applications often does not exist
        try:
            children = sorted(root.iterdir())
        except OSError as e:
            warn(f"cannot list a folder in {root.name}: {e}")
            continue
        for child in children:
            if child.name.endswith(".app"):
                found.append(child)
            elif child.is_dir():
                try:
                    found.extend(g for g in sorted(child.iterdir()) if g.name.endswith(".app"))
                except OSError as e:
                    warn(f"cannot list {child.name}: {e}")
    return found


def scan_apps() -> List[dict]:
    roots = [Path("/Applications"), Path.home() / "Applications"]
    apps = []
    for bundle in find_app_bundles(roots):
        try:
            apps.append(scan_app(bundle))
        except Exception as e:  # scan_app already guards its lookups; this is the last net
            warn(f"{bundle.name}: skipped ({e})")
    unique = {(a["name"], a["bundle_id"] or "", a["mas_id"] or 0, a["ios"]): a for a in apps}
    return [unique[k] for k in sorted(unique)]


def scan_packages() -> List[dict]:
    package_ids = [p for p in run(["pkgutil", "--pkgs"]).splitlines() if p and not p.startswith("com.apple.")]
    packages = []
    for pkg_id in sorted(set(package_ids)):
        entry = {"id": pkg_id, "version": None, "apps": []}
        try:
            match = re.search(r"^version: (.*)$", run(["pkgutil", "--pkg-info", pkg_id]), re.M)
            entry["version"] = match.group(1).strip() if match else None
        except Exception as e:
            warn(f"{pkg_id}: no version ({e})")
        try:
            entry["apps"] = app_names_from_pkg_files(run(["pkgutil", "--files", pkg_id], 120).splitlines())
        except Exception as e:
            warn(f"{pkg_id}: could not list files ({e})")
        packages.append(entry)
    return packages


def scan_casks() -> List[dict]:
    data = json.loads(run(["brew", "info", "--cask", "--json=v2", "--installed"], 300))
    casks = []
    for cask in data.get("casks", []):
        try:
            casks.append(parse_cask(cask))
        except Exception as e:
            warn(f"cask {cask.get('token', '?')}: skipped ({e})")
    return sorted(casks, key=lambda c: c["token"])


def write_json_atomic(path: Path, data: dict) -> None:
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan installed apps, packages and casks into one JSON file")
    parser.add_argument("output", type=Path, help="JSON file to write")
    args = parser.parse_args()

    result: Dict[str, list] = {"apps": scan_apps(), "packages": scan_packages(), "casks": scan_casks()}
    write_json_atomic(args.output, result)
    print(f"scanned {len(result['apps'])} apps, {len(result['packages'])} packages, {len(result['casks'])} casks")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"scan_installed: failed: {e}", file=sys.stderr)
        sys.exit(1)

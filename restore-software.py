#!/usr/bin/env python3

"""
Comprehensive software restoration script for macOS.

This script automates the "Restore on New Machine" process described in the README,
installing core software and collected software from a bootstrappable Brewfile.
It also provides detailed reporting on manual installations required.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

# Resolve paths relative to this script's location so the script works when
# called from any working directory.
_SCRIPT_DIR = Path(__file__).resolve().parent


HOMEBREW_INSTALL_URL = "https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh"

# Where the Homebrew installer puts brew (Apple Silicon, Intel). A fresh install
# does not add it to PATH of the running process, so check these directly.
_BREW_CANDIDATES = ("/opt/homebrew/bin/brew", "/usr/local/bin/brew")


def find_brew() -> Optional[str]:
    """Return the path to brew: from PATH, else a known install location."""
    on_path = shutil.which('brew')
    if on_path:
        return on_path
    for candidate in _BREW_CANDIDATES:
        if os.path.exists(candidate):
            return candidate
    return None


def run_command(command: List[str], description: str, failed_steps: List[str]) -> bool:
    """Run a command with progress feedback and return True on success.

    Output is streamed (not captured) because `brew bundle install` can run for
    a long time and prints nothing otherwise. A non-zero exit never stops the
    script: the step is recorded in failed_steps so the manual-install summary
    is still printed and the failure is reported at the end.
    """
    print(f"🔄 {description}...", flush=True)
    try:
        returncode = subprocess.run(command).returncode
    except OSError as e:
        print(f"❌ {description} failed: {e}")
        failed_steps.append(description)
        return False
    if returncode == 0:
        print(f"✅ {description} completed successfully")
        return True
    print(f"❌ {description} failed (exit status {returncode})")
    failed_steps.append(description)
    return False


def check_homebrew_installed() -> bool:
    """Check if Homebrew is installed."""
    return find_brew() is not None


def install_homebrew() -> bool:
    """Install Homebrew. Return True on success."""
    print("🍺 Installing Homebrew...")
    # Equivalent to the documented /bin/bash -c "$(curl -fsSL <url>)". The script
    # text has to be fetched first and passed as the -c argument; passing the
    # literal "$(curl ...)" string would make bash run it as a command name.
    try:
        fetched = subprocess.run(
            ['curl', '-fsSL', HOMEBREW_INSTALL_URL],
            capture_output=True, text=True, timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"❌ Could not download the Homebrew installer: {e}")
        return False
    if fetched.returncode != 0 or not fetched.stdout.strip():
        print("❌ Could not download the Homebrew installer")
        if fetched.stderr:
            print(f"   stderr: {fetched.stderr.strip()}")
        return False

    # Interactive (sudo prompt, Enter to continue), so stdio is inherited.
    result = subprocess.run(['/bin/bash', '-c', fetched.stdout])
    if result.returncode != 0:
        print("❌ Homebrew installation failed")
        return False
    print("✅ Homebrew installation completed")
    return True


def parse_brewfile_for_manual_apps(brewfile_path: Path) -> Tuple[List[str], List[str], int, List[str]]:
    """Parse a Brewfile to extract manual installation requirements.

    Returns (manual_apps, third_party_packages, vscode_extensions_count, build_apps).
    A grouped package entry (`# org.x.* (3 packages) - desc`) is one entry; its
    `#   <id>` member lines carry no ' - ' and are not entries.
    """
    manual_apps = []
    third_party_packages = []
    build_apps = []
    vscode_extensions_count = 0

    if not brewfile_path.exists():
        return manual_apps, third_party_packages, vscode_extensions_count, build_apps

    with open(brewfile_path, 'r') as f:
        content = f.read()

    # Extract VS Code extensions count from the note
    vscode_match = re.search(r'Note: (\d+) VS Code extensions excluded', content)
    if vscode_match:
        vscode_extensions_count = int(vscode_match.group(1))

    # Section headers are lines starting with '###'. Entries are '# ' lines, and
    # their text (e.g. a download URL with '=') says nothing about structure.
    # The '###' lines directly after a title are its description and do not end
    # the section; any other '###' line (even after a blank line) starts or ends one.
    manual_section = False
    build_section = False
    third_party_section = False
    in_title_block = False

    for line in content.split('\n'):
        line = line.strip()

        if line.startswith('###'):
            if in_title_block:
                continue
            in_title_block = True
            manual_section = 'Manual Installation Required' in line
            build_section = 'Build From Source' in line
            third_party_section = 'Third-Party Package Installations Required' in line
            continue

        in_title_block = False

        if manual_section and line.startswith('# ') and ', ' in line and not line.startswith('# Note:') and not line.startswith('# Excluded'):
            # Extract app name and source: # AppName, Category, Source
            manual_apps.append(line[2:].strip())
        elif build_section and line.startswith('# ') and ', ' in line:
            # Extract app name and where its source is: # AppName, source
            build_apps.append(line[2:].strip())
        elif third_party_section and line.startswith('# ') and ' - ' in line:
            # Extract package info: # package.id - Description
            third_party_packages.append(line[2:].strip())

    return manual_apps, third_party_packages, vscode_extensions_count, build_apps


def package_count(package_info: str) -> int:
    """Packages one entry stands for: N for a group header '# prefix.* (N packages) - ...', else 1."""
    match = re.match(r'^\S+\.\* \((\d+) packages\) - ', package_info)
    return int(match.group(1)) if match else 1


def main():
    parser = argparse.ArgumentParser(
        description="Comprehensive software restoration for macOS"
    )
    parser.add_argument(
        "bootstrappable_brewfile",
        type=Path,
        help="Path to the Brewfile_bootstrappable to restore from"
    )
    parser.add_argument(
        "--core-brewfile",
        type=Path,
        default=_SCRIPT_DIR / "Brewfile_core-software",
        help="Path to core software Brewfile (default: Brewfile_core-software next to this script)"
    )
    parser.add_argument(
        "--skip-homebrew-install",
        action="store_true",
        help="Skip Homebrew installation check/install"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without actually installing anything"
    )

    args = parser.parse_args()

    print("🎯 === COMPREHENSIVE SOFTWARE RESTORATION ===")
    print(f"   Bootstrappable Brewfile: {args.bootstrappable_brewfile}")
    print(f"   Core Software Brewfile: {args.core_brewfile}")
    print()

    # Validate files exist
    if not args.bootstrappable_brewfile.exists():
        print(f"❌ Error: Bootstrappable Brewfile not found: {args.bootstrappable_brewfile}")
        sys.exit(1)

    if not args.core_brewfile.exists():
        print(f"⚠️  Warning: Core software Brewfile not found: {args.core_brewfile}")
        print("   Skipping core software installation")
        args.core_brewfile = None

    if args.dry_run:
        print("🔍 DRY RUN MODE - No actual installations will be performed")
        print()

    failed_steps: List[str] = []

    # Step 1: Check/Install Homebrew
    if not args.skip_homebrew_install:
        if not check_homebrew_installed():
            if args.dry_run:
                print("🔍 Would install Homebrew")
            elif not install_homebrew():
                failed_steps.append("Installing Homebrew")
        else:
            print("✅ Homebrew is already installed")
    else:
        print("⏭️  Skipping Homebrew installation check")

    print()

    # Looked up after the install step: a fresh install is not on this process's PATH.
    brew = find_brew()
    if not args.dry_run and brew is None:
        print("❌ brew not found, skipping the Brewfile installs")
        failed_steps.append("Locating brew")

    # Step 2: Install core software
    if args.core_brewfile:
        if args.dry_run:
            print(f"🔍 Would install core software from: {args.core_brewfile}")
        elif brew:
            run_command(
                [brew, 'bundle', 'install', f'--file={args.core_brewfile}'],
                "Installing core essential software",
                failed_steps,
            )

    print()

    # Step 3: Install collected software
    if args.dry_run:
        print(f"🔍 Would install collected software from: {args.bootstrappable_brewfile}")
    elif brew:
        run_command(
            [brew, 'bundle', 'install', f'--file={args.bootstrappable_brewfile}'],
            "Installing collected software from bootstrappable Brewfile",
            failed_steps,
        )

    print()

    # Step 4: Parse and report manual installation requirements
    manual_apps, third_party_packages, vscode_extensions_count, build_apps = parse_brewfile_for_manual_apps(args.bootstrappable_brewfile)

    print("📊 === RESTORATION SUMMARY ===")
    print()

    # VS Code Extensions Report
    if vscode_extensions_count > 0:
        print(f"📦 VS Code Extensions: {vscode_extensions_count} extensions were excluded")
        print("   These extensions are best managed through VS Code's built-in sync:")
        print("   1. Sign into VS Code with your Microsoft/GitHub account")
        print("   2. Enable Settings Sync in VS Code preferences")
        print("   3. Your extensions will automatically sync across machines")
        print()

    # Manual Apps Report
    if manual_apps:
        print(f"🔧 Manual App Installations Required: {len(manual_apps)} applications")
        print("   The following applications need to be downloaded and installed manually:")
        print()
        for i, app_info in enumerate(manual_apps, 1):
            # Parse format: "AppName, Category, Source"
            parts = app_info.split(', ', 2)
            app_name = parts[0]
            category = parts[1] if len(parts) > 1 else "Category unknown"
            source = parts[2] if len(parts) > 2 else "Source unknown"
            print(f"   {i:2d}. {app_name}")
            print(f"       Category: {category}")
            print(f"       Source: {source}")
        print()

    # Build From Source Report
    if build_apps:
        print(f"🛠  Apps To Build From Source: {len(build_apps)} applications")
        print("   These are built locally (or by this repo's tooling), not downloaded:")
        print()
        for i, app_info in enumerate(build_apps, 1):
            # Parse format: "AppName, source"
            app_name, _, source = app_info.partition(', ')
            print(f"   {i:2d}. {app_name}")
            print(f"       Source: {source}")
        print()

    # Third-Party Packages Report
    if third_party_packages:
        total_packages = sum(package_count(p) for p in third_party_packages)
        print(f"📦 Third-Party Package Installations: {len(third_party_packages)} entries, {total_packages} system packages")
        print("   The following system packages were previously installed via .pkg files:")
        print()
        for i, package_info in enumerate(third_party_packages, 1):
            parts = package_info.split(' - ', 1)
            package_id = parts[0]
            description = parts[1] if len(parts) > 1 else "No description"
            print(f"   {i:2d}. {package_id}")
            print(f"       Description: {description}")
        print()

    # File Locations
    if manual_apps or build_apps or third_party_packages:
        # Calculate relative path from current directory
        try:
            rel_path = args.bootstrappable_brewfile.relative_to(Path.cwd())
        except ValueError:
            rel_path = args.bootstrappable_brewfile

        print("📍 Detailed Information:")
        print(f"   Full details can be found in: {rel_path}")
        print()
        print("💡 Installation Tips:")
        print("   • Manual apps: Look for download links in the app source information")
        print("   • Check if apps are available in the Mac App Store as alternatives")
        print("   • Third-party packages: These may be drivers, enterprise software, or system utilities")
        print("   • Some packages may no longer be needed on newer macOS versions")
        print("   • Always verify software from trusted sources before installation")

    print()
    if failed_steps:
        print("⚠️  Software restoration finished with failures")
    else:
        print("🎉 Software restoration process completed!")

    if manual_apps or build_apps or third_party_packages:
        total_manual = len(manual_apps) + len(build_apps) + len(third_party_packages)
        print(f"   📋 Review {total_manual} manual installation{'s' if total_manual != 1 else ''} listed above")
    else:
        if not failed_steps:
            print("   🚀 All software has been automatically installed!")

    if failed_steps:
        print()
        print("❌ Failed steps:")
        for step in failed_steps:
            print(f"   • {step}")
        sys.exit(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
System settings configuration script for new Mac setup.

This script configures various system settings including:
- Dock configuration (size, position, apps)
- Removing default dock items
- Adding specific apps to dock in order
- Other system preferences

Note: This contains entirely personal preferences and is probably
of no value to anyone else.
"""

import argparse
import glob
import os
import subprocess
from typing import List


def run_command(cmd: List[str], check: bool = True) -> subprocess.CompletedProcess:
    """Run a shell command and return the result."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=check)
    except subprocess.CalledProcessError as e:
        # Only reachable with check=True; with check=False subprocess never raises.
        print(f"Error running command {' '.join(cmd)}: {e}")
        raise


def dock_remove_defaults():
    """Remove default applications from the dock."""
    print("Removing default applications from dock...")
    
    # Default apps to remove from dock  
    default_apps = [
        "Mail",
        "Messages",
        "FaceTime",
        "Photos",
        "Maps",
        "News",
        "TV",
        "Music",
        "Podcasts",
        "App Store",
        "System Settings",
        "System Preferences",
        "Launchpad",
        "Calendar",
        "Contacts",
        "Reminders",
        "Notes"
    ]
    
    for app in default_apps:
        cmd = ["dockutil", "--remove", app, "--no-restart"]
        run_command(cmd, check=False)  # Don't fail if app not in dock


def dock_add_apps():
    """Organize dock apps in preferred order."""
    print("Checking dock organization...")
    
    # Preferred dock order: finder, safari, brave, chrome, bitwarden, vs-code, cursor, iterm2, obsidian, signal, discord, spotify, vlc, freeform
    preferred_dock_order = [
        ("Finder", "/System/Library/CoreServices/Finder.app"),  # Built-in (should already be there)
        ("Safari", "/Applications/Safari.app"),  # Built-in
        ("Brave Browser", "/Applications/Brave Browser.app"),
        ("Google Chrome", "/Applications/Google Chrome.app"), 
        ("Bitwarden", "/Applications/Bitwarden.app"),
        ("Visual Studio Code", "/Applications/Visual Studio Code.app"),
        ("Cursor", "/Applications/Cursor.app"),
        ("iTerm", "/Applications/iTerm.app"),
        ("Obsidian", "/Applications/Obsidian.app"),
        ("Signal", "/Applications/Signal.app"),
        ("Discord", "/Applications/Discord.app"),
        ("Spotify", "/Applications/Spotify.app"),
        ("VLC", "/Applications/VLC.app"),
        ("Freeform", "/System/Applications/Freeform.app")  # Built-in
    ]
    
    # Only remove and re-add apps that we're explicitly managing
    print("Organizing dock apps in preferred order...")
    
    # Get current dock list to see what needs repositioning
    current_dock = run_command(["dockutil", "--list"], check=False)
    
    # Only remove the specific apps we're going to reorder (not everything!)
    apps_to_reorder = [name for name, path in preferred_dock_order if name != "Finder"]
    
    print("Temporarily removing apps that need repositioning...")
    for app_name in apps_to_reorder:
        run_command(["dockutil", "--remove", app_name, "--no-restart"], check=False)
    
    # Now add them back in the correct order
    print("Adding apps back in preferred order...")
    position = 2  # Start after Finder (position 1)
    
    for app_name, app_path in preferred_dock_order:
        # Skip Finder as it's always in the dock by default at position 1
        if app_name == "Finder":
            continue
            
        if os.path.exists(app_path):
            # Check if app is already in dock before adding
            check_result = run_command(["dockutil", "--find", app_name], check=False)
            if check_result.returncode == 0:
                print(f"{app_name} already in dock, skipping")
            else:
                cmd = ["dockutil", "--add", app_path, "--position", str(position), "--no-restart"]
                result = run_command(cmd, check=False)
                if result.returncode == 0:
                    print(f"Added {app_name} to dock at position {position}")
                else:
                    print(f"Warning: Failed to add {app_name} to dock (dockutil error)")
            position += 1
        else:
            print(f"Warning: Could not find {app_name} at {app_path}")


def dock_configure():
    """Configure dock appearance and behavior."""
    print("Configuring dock settings...")
    
    # Dock size (smaller = more compact)
    run_command(["defaults", "write", "com.apple.dock", "tilesize", "-int", "48"])
    
    # Dock magnification (whether to show the hovered app in a larger size)
    run_command(["defaults", "write", "com.apple.dock", "magnification", "-bool", "false"])
    
    # Dock magnification size
    run_command(["defaults", "write", "com.apple.dock", "largesize", "-int", "64"])
    
    # Dock position (bottom)
    run_command(["defaults", "write", "com.apple.dock", "orientation", "-string", "bottom"])
    
    # Auto-hide dock
    run_command(["defaults", "write", "com.apple.dock", "autohide", "-bool", "false"])
    
    # Show recent applications in dock
    run_command(["defaults", "write", "com.apple.dock", "show-recents", "-bool", "false"])
    
    # Minimize windows into application icon
    run_command(["defaults", "write", "com.apple.dock", "minimize-to-application", "-bool", "true"])
    
    # Show indicators for open applications
    run_command(["defaults", "write", "com.apple.dock", "show-process-indicators", "-bool", "true"])


def configure_system_preferences():
    """Configure various system preferences."""
    print("Configuring system preferences...")
    
    # Disable automatic capitalization
    run_command(["defaults", "write", "NSGlobalDomain", "NSAutomaticCapitalizationEnabled", "-bool", "false"])
    
    # Disable automatic period substitution
    run_command(["defaults", "write", "NSGlobalDomain", "NSAutomaticPeriodSubstitutionEnabled", "-bool", "false"])
    
    # Disable automatic quote substitution
    run_command(["defaults", "write", "NSGlobalDomain", "NSAutomaticQuoteSubstitutionEnabled", "-bool", "false"])
    
    # Disable automatic dash substitution
    run_command(["defaults", "write", "NSGlobalDomain", "NSAutomaticDashSubstitutionEnabled", "-bool", "false"])
    
    # Show all filename extensions
    run_command(["defaults", "write", "NSGlobalDomain", "AppleShowAllExtensions", "-bool", "true"])
    
    # Show path bar in Finder
    run_command(["defaults", "write", "com.apple.finder", "ShowPathbar", "-bool", "true"])
    
    # Show status bar in Finder
    run_command(["defaults", "write", "com.apple.finder", "ShowStatusBar", "-bool", "true"])
    
    # Keep folders on top when sorting by name
    run_command(["defaults", "write", "com.apple.finder", "FXSortFoldersFirst", "-bool", "true"])
    
    # Disable the warning when changing file extensions
    run_command(["defaults", "write", "com.apple.finder", "FXEnableExtensionChangeWarning", "-bool", "false"])
    
    # Use list view in all Finder windows by default
    run_command(["defaults", "write", "com.apple.finder", "FXPreferredViewStyle", "-string", "Nlsv"])
    
    # Disable the warning before emptying the Trash
    run_command(["defaults", "write", "com.apple.finder", "WarnOnEmptyTrash", "-bool", "false"])
    
    # No shell is involved, so "~" must be expanded here.
    finder_plist = os.path.expanduser("~/Library/Preferences/com.apple.finder.plist")

    # Desktop icon view settings (simplified approach)
    # Enable snap-to-grid for icons on the desktop
    run_command(["/usr/libexec/PlistBuddy", "-c", "Set :DesktopViewSettings:IconViewSettings:arrangeBy grid", finder_plist], check=False)
    
    # Set grid spacing for desktop icons
    run_command(["/usr/libexec/PlistBuddy", "-c", "Set :DesktopViewSettings:IconViewSettings:gridSpacing 100", finder_plist], check=False)
    
    # Set the size of desktop icons
    run_command(["/usr/libexec/PlistBuddy", "-c", "Set :DesktopViewSettings:IconViewSettings:iconSize 64", finder_plist], check=False)
    
    # Add home folder to Finder sidebar favorites
    home_path = os.path.expanduser("~")
    print(f"Adding home folder ({home_path}) to Finder sidebar favorites...")
    run_command(["sfltool", "add-item", "com.apple.LSSharedFileList.FavoriteItems", home_path], check=False)


def configure_iterm2():
    """Configure iTerm2: Guake-style dropdown hotkey window bound to the
    Section key (§), clipboard access for terminal apps (e.g. OSC 52 over
    ssh), copy-on-select, and shell integration for the current user's shell.
    """
    print("Configuring iTerm2...")

    home = os.path.expanduser("~")

    # Guake-style dropdown profile, hotkey binding included (Has Hotkey /
    # HotKey Characters / HotKey Key Code are baked into the JSON itself).
    # iTerm2 reloads dynamic profiles live if it's running.
    dynamic_profiles_dir = os.path.join(
        home, "Library", "Application Support", "iTerm2", "DynamicProfiles"
    )
    os.makedirs(dynamic_profiles_dir, exist_ok=True)
    src_profile = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "home", ".config", "iterm2", "DynamicProfiles", "guake-dropdown.json",
    )
    if os.path.exists(src_profile):
        run_command(["cp", src_profile, os.path.join(dynamic_profiles_dir, "guake-dropdown.json")], check=False)

    # Let terminal apps read/write the system clipboard (needed for OSC 52
    # over ssh) and copy selected text to the clipboard automatically.
    run_command(["defaults", "write", "com.googlecode.iTerm2", "AllowClipboardAccess", "-bool", "true"])
    run_command(["defaults", "write", "com.googlecode.iTerm2", "SelectionCopiesText", "-bool", "true"])

    # Shell integration (command status marks, cmd-click to jump between
    # command output, etc).
    shell_integration_src = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "home", ".iterm2_shell_integration.zsh",
    )
    shell_integration_dst = os.path.join(home, ".iterm2_shell_integration.zsh")
    if os.path.exists(shell_integration_src):
        run_command(["cp", shell_integration_src, shell_integration_dst], check=False)

    zshrc = os.path.join(home, ".zshrc")
    source_line = 'test -e "${HOME}/.iterm2_shell_integration.zsh" && source "${HOME}/.iterm2_shell_integration.zsh"\n'
    already_present = False
    if os.path.exists(zshrc):
        with open(zshrc) as f:
            already_present = "iterm2_shell_integration" in f.read()
    if not already_present:
        with open(zshrc, "a") as f:
            f.write("\n" + source_line)

    print("iTerm2 configured: 'Dropdown' hotkey window bound to Section key (§).")


def configure_hostname(target_local_hostname: str, target_computer_name: str):
    """Configure system hostname to prevent corruption and ensure clean naming."""
    print("Checking hostname configuration...")
    
    # Check current LocalHostName
    result = run_command(["scutil", "--get", "LocalHostName"], check=False)
    current_local_hostname = result.stdout.strip() if result.returncode == 0 else ""
    
    if current_local_hostname != target_local_hostname:
        print(f"Setting LocalHostName from '{current_local_hostname}' to '{target_local_hostname}'")
        run_command(["sudo", "scutil", "--set", "LocalHostName", target_local_hostname])
    else:
        print(f"LocalHostName already set to '{target_local_hostname}'")
    
    # Check current ComputerName
    result = run_command(["scutil", "--get", "ComputerName"], check=False)
    current_computer_name = result.stdout.strip() if result.returncode == 0 else ""
    
    if current_computer_name != target_computer_name:
        print(f"Setting ComputerName from '{current_computer_name}' to '{target_computer_name}'")
        run_command(["sudo", "scutil", "--set", "ComputerName", target_computer_name])
    else:
        print(f"ComputerName already set to '{target_computer_name}'")
    
    # Check that HostName is unset (good for preventing corruption)
    result = run_command(["scutil", "--get", "HostName"], check=False)
    if result.returncode == 0:
        current_hostname = result.stdout.strip()
        if current_hostname:
            print(f"Unsetting HostName (was '{current_hostname}') to prevent corruption")
            run_command(["sudo", "scutil", "--set", "HostName", ""], check=False)
        else:
            print("HostName already unset (good)")
    else:
        print("HostName not set (good)")



def restart_dock():
    """Restart the dock to apply changes."""
    print("Restarting dock to apply changes...")
    run_command(["killall", "Dock"])


def restart_finder():
    """Restart Finder to apply changes."""
    print("Restarting Finder to apply changes...")
    run_command(["killall", "Finder"])


def launch_applications():
    """Launch applications that should be running after setup."""
    print("Launching applications...")
    
    # Applications to launch after setup
    apps_to_launch = []

    # The cask installs a versioned bundle (Alfred 5.app, Alfred 6.app, ...), so
    # match by glob and take the newest by name.
    alfred_apps = sorted(glob.glob("/Applications/Alfred*.app"))
    if alfred_apps:
        apps_to_launch.append((os.path.basename(alfred_apps[-1])[:-len(".app")], alfred_apps[-1]))
    else:
        print("Warning: Could not find Alfred in /Applications")
    # Add more apps here as needed
    # apps_to_launch.append(("Docker", "/Applications/Docker.app"))
    
    for app_name, app_path in apps_to_launch:
        if os.path.exists(app_path):
            print(f"Launching {app_name}...")
            run_command(["open", app_path], check=False)
        else:
            print(f"Warning: Could not find {app_name} at {app_path}")


def check_dockutil():
    """Check if dockutil is installed, install if not."""
    result = run_command(["which", "dockutil"], check=False)
    if result.returncode != 0:
        print("dockutil not found. Installing...")
        run_command(["brew", "install", "dockutil"])
    else:
        print("dockutil found.")


def main():
    """Main function to run all system configuration."""
    parser = argparse.ArgumentParser(description="Configure system settings on a new Mac")
    parser.add_argument("--hostname", metavar="NAME",
                        help="set LocalHostName (the .local / terminal prompt name); "
                             "without it hostname configuration is skipped")
    parser.add_argument("--computer-name", metavar="NAME",
                        help="set ComputerName (default: same as --hostname)")
    args = parser.parse_args()

    print("Setting up system settings for new Mac...")
    
    # Configure hostname early to prevent corruption
    if args.hostname:
        configure_hostname(args.hostname, args.computer_name or args.hostname)
    else:
        print("No --hostname given, skipping hostname configuration")
    
    # Check for dockutil
    check_dockutil()
    
    # Configure dock
    dock_remove_defaults()
    dock_add_apps()
    dock_configure()
    
    # Configure system preferences
    configure_system_preferences()

    # Configure iTerm2 (dropdown hotkey window, clipboard settings, shell integration)
    configure_iterm2()

    # Restart services to apply changes
    restart_dock()
    restart_finder()
    
    # Launch applications that should be running
    launch_applications()
    
    print("System settings configuration complete!")
    print("\nNote: Some settings may require a system restart to take full effect.")
    print("You may need to manually approve some security settings in System Preferences > Security & Privacy.")
    if args.hostname:
        print(f"LocalHostName is now '{args.hostname}'; new terminal sessions will show it.")


if __name__ == "__main__":
    main() 
#!/usr/bin/env python3

"""
App source mappings and curated rules for software collection.

Apps and packages are matched by identifiers (cask artifacts, package ids, App Store
ids), never by name similarity. These tables only hold what no identifier can say:
where an app comes from, what a package is, and what to leave out.

1. APP_SOURCES - where to get an app that must be installed by hand
2. LOCAL_BUILD_APPS - apps built from source or by this repo, with where the source is
3. APP_BREWFILE_ALIASES - escape hatch for an app that a Brewfile entry covers but no id links
4. PACKAGE_DESCRIPTIONS / PACKAGE_VENDOR_DESCRIPTIONS - what a listed package (or group) is
5. IGNORED_APPS / IGNORED_PACKAGE_PREFIXES / IGNORED_PACKAGE_IDS - entries to leave out
"""

# =============================================================================
# Manual Installation Sources
# =============================================================================
# Mapping of app names to their sources for manual installation comments.
# Only apps that the identifier rules leave uncovered reach this table. Source
# apps and Ansible-built apps live in LOCAL_BUILD_APPS instead.
# Categories: ~25 high-level groups for browsing and organization
APP_SOURCES = {
    # Adobe
    "Adobe Acrobat": "Productivity, adobe.com/acrobat",
    "Adobe Lightroom": "Photography, adobe.com/products/photoshop-lightroom",
    "Adobe Lightroom Classic": "Photography, adobe.com/products/photoshop-lightroom-classic",

    # Affinity
    "Affinity Designer 2": "Design, affinity.serif.com",
    "Affinity Photo 2": "Photography, affinity.serif.com",
    "Affinity Publisher 2": "Design, affinity.serif.com",

    # Apple built-in / bundled apps
    "GarageBand": "Audio, Built-in macOS app",
    "iMovie": "Video, Built-in macOS app",
    "Keynote": "Office Suite, Built-in macOS app",
    "Numbers": "Office Suite, Built-in macOS app",
    "Pages": "Office Suite, Built-in macOS app",
    "Xcode": "Development, Mac App Store (developer.apple.com/xcode)",

    # Productivity & Launchers
    "Alfred 4": "Productivity, alfredapp.com (legacy version)",
    "Alfred 5": "Productivity, alfredapp.com",
    "Anydo": "Productivity, any.do",
    "AutoClicker": "Automation, autoclicker.app",
    "Bartender 6": "Utility, macbartender.com",
    "BetterTouchTool": "Automation, folivora.ai",

    # Blackmagic / DaVinci
    "Blackmagic Proxy Generator Lite": "Video, blackmagicdesign.com",
    "Blackmagic RAW Player": "Video, blackmagicdesign.com",
    "Blackmagic RAW Speed Test": "Utility, blackmagicdesign.com",
    "DaVinci Control Panels Setup": "Video, blackmagicdesign.com",
    "DaVinci Remote Monitor": "Video, blackmagicdesign.com",
    "DaVinci Resolve": "Video, blackmagicdesign.com/products/davinciresolve",
    "Fairlight Studio Utility": "Audio, blackmagicdesign.com",

    # Browsers
    "Safari Technology Preview": "Browser, developer.apple.com/safari/technology-preview",
    "Tor Browser": "Browser, torproject.org",
    "Zen": "Browser, zen-browser.app",
    "Arc": "Browser, arc.net",
    "Brave Browser": "Browser, brave.com",
    "Firefox": "Browser, mozilla.org/firefox",
    "Google Chrome": "Browser, google.com/chrome",
    "Safari": "Browser, Built-in macOS browser",

    # Communication
    "Telegram": "Communication, macos.telegram.org",
    "Claude": "AI Assistant, claude.ai (anthropic.com)",
    "Discord": "Communication, discord.com",
    "Microsoft Outlook": "Communication, microsoft.com/outlook",
    "Microsoft Teams": "Communication, microsoft.com/teams",
    "Signal": "Communication, signal.org",
    "Slack": "Communication, slack.com",

    # Design & Creative
    "FontForge": "Design, fontforge.org",
    "GIMP-2.10": "Design, gimp.org",
    "Inkscape": "Design, inkscape.org",
    "Super Vectorizer Pro": "Design, Mac App Store",

    # Development
    "Antigravity": "Development, antigravity.google",
    "ChatGPT": "AI Assistant, chatgpt.com/download",
    # Registered by Claude Code itself on first run; nothing to install
    "Claude Code URL Handler": "Development, created by Claude Code (no install needed)",
    "Beyond Compare": "Development, scootersoftware.com",
    "Cursor": "Development, cursor.so",
    "DB Browser for SQLite": "Development, sqlitebrowser.org",
    "Docker": "Development, docker.com",
    "GitHub Desktop": "Development, desktop.github.com",
    "Gitify": "Development, gitify.io",
    "IDLE": "Development, Bundled with Python (python.org)",
    "Notable": "Productivity, notable.app",
    "Postman": "Development, postman.com",
    "Python Launcher": "Development, Bundled with Python (python.org)",
    "Reality Converter": "Development, Apple Developer Tools",
    "Sequel Pro": "Development, sequelpro.com",
    "Tinkerwell": "Development, tinkerwell.app",
    "Visual Studio Code": "Development, code.visualstudio.com",

    # Epson Printer/Scanner
    "Epson Connect Printer Setup": "Printer Utility, epson.com/connect",
    "EPSON Manuals": "Printer Utility, epson.com",
    "Epson Photo+": "Printer Utility, epson.com",
    "Epson Print Layout": "Printer Utility, epson.com",
    "Epson Scan 2": "Scanner Utility, epson.com",
    "Epson Scan 2 Utility": "Scanner Utility, epson.com",
    "Epson ScanSmart": "Scanner Utility, epson.com",
    "EPSON Software Updater": "Printer Utility, epson.com",
    "EpsonPhotoPlusTool": "Printer Utility, epson.com",
    "Event Manager": "Printer Utility, epson.com",

    # Gaming
    "Battle.net": "Gaming, battle.net",
    "Dota 2": "Gaming, Steam (store.steampowered.com)",
    "Minecraft": "Gaming, minecraft.net",
    "mudlet": "Gaming, mudlet.net",
    "Organ Trail Director's Cut": "Gaming, hatsproductions.com",
    "Starsector": "Gaming, fractalsoftworks.com",
    "Steam": "Gaming, steampowered.com",

    # Google
    "Google Docs": "Office Suite, Chrome PWA (docs.google.com)",
    "Google Sheets": "Office Suite, Chrome PWA (sheets.google.com)",
    "Google Slides": "Office Suite, Chrome PWA (slides.google.com)",

    # IoT / Smart Home
    "Marshall": "Audio, marshallheadphones.com",
    "Tapo": "IoT, tp-link.com/tapo",

    # Microsoft Office
    "Microsoft Excel": "Office Suite, microsoft.com/excel",
    "Microsoft OneNote": "Productivity, microsoft.com/onenote",
    "Microsoft PowerPoint": "Office Suite, microsoft.com/powerpoint",
    "Microsoft Word": "Office Suite, microsoft.com/word",
    "OneDrive": "Cloud Storage, microsoft.com/onedrive",

    # Audio & Music
    "FL Studio 20": "Audio, image-line.com",

    # Networking & Remote Access
    # The standalone (non-App Store) build; bundle ID io.tailscale.ipn.macsys
    "Tailscale": "Networking, tailscale.com/download (standalone build)",
    "BIG-IP Edge Client": "Networking, f5.com",
    "DEPNotify": "Enterprise, gitlab.com/Mactroll/DEPNotify",
    "GoToMeeting": "Networking, gotomeeting.com",
    "NoMAD": "Enterprise, nomad.menu",
    "NoMachine": "Networking, nomachine.com",
    "OpenVPN Connect": "Networking, openvpn.net",
    "StableNetGUI": "Networking, infosim.net",
    "WiFiman Desktop": "Networking, ui.com/wifiman",
    "Windows App": "Networking, microsoft.com/windows-app",
    "zoom.us": "Networking, zoom.us",

    # Productivity & Note Taking
    "Joplin": "Productivity, joplinapp.org",
    "Obsidian": "Productivity, obsidian.md",

    # Photography / Camera
    "OM Capture": "Photography, getolympus.com/om-system",
    "OM Workspace": "Photography, getolympus.com/om-system",

    # Security & Authentication
    "GPG Keychain": "Security, gpgtools.org",
    "Endpoint Security for Mac": "Security, bitdefender.com",
    "EndpointSecurityforMacUninstaller": "Security, bitdefender.com",
    "F5 Endpoint Inspector": "Security, f5.com",
    "KeePassXC": "Security, keepassxc.org",
    "SecurityNetworkInstallerApp": "Enterprise, corporate-managed",
    "SecuritySpy 2": "Security, bensoftware.com/securityspy",
    "YubiKey Manager": "Security, yubico.com",
    "Yubico Authenticator": "Security, yubico.com",

    # Storage & Backup
    "Arq": "Storage, arqbackup.com",
    "Cryptomator": "Storage, cryptomator.org",
    "HyperBackupExplorer": "Storage, synology.com",
    "IPFS Desktop": "Storage, ipfs.io",

    # System & Utilities
    "LogUI": "Utility, eclecticlight.co",
    "Qudelix Menu Bar": "Audio, github.com/FrankieMa77/qudelix",
    "QuickLook Video": "Utility, github.com/Marginal/QLVideo",
    "AI Voice Dictation": "Utility, wisprflow.ai",
    "balenaEtcher": "Utility, balena.io/etcher",
    "Company Portal": "Enterprise, microsoft.com/intune",
    "CP210xVCPDriver": "Utility, silabs.com",
    "DinoXcope": "Utility, dino-lite.com",
    "Flying Logic": "Productivity, flyinglogic.com",
    "GrandPerspective": "Utility, grandperspectiv.sourceforge.net",
    "Granola": "Productivity, granola.so",
    "HandBrake": "Video, handbrake.fr",
    "iTermBrowserPlugin": "Development, iterm2.com",
    "iTerm": "Development, iterm2.com",
    "LyX": "Office Suite, lyx.org",
    "MakeMKV": "Video, makemkv.com",
    "MonitorControl": "Utility, github.com/MonitorControl/MonitorControl",
    "MQTT Explorer": "Development, mqtt-explorer.com",
    "NBI Self Service": "Enterprise, jamf.com",
    "OpenMTP": "Utility, ganeshrvel.github.io/openmtp",
    "SD Card Formatter": "Utility, sdcard.org/downloads/formatter",
    "SamsungMagician": "Storage, samsung.com",
    "SoundSource": "Audio, rogueamoeba.com/soundsource",
    "Spotify": "Audio, spotify.com",
    "SquirrelDisk": "Utility, squirreldisk.com",
    "Star Micronics Cloud": "Utility, starmicronics.com",
    "Support": "Enterprise, jamf.com",
    "SynologyAssistant": "Storage, synology.com",
    "Transmission": "Utility, transmissionbt.com",
    "Ulbow": "Utility, logdeli.jp/ulbow",
    "UTM": "Virtualization, mac.getutm.app",
    "Vent-Axia Connect": "IoT, vent-axia.com",
    "VLC": "Video, videolan.org/vlc",
    "VMware Fusion": "Virtualization, vmware.com",
    "WD Discovery": "Storage, westerndigital.com",
    "Wispr Flow": "Utility, wisprflow.ai",
    "X11": "Development, xquartz.org",

    # Mac App Store
    "Amazon Kindle": "Reading, Mac App Store (amazon.com/kindle)",
    "Bitwarden": "Security, Mac App Store (bitwarden.com)",
    "Seashore": "Design, Mac App Store (github.com/robaho/seashore)",
    "The Unarchiver": "Utility, Mac App Store (theunarchiver.com)",

    # Miscellaneous
    "ambi": "Utility, corporate-managed",
    "Haveno": "Crypto, haveno.exchange",
    "pgAdmin 4": "Development, pgadmin.org",
    "RazorSQL": "Development, razorsql.com",
    "RoomSketcher": "Productivity, roomsketcher.com",
    "Rust": "Development, rust-lang.org",
}

# =============================================================================
# Local Builds
# =============================================================================
# Apps that are built from source or installed by this repo's own tooling, so
# there is nothing to download. They get their own "Build From Source" section.
# Format: app name -> where the source lives
LOCAL_BUILD_APPS = {
    "Burndown": "github.com/aioue/burndown",
    # Built and installed by the homelab repo's host_mac Ansible role
    "Homelab": "homelab repo host_mac role",
    "SpeakEasy": "github.com/shaunchurch/speak-easy-native",
    "T3 Code (Beta)": "github.com/pingdotgg/t3code",
    "T3 Code (Skills)": "github.com/pingdotgg/t3code (second local build)",
}

# =============================================================================
# App-to-Brewfile Aliases
# =============================================================================
# Escape hatch, checked after every identifier rule has failed. Use it only for an
# app that a Brewfile entry really covers but that no cask artifact, package id or
# App Store id links to it. Key is the app name lowercased with everything but
# letters and digits removed; value is a cask token or mas app name that must be in
# the Brewfile, or the alias does nothing. A wrong alias hides software from the
# manual list, which is worse than listing an app twice.
# Format: normalised app name -> Brewfile cask token or mas name
APP_BREWFILE_ALIASES = {
    'alfred5': 'alfred',  # a leftover Alfred 5.app beside the cask's Alfred 6.app
}

# =============================================================================
# Ignore Lists
# =============================================================================
# Apps ignored when listing unmanaged apps.
IGNORED_APPS = {
    "Safari",  # ships with macOS and cannot be installed separately
}

# Third-party package ID prefixes that are provisioned automatically by MDM on a
# managed machine and don't require manual reinstall.
IGNORED_PACKAGE_PREFIXES = (
    "com.jamf.",
    "com.jamfsoftware.",
    "org.JamfRemoteAssist",
    "com.epsecurity.",             # endpoint security agent pushed by MDM
    "com.trusourcelabs.",          # MDM-pushed agent
    "com.microsoft.CompanyPortalMac",  # Intune Company Portal, pushed by MDM
    "menu.nomad.",                 # NoMAD, pushed by MDM
)

# Exact package IDs to ignore.
IGNORED_PACKAGE_IDS = {
    "certificate.pfx",  # a certificate import receipt, not software
}

# =============================================================================
# Third-Party Package Descriptions
# =============================================================================
# Descriptions for known third-party packages (.pkg installers), used for a package
# that is listed on its own. Without an entry the generator derives a "Company Product"
# title from the id.
PACKAGE_DESCRIPTIONS = {
    # Alphabetized by key for easier maintenance and lookups
    "com.amazon.aws.cli2": "AWS Command Line Interface",
    "jp.co.canon.pkg.canonijscanner1.040000": "Canon IJ Scan Utility (scanner driver), canon.com support downloads",
    "com.amazon.aws.sam.cli": "AWS SAM CLI",
    "com.google.pkg.Keystone": "Google software updater",
    "com.microsoft.package.Microsoft_AutoUpdate.app": "Microsoft AutoUpdate",
    "com.nomachine.nxplayer": "NoMachine remote desktop",
    "com.nomachine.nxserver": "NoMachine server",
    "com.samsung.magician.softwarepkg": "Samsung SSD management tools",
    "com.samsung.portablessdplusuniversal.softwarepkg": "Samsung portable SSD tools",
    "com.wdc.WDDesktop": "Western Digital utilities",
    "org.exiftool": "ExifTool metadata editor",
    "org.fuse-t.1.0.44": "FUSE-T file system support",
    "org.gpgtools.gpgkeychain.pkg": "GPG key management",
    "org.gpgtools.libmacgpg.pkg": "GPG encryption tools",
    "org.gpgtools.gpgmail7.pkg": "GPG Mail integration",
    "org.macports.MacPorts": "MacPorts package manager",
    "org.openzfsonosx.zfs": "OpenZFS file system support",
    "org.sshfs.1.0.2": "SSHFS file system",
    "us.zoom.pkg.videomeeting": "Zoom video conferencing",
}

# Descriptions for a group of listed packages that share their first two id components
# (e.g. org.gpgtools). Used when 2 or more packages of that vendor are listed.
# Format: first two id components -> description
PACKAGE_VENDOR_DESCRIPTIONS = {
    "org.gpgtools": "GPG Suite, gpgtools.org",
}

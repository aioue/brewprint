"""Tests for restore-software.py: Brewfile parsing and brew lookup. No network, no installs."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("restore_software", REPO / "restore-software.py")
restore = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(restore)

# Invented machines, one file per output format. Real inventories are not kept in
# this repo (see "Where the output lives" in the README).
FIXTURES = REPO / "tests" / "fixtures"
CURRENT_BREWFILE = FIXTURES / "Brewfile_bootstrappable"
LEGACY_BREWFILE = FIXTURES / "Brewfile_bootstrappable_legacy"


def parse_text(text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Brewfile_bootstrappable"
        path.write_text(text)
        return restore.parse_brewfile_for_manual_apps(path)


class ParseBrewfileTests(unittest.TestCase):
    def test_equals_sign_in_entry_does_not_end_section(self):
        apps, pkgs, _, _ = parse_text(
            "### 📦 Manual Installation Required\n"
            "### Software found in Applications\n"
            "\n"
            "# Foo, Utility, example.com/dl?id=1\n"
            "# Bar, Browser, bar.com\n"
            "\n"
            "### ⚙️ Third-Party Package Installations Required\n"
            "### System packages\n"
            "\n"
            "# com.foo.pkg - Foo = package\n"
            "# com.bar.pkg - Bar\n"
        )
        self.assertEqual(apps, ["Foo, Utility, example.com/dl?id=1", "Bar, Browser, bar.com"])
        self.assertEqual(pkgs, ["com.foo.pkg - Foo = package", "com.bar.pkg - Bar"])

    def test_current_format_fixture(self):
        apps, pkgs, vscode, build = restore.parse_brewfile_for_manual_apps(CURRENT_BREWFILE)
        self.assertEqual(apps, [
            "Example Editor, Development, example.com/editor?channel=stable",
            "Sample Sync, Storage, sample.example/download",
            "Mystery Tool, Category Unknown, manual-download-required",
            "Pocket Notes, App Store iOS app, https://apps.apple.com/app/id1234567890",
        ])
        self.assertEqual(build, [
            "Widget Bar, github.com/example/widget-bar",
            "Widget Bar (Beta), github.com/example/widget-bar (second local build)",
        ])
        self.assertEqual(pkgs, [
            "com.example.scanner.driver - Example scanner driver, example.com/support",
            "org.sample.* (3 packages) - Sample Suite, sample.example",
        ])
        self.assertEqual(sum(restore.package_count(p) for p in pkgs), 4)
        self.assertEqual(vscode, 3)

    def test_legacy_format_fixture(self):
        apps, pkgs, vscode, build = restore.parse_brewfile_for_manual_apps(LEGACY_BREWFILE)
        self.assertEqual(len(apps), 3)
        self.assertEqual(len(pkgs), 4)
        self.assertEqual(vscode, 2)
        self.assertEqual(build, [])  # the old format has no Build From Source section

    def test_handpicked_section_between_others_is_not_manual(self):
        apps, pkgs, _, _ = parse_text(
            "### 📦 Manual Installation Required\n"
            "### desc\n"
            "\n"
            "# Foo, Utility, foo.com\n"
            "\n"
            "### 🤏 Handpicked Installations\n"
            "### desc\n"
            "\n"
            "# Picked, Utility, picked.com\n"
            "# picked.pkg - Picked package\n"
            "\n"
            "### ⚙️ Third-Party Package Installations Required\n"
            "### desc\n"
            "\n"
            "# com.foo.pkg - Foo\n"
        )
        self.assertEqual(apps, ["Foo, Utility, foo.com"])
        self.assertEqual(pkgs, ["com.foo.pkg - Foo"])

    def test_build_from_source_section_is_its_own_list(self):
        apps, pkgs, _, build = parse_text(
            "### 📦 Manual Installation Required\n"
            "### desc\n"
            "\n"
            "# Foo, Utility, foo.com\n"
            "\n"
            "### 🛠 Build From Source\n"
            "### desc\n"
            "\n"
            "# Burndown, github.com/aioue/burndown\n"
            "# T3 Code (Skills), github.com/pingdotgg/t3code (second local build)\n"
            "\n"
            "### ⚙️ Third-Party Package Installations Required\n"
            "### desc\n"
            "\n"
            "# com.foo.pkg - Foo\n"
        )
        self.assertEqual(apps, ["Foo, Utility, foo.com"])
        self.assertEqual(build, ["Burndown, github.com/aioue/burndown",
                                 "T3 Code (Skills), github.com/pingdotgg/t3code (second local build)"])
        self.assertEqual(pkgs, ["com.foo.pkg - Foo"])

    def test_grouped_packages_count_as_one_entry(self):
        _, pkgs, _, _ = parse_text(
            "### ⚙️ Third-Party Package Installations Required\n"
            "### desc\n"
            "\n"
            "# com.solo.thing - Solo Thing\n"
            "# org.gpgtools.* (3 packages) - GPG Suite, gpgtools.org\n"
            "#   org.gpgtools.key\n"
            "#   org.gpgtools.pinentry.pkg\n"
            "#   org.gpgtools.updater.pkg\n"
        )
        self.assertEqual(pkgs, ["com.solo.thing - Solo Thing", "org.gpgtools.* (3 packages) - GPG Suite, gpgtools.org"])
        self.assertEqual([restore.package_count(p) for p in pkgs], [1, 3])

    def test_missing_file(self):
        self.assertEqual(restore.parse_brewfile_for_manual_apps(Path("/nonexistent/Brewfile")), ([], [], 0, []))


class FindBrewTests(unittest.TestCase):
    def test_prefers_path(self):
        with mock.patch.object(restore.shutil, "which", return_value="/somewhere/brew"):
            self.assertEqual(restore.find_brew(), "/somewhere/brew")

    def test_falls_back_to_apple_silicon_location(self):
        with mock.patch.object(restore.shutil, "which", return_value=None), \
             mock.patch.object(restore.os.path, "exists", side_effect=lambda p: p == "/opt/homebrew/bin/brew"):
            self.assertEqual(restore.find_brew(), "/opt/homebrew/bin/brew")

    def test_falls_back_to_intel_location(self):
        with mock.patch.object(restore.shutil, "which", return_value=None), \
             mock.patch.object(restore.os.path, "exists", side_effect=lambda p: p == "/usr/local/bin/brew"):
            self.assertEqual(restore.find_brew(), "/usr/local/bin/brew")

    def test_none_when_missing(self):
        with mock.patch.object(restore.shutil, "which", return_value=None), \
             mock.patch.object(restore.os.path, "exists", return_value=False):
            self.assertIsNone(restore.find_brew())
            self.assertFalse(restore.check_homebrew_installed())


if __name__ == "__main__":
    unittest.main()

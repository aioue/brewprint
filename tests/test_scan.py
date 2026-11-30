"""Pure parsing helpers of scan_installed.py, with literal inputs. No brew, pkgutil or mdls calls."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import scan_installed as si  # noqa: E402


class PkgFilesTests(unittest.TestCase):
    def test_app_at_root_or_under_applications(self):
        files = ["Mullvad VPN.app", "Applications/Arq.app", "Applications", "usr/local/bin/mullvad"]
        self.assertEqual(si.app_names_from_pkg_files(files), ["Arq", "Mullvad VPN"])

    def test_nested_helper_apps_are_not_apps(self):
        files = ["Mullvad VPN.app", "Mullvad VPN.app/Contents/Frameworks/Mullvad VPN Helper.app"]
        self.assertEqual(si.app_names_from_pkg_files(files), ["Mullvad VPN"])

    def test_files_inside_an_app_and_non_app_suffixes_are_ignored(self):
        files = ["Foo.app/Contents/Info.plist", "Library/foo.application", "Library/Frameworks/Bar.framework"]
        self.assertEqual(si.app_names_from_pkg_files(files), [])

    def test_empty_and_duplicate(self):
        self.assertEqual(si.app_names_from_pkg_files([]), [])
        self.assertEqual(si.app_names_from_pkg_files(["A.app", "Applications/A.app"]), ["A"])


class CaskTests(unittest.TestCase):
    def test_app_artifact_with_subpath_and_target(self):
        cask = {"token": "foo", "artifacts": [
            {"app": ["Foo Suite/Foo 6.app"], "target": "/Applications/Foo 6.app"},
            {"app": ["Other.app", {"target": "Renamed.app"}]},
            {"binary": ["x"]},
        ]}
        self.assertEqual(si.parse_cask(cask), {"token": "foo", "apps": ["Foo 6", "Other", "Renamed"], "pkg_ids": []})

    def test_pkgutil_string_and_list(self):
        cask = {"token": "bar", "artifacts": [
            {"uninstall": [{"quit": "com.bar", "pkgutil": "net.bar.vpn"}]},
            {"uninstall": [{"pkgutil": ["com.bar.a", r"com\.bar\.b.*"]}]},
        ]}
        self.assertEqual(si.parse_cask(cask)["pkg_ids"], ["com.bar.a", r"com\.bar\.b.*", "net.bar.vpn"])

    def test_uninstall_as_a_dict_and_missing_artifacts(self):
        self.assertEqual(si.parse_cask({"token": "x", "artifacts": [{"uninstall": {"pkgutil": "a.b"}}]})["pkg_ids"], ["a.b"])
        self.assertEqual(si.parse_cask({"token": "x"}), {"token": "x", "apps": [], "pkg_ids": []})

    def test_non_app_target_is_ignored(self):
        cask = {"token": "x", "artifacts": [{"binary": ["x"], "target": "/usr/local/bin/x"}]}
        self.assertEqual(si.parse_cask(cask)["apps"], [])


class MdlsTests(unittest.TestCase):
    def test_id_and_null(self):
        self.assertEqual(si.parse_mdls_adam_id("497799835\n"), 497799835)
        self.assertIsNone(si.parse_mdls_adam_id("(null)"))
        self.assertIsNone(si.parse_mdls_adam_id(""))


if __name__ == "__main__":
    unittest.main()

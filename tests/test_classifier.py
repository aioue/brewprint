"""Classifier tests driven by hand-built scan dicts and Brewfile text.

Stdlib only. No network and no brew, mas or pkgutil calls.
"""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))  # so the script can import app_sources

_spec = importlib.util.spec_from_file_location(
    "create_bootstrappable_brewfile", SCRIPTS / "create-bootstrappable-brewfile.py")
cb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cb)

BREWFILE = (
    'tap "x/y"\n'
    'brew "git"\n'
    'cask "alfred"\n'
    'cask "mullvad-vpn"\n'
    'mas "Numbers", id: 361304891\n'
    'vscode "foo.bar"\n'
    'npm "typescript"\n'
)


def app(name, bundle_id=None, mas_id=None, ios=False):
    return {"name": name, "bundle_id": bundle_id, "mas_id": mas_id, "ios": ios}


def pkg(pkg_id, apps=()):
    return {"id": pkg_id, "version": "1", "apps": list(apps)}


def cask(token, apps=(), pkg_ids=()):
    return {"token": token, "apps": list(apps), "pkg_ids": list(pkg_ids)}


def classify(apps=(), packages=(), casks=(), brewfile=BREWFILE):
    scan = {"apps": list(apps), "packages": list(packages), "casks": list(casks)}
    return cb.classify_apps(scan, cb.parse_brewfile(brewfile))


def rules(result):
    return {name: rule[0] for name, rule, _ in result["covered"] + result["skipped"]}


class AppRuleTests(unittest.TestCase):
    def test_a_ignored_app(self):
        r = classify([app("Safari")])
        self.assertEqual(rules(r), {"Safari": "a"})
        self.assertFalse(r["manual"])

    def test_b_cask_app_artifact(self):
        r = classify([app("Alfred 6")], casks=[cask("alfred", ["Alfred 6"])])
        self.assertEqual(rules(r), {"Alfred 6": "b"})

    def test_b_beats_every_later_rule(self):
        r = classify([app("Numbers Creator Studio", mas_id=361304891)],
                     casks=[cask("numbers", ["Numbers Creator Studio"])])
        self.assertEqual(rules(r), {"Numbers Creator Studio": "b"})

    def test_c_package_matching_cask_pkg_id(self):
        r = classify([app("Mullvad VPN")], [pkg("net.mullvad.vpn", ["Mullvad VPN"])],
                     [cask("mullvad-vpn", [], ["net.mullvad.vpn"])])
        self.assertEqual(rules(r), {"Mullvad VPN": "c"})

    def test_c_uses_regex_pkg_ids(self):
        r = classify([app("Foo")], [pkg("com.foo.installer.v2", ["Foo"])],
                     [cask("foo", [], [r"com\.foo\.installer\..*"])])
        self.assertEqual(rules(r), {"Foo": "c"})

    def test_c_regex_must_match_the_whole_id(self):
        r = classify([app("Foo")], [pkg("com.foo.installer.v2", ["Foo"])],
                     [cask("foo", [], [r"com\.foo"])])
        self.assertEqual(r["manual"], {"Foo, Category Unknown, manual-download-required"})

    def test_d_mas_id_in_brewfile_despite_renamed_app(self):
        r = classify([app("Numbers Creator Studio", mas_id=361304891)])
        self.assertEqual(rules(r), {"Numbers Creator Studio": "d"})

    def test_e_mas_id_not_in_brewfile_becomes_mas_line(self):
        r = classify([app("Xcode", mas_id=497799835)])
        self.assertEqual(r["mas_lines"], {497799835: "Xcode"})
        self.assertFalse(r["manual"])
        text = cb.render_bootstrappable(BREWFILE, r, [])
        self.assertIn('mas "Xcode", id: 497799835\n', text)
        self.assertIn("### 🍏 App Store Apps Not Reported By mas", text)

    def test_e_quotes_in_name_are_escaped(self):
        r = classify([app('Say "Hi"', mas_id=5)])
        self.assertIn('mas "Say \\"Hi\\"", id: 5\n', cb.render_bootstrappable("", r, []))

    def test_f_ios_app_is_manual_with_store_url(self):
        r = classify([app("ntfy", "io.heckel.ntfy", 1625396347, ios=True)])
        self.assertEqual(r["manual"], {"ntfy, App Store iOS app, https://apps.apple.com/app/id1625396347"})
        self.assertFalse(r["mas_lines"])

    def test_f_ios_app_with_id_in_brewfile_is_covered_first(self):
        r = classify([app("Pages", mas_id=361304891, ios=True)])
        self.assertEqual(rules(r), {"Pages": "d"})

    def test_g_alias_needs_the_brewfile_entry(self):
        self.assertEqual(rules(classify([app("Alfred 5")])), {"Alfred 5": "g"})
        r = classify([app("Alfred 5")], brewfile='brew "git"\n')
        self.assertEqual(r["manual"], {"Alfred 5, Productivity, alfredapp.com"})

    def test_h_local_build(self):
        r = classify([app("Burndown")])
        self.assertEqual(r["build"], {"Burndown, github.com/aioue/burndown"})
        self.assertFalse(r["manual"])

    def test_i_manual_with_known_and_unknown_source(self):
        r = classify([app("Arq"), app("Mystery Tool")])
        self.assertEqual(r["manual"], {"Arq, Storage, arqbackup.com",
                                       "Mystery Tool, Category Unknown, manual-download-required"})

    def test_names_are_matched_exactly_not_by_similarity(self):
        r = classify([app("Claude")], casks=[cask("claude-code")], brewfile='cask "claude-code"\n')
        self.assertEqual(r["manual"], {"Claude, AI Assistant, claude.ai (anthropic.com)"})


class PackageRuleTests(unittest.TestCase):
    def classify(self, packages, apps=(), casks=()):
        return cb.classify_packages({"apps": list(apps), "packages": list(packages), "casks": list(casks)})

    def test_ignored_by_prefix_and_id(self):
        r = self.classify([pkg("com.jamf.connect"), pkg("certificate.pfx"), pkg("com.keep.me")])
        self.assertEqual([p for p, _, _ in r["skipped"]], ["com.jamf.connect", "certificate.pfx"])
        self.assertEqual(r["listed"], ["com.keep.me"])

    def test_covered_by_cask_pkg_id(self):
        r = self.classify([pkg("audio.existential.BlackHole2ch")],
                          casks=[cask("blackhole-2ch", [], ["audio.existential.BlackHole2ch"])])
        self.assertEqual([(p, why) for p, why, _ in r["covered"]], [("audio.existential.BlackHole2ch", "cask pkgutil id")])

    def test_covered_when_all_its_apps_are_in_the_scan(self):
        r = self.classify([pkg("com.haystacksoftware.Arq", ["Arq"])], apps=[app("Arq")])
        self.assertEqual(len(r["covered"]), 1)
        self.assertFalse(r["listed"])

    def test_listed_when_one_installed_app_is_missing_from_the_scan(self):
        r = self.classify([pkg("com.foo.suite", ["Foo", "Foo Helper"])], apps=[app("Foo")])
        self.assertEqual(r["listed"], ["com.foo.suite"])

    def test_listed_when_it_installed_no_app(self):
        r = self.classify([pkg("com.foo.driver")], apps=[app("Foo")])
        self.assertEqual(r["listed"], ["com.foo.driver"])


class PatternTests(unittest.TestCase):
    def test_regex_matches_whole_id(self):
        self.assertTrue(cb.pkg_id_matches(r"com\.foo\..*", "com.foo.bar"))
        self.assertFalse(cb.pkg_id_matches(r"com\.foo", "com.foo.bar"))

    def test_non_compiling_pattern_falls_back_to_equality(self):
        self.assertTrue(cb.pkg_id_matches("com.foo(", "com.foo("))
        self.assertFalse(cb.pkg_id_matches("com.foo(", "com.foo"))


class GroupingTests(unittest.TestCase):
    def test_group_of_two_or_more_and_single(self):
        lines = cb.format_package_lines(["org.gpgtools.key", "org.gpgtools.pinentry.pkg", "com.solo.thing"])
        self.assertEqual(lines, [
            "# com.solo.thing - Solo Thing",
            "# org.gpgtools.* (2 packages) - GPG Suite, gpgtools.org",
            "#   org.gpgtools.key",
            "#   org.gpgtools.pinentry.pkg",
        ])

    def test_known_single_uses_package_description(self):
        self.assertEqual(cb.format_package_lines(["com.amazon.aws.cli2"]),
                         ["# com.amazon.aws.cli2 - AWS Command Line Interface"])

    def test_group_without_vendor_description_uses_company(self):
        self.assertEqual(cb.format_package_lines(["com.acme.a", "com.acme.b"])[0],
                         "# com.acme.* (2 packages) - Acme")


class BrewfileTests(unittest.TestCase):
    def test_generic_counts_and_ids(self):
        parsed = cb.parse_brewfile(BREWFILE)
        self.assertEqual(parsed["counts"], {"tap": 1, "brew": 1, "cask": 2, "mas": 1, "vscode": 1, "npm": 1})
        self.assertEqual(parsed["mas_ids"], {361304891: "Numbers"})
        self.assertEqual(parsed["casks"], {"alfred", "mullvad-vpn"})

    def test_vscode_lines_are_listed_as_comments_and_other_lines_kept_verbatim(self):
        text = cb.render_bootstrappable(BREWFILE, classify(), [])
        self.assertNotIn('\nvscode "foo.bar"', text)
        self.assertIn('# vscode "foo.bar"', text)
        self.assertIn("### Note: 1 VS Code extensions excluded", text)
        for line in BREWFILE.splitlines():
            if not line.startswith("vscode"):
                self.assertIn(line + "\n", text)

    def test_section_titles_restore_parses(self):
        r = classify([app("Arq")], [pkg("com.x.y")])
        text = cb.render_bootstrappable("", r, cb.format_package_lines(["com.x.y"]))
        self.assertIn("### 📦 Manual Installation Required\n", text)
        self.assertIn("### ⚙️ Third-Party Package Installations Required\n", text)


class GenerateTests(unittest.TestCase):
    SCAN = {
        "apps": [app("Arq"), app("Xcode", mas_id=497799835), app("Burndown")],
        "packages": [pkg("org.gpgtools.a"), pkg("org.gpgtools.b")],
        "casks": [],
    }

    def setUp(self):
        # generate() reports what it wrote; keep that out of the test output
        patcher = contextlib.redirect_stdout(io.StringIO())
        patcher.__enter__()
        self.addCleanup(patcher.__exit__, None, None, None)

    def make_dir(self, tmp):
        (Path(tmp) / "Brewfile").write_text(BREWFILE)
        (Path(tmp) / "installed.json").write_text(json.dumps(self.SCAN))
        return Path(tmp)

    def test_two_runs_are_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make_dir(tmp)
            cb.generate(d)
            first = {n: (d / n).read_bytes() for n in ("Brewfile_bootstrappable", "SUMMARY.md")}
            cb.generate(d)
            second = {n: (d / n).read_bytes() for n in first}
        self.assertEqual(first, second)

    def test_no_dates_or_absolute_paths_in_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make_dir(tmp)
            cb.generate(d)
            for name in ("Brewfile_bootstrappable", "SUMMARY.md"):
                text = (d / name).read_text()
                self.assertNotIn(str(Path.home()), text)
                self.assertNotIn(tmp, text)
                self.assertNotRegex(text, r"\b20\d\d-\d\d-\d\d\b")

    def test_no_temp_file_left_behind(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make_dir(tmp)
            cb.generate(d)
            self.assertEqual(sorted(p.name for p in d.iterdir()),
                             ["Brewfile", "Brewfile_bootstrappable", "SUMMARY.md", "installed.json"])

    def test_failed_write_leaves_no_temp_file_and_keeps_old_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out"
            target.write_text("old")
            with self.assertRaises(UnicodeEncodeError):
                cb.write_atomic(target, "\ud800")  # lone surrogate cannot be encoded
            self.assertEqual(target.read_text(), "old")
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["out"])

    def test_missing_input_exits_without_prompting(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                cb.generate(Path(tmp))


if __name__ == "__main__":
    unittest.main()

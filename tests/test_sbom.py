# =============================================================================
# SYNWAVE - tests/test_sbom.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""A made-up project with one known vulnerable component and components without a licence."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sbom  # noqa: E402

LOCK = {"lockfileVersion": 3, "packages": {
    "": {"name": "demo"},
    "node_modules/left": {"version": "1.0.0", "license": "MIT", "resolved": "https://example.invalid/left.tgz"},
    "node_modules/@demo/right": {"version": "2.0.0"},
    "node_modules/a/node_modules/left": {"version": "1.0.0", "license": "MIT"},
    "node_modules/own": {"link": True},
}}
CARGO = '''[[package]]
name = "mine"
version = "0.1.0"

[[package]]
name = "serde"
version = "1.0.0"
source = "registry+https://example.invalid/index"
'''
PYPROJECT = '[project]\nname = "demo"\ndependencies = ["Some_Lib==1.2", "other>=3", "extra[x] == 4.0 ; python_version > \'3\'"]\n'
ADVISORIES = {"checked_at": "today", "advisories": [
    {"ecosystem": "npm", "name": "left", "versions": ["1.0.0"], "severity": "high", "fixed": "1.0.1"},
    {"ecosystem": "pypi", "name": "other", "versions": ["3.0"]},
    {"ecosystem": "cargo", "name": "serde", "versions": ["0.9.0"]},
]}


class SbomTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = self.root / "project"
        (self.project / "node_modules" / "x").mkdir(parents=True)
        (self.project / "node_modules" / "x" / "package-lock.json").write_text("not read", encoding="utf-8")
        (self.project / "package-lock.json").write_text(json.dumps(LOCK), encoding="utf-8")
        (self.project / "Cargo.lock").write_text(CARGO, encoding="utf-8")
        (self.project / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")

    def run_main(self, *extra):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = sbom.main([str(self.project), "--out", str(self.root / "out.json"), *extra])
        return code, output.getvalue()

    def test_components_of_the_three_ecosystems_once_each(self):
        purls = [c["purl"] for c in sbom.components(self.project)]
        self.assertEqual(purls, ["pkg:cargo/serde@1.0.0", "pkg:npm/%40demo/right@2.0.0", "pkg:npm/left@1.0.0",
                                 "pkg:pypi/extra@4.0", "pkg:pypi/other", "pkg:pypi/some-lib@1.2"])

    def test_without_advisories_nothing_is_called_clean(self):
        code, text = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("(not checked)", text)
        self.assertIn("without_licence=5", text)
        self.assertNotIn("vulnerabilities", json.loads((self.root / "out.json").read_text(encoding="utf-8")))

    def test_an_advisory_is_reported_and_an_unpinned_version_is_said(self):
        path = self.root / "advisories.json"
        path.write_text(json.dumps(ADVISORIES), encoding="utf-8")
        code, text = self.run_main("--advisories", str(path))
        self.assertEqual(code, 1)
        self.assertIn("not comparable without a version: other", text)
        found = json.loads((self.root / "out.json").read_text(encoding="utf-8"))["vulnerabilities"]
        self.assertEqual(found, [{"affects": [{"ref": "pkg:npm/left@1.0.0"}], "ratings": [{"severity": "high"}],
                                  "recommendation": "update to 1.0.1"}])

    def test_the_same_files_give_the_same_list(self):
        self.run_main()
        first = (self.root / "out.json").read_bytes()
        self.run_main()
        self.assertEqual((self.root / "out.json").read_bytes(), first)

    def test_unreadable_input_fails(self):
        (self.project / "package-lock.json").write_text('{"lockfileVersion": 1}', encoding="utf-8")
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual(self.run_main("--advisories", str(self.root / "none.json"))[0], 2)


if __name__ == "__main__":
    unittest.main()

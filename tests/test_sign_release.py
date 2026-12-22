# =============================================================================
# SYNWAVE - tests/test_sign_release.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The signing step, with a stand-in signer and a file that is only named like a key."""
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import checksums  # noqa: E402
import sign_release  # noqa: E402

SIGNER = """import { writeFileSync } from "node:fs";
const file = process.argv[4];
if (process.argv[2] !== "--key") process.exit(2);
writeFileSync(`${file}.sha256`, "x");
if (!process.argv[3].endsWith("broken.pem")) writeFileSync(`${file}.sig`, "x");
"""


@unittest.skipUnless(shutil.which("node"), "needs node")
class SignReleaseTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.build = self.work / "build"
        self.build.mkdir()
        self.out = self.work / "out"
        self.package = "synwave-server-1.0.0.tgz"
        (self.build / self.package).write_bytes(b"package")
        checksums.write(self.build)
        self.signer = self.work / "sign_package.mjs"
        self.signer.write_text(SIGNER, encoding="utf-8")
        self.key = self.work / "key.pem"
        self.key.write_text("not a key", encoding="utf-8")

    def sign(self, key: Path | None = None) -> tuple[int, str]:
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            code = sign_release.main(["--component", "server", "--folder", str(self.build), "--signer", str(self.signer),
                                      "--key", str(key or self.key), "--out", str(self.out)])
        return code, text.getvalue()

    def test_a_good_build_gets_its_two_files_and_is_never_overwritten(self):
        code, text = self.sign()
        self.assertEqual(code, 0, text)
        for suffix in ("", ".sha256", ".sig"):
            self.assertTrue((self.out / (self.package + suffix)).is_file())
        self.assertIn("not overwritten", self.sign()[1])

    def test_a_changed_build_is_not_signed(self):
        (self.build / self.package).write_bytes(b"changed")
        code, text = self.sign()
        self.assertEqual(code, 1)
        self.assertIn("SHA256SUMS", text)
        self.assertFalse(self.out.exists())

    def test_a_signer_that_leaves_no_signature_leaves_no_package(self):
        broken = self.work / "broken.pem"
        broken.write_text("x", encoding="utf-8")
        self.assertEqual(self.sign(broken)[0], 1)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_a_key_inside_a_repository_or_absent_is_refused(self):
        (self.work / "repository" / ".git").mkdir(parents=True)
        inside = self.work / "repository" / "key.pem"
        inside.write_text("x", encoding="utf-8")
        self.assertIn("inside a git repository", self.sign(inside)[1])
        self.assertIn("does not exist", self.sign(self.work / "none.pem")[1])


if __name__ == "__main__":
    unittest.main()

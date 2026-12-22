# =============================================================================
# SYNWAVE - tests/test_checksums_entry_point.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "checksums.py"
sys.path.insert(0, str(SCRIPT.parent))
from checksums import NAME, main, verify, write  # noqa: E402

DIGEST = "0" * 64


class EntryPointTest(unittest.TestCase):
    def run_script(self, *arguments):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *arguments], capture_output=True, text=True)

    def test_the_script_writes_then_verifies_and_exits_with_the_result(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a.bin").write_bytes(b"a")
            self.assertEqual(self.run_script("write", name).returncode, 0)
            done = self.run_script("verify", name)
            self.assertEqual((done.returncode, done.stdout.strip()), (0, "CHECKSUMS=PASS"))
            (folder / "a.bin").write_bytes(b"changed")
            done = self.run_script("verify", name)
            self.assertEqual((done.returncode, done.stdout.strip()), (1, "CHECKSUMS=FAIL a.bin"))

    def test_the_script_without_arguments_prints_the_usage_and_exits_with_2(self):
        done = self.run_script()
        self.assertEqual(done.returncode, 2)
        self.assertIn("checksums.py write", done.stdout)


class DuplicateEntryTest(unittest.TestCase):
    def test_a_name_listed_twice_is_refused_even_when_one_digest_is_right(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a.bin").write_bytes(b"a")
            write(folder)
            good = (folder / NAME).read_text(encoding="utf-8")
            (folder / NAME).write_text(f"{DIGEST}  a.bin\n{good}", encoding="utf-8")
            with self.assertRaises(ValueError):
                verify(folder)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main(["verify", name])
            self.assertEqual(code, 1)
            self.assertTrue(out.getvalue().startswith("CHECKSUMS=FAIL"))
            self.assertNotIn("PASS", out.getvalue())

    def test_the_same_line_twice_is_refused(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a.bin").write_bytes(b"a")
            write(folder)
            line = (folder / NAME).read_text(encoding="utf-8")
            (folder / NAME).write_text(line + line, encoding="utf-8")
            with self.assertRaises(ValueError):
                verify(folder)


if __name__ == "__main__":
    unittest.main()

# =============================================================================
# SYNWAVE - tests/test_checksums_malformed.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from checksums import NAME, main  # noqa: E402


def run_verify(folder: Path) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(["verify", str(folder)])
    return code, out.getvalue()


class MalformedChecksumsTest(unittest.TestCase):
    def test_line_without_double_space_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a.bin").write_bytes(b"a")
            (folder / NAME).write_text("abc a.bin\n", encoding="utf-8")
            code, text = run_verify(folder)
            self.assertEqual(code, 1)
            self.assertTrue(text.startswith("CHECKSUMS=FAIL"))

    def test_missing_list_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a.bin").write_bytes(b"a")
            code, text = run_verify(folder)
            self.assertEqual(code, 1)
            self.assertTrue(text.startswith("CHECKSUMS=FAIL"))

    def test_binary_list_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / NAME).write_bytes(b"\xff\xfe\x00\x80")
            code, text = run_verify(folder)
            self.assertEqual(code, 1)
            self.assertTrue(text.startswith("CHECKSUMS=FAIL"))


if __name__ == "__main__":
    unittest.main()

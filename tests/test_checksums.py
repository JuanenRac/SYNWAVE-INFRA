# =============================================================================
# SYNWAVE - tests/test_checksums.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from checksums import verify, write  # noqa: E402


class ChecksumsTest(unittest.TestCase):
    def test_changed_missing_and_extra_files_are_reported(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a.bin").write_bytes(b"a")
            (folder / "b.bin").write_bytes(b"b")
            write(folder)
            self.assertEqual(verify(folder), [])
            (folder / "a.bin").write_bytes(b"changed")
            (folder / "b.bin").unlink()
            (folder / "c.bin").write_bytes(b"c")
            self.assertEqual(verify(folder), ["a.bin", "b.bin", "c.bin"])


if __name__ == "__main__":
    unittest.main()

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
from checksums import NAME, main, sums, verify, write  # noqa: E402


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

    def test_known_digest_vector_and_file_format(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "abc.txt").write_bytes(b"abc")
            (folder / "empty.bin").write_bytes(b"")
            write(folder)
            raw = (folder / NAME).read_bytes()
        self.assertEqual(raw, (
            b"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  abc.txt\n"
            b"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  empty.bin\n"))

    def test_nested_files_use_forward_slashes_and_the_list_is_not_hashed(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "sub" / "deep").mkdir(parents=True)
            (folder / "sub" / "deep" / "x.bin").write_bytes(b"x")
            write(folder)
            write(folder)
            self.assertEqual(list(sums(folder)), ["sub/deep/x.bin"])
            self.assertEqual(verify(folder), [])

    def test_empty_folder_writes_an_empty_list_that_verifies(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            write(folder)
            self.assertEqual((folder / NAME).read_text(encoding="utf-8"), "")
            self.assertEqual(verify(folder), [])

    def test_name_with_two_spaces_survives_the_round_trip(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a  b.bin").write_bytes(b"1")
            write(folder)
            self.assertEqual(verify(folder), [])

    def test_crlf_list_is_accepted(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a.bin").write_bytes(b"a")
            write(folder)
            text = (folder / NAME).read_bytes().replace(b"\n", b"\r\n")
            (folder / NAME).write_bytes(text)
            self.assertEqual(verify(folder), [])

    def test_listed_digest_for_a_wrong_file_and_an_unknown_name_are_reported(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a.bin").write_bytes(b"a")
            (folder / NAME).write_text(
                "0" * 64 + "  a.bin\n" + "1" * 64 + "  ../outside.bin\n", encoding="utf-8")
            self.assertEqual(verify(folder), ["../outside.bin", "a.bin"])

    def test_main_exit_codes_and_messages(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "a.bin").write_bytes(b"a")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["write", str(folder)]), 0)
                self.assertEqual(main(["verify", str(folder)]), 0)
            self.assertIn("CHECKSUMS=PASS", out.getvalue())
            (folder / "a.bin").write_bytes(b"tampered")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["verify", str(folder)]), 1)
            self.assertIn("CHECKSUMS=FAIL a.bin", out.getvalue())

    def test_main_rejects_bad_usage(self):
        import contextlib
        import io
        for arguments in ([], ["write"], ["erase", "x"], ["verify", "a", "b"]):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(arguments), 2)


if __name__ == "__main__":
    unittest.main()

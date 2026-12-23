# =============================================================================
# SYNWAVE - tests/test_cuts.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Cut answers and missing programs in the health check and in the signing step."""
import contextlib
import io
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import checksums  # noqa: E402
import doctor  # noqa: E402
import sign_release  # noqa: E402


class CutAnswerTest(unittest.TestCase):
    def serve_once(self, answer: bytes) -> str:
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)

        def run():
            connection, _ = listener.accept()
            with connection:
                connection.recv(4096)
                connection.sendall(answer)

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        return str(listener.getsockname()[1])

    def levels(self, port):
        report = doctor.Report()
        doctor.check_online(port, report)
        return [level for level, _ in report.lines]

    def test_an_answer_that_is_not_http_or_is_cut_fails_without_raising(self):
        for answer in (b"not http at all\r\n\r\n", b"",
                       b"HTTP/1.1 200 OK\r\nContent-Length: 40\r\n\r\n{\"status\"",
                       b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nff\r\n{"):
            self.assertEqual(self.levels(self.serve_once(answer)), ["FAIL"], answer)

    def test_a_port_out_of_range_fails_without_raising(self):
        for port in ("65536", "99999", "", "-1"):
            self.assertEqual(self.levels(port), ["FAIL"], port)


class SigningWithoutProgramsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.build = self.work / "build"
        self.build.mkdir()
        (self.build / "synwave-studio-1.0.0.tgz").write_bytes(b"package")
        checksums.write(self.build)
        (self.work / "sign_package.mjs").write_text("", encoding="utf-8")
        (self.work / "key.pem").write_text("not a key", encoding="utf-8")
        self.out = self.work / "out"

    def sign(self, *source):
        with contextlib.redirect_stdout(io.StringIO()) as text:
            code = sign_release.main(["--component", "studio", *(source or ("--folder", str(self.build))),
                                      "--signer", str(self.work / "sign_package.mjs"),
                                      "--key", str(self.work / "key.pem"), "--out", str(self.out)])
        return code, text.getvalue()

    def test_a_missing_node_leaves_no_package_so_signing_can_be_repeated(self):
        with mock.patch.object(sign_release.subprocess, "run", side_effect=FileNotFoundError("node")):
            self.assertEqual(self.sign()[0], 1)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_a_build_without_its_list_or_with_two_packages_is_refused(self):
        (self.build / checksums.NAME).unlink()
        self.assertIn("SHA256SUMS is missing", self.sign()[1])
        (self.build / checksums.NAME).write_bytes(b"\xff")
        self.assertIn("cannot be read", self.sign()[1])
        (self.build / "synwave-studio-1.0.1.tgz").write_bytes(b"other")
        checksums.write(self.build)
        self.assertIn("found 2", self.sign()[1])
        self.assertFalse(self.out.exists())

    def test_a_download_is_flattened_and_every_file_has_its_attestation_checked(self):
        commands = []

        def stand_in(command):
            commands.append(command)
            if command[:3] == ["gh", "run", "download"]:
                folder = Path(command[command.index("--dir") + 1])
                shutil.copytree(self.build, folder / "synwave-studio-build")
            elif command[0] == "node":
                for suffix in (".sha256", ".sig"):
                    Path(command[-1] + suffix).write_text("x", encoding="utf-8")

        with mock.patch.object(sign_release, "run", stand_in):
            code, text = self.sign("--run", "7")
        self.assertEqual(code, 0, text)
        checked = [Path(command[3]).name for command in commands if command[:3] == ["gh", "attestation", "verify"]]
        self.assertEqual(checked, ["SHA256SUMS", "synwave-studio-1.0.0.tgz"])
        self.assertTrue(all("JuanenRac/SYNWAVE-STUDIO" in command for command in commands[:-1]))

    def test_a_failed_download_signs_nothing(self):
        with mock.patch.object(sign_release, "run", side_effect=sign_release.Refused("gh run failed")):
            self.assertEqual(self.sign("--run", "7")[0], 1)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()

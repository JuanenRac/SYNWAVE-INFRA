# =============================================================================
# SYNWAVE - tests/test_backup_machine.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Backup and restore of the settings of a machine, on folders made up for the test."""
import contextlib
import hashlib
import io
import json
import os
import stat
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import backup_machine as backup  # noqa: E402


def archive_of(path: Path, files: dict[str, bytes], manifest: dict | None = None, link: str = "") -> None:
    listed = manifest if manifest is not None else {n: hashlib.sha256(d).hexdigest() for n, d in files.items()}
    with tarfile.open(path, "w:gz") as tar:
        for name, data in {backup.MANIFEST: json.dumps(listed).encode(), **files}.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        if link:
            info = tarfile.TarInfo(link)
            info.type, info.linkname = tarfile.SYMTYPE, "/etc/passwd"
            tar.addfile(info)


class BackupTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.root = self.work / "machine"
        for name, data in (("etc/synwave/synwave.env", b"SYNWAVE_PORT=8470\n"), ("etc/synwave/security.json", b"{}"),
                           ("etc/synwave/tls/server.key", b"key"), ("var/lib/synwave-update/installed.json", b"{}")):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_bytes(data)
        self.archive = self.work / "settings.tgz"

    def run_tool(self, *arguments):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = backup.main([str(a) for a in arguments])
        return code, out.getvalue()

    def test_a_backup_brings_back_what_was_lost_or_changed(self):
        self.assertEqual(self.run_tool("create", self.archive, "--root", self.root), (0, "BACKUP=PASS files=4\n"))
        self.assertEqual(self.run_tool("check", self.archive)[0], 0)
        (self.root / "etc/synwave/tls/server.key").unlink()
        (self.root / "etc/synwave/synwave.env").write_bytes(b"changed\n")
        code, plan = self.run_tool("restore", self.archive, "--root", self.root)
        self.assertEqual(code, 0)
        self.assertIn("write etc/synwave/tls/server.key", plan)
        self.assertIn("change etc/synwave/synwave.env", plan)
        self.assertEqual((self.root / "etc/synwave/synwave.env").read_bytes(), b"changed\n")
        self.assertEqual(self.run_tool("restore", self.archive, "--root", self.root, "--apply")[0], 0)
        self.assertEqual((self.root / "etc/synwave/synwave.env").read_bytes(), b"SYNWAVE_PORT=8470\n")
        key = self.root / "etc/synwave/tls/server.key"
        self.assertEqual(key.read_bytes(), b"key")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)

    def test_the_list_of_installed_versions_is_never_written_back(self):
        self.run_tool("create", self.archive, "--root", self.root)
        installed = self.root / "var/lib/synwave-update/installed.json"
        installed.write_bytes(b'{"server": 2}')
        self.run_tool("restore", self.archive, "--root", self.root, "--apply")
        self.assertEqual(installed.read_bytes(), b'{"server": 2}')

    def test_a_backup_is_not_overwritten_or_put_in_a_repository(self):
        self.run_tool("create", self.archive, "--root", self.root)
        self.assertEqual(self.run_tool("create", self.archive, "--root", self.root)[0], 1)
        (self.work / "repo" / ".git").mkdir(parents=True)
        self.assertEqual(self.run_tool("create", self.work / "repo" / "a.tgz", "--root", self.root)[0], 1)
        self.assertFalse((self.work / "repo" / "a.tgz").exists())

    def test_a_root_without_settings_is_refused(self):
        self.assertEqual(self.run_tool("create", self.archive, "--root", self.work / "nothing")[0], 1)
        self.assertFalse(self.archive.exists())

    def test_names_that_leave_the_settings_folder_are_refused_and_nothing_is_written(self):
        for name in ("../outside", "etc/synwave/../passwd", "/etc/synwave/a", "etc/passwd", "etc/synwave/a\\b", "etc/synwave//a"):
            archive_of(self.archive, {"etc/synwave/good": b"1", name: b"2"})
            code, out = self.run_tool("restore", self.archive, "--root", self.root, "--apply")
            self.assertEqual(code, 1, name)
            self.assertFalse((self.root / "etc/synwave/good").exists(), name)
        self.assertFalse((self.work / "outside").exists())

    def test_links_changed_files_and_damaged_archives_are_refused(self):
        archive_of(self.archive, {}, link="etc/synwave/link")
        self.assertEqual(self.run_tool("check", self.archive)[0], 1)
        archive_of(self.archive, {"etc/synwave/a": b"1"}, manifest={"etc/synwave/a": "0" * 64})
        self.assertEqual(self.run_tool("check", self.archive)[0], 1)
        self.archive.write_bytes(b"not an archive")
        self.assertEqual(self.run_tool("check", self.archive)[0], 1)

    def test_apply_only_goes_with_restore(self):
        self.assertEqual(self.run_tool("create", self.archive, "--root", self.root, "--apply")[0], 1)

    def state(self, name: str, data: bytes = b"state") -> Path:
        path = self.root / "var/lib/synwave/data" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_the_state_of_the_server_is_taken_only_when_asked(self):
        users = self.state("users.json")
        self.assertEqual(self.run_tool("create", self.work / "a.tgz", "--root", self.root)[1], "BACKUP=PASS files=4\n")
        self.assertEqual(self.run_tool("create", self.archive, "--root", self.root, "--data")[1], "BACKUP=PASS files=5\n")
        users.write_bytes(b"lost")
        self.assertEqual(self.run_tool("restore", self.archive, "--root", self.root, "--apply")[0], 0)
        self.assertEqual(users.read_bytes(), b"state")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(users.stat().st_mode), 0o600)

    def test_data_needs_a_state_folder_and_goes_with_create_only(self):
        self.assertEqual(self.run_tool("create", self.archive, "--root", self.root, "--data")[0], 1)
        self.assertFalse(self.archive.exists())
        self.assertEqual(self.run_tool("check", self.archive, "--data")[0], 1)

    def test_the_state_is_not_written_under_a_running_server(self):
        users = self.state("users.json")
        self.run_tool("create", self.archive, "--root", self.root, "--data")
        users.write_bytes(b"newer")
        with mock.patch.object(backup, "server_running", return_value=True), \
                mock.patch.object(backup, "is_system", return_value=True):
            code, out = self.run_tool("restore", self.archive, "--root", self.root, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("is running", out)
        self.assertEqual(users.read_bytes(), b"newer")

    @unittest.skipUnless(os.name == "posix", "needs links")
    def test_the_link_of_the_state_folder_is_followed_and_no_other(self):
        private = self.root / "var/lib/private/synwave"
        private.mkdir(parents=True)
        (self.root / "var/lib/synwave").symlink_to("private/synwave")
        users = self.state("users.json")
        self.assertEqual(self.run_tool("create", self.archive, "--root", self.root, "--data")[0], 0)
        users.unlink()
        self.assertEqual(self.run_tool("restore", self.archive, "--root", self.root, "--apply")[0], 0)
        self.assertEqual((private / "data/users.json").read_bytes(), b"state")
        (self.root / "var/lib/synwave").unlink()
        elsewhere = self.work / "elsewhere"
        elsewhere.mkdir()
        (self.root / "var/lib/synwave").symlink_to(elsewhere)
        code, out = self.run_tool("restore", self.archive, "--root", self.root, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("unexpected", out)
        self.assertEqual(list(elsewhere.iterdir()), [])


    def test_the_history_of_the_readings_is_left_out(self):
        self.state("users.json")
        self.state("history/2030-01-01.jsonl", b"x" * (backup.LIMIT + 1))
        self.assertEqual(self.run_tool("create", self.archive, "--root", self.root, "--data"), (0, "BACKUP=PASS files=5\n"))

    def test_an_empty_folder_gives_no_backup(self):
        (self.root / "var/lib/synwave/data/history").mkdir(parents=True)
        code, out = self.run_tool("create", self.archive, "--root", self.root, "--data")
        self.assertEqual(code, 1)
        self.assertIn("without the state", out)
        self.assertFalse(self.archive.exists())

    @unittest.skipUnless(os.name == "posix", "needs links")
    def test_a_link_refuses_the_backup_instead_of_being_left_out(self):
        self.state("users.json")
        outside = self.work / "outside"
        outside.mkdir()
        (outside / "server.crt").write_bytes(b"certificate")
        for link, target in (("etc/synwave/tls/server.crt", outside / "server.crt"), ("etc/synwave/more", outside),
                             ("var/lib/synwave/data/alarms.json", outside / "server.crt")):
            (self.root / link).symlink_to(target)
            code, out = self.run_tool("create", self.archive, "--root", self.root, "--data")
            self.assertEqual(code, 1, link)
            self.assertIn("is a link", out)
            self.assertFalse(self.archive.exists(), link)
            (self.root / link).unlink()


if __name__ == "__main__":
    unittest.main()

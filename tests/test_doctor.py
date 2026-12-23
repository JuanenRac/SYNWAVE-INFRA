# =============================================================================
# SYNWAVE - tests/test_doctor.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The read-only check of an installed machine, on trees made up in a temporary folder."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import doctor  # noqa: E402

DIGEST = "ab" * 32
KEY = "cd" * 32


def put(root: Path, name: str, text: str, mode: int = 0o644) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)


def healthy_tree(root: Path) -> None:
    put(root, "var/lib/synwave-update/installed.json",
        json.dumps({c: {"version": "1.0.0", "folder": f"{c}-1.0.0"} for c in ("server", "studio")}))
    put(root, "opt/synwave/server/dist/server.mjs", "")
    put(root, "opt/synwave/studio/dist/index.html", "")
    for unit in doctor.UNITS:
        put(root, f"etc/systemd/system/{unit}", "SYNWAVE")
    put(root, "etc/synwave/synwave.env",
        "# comment\nSYNWAVE_HOST=127.0.0.1\nSYNWAVE_DATA_DIR=/d\nSYNWAVE_SECURITY_FILE=/s\nSYNWAVE_PORT=8470\n")
    put(root, "etc/synwave/update.env", "SYNWAVE_UPDATE_UPLOAD=0\nSYNWAVE_UPDATE_GITHUB=0\n")
    put(root, "etc/synwave/update-agent.env", "SYNWAVE_AGENT_ENABLED=0\n")
    put(root, "etc/synwave/web.env", "SYNWAVE_WEB_HOST=127.0.0.1\n")
    put(root, "etc/synwave/security.json",
        json.dumps({"tokens": [{"actor": "admin", "role": "administrator", "token_sha256": DIGEST}]}), 0o600)
    put(root, "etc/synwave/tls/server.crt", "certificate")
    put(root, "etc/synwave/tls/server.key", "key", 0o600)


class Base(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        healthy_tree(self.root)
        # The certificate is made up: openssl is asked about in its own tests.
        patch = mock.patch.object(doctor, "check_certificate", lambda root, report: None)
        patch.start()
        self.addCleanup(patch.stop)

    def levels(self, level):
        return [text for found, text in doctor.diagnose(self.root).lines if found == level]


class TreeTest(Base):
    def test_a_fresh_install_passes_without_warnings(self):
        self.assertEqual(self.levels("FAIL"), [])
        self.assertEqual(self.levels("WARN"), [])

    def test_nothing_is_written(self):
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        doctor.diagnose(self.root)
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.root.rglob("*")}, before)

    def test_an_empty_tree_fails_without_raising(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertGreater(doctor.diagnose(Path(empty)).count("FAIL"), 3)

    def test_a_missing_program_or_unit_fails(self):
        (self.root / "opt/synwave/studio/dist/index.html").unlink()
        (self.root / "etc/systemd/system/synwave-web.service").unlink()
        failed = " ".join(self.levels("FAIL"))
        self.assertIn("studio", failed)
        self.assertIn("synwave-web.service", failed)

    def test_an_installed_list_that_is_not_an_object_fails(self):
        put(self.root, "var/lib/synwave-update/installed.json", "[]")
        self.assertTrue(self.levels("FAIL"))

    def test_updates_on_without_a_key_fail_and_with_a_key_and_no_agent_warn(self):
        put(self.root, "etc/synwave/update.env", "SYNWAVE_UPDATE_GITHUB=1\n")
        self.assertIn("public key", " ".join(self.levels("FAIL")))
        put(self.root, "etc/synwave/update.env", f"SYNWAVE_UPDATE_GITHUB=1\nSYNWAVE_UPDATE_PUBLIC_KEY={KEY}\n")
        self.assertEqual(self.levels("FAIL"), [])
        self.assertIn("agent", " ".join(self.levels("WARN")))

    def test_plain_http_on_the_network_fails_unless_allowed_by_name(self):
        put(self.root, "etc/synwave/synwave.env", "SYNWAVE_HOST=0.0.0.0\n")
        self.assertIn("plain HTTP", " ".join(self.levels("FAIL")))
        put(self.root, "etc/synwave/synwave.env", "SYNWAVE_HOST=0.0.0.0\nSYNWAVE_ALLOW_PLAINTEXT_REMOTE=1\n")
        self.assertIn("plain HTTP", " ".join(self.levels("WARN")))

    def test_a_security_file_that_is_wrong_fails(self):
        for text in ("{", "{}", '{"tokens": 3}', '{"tokens": [{"role": "root", "token_sha256": "%s"}]}' % DIGEST,
                     '{"tokens": [{"role": "viewer", "token_sha256": "plain"}]}'):
            put(self.root, "etc/synwave/security.json", text, 0o600)
            self.assertTrue(self.levels("FAIL"), text)

    def test_the_first_token_left_behind_is_a_warning(self):
        put(self.root, "etc/synwave/first-admin-token", "value\n", 0o600)
        self.assertIn("first administrator", " ".join(self.levels("WARN")))

    @unittest.skipUnless(os.name == "posix", "file modes are a POSIX matter")
    def test_secrets_others_can_read_fail(self):
        os.chmod(self.root / "etc/synwave/security.json", 0o644)
        self.assertIn("other users", " ".join(self.levels("FAIL")))

    def test_the_output_holds_no_digest_or_token(self):
        put(self.root, "etc/synwave/first-admin-token", "SAMPLEVALUE\n", 0o600)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = doctor.main(["--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertNotIn(DIGEST, out.getvalue())
        self.assertNotIn("SAMPLEVALUE", out.getvalue())
        self.assertIn("DOCTOR=PASS failed=0 warnings=1", out.getvalue())


class OnlineTest(unittest.TestCase):
    def serve(self, body: bytes):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *arguments):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return str(server.server_address[1])

    def check(self, port):
        report = doctor.Report()
        doctor.check_online(port, report)
        return report.lines[0][0]

    def test_health(self):
        self.assertEqual(self.check(self.serve(b'{"status": "ok", "version": "1.0.0"}')), "OK")
        self.assertEqual(self.check(self.serve(b'{"status": "bad"}')), "FAIL")
        self.assertEqual(self.check(self.serve(b"not json")), "FAIL")
        self.assertEqual(self.check("70x"), "FAIL")


@unittest.skipUnless(shutil.which("openssl"), "openssl is not installed")
class CertificateTest(unittest.TestCase):
    def result(self, days):
        with tempfile.TemporaryDirectory() as folder:
            tls = Path(folder) / "etc/synwave/tls"
            tls.mkdir(parents=True)
            done = subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", str(days), "-subj", "/CN=test",
                                   "-keyout", str(tls / "server.key"), "-out", str(tls / "server.crt")], capture_output=True, check=False)
            if done.returncode != 0:
                self.skipTest("openssl cannot make a certificate here")
            os.chmod(tls / "server.key", 0o600)
            report = doctor.Report()
            doctor.check_certificate(Path(folder), report)
            return [level for level, _ in report.lines]

    def test_a_long_and_a_short_certificate(self):
        self.assertEqual(self.result(400), ["OK"])
        self.assertEqual(self.result(5), ["WARN"])


if __name__ == "__main__":
    unittest.main()

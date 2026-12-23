# =============================================================================
# SYNWAVE - scripts/doctor.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Read-only health check of a machine where SYNWAVE was installed by SYNWAVE-OS/tools/install_cm5.py.

    python scripts/doctor.py [--root /] [--online]

It changes nothing and prints no secret: no token, no digest, no key, no address. --online also asks the server on
this computer for its health. Run it as root, otherwise the files only root can read are reported as not readable.
Exit code 0 (warnings allowed), 1 when a check fails.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import urllib.request
from pathlib import Path

ROLES = {"viewer", "operator", "engineer", "service", "administrator"}
LOOPBACK = {"127.0.0.1", "::1", "localhost", ""}
REQUIRED = {"server": "dist/server.mjs", "studio": "dist/index.html"}
ENV_FILES = ("synwave.env", "update.env", "update-agent.env", "web.env")
UNITS = ("synwave-server.service", "synwave-update.service", "synwave-update.path", "synwave-web.service")
CERTIFICATE_DAYS = 30


class Report:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str]] = []

    def add(self, level: str, text: str) -> None:
        self.lines.append((level, text))

    def count(self, level: str) -> int:
        return sum(1 for found, _ in self.lines if found == level)


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            name, _, value = line.partition("=")
            values[name.strip()] = value.strip()
    return values


def check_programs(root: Path, report: Report) -> None:
    try:
        installed = json.loads((root / "var/lib/synwave-update/installed.json").read_text(encoding="utf-8"))
        if not isinstance(installed, dict):
            raise ValueError("not an object")
    except (OSError, ValueError):
        report.add("FAIL", "installed.json is missing or not readable: nothing was installed by the installer")
        installed = {}
    for component, wanted in REQUIRED.items():
        entry = installed.get(component)
        folder = root / "opt/synwave" / component
        if not (folder / wanted).is_file():
            report.add("FAIL", f"{component}: opt/synwave/{component}/{wanted} is missing")
        elif not isinstance(entry, dict) or not isinstance(entry.get("version"), str):
            report.add("FAIL", f"{component}: installed.json does not name its version")
        elif folder.resolve().name != entry.get("folder") and folder.is_symlink():
            report.add("FAIL", f"{component}: the link does not point at the folder installed.json names")
        else:
            report.add("OK", f"{component} {entry['version']} is in place")


def check_units(root: Path, report: Report) -> None:
    missing = [name for name in UNITS if not (root / "etc/systemd/system" / name).is_file()]
    if missing:
        report.add("FAIL", "unit files missing: " + ", ".join(missing))
    else:
        report.add("OK", "unit files are in place")


def check_settings(root: Path, report: Report) -> dict[str, str]:
    settings: dict[str, dict[str, str]] = {}
    for name in ENV_FILES:
        try:
            settings[name] = read_env(root / "etc/synwave" / name)
        except (OSError, UnicodeDecodeError):
            report.add("FAIL", f"etc/synwave/{name} is missing or not readable")
            settings[name] = {}
    server, update, agent, web = (settings[name] for name in ENV_FILES)
    if server.get("SYNWAVE_HOST", "") not in LOOPBACK:
        allowed = server.get("SYNWAVE_ALLOW_PLAINTEXT_REMOTE") == "1"
        report.add("WARN" if allowed else "FAIL", "the server listens outside this computer over plain HTTP")
    if server.get("SYNWAVE_SIMULATOR_CONTROL") == "1":
        report.add("WARN", "SYNWAVE_SIMULATOR_CONTROL=1: faults can be injected")
    if not server.get("SYNWAVE_DATA_DIR"):
        report.add("WARN", "SYNWAVE_DATA_DIR is empty: alarms, users and audit are lost at every restart")
    if not server.get("SYNWAVE_SECURITY_FILE"):
        report.add("WARN", "SYNWAVE_SECURITY_FILE is empty: only health and information answer")
    ways = [name for name in ("SYNWAVE_UPDATE_UPLOAD", "SYNWAVE_UPDATE_GITHUB") if update.get(name) == "1"]
    for source, values, on in (("update.env", update, bool(ways)), ("update-agent.env", agent, agent.get("SYNWAVE_AGENT_ENABLED") == "1")):
        if on and not re.fullmatch(r"[0-9a-f]{64}", values.get("SYNWAVE_UPDATE_PUBLIC_KEY", "")):
            report.add("FAIL", f"{source}: updates are on without a public key of 64 hexadecimal digits")
    if ways and agent.get("SYNWAVE_AGENT_ENABLED") != "1":
        report.add("WARN", "an update can be asked for but the agent that installs it is off")
    if agent.get("SYNWAVE_AGENT_ALLOW_DOWNGRADE") == "1":
        report.add("WARN", "the update agent accepts older versions")
    if web.get("SYNWAVE_WEB_HOST", "") not in LOOPBACK and server.get("SYNWAVE_TRUST_PROXY") != "1":
        report.add("WARN", "Studio is reachable from the network and failed sign-ins are all counted as the proxy")
    return server


def _open_to_others(path: Path) -> bool:
    return os.name == "posix" and bool(stat.S_IMODE(path.stat().st_mode) & 0o077)


def check_secrets(root: Path, report: Report) -> None:
    folder = root / "etc/synwave"
    security = folder / "security.json"
    try:
        tokens = json.loads(security.read_text(encoding="utf-8"))["tokens"]
        good = isinstance(tokens, list) and all(
            isinstance(t, dict) and t.get("role") in ROLES and re.fullmatch(r"[0-9a-f]{64}", str(t.get("token_sha256", ""))) for t in tokens)
        if not good:
            report.add("FAIL", "security.json: an entry lacks a known role or a SHA-256 digest")
        elif not any(t["role"] == "administrator" for t in tokens):
            report.add("WARN", "security.json names no administrator token")
        else:
            report.add("OK", f"security.json: {len(tokens)} token entries")
        if _open_to_others(security):
            report.add("FAIL", "security.json can be read by other users")
    except (OSError, ValueError, KeyError, TypeError):
        report.add("FAIL", "security.json is missing, not readable or not understood")
    token = folder / "first-admin-token"
    if token.exists():
        report.add("WARN", "the token of the first administrator is still on the machine: move it away and delete the file")
        if _open_to_others(token):
            report.add("FAIL", "first-admin-token can be read by other users")


def check_certificate(root: Path, report: Report) -> None:
    certificate, key = root / "etc/synwave/tls/server.crt", root / "etc/synwave/tls/server.key"
    if not certificate.is_file() or not key.is_file():
        report.add("FAIL", "the certificate or its key is missing from etc/synwave/tls")
        return
    if _open_to_others(key):
        report.add("FAIL", "the key of the certificate can be read by other users")
    openssl = shutil.which("openssl")
    if openssl is None:
        report.add("WARN", "openssl is not there: the expiry of the certificate was not checked")
        return
    done = subprocess.run([openssl, "x509", "-noout", "-checkend", "0", "-in", str(certificate)], capture_output=True, check=False)
    if done.returncode != 0:
        report.add("FAIL", "the certificate has expired or cannot be read")
        return
    soon = subprocess.run([openssl, "x509", "-noout", "-checkend", str(CERTIFICATE_DAYS * 86400), "-in", str(certificate)],
                          capture_output=True, check=False)
    if soon.returncode != 0:
        report.add("WARN", f"the certificate expires within {CERTIFICATE_DAYS} days")
    else:
        report.add("OK", "the certificate is valid")


def check_online(port: str, report: Report) -> None:
    if not re.fullmatch(r"[0-9]{1,5}", port) or int(port) > 65535:
        report.add("FAIL", "SYNWAVE_PORT is not a port number")
        return
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{int(port)}/api/health", timeout=3) as answer:
            body = json.load(answer)
        if body.get("status") != "ok":
            report.add("FAIL", "the server answers but its health is not ok")
        else:
            report.add("OK", f"the server answers (version {body.get('version')})")
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        report.add("FAIL", "the server does not answer on this computer")


def diagnose(root: Path, online: bool = False) -> Report:
    report = Report()
    check_programs(root, report)
    check_units(root, report)
    server = check_settings(root, report)
    check_secrets(root, report)
    check_certificate(root, report)
    if online:
        check_online(server.get("SYNWAVE_PORT") or "8470", report)
    return report


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only health check of an installed SYNWAVE machine.")
    parser.add_argument("--root", default="/", help="folder that holds etc, opt and var (default: the system)")
    parser.add_argument("--online", action="store_true", help="also ask the server on this computer")
    options = parser.parse_args(arguments)
    report = diagnose(Path(options.root), options.online)
    for level, text in report.lines:
        print(f"{level:4} {text}")
    failed = report.count("FAIL")
    print(f"DOCTOR={'FAIL' if failed else 'PASS'} failed={failed} warnings={report.count('WARN')}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

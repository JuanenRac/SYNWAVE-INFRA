# =============================================================================
# SYNWAVE - scripts/backup_machine.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Saves and puts back the settings of an installed SYNWAVE machine (etc/synwave and the list of installed versions).

    python scripts/backup_machine.py create <archive.tgz> [--root /]
    python scripts/backup_machine.py check <archive.tgz>
    python scripts/backup_machine.py restore <archive.tgz> [--root /] [--apply]

The archive is NOT encrypted and holds the token digests and the key of the certificate: it is written for its owner
only, and must be kept like the machine itself. Users, alarms and audit of the server are not in it: the server has
its own encrypted backup. Restore only prints what it would write, unless --apply is given; it starts and stops
nothing, and never writes installed.json, which describes the programs that are on the machine.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import tarfile
from pathlib import Path, PurePosixPath

SETTINGS = "etc/synwave/"
INSTALLED = "var/lib/synwave-update/installed.json"
MANIFEST = "MANIFEST.json"
PRIVATE = ("etc/synwave/security.json", "etc/synwave/first-admin-token", "etc/synwave/tls/server.key")
LIMIT = 10 * 1024 * 1024
FILES = 500


class Refused(Exception):
    pass


def _allowed(name: str) -> bool:
    path = PurePosixPath(name)
    if path.as_posix() != name or path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
        return False
    return name == INSTALLED or (name.startswith(SETTINGS) and len(name) > len(SETTINGS))


def collect(root: Path) -> dict[str, bytes]:
    base = root / SETTINGS
    if not base.is_dir():
        raise Refused("there is no etc/synwave folder under the root")
    paths = sorted(p for p in base.rglob("*") if p.is_file() and not p.is_symlink())
    if (root / INSTALLED).is_file():
        paths.append(root / INSTALLED)
    if len(paths) > FILES or sum(p.stat().st_size for p in paths) > LIMIT:
        raise Refused("the settings are larger than a settings folder should be")
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in paths}


def create(root: Path, archive: Path) -> int:
    if archive.exists():
        raise Refused(f"{archive} exists: a backup is not overwritten")
    if any((folder / ".git").exists() for folder in archive.resolve().parents):
        raise Refused("the archive would be inside a git repository: it holds secrets")
    files = collect(root)
    manifest = json.dumps({name: hashlib.sha256(data).hexdigest() for name, data in files.items()}).encode()
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in {MANIFEST: manifest, **files}.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o600
            tar.addfile(info, io.BytesIO(data))
    with open(os.open(archive, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(buffer.getvalue())
    return len(files)


def load(archive: Path) -> dict[str, bytes]:
    """The files of a backup; anything unexpected, missing or changed refuses all of it."""
    found: dict[str, bytes] = {}
    total = 0
    try:
        with tarfile.open(archive, mode="r:gz") as tar:
            for info in tar:
                if not info.isfile() or info.name in found or not (info.name == MANIFEST or _allowed(info.name)):
                    raise Refused(f"unexpected entry in the archive: {info.name!r}")
                total += info.size
                if total > LIMIT or len(found) > FILES:
                    raise Refused("the archive is too large")
                found[info.name] = tar.extractfile(info).read()  # type: ignore[union-attr]
        manifest = json.loads(found.pop(MANIFEST))
        if manifest != {name: hashlib.sha256(data).hexdigest() for name, data in found.items()}:
            raise Refused("the files do not match the manifest of the archive")
    except (tarfile.TarError, OSError, EOFError, ValueError, KeyError) as error:
        raise Refused(f"the archive cannot be read ({error.__class__.__name__})") from error
    return found


def restore(archive: Path, root: Path, apply: bool) -> list[str]:
    lines = []
    for name, data in sorted(load(archive).items()):
        if name == INSTALLED:
            continue
        target = root / name
        if any(part.is_symlink() for part in (target, *target.parents) if part != root and root in part.parents):
            raise Refused(f"{name} goes through a link")
        if target.is_file() and target.read_bytes() == data:
            lines.append(f"same  {name}")
            continue
        lines.append(f"{'write' if not target.exists() else 'change'} {name}")
        if apply:
            mode = 0o600 if name in PRIVATE else 0o644
            target.parent.mkdir(parents=True, exist_ok=True)
            next_path = target.with_name(target.name + ".restore")
            next_path.unlink(missing_ok=True)
            with open(os.open(next_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode), "wb") as handle:
                handle.write(data)
            os.chmod(next_path, mode)
            os.replace(next_path, target)
    return lines


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Back up and restore the settings of an installed SYNWAVE machine.")
    parser.add_argument("action", choices=("create", "check", "restore"))
    parser.add_argument("archive")
    parser.add_argument("--root", default="/")
    parser.add_argument("--apply", action="store_true", help="restore only: write the files")
    options = parser.parse_args(arguments)
    archive, root = Path(options.archive), Path(options.root).resolve()
    try:
        if options.apply and options.action != "restore":
            raise Refused("--apply belongs to restore")
        if options.action == "create":
            print(f"BACKUP=PASS files={create(root, archive)}")
        elif options.action == "check":
            print(f"BACKUP=PASS files={len(load(archive))}")
        else:
            for line in restore(archive, root, options.apply):
                print(line)
            print("BACKUP=RESTORED" if options.apply else "BACKUP=PLAN nothing was changed (--apply writes)")
    except (Refused, OSError) as error:
        print(f"BACKUP=FAIL {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

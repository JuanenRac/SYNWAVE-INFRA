# =============================================================================
# SYNWAVE - scripts/backup_machine.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Saves and puts back the settings of an installed SYNWAVE machine (etc/synwave and the list of installed versions) and,
with --data, the state folder of the server (var/lib/synwave/data: state, alarms, audit, users and their key). The
history of the readings (data/history) is left out: it grows large. A link among the files refuses the backup, since the
archive would not hold what it points at.

    python scripts/backup_machine.py create <archive.tgz> [--root /] [--data]
    python scripts/backup_machine.py check <archive.tgz>
    python scripts/backup_machine.py restore <archive.tgz> [--root /] [--apply]

The archive is NOT encrypted and holds the token digests, the key of the certificate and, with --data, the password
digests and the key of the one-time codes: it is written for its owner only, and must be kept like the machine itself.
The server also has its own encrypted backup. Restore only prints what it would write, unless --apply is given; it starts
and stops nothing, refuses to write the state while the server is running, and never writes installed.json, which
describes the programs that are on the machine.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath

SETTINGS = "etc/synwave/"
INSTALLED = "var/lib/synwave-update/installed.json"
MANIFEST = "MANIFEST.json"
# With the dynamic user of the service this folder is a link to private/synwave.
STATE = "var/lib/synwave"
DATA = f"{STATE}/data/"
HISTORY = f"{DATA}history/"
PRIVATE = ("etc/synwave/security.json", "etc/synwave/first-admin-token", "etc/synwave/tls/server.key")
LIMIT = 10 * 1024 * 1024
FILES = 500


class Refused(Exception):
    pass


def _allowed(name: str) -> bool:
    path = PurePosixPath(name)
    if path.as_posix() != name or path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
        return False
    return name == INSTALLED or any(name.startswith(folder) and len(name) > len(folder) for folder in (SETTINGS, DATA))


def server_running() -> bool:
    try:
        return subprocess.run(["systemctl", "is-active", "--quiet", "synwave-server.service"], check=False).returncode == 0
    except OSError:
        return False


def is_system(root: Path) -> bool:
    """False for a staging tree, where no service of the machine matters."""
    return root == Path(root.anchor)


def collect(root: Path, data: bool = False) -> dict[str, bytes]:
    base = root / SETTINGS
    if not base.is_dir():
        raise Refused("there is no etc/synwave folder under the root")
    if base.is_symlink():
        raise Refused(f"{base} is a link: put the folder itself there")
    paths = files_under(root, base)
    if not paths:
        raise Refused("etc/synwave holds no file: the backup would be empty")
    if data:
        if not (root / DATA).is_dir():
            raise Refused("there is no var/lib/synwave/data folder under the root")
        state = files_under(root, root / DATA, HISTORY)
        if not state:
            raise Refused("var/lib/synwave/data holds no file: the backup would be without the state")
        paths += state
    if (root / INSTALLED).is_file():
        paths.append(root / INSTALLED)
    if len(paths) > FILES or sum(p.stat().st_size for p in paths) > LIMIT:
        raise Refused("the settings are larger than a settings folder should be")
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in paths}


def files_under(root: Path, folder: Path, left_out: str = "") -> list[Path]:
    """Every file of a folder; a link stops it instead of being passed over, which would leave the copy short."""
    found: list[Path] = []

    def failed(error: OSError) -> None:
        raise Refused(f"{folder} cannot be read: {error}")

    # The folder may be reached through a link (the state folder is); what is inside may not be one.
    for where, folders, files in os.walk(folder, onerror=failed):
        if left_out:
            folders[:] = [name for name in folders if f"{Path(where, name).relative_to(root).as_posix()}/" != left_out]
        for name in folders + files:
            if Path(where, name).is_symlink():
                raise Refused(f"{Path(where, name)} is a link: put a copy of the file there, a link is not saved")
        found += [Path(where, name) for name in files]
    return sorted(found)


def create(root: Path, archive: Path, data: bool = False) -> int:
    if archive.exists():
        raise Refused(f"{archive} exists: a backup is not overwritten")
    if any((folder / ".git").exists() for folder in archive.resolve().parents):
        raise Refused("the archive would be inside a git repository: it holds secrets")
    files = collect(root, data)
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


def target_of(root: Path, name: str) -> Path:
    """Where a file of the archive goes; no link may lead there, but the one systemd makes for the state folder."""
    base = root
    if name.startswith(DATA):
        state = root / STATE
        if state.is_symlink():
            base = state.resolve()
            if base != (root / "var/lib/private/synwave").resolve():
                raise Refused(f"{STATE} is a link to somewhere unexpected")
            name = name[len(STATE) + 1:]
    target = base / name
    if any(part.is_symlink() for part in (target, *target.parents) if part != base and base in part.parents):
        raise Refused(f"{name} goes through a link")
    return target


def owner_of_state(root: Path) -> tuple[int, int] | None:
    """The user the server runs as, taken from its state folder; None when there is no folder yet."""
    try:
        found = (root / DATA).stat()
    except OSError:
        return None
    return found.st_uid, found.st_gid


def restore(archive: Path, root: Path, apply: bool) -> list[str]:
    files = load(archive)
    files.pop(INSTALLED, None)
    # Every place is checked before anything is written.
    targets = {name: target_of(root, name) for name in sorted(files)}
    state = any(name.startswith(DATA) for name in files)
    if apply and state and is_system(root) and server_running():
        raise Refused("synwave-server is running and would overwrite the state: stop it first")
    owner = owner_of_state(root)
    lines = []
    for name, target in targets.items():
        data = files[name]
        if target.is_file() and target.read_bytes() == data:
            lines.append(f"same  {name}")
            continue
        lines.append(f"{'write' if not target.exists() else 'change'} {name}")
        if apply:
            mine = name.startswith(DATA)
            mode = 0o600 if mine or name in PRIVATE else 0o644
            target.parent.mkdir(parents=True, exist_ok=True)
            next_path = target.with_name(target.name + ".restore")
            next_path.unlink(missing_ok=True)
            with open(os.open(next_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode), "wb") as handle:
                handle.write(data)
            os.chmod(next_path, mode)
            # The server has its own user: a file of root with this mode would be closed to it. Without a state folder
            # yet, systemd gives the whole folder to that user at the next start.
            if mine and owner is not None and hasattr(os, "chown") and owner[0] != os.getuid():
                os.chown(next_path, *owner)
            os.replace(next_path, target)
    return lines


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Back up and restore the settings of an installed SYNWAVE machine.")
    parser.add_argument("action", choices=("create", "check", "restore"))
    parser.add_argument("archive")
    parser.add_argument("--root", default="/")
    parser.add_argument("--apply", action="store_true", help="restore only: write the files")
    parser.add_argument("--data", action="store_true", help="create only: also the state folder of the server (stop it first)")
    options = parser.parse_args(arguments)
    archive, root = Path(options.archive), Path(options.root).resolve()
    try:
        if options.apply and options.action != "restore":
            raise Refused("--apply belongs to restore")
        if options.data and options.action != "create":
            raise Refused("--data belongs to create: restore writes what the archive holds")
        if options.action == "create":
            print(f"BACKUP=PASS files={create(root, archive, options.data)}")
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

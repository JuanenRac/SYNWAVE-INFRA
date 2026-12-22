# =============================================================================
# SYNWAVE - scripts/checksums.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Writes and verifies the SHA256SUMS file of the folder of a package.

    python scripts/checksums.py write <folder>
    python scripts/checksums.py verify <folder>
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

NAME = "SHA256SUMS"


def sums(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file() and p.name != NAME}


def write(folder: Path) -> None:
    text = "".join(f"{digest}  {name}\n" for name, digest in sums(folder).items())
    (folder / NAME).write_text(text, encoding="utf-8", newline="\n")


def verify(folder: Path) -> list[str]:
    """The files that are missing, extra or changed."""
    listed: dict[str, str] = {}
    for line in (folder / NAME).read_text(encoding="utf-8").splitlines():
        digest, separator, name = line.partition("  ")
        if not separator:
            raise ValueError(f"malformed line in {NAME}: {line!r}")
        if name in listed:
            raise ValueError(f"{name!r} is listed twice in {NAME}")
        listed[name] = digest
    found = sums(folder)
    return sorted(name for name in listed.keys() | found.keys() if listed.get(name) != found.get(name))


def main(arguments: list[str]) -> int:
    if len(arguments) != 2 or arguments[0] not in ("write", "verify"):
        print(__doc__)
        return 2
    folder = Path(arguments[1])
    if arguments[0] == "write":
        write(folder)
        return 0
    try:
        wrong = verify(folder)
    except (OSError, ValueError) as error:
        print(f"CHECKSUMS=FAIL {NAME}: {error.__class__.__name__}")
        return 1
    print("CHECKSUMS=FAIL " + ", ".join(wrong) if wrong else "CHECKSUMS=PASS")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

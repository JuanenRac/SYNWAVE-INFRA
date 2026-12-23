#!/usr/bin/env python3
# =============================================================================
# SYNWAVE - scripts/sign_release.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Signs, on the owner's computer, a package built by GitHub Actions.

    python scripts/sign_release.py --component server --run RUN_ID --signer ../SYNWAVE-SERVER/tools/sign_package.mjs
        --key /outside/every/repository/key.pem --out dist/release-X.Y.Z

With --run the build of the "Package build (manual)" workflow is downloaded and its attestation checked; with
--folder a build downloaded before is used. Either way the SHA256SUMS must match, then sign_package.mjs writes the
.sha256 and .sig next to the package. The private key is only handed to the signer by its path: this script never
opens it, and refuses a key kept inside a repository. It publishes nothing.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checksums  # noqa: E402

OWNER = "JuanenRac"
REPOSITORIES = {"server": "SYNWAVE-SERVER", "studio": "SYNWAVE-STUDIO"}


class Refused(Exception):
    pass


def run(command: list[str]) -> None:
    if subprocess.run(command, check=False).returncode != 0:
        raise Refused(f"{command[0]} {command[1]} failed")


def outside_repositories(key: Path) -> None:
    if not key.is_file():
        raise Refused("the key file does not exist")
    if any((folder / ".git").exists() for folder in key.resolve().parents):
        raise Refused("the key is inside a git repository: keep it outside every repository")


def download(component: str, run_id: str, folder: Path) -> None:
    repository = f"{OWNER}/{REPOSITORIES[component]}"
    run(["gh", "run", "download", run_id, "--repo", repository, "--dir", str(folder), "--pattern", f"synwave-{component}-*"])
    builds = [entry for entry in folder.iterdir() if entry.is_dir()]
    # One artifact may land in a folder of its own or straight into the folder asked for.
    for entry in builds:
        for file in entry.iterdir():
            shutil.move(str(file), folder / file.name)
        entry.rmdir()
    for file in sorted(folder.iterdir()):
        run(["gh", "attestation", "verify", str(file), "--repo", repository,
             "--signer-workflow", f"{repository}/.github/workflows/package-build.yml"])


def package_of(folder: Path, component: str) -> Path:
    if not (folder / checksums.NAME).is_file():
        raise Refused(f"{checksums.NAME} is missing")
    try:
        wrong = checksums.verify(folder)
    except (OSError, ValueError) as error:
        raise Refused(f"{checksums.NAME} cannot be read") from error
    if wrong:
        raise Refused("files that do not match SHA256SUMS: " + ", ".join(wrong))
    found = list(folder.glob(f"synwave-{component}-*.tgz"))
    if len(found) != 1:
        raise Refused(f"expected one synwave-{component} package, found {len(found)}")
    return found[0]


def sign(options: argparse.Namespace) -> Path:
    key, signer, out = Path(options.key), Path(options.signer), Path(options.out)
    outside_repositories(key)
    if not signer.is_file():
        raise Refused("sign_package.mjs of SYNWAVE-SERVER is not at --signer")
    with tempfile.TemporaryDirectory() as temporary:
        if options.run:
            folder = Path(temporary)
            download(options.component, options.run, folder)
        else:
            folder = Path(options.folder)
        package = package_of(folder, options.component)
        target = out / package.name
        if target.exists():
            raise Refused(f"{target} exists: a released package is not overwritten")
        out.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(package, target)
    try:
        run(["node", str(signer), "--key", str(key), str(target)])
        for suffix in (".sha256", ".sig"):
            if not target.with_name(target.name + suffix).is_file():
                raise Refused(f"the signer did not write {target.name}{suffix}")
    except (Refused, OSError):
        for suffix in ("", ".sha256", ".sig"):
            target.with_name(target.name + suffix).unlink(missing_ok=True)
        raise
    return target


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sign a package built by GitHub Actions; the key stays on this computer.")
    parser.add_argument("--component", required=True, choices=sorted(REPOSITORIES))
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--run", help="id of the Package build run to download")
    source.add_argument("--folder", help="folder with the files of a build already downloaded")
    parser.add_argument("--signer", required=True, help="path of SYNWAVE-SERVER/tools/sign_package.mjs")
    parser.add_argument("--key", required=True, help="path of the private key, outside every repository")
    parser.add_argument("--out", required=True, help="folder for the signed package")
    try:
        target = sign(parser.parse_args(arguments))
    except (Refused, OSError) as error:
        print(f"SIGNING=FAIL {error}")
        return 1
    print(f"SIGNING=PASS {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

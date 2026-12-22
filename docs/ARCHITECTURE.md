# SYNWAVE-INFRA architecture

Delivery: packaging, signing, component lists, deployment and rollback.

It serves every repository and is never needed at run time. Signing keys are never stored in a repository.

Flow: Build (GitHub Actions) -> SYNWAVE-INFRA (package and hashes) -> Release (verified files).

## Releasing a package

Start "Package build (manual)" in SYNWAVE-SERVER or SYNWAVE-STUDIO, note the run id, then run

```bash
python scripts/sign_release.py --component server --run <run id> --signer ../SYNWAVE-SERVER/tools/sign_package.mjs --key <key outside every repository> --out dist/release-<version>
```

The `.tgz`, `.sha256` and `.sig` of that folder are the files of a release, and what `SYNWAVE-OS/tools/install_cm5.py` installs (put both components in one folder).

## Today

A tool that writes and verifies a SHA-256 list of the files of a package, and `scripts/sign_release.py`, which signs on the owner's computer what GitHub Actions built; both with tests. Nothing has been released signed by it yet.

![Architecture](../images/architecture.svg)

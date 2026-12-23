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

## Component list

```bash
python scripts/sbom.py <checkout> --out sbom.cdx.json [--advisories advisories.json]
```

A CycloneDX 1.5 list of what `package-lock.json`, `Cargo.lock` and `pyproject.toml` declare, without network or key. Licences are only what the lock
file carries (npm); a component without one is counted. Without an advisories file the list says "not checked". It helps the documentation of a
release; it does not prove conformity.

## Today

A tool that writes and verifies a SHA-256 list of the files of a package, and `scripts/sign_release.py`, which signs on the owner's computer what GitHub Actions built; both with tests. Nothing has been released signed by it yet. It also has a backup and restore of a machine, a read-only health check and a component list built from the lock files.

![Architecture](../images/architecture.svg)

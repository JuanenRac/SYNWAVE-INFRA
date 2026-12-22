# Changelog

All notable changes to this project are documented here.

## [Unreleased]

### Added

- `scripts/sbom.py`: component list (CycloneDX 1.5) from `package-lock.json`, `Cargo.lock` and `pyproject.toml`, with an optional check against an advisories file; no network and no key; "not checked" without the file. Tested with a made-up project.
- `scripts/sign_release.py`: downloads the package built by GitHub Actions (or takes a folder), checks its attestation and `SHA256SUMS`, and has `sign_package.mjs` of SYNWAVE-SERVER write the `.sha256` and `.sig` with a key kept outside every repository. It publishes nothing. Tested with a stand-in signer and no real key.
- The checksums script refuses a checksum list that names the same file twice (the later line used to hide a wrong earlier digest) and the verification reports it as a failure; tests of the script run as a program (write, verify, usage) and of the duplicate entries, which fail without the change. Host tests only.
- Tests for the checksums script: known SHA-256 vectors and exact file format, nested paths, empty folders, double-space names, CRLF lists, wrong digests, unknown names and exit codes.

### Changed

- README (eight languages) and architecture page brought up to date from the shared sources: the signing of packages built by GitHub Actions.
- The name and e-mail of the author are now in the file headers and in an author section of the README in the eight languages.
- README (eight languages): SYNWAVE-UPDATER added to the related repositories.
- The workflows use the newer pinned versions of the actions they call.

### Fixed

- Verifying a checksums list with a malformed line, a missing list or an unreadable list now prints CHECKSUMS=FAIL and exits with 1 instead of raising; regression tests.

## [0.0.1]

- Repository skeleton: SHA-256 list of the files of a package, written and verified; tests.

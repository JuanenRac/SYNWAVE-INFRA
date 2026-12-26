# Changelog

All notable changes to this project are documented here.

## [Unreleased]

- Project manifest: maturity `functional` and evidence `simulator`, shown by the README files and the banner. Tried with automated tests and simulation, not on real hardware.

## [0.0.2] - Safer backup of a machine

- CI: a push starts the workflow only on `main`, so a pull request is checked once.

### Fixed

- README (eight languages): the number of automated tests.
- `backup_machine.py create` no longer passes over linked files and folders, which left them out of an archive reported as good: a link, or a settings or state folder without files, fails the backup.
- `backup_machine.py create --data` leaves out the history of the readings, which soon grew past the size limit and made the backup fail.

### Changed

- The project manifest and the texts of the README files (eight languages) describe what the repository does today in place of calling it a skeleton.
- README (eight languages): the quick facts give the number of automated tests. The list of repositories includes SYNWAVE-IOS.

## [0.0.1] - Backup, health check and delivery tools

- Repository skeleton: SHA-256 list of the files of a package, written and verified; tests.

### Fixed

- `doctor.py --online` reports a failure, not a traceback, when the answer of the server is cut or is not HTTP, or when the port is above 65535.
- `sign_release.py` removes the copied package when the signer cannot be started (for example without node), so signing can be repeated.
- Tests of these cuts and of the download and attestation steps of the signing script, with a stand-in instead of `gh`.
- Verifying a checksums list with a malformed line, a missing list or an unreadable list now prints CHECKSUMS=FAIL and exits with 1 instead of raising; regression tests.

### Added

- `backup_machine.py create --data` also saves the state folder of the server (state, alarms, audit, users and their key). Restore gives the files to the user of the server, follows only the link systemd makes for that folder and refuses while the server is running. Tested on made-up folders and in the container rehearsal of SYNWAVE-OS, not on a real machine.
- `scripts/doctor.py`: read-only health check of an installed machine (programs, unit files, unsafe settings, users file, certificate, optionally the health of the server); it prints no secret. Tested on made-up folders, not on a real installed machine.
- `scripts/backup_machine.py`: backup, check and restore of `/etc/synwave`; restore only prints a plan unless `--apply`, unsafe or altered archives are refused. The archive is not encrypted.
- Documentation of the operation of a machine, of the security of the delivery and of the tests (`docs/OPERATIONS.md`, `docs/SECURITY_DESIGN.md`, `docs/TESTING.md`).
- `scripts/sbom.py`: component list (CycloneDX 1.5) from `package-lock.json`, `Cargo.lock` and `pyproject.toml`, with an optional check against an advisories file; no network and no key; "not checked" without the file. Tested with a made-up project.
- `scripts/sign_release.py`: downloads the package built by GitHub Actions (or takes a folder), checks its attestation and `SHA256SUMS`, and has `sign_package.mjs` of SYNWAVE-SERVER write the `.sha256` and `.sig` with a key kept outside every repository. It publishes nothing. Tested with a stand-in signer and no real key.
- The checksums script refuses a checksum list that names the same file twice (the later line used to hide a wrong earlier digest) and the verification reports it as a failure; tests of the script run as a program (write, verify, usage) and of the duplicate entries, which fail without the change. Host tests only.
- Tests for the checksums script: known SHA-256 vectors and exact file format, nested paths, empty folders, double-space names, CRLF lists, wrong digests, unknown names and exit codes.

### Changed

- README (eight languages) brought up to date from the shared sources: what is here today and the features row of the status table now say what is in the repository.
- README (eight languages) and architecture page brought up to date from the shared sources: the signing of packages built by GitHub Actions.
- The name and e-mail of the author are now in the file headers and in an author section of the README in the eight languages.
- README (eight languages): SYNWAVE-UPDATER added to the related repositories.
- The workflows use the newer pinned versions of the actions they call.

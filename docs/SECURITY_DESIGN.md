# Delivery security

To report a vulnerability see [SECURITY.md](../SECURITY.md).

| Step | Protection | Limit |
|---|---|---|
| Build | GitHub Actions, with an attestation checked by `sign_release.py` | the workflow and its pinned actions are trusted |
| Signature | Ed25519 over component, version and SHA-256, made on the owner's computer with a key outside every repository | losing the key means a new public key on every machine |
| Install and update | checksum and signature checked before anything is unpacked (SYNWAVE-OS installer, SYNWAVE-SERVER agent) | updates are off until switched on |
| Component list | `sbom.py` from the lock files | without an advisories file it says "not checked"; it proves no conformity |
| Machine settings | backup written for its owner only | the archive is not encrypted |

No key, token or password belongs in this repository. No release has been signed yet.

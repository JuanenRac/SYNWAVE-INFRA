# SYNWAVE-INFRA architecture

Delivery: packaging, signing, component lists, deployment and rollback.

It serves every repository and is never needed at run time. Signing keys are never stored in a repository.

Flow: Build (GitHub Actions) -> SYNWAVE-INFRA (package and hashes) -> Release (verified files).

## Today

A tool that writes and verifies a SHA-256 list of the files of a package, with tests. Nothing is signed yet.

![Architecture](../images/architecture.svg)

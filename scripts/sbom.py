# =============================================================================
# SYNWAVE - scripts/sbom.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Writes the list of software components of a checkout (CycloneDX 1.5 JSON) from its lock files.

    python scripts/sbom.py <checkout> --out sbom.cdx.json [--advisories advisories.json]

Read: package-lock.json, Cargo.lock and the dependencies of pyproject.toml. It uses no network and no key, and the
same files give the same list. Without an advisories file the vulnerability state is "not checked", never "clean".
Exit code 0, 1 when a component is named by an advisory, 2 when a file cannot be read.

Advisories file: {"checked_at": "...", "advisories": [{"ecosystem": "npm", "name": "...", "versions": ["..."],
"severity": "...", "fixed": "..."}]}
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path
from urllib.parse import quote


def _component(ecosystem: str, name: str, version: str, licence: str = "", origin: str = "") -> dict:
    purl = f"pkg:{ecosystem}/{quote(name, safe='/')}" + (f"@{quote(version, safe='')}" if version else "")
    component = {"type": "library", "name": name, "purl": purl, "bom-ref": purl}
    if version:
        component["version"] = version
    if licence:
        component["licenses"] = [{"expression": licence}]
    if origin:
        component["externalReferences"] = [{"type": "distribution", "url": origin}]
    return component


def npm(path: Path) -> list[dict]:
    lock = json.loads(path.read_text(encoding="utf-8"))
    if "packages" not in lock:
        raise ValueError(f"{path.name}: lock files before version 2 are not read")
    found = []
    for key, entry in lock["packages"].items():
        # The empty key is the project itself; a link is a workspace of this checkout.
        if "node_modules/" not in key or entry.get("link"):
            continue
        name = entry.get("name") or key.rsplit("node_modules/", 1)[1]
        licence = entry.get("license")
        found.append(_component("npm", name, entry.get("version", ""), licence if isinstance(licence, str) else "",
                                entry.get("resolved", "")))
    return found


def cargo(path: Path) -> list[dict]:
    lock = tomllib.loads(path.read_text(encoding="utf-8"))
    # A package without a source is a crate of this checkout.
    return [_component("cargo", p["name"], p["version"], origin=p["source"].split("+", 1)[-1])
            for p in lock.get("package", []) if "source" in p]


def pypi(path: Path) -> list[dict]:
    project = tomllib.loads(path.read_text(encoding="utf-8")).get("project", {})
    found = []
    for requirement in project.get("dependencies", []):
        match = re.match(r"\s*([A-Za-z0-9._-]+)\s*(?:\[[^\]]*\])?\s*(?:==\s*([^\s,;*]+)\s*(?:;|$))?", requirement)
        if not match:
            raise ValueError(f"{path.name}: cannot read the requirement {requirement!r}")
        # Only an exact pin says which version is shipped.
        found.append(_component("pypi", re.sub(r"[-_.]+", "-", match.group(1)).lower(), match.group(2) or ""))
    return found


READERS = {"package-lock.json": npm, "Cargo.lock": cargo, "pyproject.toml": pypi}
SKIPPED = {".git", "node_modules", "build", "dist", "target", "__pycache__"}


def components(checkout: Path) -> list[dict]:
    if not checkout.is_dir():
        raise ValueError("the checkout is not a folder")
    found: dict[str, dict] = {}
    for path in sorted(checkout.rglob("*")):
        if path.name in READERS and not SKIPPED.intersection(path.relative_to(checkout).parts[:-1]):
            for component in READERS[path.name](path):
                found.setdefault(component["purl"], component)
    return [found[purl] for purl in sorted(found)]


def vulnerabilities(listed: list[dict], advisories: dict) -> tuple[list[dict], list[str]]:
    """(vulnerabilities of the list, components whose version is unknown so they could not be compared)."""
    named = {(item["ecosystem"], item["name"]): [] for item in advisories["advisories"]}
    for item in advisories["advisories"]:
        named[item["ecosystem"], item["name"]].append(item)
    found, unknown = [], []
    for component in listed:
        ecosystem = component["purl"].split(":", 1)[1].split("/", 1)[0]
        for item in named.get((ecosystem, component["name"]), []):
            if "version" not in component:
                unknown.append(component["name"])
            elif component["version"] in item["versions"]:
                entry = {"affects": [{"ref": component["bom-ref"]}], "ratings": [{"severity": item.get("severity", "unknown")}]}
                if item.get("fixed"):
                    entry["recommendation"] = f"update to {item['fixed']}"
                found.append(entry)
    return found, sorted(set(unknown))


def build(checkout: Path, advisories: dict | None) -> dict:
    listed = components(checkout)
    document = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1, "components": listed}
    checked = "not checked"
    if advisories is not None:
        document["vulnerabilities"], unknown = vulnerabilities(listed, advisories)
        checked = f"checked against advisories of {advisories.get('checked_at') or 'unknown date'}"
        if unknown:
            checked += f"; not comparable without a version: {', '.join(unknown)}"
    document["metadata"] = {"properties": [
        {"name": "synwave:vulnerabilities", "value": checked},
        {"name": "synwave:without-licence", "value": str(sum("licenses" not in c for c in listed))},
    ]}
    return document


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the component list of a checkout; no network, no key.")
    parser.add_argument("checkout")
    parser.add_argument("--out", required=True)
    parser.add_argument("--advisories")
    options = parser.parse_args(arguments)
    try:
        advisories = None
        if options.advisories:
            advisories = json.loads(Path(options.advisories).read_text(encoding="utf-8"))
        document = build(Path(options.checkout), advisories)
        Path(options.out).write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8", newline="\n")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"SBOM=FAIL {error.__class__.__name__}: {error}")
        return 2
    state = {p["name"]: p["value"] for p in document["metadata"]["properties"]}
    affected = len(document.get("vulnerabilities", []))
    print(f"SBOM={'VULNERABLE' if affected else 'WRITTEN'} components={len(document['components'])} "
          f"without_licence={state['synwave:without-licence']} vulnerabilities={affected} ({state['synwave:vulnerabilities']})")
    return 1 if affected else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Generate SPDX inventories for the vendored Hermes Python lockfiles."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "docs/research/sbom"
LOCKFILES = (
    (Path("engine/uv.lock"), "Hermes Agent Python lock inventory"),
    (Path("engine/pm/uv.lock"), "Hermes package manager Python lock inventory"),
)


def _normalized_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _purl(package: dict[str, Any]) -> str:
    name = str(package["name"])
    version = quote(str(package["version"]), safe=".+-_")
    source = package.get("source", {})
    git_url = source.get("git")
    if git_url:
        parsed = urlsplit(str(git_url))
        owner, _, repository = (
            parsed.path.strip("/").removesuffix(".git").rpartition("/")
        )
        if owner and repository and parsed.hostname == "github.com":
            query_revision = parse_qs(parsed.query).get("rev", [None])[0]
            revision = str(
                source.get("rev") or parsed.fragment or query_revision or version
            )
            return f"pkg:github/{owner}/{repository}@{quote(revision, safe='.+-_')}"
        return f"pkg:generic/{quote(_normalized_name(name), safe='')}@{version}"
    if source.get("registry"):
        return f"pkg:pypi/{quote(_normalized_name(name), safe='')}@{version}"
    return f"pkg:generic/{quote(_normalized_name(name), safe='')}@{version}"


def _package_id(purl: str) -> str:
    return f"SPDXRef-Package-{hashlib.sha256(purl.encode('utf-8')).hexdigest()[:24]}"


def _checksums(package: dict[str, Any]) -> list[dict[str, str]]:
    hashes: set[str] = set()
    for artifact in [package.get("sdist"), *package.get("wheels", [])]:
        if not isinstance(artifact, dict):
            continue
        digest = artifact.get("hash")
        if isinstance(digest, str) and digest.startswith("sha256:"):
            hashes.add(digest.removeprefix("sha256:").lower())
    return [{"algorithm": "SHA256", "checksumValue": value} for value in sorted(hashes)]


def build_sbom(lock_path: Path, title: str) -> dict[str, Any]:
    lock_bytes = lock_path.read_bytes()
    lock = tomllib.loads(lock_bytes.decode("utf-8"))
    created = (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    lock_sha256 = hashlib.sha256(lock_bytes).hexdigest()
    namespace_uuid = uuid.uuid5(uuid.NAMESPACE_URL, f"zaur:{lock_path}:{lock_sha256}")
    root_package_id = "SPDXRef-RootPackage"
    packages: list[dict[str, Any]] = [
        {
            "SPDXID": root_package_id,
            "name": "Hermes Agent",
            "versionInfo": "v0.23.6",
            "downloadLocation": "NOASSERTION",
            "filesAnalyzed": False,
            "primaryPackagePurpose": "LIBRARY",
            "licenseConcluded": "MIT",
            "licenseDeclared": "MIT",
            "copyrightText": "NOASSERTION",
            "externalRefs": [
                {
                    "referenceCategory": "PACKAGE-MANAGER",
                    "referenceType": "purl",
                    "referenceLocator": "pkg:github/NousResearch/hermes-agent@a6d60eda2aa6d0bf59189a79647ca8e35600a141",
                }
            ],
        }
    ]

    seen: set[str] = set()
    for item in lock.get("package", []):
        package_purl = _purl(item)
        package_id = _package_id(package_purl)
        if package_purl in seen:
            raise ValueError(f"duplicate package URL in {lock_path}: {package_purl}")
        seen.add(package_purl)
        source = item.get("source", {})
        artifact = item.get("sdist") or next(iter(item.get("wheels", [])), {})
        package: dict[str, Any] = {
            "SPDXID": package_id,
            "name": item["name"],
            "versionInfo": item["version"],
            "downloadLocation": artifact.get("url", "NOASSERTION"),
            "filesAnalyzed": False,
            "licenseConcluded": "NOASSERTION",
            "licenseDeclared": "NOASSERTION",
            "copyrightText": "NOASSERTION",
            "sourceInfo": (
                f"Inventory record from {lock_path.as_posix()}; "
                f"source metadata: {json.dumps(source, sort_keys=True)}. "
                "Python lock entries may cover optional extras and mutually exclusive platform artifacts; "
                "this is not an installed-environment inventory."
            ),
            "externalRefs": [
                {
                    "referenceCategory": "PACKAGE-MANAGER",
                    "referenceType": "purl",
                    "referenceLocator": package_purl,
                }
            ],
        }
        checksums = _checksums(item)
        if checksums:
            package["checksums"] = checksums
        packages.append(package)

    return {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": title,
        "documentNamespace": f"https://spdx.org/spdxdocs/zaur-{namespace_uuid}",
        "creationInfo": {
            "created": created,
            "creators": ["Tool: ZAUR generate_python_lock_sbom.py"],
            "comment": f"Input lockfile SHA-256: {lock_sha256}",
        },
        "documentDescribes": [root_package_id],
        "packages": packages,
        "relationships": [
            {
                "spdxElementId": "SPDXRef-DOCUMENT",
                "relationshipType": "DESCRIBES",
                "relatedSpdxElement": root_package_id,
            }
        ],
        "annotations": [
            {
                "annotationDate": created,
                "annotationType": "OTHER",
                "annotator": "Tool: ZAUR generate_python_lock_sbom.py",
                "comment": (
                    "The lockfile contains package identities and artifact SHA-256 values, "
                    "but no license declarations. Dependency license fields are therefore NOASSERTION; "
                    "this inventory is not a legal approval or an installed-runtime SBOM."
                ),
            }
        ],
    }


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for lock_path, title in LOCKFILES:
        output_path = OUTPUT_DIR / f"{lock_path.parent.name}-{lock_path.name}.spdx.json"
        sbom = build_sbom(ROOT / lock_path, title)
        output_path.write_text(
            json.dumps(sbom, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(
            f"{output_path.relative_to(ROOT)}: {len(sbom['packages']) - 1} Python lock entries"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

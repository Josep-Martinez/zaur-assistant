#!/usr/bin/env python3
"""Deduplicate OSV lockfile results by canonical advisory aliases."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPOSITORY = ROOT.parents[2]
report = json.loads((ROOT / "source-locks.osv.json").read_text(encoding="utf-8"))
rows: dict[tuple[str, str], dict[str, object]] = {}
for result in report.get("results", []):
    source_path = str(result.get("source", {}).get("path", ""))
    try:
        path = str(Path(source_path).resolve().relative_to(REPOSITORY))
    except (OSError, ValueError):
        path = source_path
    for scanned_package in result.get("packages", []):
        package = scanned_package.get("package", {})
        purl = str(package.get("purl", ""))
        for vulnerability in scanned_package.get("vulnerabilities", []):
            aliases = set(vulnerability.get("aliases", [])) | {str(vulnerability.get("id", ""))}
            canonical = next((alias for alias in sorted(aliases) if alias.startswith("GHSA-")), str(vulnerability.get("id", "")))
            key = (canonical, purl)
            row = rows.setdefault(
                key,
                {
                    "canonical": canonical,
                    "package": package.get("name", ""),
                    "version": package.get("version", ""),
                    "purl": purl,
                    "aliases": set(),
                    "paths": set(),
                    "severity": vulnerability.get("database_specific", {}).get("severity", "UNKNOWN"),
                    "fixed": set(),
                    "ranges": set(),
                },
            )
            row["aliases"].update(aliases)
            row["paths"].add(path)
            for affected in vulnerability.get("affected", []):
                for version_range in affected.get("ranges", []):
                    events = version_range.get("events", [])
                    introduced = next((event.get("introduced") for event in events if "introduced" in event), None)
                    fixed = [event["fixed"] for event in events if "fixed" in event]
                    last_affected = [event["last_affected"] for event in events if "last_affected" in event]
                    if introduced or fixed or last_affected:
                        row["ranges"].add(json.dumps({"type": version_range.get("type"), "introduced": introduced, "fixed": fixed, "last_affected": last_affected}, sort_keys=True))
                    row["fixed"].update(fixed)

with (ROOT / "source-locks-vulnerability-triage.csv").open("w", newline="", encoding="utf-8") as stream:
    fields = ["advisory", "aliases", "package", "version", "purl", "source_lockfiles", "severity", "affected_ranges", "fixed_versions", "artifact_presence", "exposure", "dependency_responsible", "status"]
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for key in sorted(rows):
        row = rows[key]
        if row["package"] == "hermes-agent":
            responsible = "V0.23.6 vendored source; 0.0.0 is a local editable identity placeholder; refer to the per-advisory source review"
            status = "Previously individually reviewed for pinned v0.23.6; runtime gates listed in docs/research/hermes-placeholder-advisory-review.md remain conditions"
        elif row["package"] == "minimatch":
            responsible = "engine/pnpm-lock.yaml; package remains in source inventory but was not found in the exact runtime image"
            status = "OPEN — quarantine not eligible on 2026-12-15; do not bypass; re-evaluate after 2026-12-22 18:07:54 UTC"
        else:
            responsible = "Not resolved"
            status = "OPEN — requires review"
        writer.writerow({
            "advisory": row["canonical"],
            "aliases": ";".join(sorted(row["aliases"])),
            "package": row["package"],
            "version": row["version"],
            "purl": row["purl"],
            "source_lockfiles": ";".join(sorted(row["paths"])),
            "severity": row["severity"],
            "affected_ranges": ";".join(sorted(row["ranges"])),
            "fixed_versions": ";".join(sorted(row["fixed"])) or "not listed",
            "artifact_presence": "Source/lockfile finding; check runtime SBOM separately",
            "exposure": "Source dependency inventory; not an exploitability finding",
            "dependency_responsible": responsible,
            "status": status,
        })
print(f"deduplicated_rows={len(rows)}")

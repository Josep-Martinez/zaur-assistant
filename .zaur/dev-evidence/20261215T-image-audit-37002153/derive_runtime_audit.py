#!/usr/bin/env python3
"""Derive review matrices from Docker Scout's exact-image SBOM and SARIF."""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SBOM = json.loads((ROOT / "runtime.spdx.json").read_text(encoding="utf-8"))
SARIF = json.loads((ROOT / "runtime.sarif.json").read_text(encoding="utf-8"))["runs"][0]


def package_purl(package: dict[str, object]) -> list[str]:
    return [
        str(ref["referenceLocator"])
        for ref in package.get("externalRefs", [])
        if ref.get("referenceType") == "purl"
        and isinstance(ref.get("referenceLocator"), str)
    ]


packages = {
    purl: package
    for package in SBOM.get("packages", [])
    for purl in package_purl(package)
}
with (ROOT / "runtime-license-inventory.csv").open("w", newline="", encoding="utf-8") as stream:
    writer = csv.writer(stream)
    writer.writerow(
        ["name", "version", "purl", "license_declared", "license_concluded", "supplier", "download_location"]
    )
    for package in sorted(SBOM.get("packages", []), key=lambda row: (row.get("name", ""), row.get("versionInfo", ""))):
        purls = package_purl(package)
        writer.writerow(
            [
                package.get("name", ""),
                package.get("versionInfo", ""),
                ";".join(purls),
                package.get("licenseDeclared", "MISSING"),
                package.get("licenseConcluded", "MISSING"),
                package.get("supplier", ""),
                package.get("downloadLocation", ""),
            ]
        )

rules = {rule["id"]: rule for rule in SARIF["tool"]["driver"].get("rules", [])}
with (ROOT / "runtime-vulnerability-triage.csv").open("w", newline="", encoding="utf-8") as stream:
    writer = csv.writer(stream)
    writer.writerow(
        [
            "id", "package", "version", "purl", "paths", "origin", "dependency_responsible",
            "severity", "present_in_artifact", "exposure", "affected_range", "fixed_version",
            "mitigation", "status",
        ]
    )
    for result in sorted(SARIF.get("results", []), key=lambda row: row["ruleId"]):
        rule = rules[result["ruleId"]]
        props = rule.get("properties", {})
        for purl in props.get("purls", [""]):
            package = packages.get(purl, {})
            locations = sorted(
                {
                    loc.get("physicalLocation", {}).get("artifactLocation", {}).get("uri", "")
                    for loc in result.get("locations", [])
                    if loc.get("physicalLocation", {}).get("artifactLocation", {}).get("uri")
                }
            )
            if purl.startswith("pkg:deb/ubuntu/"):
                origin = "Ubuntu 24.04 system package in exact runtime image"
                responsible = "Base-image package ancestry not resolved; inspect Dockerfile/apt dependency graph"
            elif purl.startswith("pkg:pypi/hermes-agent@0.0.0"):
                origin = "Hermes vendored runtime identity placeholder"
                responsible = "Local engine/ install metadata; compare advisory fix range with pinned v0.23.6 source"
            else:
                origin = "Python package in exact runtime image"
                responsible = "Dependency parent not resolved from SARIF; inspect installer/lock graph"
            fixed = str(props.get("fixed_version", "not listed"))
            mitigation = (
                f"Evaluate {fixed} for compatibility or remove the package; not yet validated"
                if fixed not in {"not fixed", "not listed"}
                else "No fix listed by Scout; review package necessity, official advisory and bounded mitigation"
            )
            writer.writerow(
                [
                    result["ruleId"],
                    package.get("name", purl.split("/")[-1].split("@")[0]),
                    package.get("versionInfo", purl.rsplit("@", 1)[-1]),
                    purl,
                    ";".join(locations),
                    origin,
                    responsible,
                    props.get("cvssV3_severity", result.get("level", "unknown")),
                    "Yes — Docker Scout detected it in this exact image",
                    "Present in runtime artifact; vulnerable-code reachability/exploitability not established by Scout",
                    props.get("affected_version", "not listed"),
                    fixed,
                    mitigation,
                    "OPEN — detected; source-level triage pending; not declared non-applicable",
                ]
            )

licenses = Counter(package.get("licenseDeclared", "MISSING") for package in SBOM.get("packages", []))
counts = Counter(
    rules[result["ruleId"]].get("properties", {}).get("cvssV3_severity", "UNKNOWN")
    for result in SARIF.get("results", [])
)
summary = {
    "sbom_name": SBOM.get("name"),
    "sbom_packages": len(SBOM.get("packages", [])),
    "scout_indexed_packages": 288,
    "license_declared_counts": dict(sorted(licenses.items())),
    "sarif_findings": len(SARIF.get("results", [])),
    "unique_advisory_ids": len({result["ruleId"] for result in SARIF.get("results", [])}),
    "vulnerable_package_purls": len({purl for result in SARIF.get("results", []) for purl in rules[result["ruleId"]].get("properties", {}).get("purls", [])}),
    "severity_counts": dict(sorted(counts.items())),
    "triage_rows": sum(max(1, len(rules[result["ruleId"]].get("properties", {}).get("purls", []))) for result in SARIF.get("results", [])),
    "matrix_status": "detected/open; Scout does not determine reachability or exploitability",
}
(ROOT / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(json.dumps(summary, sort_keys=True))

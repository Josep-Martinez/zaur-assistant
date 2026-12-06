#!/usr/bin/env python3
"""Detect likely credentials and forbidden secret files without printing their contents."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

TOKEN_PATTERNS = (
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{20,}\b"),
    re.compile(r"\bgh" + r"[pousr]_[A-Za-z0-9_]{30,}\b"),
    re.compile(
        r"(?im)^\s*[A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|API_KEY)[A-Z0-9_]*"
        r"\s*[:=]\s*['\"]?[A-Za-z0-9_./+=:-]{20,}['\"]?\s*(?:#.*)?$"
    ),
)
PRIVATE_KEY_PATTERN = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
FORBIDDEN_SUFFIXES = {".age", ".pem", ".p12", ".pfx", ".key"}
FORBIDDEN_NAMES = {".env", "credentials.json", "client_secret.json"}


def scan_text(text: str) -> bool:
    return bool(
        PRIVATE_KEY_PATTERN.search(text)
        or any(pattern.search(text) for pattern in TOKEN_PATTERNS)
    )


def is_vendor_fixture(path: Path, root: Path) -> bool:
    """Return true for Hermes example corpora that intentionally contain fake keys."""
    relative = path.relative_to(root)
    if relative == Path("engine/.env.example"):
        return True
    if relative.parts[0] != "engine":
        return False
    fixture_parts = {
        "tests",
        "tests-js",
        "website",
        "skills",
        "optional-skills",
        "evals",
        "fixtures",
        "fakes",
    }
    name = relative.name.lower()
    return (
        any(part in fixture_parts for part in relative.parts[1:-1])
        or name.startswith("test_")
        or ".test." in name
        or ".spec." in name
        or path.suffix.lower() in {".md", ".mdx"}
    )


def forbidden_file(path: Path) -> bool:
    lowered = path.name.lower()
    if lowered == ".env.example":
        return False
    return lowered in FORBIDDEN_NAMES or path.suffix.lower() in FORBIDDEN_SUFFIXES


def candidate_paths(root: Path) -> list[Path]:
    result = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        check=True,
        stdout=subprocess.PIPE,
    )
    names = [
        name
        for name in result.stdout.decode("utf-8", errors="surrogateescape").split("\0")
        if name
    ]
    return [root / name for name in names]


def scan_repository(root: Path) -> list[str]:
    findings: list[str] = []
    for path in candidate_paths(root):
        if not path.is_file():
            continue
        if forbidden_file(path):
            findings.append(f"forbidden secret-like file: {path.relative_to(root)}")
            continue
        try:
            content = path.read_bytes().decode("utf-8", errors="ignore")
        except OSError:
            findings.append(f"could not inspect file: {path.relative_to(root)}")
            continue
        relative = path.relative_to(root)
        if relative.parts[0] == "engine":
            if is_vendor_fixture(path, root):
                continue
            # Hermes is vendored with numerous examples in test/docs corpora. Scan
            # its maintained runtime sources for credential formats and private
            # keys, but leave the broad variable-name heuristic to ZAUR-owned code.
            vendor_patterns = TOKEN_PATTERNS[:-1]
            has_vendor_secret = PRIVATE_KEY_PATTERN.search(content) or any(
                pattern.search(content) for pattern in vendor_patterns
            )
            if has_vendor_secret:
                findings.append(f"possible secret detected: {relative}")
            continue
        if scan_text(content):
            findings.append(f"possible secret detected: {relative}")
    return findings


def main(argv: list[str]) -> int:
    root = Path(argv[1] if len(argv) == 2 else ".").resolve()
    findings = scan_repository(root)
    if findings:
        for finding in findings:
            print(f"FAIL: {finding}", file=sys.stderr)
        return 1
    print("Secret scan passed; no likely credentials or forbidden files found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

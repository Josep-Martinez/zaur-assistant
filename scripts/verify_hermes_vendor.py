#!/usr/bin/env python3
"""Verify the vendored Hermes tree against its pinned GitHub Git tree."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "docs/research/hermes-provenance.json"
VERSIONS_PATH = ROOT / "versions.env"
API_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "ZAUR-Hermes-Provenance-Check/1.0",
}


class VerificationError(RuntimeError):
    """Raised when local Hermes content differs from the provenance manifest."""


def _read_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers=API_HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            value = json.load(response)
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
        raise VerificationError(
            f"cannot read GitHub API response from {url}: {exc}"
        ) from exc
    if not isinstance(value, dict):
        raise VerificationError(f"unexpected JSON object from {url}")
    return value


def _git_blob_sha1(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def _checkout_eol_attributes(paths: list[str]) -> dict[str, str]:
    """Read Git's effective EOL attribute for vendored paths in one call."""
    if not paths:
        return {}
    path_input = b"".join(os.fsencode(f"engine/{path}") + b"\0" for path in paths)
    try:
        result = subprocess.run(
            ["git", "check-attr", "-z", "--stdin", "eol"],
            cwd=ROOT,
            input=path_input,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise VerificationError(f"cannot read Git EOL attributes: {exc}") from exc

    fields = result.stdout.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    if len(fields) % 3:
        raise VerificationError("Git returned malformed EOL attributes")

    attributes: dict[str, str] = {}
    for path, attribute, value in zip(fields[0::3], fields[1::3], fields[2::3]):
        if attribute != b"eol":
            raise VerificationError("Git returned an unexpected attribute")
        decoded_path = os.fsdecode(path)
        if not decoded_path.startswith("engine/"):
            raise VerificationError("Git returned an unexpected path for EOL lookup")
        attributes[decoded_path.removeprefix("engine/")] = value.decode("ascii")
    return attributes


def _normalize_checkout_eol(content: bytes, eol: str | None) -> bytes:
    """Convert checkout CRLF to Git's canonical LF only when attributes require it."""
    if eol in {"crlf", "lf"}:
        return content.replace(b"\r\n", b"\n")
    return content


def _is_excluded(path: str, exclusions: list[str]) -> bool:
    for pattern in exclusions:
        if pattern.endswith("/**") and path.startswith(pattern[:-2]):
            return True
        if path == pattern:
            return True
    return False


def _pinned_commit() -> str:
    versions = VERSIONS_PATH.read_text(encoding="utf-8")
    match = re.search(r"^HERMES_COMMIT=([0-9a-f]{40})$", versions, re.MULTILINE)
    if not match:
        raise VerificationError("versions.env has no valid HERMES_COMMIT pin")
    return match.group(1)


def _pinned_version() -> str:
    versions = VERSIONS_PATH.read_text(encoding="utf-8")
    match = re.search(
        r"^HERMES_VERSION=(v[0-9]+\.[0-9]+\.[0-9]+)$", versions, re.MULTILINE
    )
    if not match:
        raise VerificationError("versions.env has no valid HERMES_VERSION pin")
    return match.group(1)


def verify() -> dict[str, int | str]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    commit_sha = manifest["commit"]
    if _pinned_commit() != commit_sha:
        raise VerificationError(
            "versions.env HERMES_COMMIT differs from the provenance manifest"
        )
    if _pinned_version() != manifest["tag"]:
        raise VerificationError(
            "versions.env HERMES_VERSION differs from the provenance manifest"
        )
    repository = manifest["repository"]
    expected_commit_url = (
        f"https://api.github.com/repos/{repository}/git/commits/{commit_sha}"
    )
    expected_tree_url = (
        f"https://api.github.com/repos/{repository}/git/trees/"
        f"{manifest['tree']}?recursive=1"
    )
    if manifest["source"]["commit_api"] != expected_commit_url:
        raise VerificationError(
            "provenance manifest commit source is not the pinned GitHub repository"
        )
    if manifest["source"]["tree_api"] != expected_tree_url:
        raise VerificationError(
            "provenance manifest tree source is not the pinned GitHub repository"
        )

    commit = _read_json(manifest["source"]["commit_api"])
    if commit.get("sha") != commit_sha:
        raise VerificationError("GitHub returned a different commit SHA")
    if commit.get("tree", {}).get("sha") != manifest["tree"]:
        raise VerificationError(
            "GitHub commit tree differs from the provenance manifest"
        )
    if (
        commit.get("verification", {}).get("verified")
        is not manifest["signature_verified_by_github"]
    ):
        raise VerificationError(
            "GitHub signature verification state differs from the manifest"
        )

    tree = _read_json(manifest["source"]["tree_api"])
    if tree.get("sha") != manifest["tree"] or tree.get("truncated") is not False:
        raise VerificationError(
            "GitHub tree SHA mismatch or recursive tree response is truncated"
        )

    upstream: dict[str, dict[str, str]] = {
        entry["path"]: entry
        for entry in tree.get("tree", [])
        if entry.get("type") == "blob"
    }
    exclusions = manifest["intentional_exclusions"]
    local_root = ROOT / "engine"
    local: dict[str, Path] = {}
    for directory, dirnames, filenames in os.walk(local_root, followlinks=False):
        current = Path(directory)
        if ".git" in dirnames or (current / ".git").exists():
            raise VerificationError("nested Git metadata found inside engine/")
        symlink_dirs = [name for name in dirnames if (current / name).is_symlink()]
        dirnames[:] = [name for name in dirnames if name not in symlink_dirs]
        for name in symlink_dirs:
            path = current / name
            local[path.relative_to(local_root).as_posix()] = path
        for filename in filenames:
            path = current / filename
            local[path.relative_to(local_root).as_posix()] = path

    expected_paths = {path for path in upstream if not _is_excluded(path, exclusions)}
    actual_paths = set(local)
    missing = sorted(expected_paths - actual_paths)
    extra = sorted(actual_paths - expected_paths)
    comparable_paths = sorted(expected_paths & actual_paths)
    eol_attributes = _checkout_eol_attributes(comparable_paths)
    content_mismatches: list[str] = []
    mode_mismatches: list[str] = []
    checkout_eol_normalized_files = 0
    checked_bytes = 0
    for path in comparable_paths:
        local_path = local[path]
        is_symlink = local_path.is_symlink()
        if is_symlink:
            content = os.readlink(local_path).encode("utf-8")
            mode = "120000"
        else:
            content = local_path.read_bytes()
            mode = "100755" if local_path.stat().st_mode & 0o111 else "100644"
        checked_bytes += len(content)
        upstream_entry = upstream[path]
        if _git_blob_sha1(content) != upstream_entry.get("sha"):
            eol = None if is_symlink else eol_attributes.get(path)
            normalized = _normalize_checkout_eol(content, eol)
            if normalized != content and _git_blob_sha1(
                normalized
            ) == upstream_entry.get("sha"):
                checkout_eol_normalized_files += 1
            else:
                content_mismatches.append(path)
        if mode != upstream_entry.get("mode"):
            mode_mismatches.append(path)

    if missing or extra or content_mismatches or mode_mismatches:
        problems = []
        if missing:
            problems.append(f"missing ({len(missing)}): {', '.join(missing[:10])}")
        if extra:
            problems.append(f"extra ({len(extra)}): {', '.join(extra[:10])}")
        if content_mismatches:
            problems.append(
                f"content mismatch ({len(content_mismatches)}): {', '.join(content_mismatches[:10])}"
            )
        if mode_mismatches:
            problems.append(
                f"mode mismatch ({len(mode_mismatches)}): {', '.join(mode_mismatches[:10])}"
            )
        raise VerificationError("; ".join(problems))

    ignored = manifest["previously_ignored_files"]
    for item in ignored:
        path = item["path"]
        if upstream.get(path, {}).get("sha") != item["git_blob_sha1"]:
            raise VerificationError(
                f"ignored-file blob pin differs from upstream for {path}"
            )

    return {
        "commit": commit_sha,
        "tree": manifest["tree"],
        "verified_files": len(expected_paths),
        "verified_bytes": checked_bytes,
        "checkout_eol_normalized_files": checkout_eol_normalized_files,
        "excluded_upstream_files": len(upstream) - len(expected_paths),
        "result": "PASS",
    }


def main() -> int:
    try:
        print(json.dumps(verify(), indent=2, sort_keys=True))
    except (KeyError, OSError, json.JSONDecodeError, VerificationError) as exc:
        print(f"Hermes provenance verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

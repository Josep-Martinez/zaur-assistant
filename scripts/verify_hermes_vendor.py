#!/usr/bin/env python3
"""Verify the vendored Hermes tree against its pinned GitHub Git tree."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "docs/research/hermes-provenance.json"
VERSIONS_PATH = ROOT / "versions.env"
API_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "ZAUR-Hermes-Provenance-Check/1.0",
}
API_READ_ATTEMPTS = 3


class VerificationError(RuntimeError):
    """Raised when local Hermes content differs from the provenance manifest."""


def _read_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers=API_HEADERS)
    last_error: Exception | None = None
    for attempt in range(API_READ_ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                value = json.load(response)
            break
        except (
            http.client.HTTPException,
            OSError,
            urllib.error.URLError,
            json.JSONDecodeError,
        ) as exc:
            last_error = exc
            if attempt + 1 < API_READ_ATTEMPTS:
                time.sleep(min(2**attempt, 4))
    else:
        raise VerificationError(
            f"cannot read GitHub API response from {url} after "
            f"{API_READ_ATTEMPTS} attempts: {last_error}"
        ) from last_error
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
            capture_output=True,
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


def _validate_delta_path(value: object) -> str:
    """Validate a manifest path before using it to address the local vendor tree."""
    if not isinstance(value, str) or not value or "\\" in value or "\0" in value:
        raise VerificationError("local Hermes delta has an invalid path")
    path = PurePosixPath(value)
    windows_path = PureWindowsPath(value)
    if (
        path.is_absolute()
        or windows_path.is_absolute()
        or windows_path.drive
        or path.as_posix() != value
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise VerificationError(f"local Hermes delta has an unsafe path: {value!r}")
    return value


def _local_blob(path: Path) -> tuple[bytes, str]:
    """Return the bytes and Git mode of one regular vendor file or symlink."""
    if path.is_symlink():
        return os.readlink(path).encode("utf-8"), "120000"
    try:
        mode = path.stat(follow_symlinks=False).st_mode
    except OSError as exc:
        raise VerificationError(
            f"cannot inspect local Hermes delta {path}: {exc}"
        ) from exc
    if not stat.S_ISREG(mode):
        raise VerificationError(
            f"local Hermes delta is not a regular file or symlink: {path}"
        )
    return path.read_bytes(), "100755" if mode & 0o111 else "100644"


def _validate_local_deltas(
    declarations: object,
    upstream: dict[str, dict[str, str]],
    local: dict[str, Path],
    exclusions: list[str],
    eol_attributes: dict[str, str],
) -> tuple[dict[str, dict[str, str | None]], set[str], int]:
    """Validate the narrow, hash-pinned list of intentional local changes.

    An existing upstream blob may be modified only when its original Git blob ID and the exact local
    byte hash/mode are declared. A new local file needs an explicit reason and has no upstream blob
    ID. Deletions and broad path/prefix exemptions are never authorized here.
    """
    if not isinstance(declarations, list):
        raise VerificationError("provenance manifest local_deltas must be a list")

    required_fields = {
        "path",
        "upstream_git_blob_sha1",
        "local_sha256",
        "mode",
        "reason",
    }
    delta_by_path: dict[str, dict[str, str | None]] = {}
    additions: set[str] = set()
    delta_bytes = 0
    for item in declarations:
        if not isinstance(item, dict) or set(item) != required_fields:
            raise VerificationError(
                "provenance manifest has a malformed local Hermes delta"
            )
        path = _validate_delta_path(item.get("path"))
        if path in delta_by_path:
            raise VerificationError(f"duplicate local Hermes delta declaration: {path}")
        if _is_excluded(path, exclusions):
            raise VerificationError(
                f"excluded upstream path cannot be a local Hermes delta: {path}"
            )
        reason = item.get("reason")
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
            raise VerificationError(
                f"local Hermes delta needs a concise reason: {path}"
            )
        local_sha256 = item.get("local_sha256")
        if not isinstance(local_sha256, str) or not re.fullmatch(
            r"[0-9a-f]{64}", local_sha256
        ):
            raise VerificationError(
                f"local Hermes delta has an invalid local SHA-256: {path}"
            )
        mode = item.get("mode")
        if not isinstance(mode, str) or mode not in {"100644", "100755", "120000"}:
            raise VerificationError(
                f"local Hermes delta has an invalid Git mode: {path}"
            )

        local_path = local.get(path)
        if local_path is None:
            raise VerificationError(f"declared local Hermes delta is missing: {path}")
        content, actual_mode = _local_blob(local_path)
        if hashlib.sha256(content).hexdigest() != local_sha256 or actual_mode != mode:
            raise VerificationError(
                f"local Hermes delta content or mode mismatch: {path}"
            )
        delta_bytes += len(content)

        upstream_entry = upstream.get(path)
        upstream_sha = item.get("upstream_git_blob_sha1")
        if upstream_entry is None:
            if upstream_sha is not None:
                raise VerificationError(
                    f"local Hermes addition unexpectedly names an upstream blob: {path}"
                )
            additions.add(path)
        else:
            if not isinstance(upstream_sha, str) or not re.fullmatch(
                r"[0-9a-f]{40}", upstream_sha
            ):
                raise VerificationError(
                    f"modified Hermes file lacks a valid upstream blob ID: {path}"
                )
            if upstream_sha != upstream_entry.get("sha"):
                raise VerificationError(
                    f"local Hermes delta upstream blob differs from the pin: {path}"
                )
            normalized = _normalize_checkout_eol(content, eol_attributes.get(path))
            if _git_blob_sha1(
                normalized
            ) == upstream_sha and actual_mode == upstream_entry.get("mode"):
                raise VerificationError(f"stale local Hermes delta declaration: {path}")

        delta_by_path[path] = {
            "upstream_git_blob_sha1": upstream_sha,
            "local_sha256": local_sha256,
            "mode": mode,
            "reason": reason.strip(),
        }
    return delta_by_path, additions, delta_bytes


def _compare_local_inventory(
    upstream: dict[str, dict[str, str]],
    local_root: Path,
    exclusions: list[str],
    local_deltas: object,
) -> dict[str, int]:
    """Compare a local vendor tree against an upstream tree plus exact authorized deltas."""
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
    overlapping_paths = sorted(expected_paths & set(local))
    eol_attributes = _checkout_eol_attributes(overlapping_paths)
    delta_by_path, additions, delta_bytes = _validate_local_deltas(
        local_deltas, upstream, local, exclusions, eol_attributes
    )

    missing = sorted(expected_paths - set(local))
    extra = sorted(set(local) - expected_paths - additions)
    comparable_paths = sorted((expected_paths & set(local)) - set(delta_by_path))
    content_mismatches: list[str] = []
    mode_mismatches: list[str] = []
    checkout_eol_normalized_files = 0
    checked_bytes = delta_bytes
    for path in comparable_paths:
        content, mode = _local_blob(local[path])
        checked_bytes += len(content)
        upstream_entry = upstream[path]
        if _git_blob_sha1(content) != upstream_entry.get("sha"):
            normalized = _normalize_checkout_eol(content, eol_attributes.get(path))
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

    return {
        "verified_files": len(expected_paths) + len(additions),
        "verified_upstream_files": len(expected_paths),
        "verified_bytes": checked_bytes,
        "checkout_eol_normalized_files": checkout_eol_normalized_files,
        "verified_local_deltas": len(delta_by_path),
        "authorized_local_additions": len(additions),
        "excluded_upstream_files": len(upstream) - len(expected_paths),
    }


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


def verify(engine_root: Path | None = None) -> dict[str, int | str]:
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
    inventory = _compare_local_inventory(
        upstream,
        (engine_root or ROOT / "engine").resolve(),
        exclusions,
        manifest.get("local_deltas", []),
    )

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
        **inventory,
        "result": "PASS",
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--engine-root",
        type=Path,
        default=ROOT / "engine",
        help="Hermes source snapshot to verify (defaults to the repository engine/ tree)",
    )
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.engine_root), indent=2, sort_keys=True))
    except (KeyError, OSError, json.JSONDecodeError, VerificationError) as exc:
        print(f"Hermes provenance verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

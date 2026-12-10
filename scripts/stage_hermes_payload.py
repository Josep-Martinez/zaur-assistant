#!/usr/bin/env python3
"""Build and verify ZAUR's filtered, source-pinned Hermes runtime payload.

The vendored tree under engine/ remains untouched. This script omits separately reviewed
frontend trees, source test suites, Node package manifests, and optional platform adapters that
cannot run in the locked runtime image; it retains the Python runtime and plugins/web/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
from pathlib import Path, PurePosixPath
from typing import Any


MANIFEST_NAME = "zaur-runtime-payload.json"
MARKER_NAME = ".zaur-vendor.json"
EXCLUDED_DIRECTORIES = (
    "apps/desktop",
    "apps/shared",
    "plugins/platforms/photon",
    "scripts/whatsapp-bridge",
    "tests",
    "tests-js",
    "ui-tui",
    "web",
    "website",
)
NODE_MANIFEST_BASENAMES = frozenset(
    {
        "bun.lock",
        "bun.lockb",
        "npm-shrinkwrap.json",
        "package-lock.json",
        "package.json",
        "pnpm-lock.yaml",
        "pnpm-workspace.yaml",
        "yarn.lock",
    }
)
GENERATED_DIRECTORY_BASENAMES = frozenset({"__pycache__", ".pytest_cache"})
PIN_RE = re.compile(r"^v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


class PayloadError(RuntimeError):
    """The source or installed payload does not match the reviewed policy."""


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _mode(path: Path) -> str:
    return f"{stat.S_IMODE(path.stat(follow_symlinks=False).st_mode):04o}"


def _inside_excluded_directory(relative: str) -> bool:
    return any(
        relative == item or relative.startswith(item + "/")
        for item in EXCLUDED_DIRECTORIES
    )


def _validate_relpath(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise PayloadError("manifest contains an empty or non-string path")
    if "\\" in value:
        raise PayloadError(f"manifest contains a non-POSIX path: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise PayloadError(f"manifest contains an unsafe path: {value!r}")
    if path.as_posix() != value:
        raise PayloadError(f"manifest path is not normalized: {value!r}")
    return value


def _walk_source(source: Path) -> tuple[list[Path], list[str]]:
    """Return payload files and exact Node manifest paths from the full source tree."""
    files: list[Path] = []
    node_manifests: list[str] = []
    for current, dirs, names in os.walk(source, topdown=True, followlinks=False):
        directory = Path(current)
        for dirname in list(dirs):
            path = directory / dirname
            if path.is_symlink():
                raise PayloadError(
                    f"source tree contains a symlink: {_relative(path, source)}"
                )
        # Walk excluded frontend trees too: their exact Node manifest paths belong in the
        # exclusion record, and symlinks must never be silently traversed or omitted.
        dirs[:] = sorted(dirs)
        for filename in sorted(names):
            path = directory / filename
            if path.is_symlink():
                raise PayloadError(
                    f"source tree contains a symlink: {_relative(path, source)}"
                )
            if not path.is_file():
                raise PayloadError(
                    f"source tree contains a non-regular file: {_relative(path, source)}"
                )
            relative = _relative(path, source)
            if filename in NODE_MANIFEST_BASENAMES:
                node_manifests.append(relative)
            if (
                _inside_excluded_directory(relative)
                or filename in NODE_MANIFEST_BASENAMES
                or any(
                    part in GENERATED_DIRECTORY_BASENAMES
                    for part in PurePosixPath(relative).parts
                )
            ):
                continue
            files.append(path)
    return files, sorted(node_manifests)


def _copy_hashed(source: Path, destination: Path) -> str:
    digest = hashlib.sha256()
    with source.open("rb") as src, destination.open("xb") as dst:
        shutil.copyfileobj(_HashingReader(src, digest), dst, length=1024 * 1024)
    os.chmod(destination, stat.S_IMODE(source.stat(follow_symlinks=False).st_mode))
    return digest.hexdigest()


class _HashingReader:
    """File-like adapter that hashes the exact bytes copied by ``copyfileobj``."""

    def __init__(self, wrapped: Any, digest: Any) -> None:
        self._wrapped = wrapped
        self._digest = digest

    def read(self, size: int = -1) -> bytes:
        data = self._wrapped.read(size)
        self._digest.update(data)
        return data


def _write_json(path: Path, value: dict[str, Any]) -> bytes:
    payload = (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(temporary, 0o644)
    temporary.replace(path)
    return payload


def create_payload(
    source: Path, destination: Path, *, version: str, commit: str
) -> str:
    """Copy reviewed source into an empty destination and return the manifest SHA-256."""
    if not PIN_RE.fullmatch(version):
        raise PayloadError("Hermes version must be a stable vX.Y.Z pin")
    if not COMMIT_RE.fullmatch(commit):
        raise PayloadError("Hermes commit must be a full lowercase 40-character SHA")
    source = Path(os.path.abspath(source))
    if source.is_symlink() or not source.is_dir():
        raise PayloadError("source must be a real directory")
    source = source.resolve(strict=True)
    destination = Path(os.path.abspath(destination))
    if destination.is_symlink() or not destination.is_dir():
        raise PayloadError("destination must be an existing real directory")
    destination = destination.resolve(strict=True)
    try:
        destination.relative_to(source)
    except ValueError:
        pass
    else:
        raise PayloadError("destination must be outside the source tree")
    if any(destination.iterdir()):
        raise PayloadError("destination must be empty; refusing to overwrite files")
    if any(
        (source / name).exists()
        for name in (MANIFEST_NAME, MARKER_NAME, ".hermes", "install-stamp.json")
    ):
        raise PayloadError("source contains a reserved ZAUR payload metadata filename")

    source_files, node_manifest_paths = _walk_source(source)
    required = {
        "LICENSE",
        "pyproject.toml",
        "uv.lock",
        "pm/lock.json",
        "scripts/install.sh",
        "scripts/write_install_stamp.py",
        "hermes_cli/_launchers.py",
    }
    copied_paths = {_relative(path, source) for path in source_files}
    missing = required - copied_paths
    if missing:
        raise PayloadError(
            "filtered payload is missing python-deps inputs: "
            + ", ".join(sorted(missing))
        )

    included_directories: list[dict[str, str]] = []
    included_files: list[dict[str, str]] = []
    for current, dirs, _names in os.walk(source, topdown=True, followlinks=False):
        current_path = Path(current)
        rel_current = "" if current_path == source else _relative(current_path, source)
        destination_dir = destination if not rel_current else destination / rel_current
        if rel_current:
            destination_dir.mkdir(exist_ok=True)
            included_directories.append(
                {"path": rel_current, "mode": _mode(current_path)}
            )
        kept_dirs = []
        for dirname in sorted(dirs):
            relative = f"{rel_current}/{dirname}".lstrip("/")
            source_dir = current_path / dirname
            if source_dir.is_symlink():
                raise PayloadError(f"source tree contains a symlink: {relative}")
            if (
                _inside_excluded_directory(relative)
                or dirname in GENERATED_DIRECTORY_BASENAMES
            ):
                continue
            target_dir = destination / relative
            target_dir.mkdir(parents=True, exist_ok=True)
            kept_dirs.append(dirname)
        dirs[:] = kept_dirs
        for filename in sorted(_names):
            source_file = current_path / filename
            relative = _relative(source_file, source)
            if (
                _inside_excluded_directory(relative)
                or filename in NODE_MANIFEST_BASENAMES
                or any(
                    part in GENERATED_DIRECTORY_BASENAMES
                    for part in PurePosixPath(relative).parts
                )
            ):
                continue
            target_file = destination / relative
            target_file.parent.mkdir(parents=True, exist_ok=True)
            digest = _copy_hashed(source_file, target_file)
            included_files.append(
                {"path": relative, "mode": _mode(source_file), "sha256": digest}
            )

    # Apply directory modes only after children have been created, so restrictive upstream modes
    # cannot prevent the staged copy from being populated.
    for item in sorted(
        included_directories, key=lambda row: row["path"].count("/"), reverse=True
    ):
        os.chmod(destination / item["path"], int(item["mode"], 8))
    included_directories.sort(key=lambda row: row["path"])
    included_files.sort(key=lambda row: row["path"])

    manifest = {
        "schemaVersion": 1,
        "source": {"version": version, "commit": commit},
        "policy": {
            "excludedDirectories": list(EXCLUDED_DIRECTORIES),
            "excludedNodeManifestBasenames": sorted(NODE_MANIFEST_BASENAMES),
            "excludedNodeManifestPaths": node_manifest_paths,
            "excludedGeneratedDirectoryBasenames": sorted(
                GENERATED_DIRECTORY_BASENAMES
            ),
            "runtimeGeneratedPathsIgnoredOnVerify": [
                ".hermes/",
                "**/__pycache__/",
                ".zaur-vendor.json",
                "install-stamp.json",
                MANIFEST_NAME,
            ],
        },
        "directories": included_directories,
        "files": included_files,
    }
    payload = _write_json(destination / MANIFEST_NAME, manifest)
    return hashlib.sha256(payload).hexdigest()


def _read_manifest(
    destination: Path, *, version: str, commit: str
) -> tuple[dict[str, Any], bytes]:
    marker_path = destination / MARKER_NAME
    manifest_path = destination / MANIFEST_NAME
    try:
        marker_bytes = marker_path.read_bytes()
        marker = json.loads(marker_bytes)
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
    except (OSError, json.JSONDecodeError) as exc:
        raise PayloadError(f"payload metadata is missing or invalid: {exc}") from exc
    if not isinstance(marker, dict) or not isinstance(manifest, dict):
        raise PayloadError("payload metadata must contain JSON objects")
    if marker.get("schemaVersion") != 2:
        raise PayloadError(
            "source marker predates the filtered runtime payload; reinstall explicitly"
        )
    if marker.get("version") != version or marker.get("commit") != commit:
        raise PayloadError(
            "installed source marker does not match the requested Hermes pin"
        )
    if marker.get("payloadManifest") != MANIFEST_NAME:
        raise PayloadError("source marker names an unexpected payload manifest")
    manifest_digest = hashlib.sha256(manifest_bytes).hexdigest()
    if marker.get("payloadManifestSha256") != manifest_digest:
        raise PayloadError("payload manifest hash does not match the source marker")
    if manifest.get("schemaVersion") != 1 or manifest.get("source") != {
        "version": version,
        "commit": commit,
    }:
        raise PayloadError("payload manifest does not match the requested Hermes pin")
    policy = manifest.get("policy")
    if not isinstance(policy, dict):
        raise PayloadError("payload manifest exclusion policy is malformed")
    expected_dirs = policy.get("excludedDirectories")
    if expected_dirs != list(EXCLUDED_DIRECTORIES):
        raise PayloadError(
            "payload manifest exclusion policy does not match this installer"
        )
    expected_basenames = policy.get("excludedNodeManifestBasenames")
    if expected_basenames != sorted(NODE_MANIFEST_BASENAMES):
        raise PayloadError(
            "payload manifest Node exclusion policy does not match this installer"
        )
    expected_generated_dirs = policy.get("excludedGeneratedDirectoryBasenames")
    if expected_generated_dirs != sorted(GENERATED_DIRECTORY_BASENAMES):
        raise PayloadError(
            "payload manifest generated-directory policy does not match this installer"
        )
    return manifest, manifest_bytes


def _ignored_generated_path(relative: str) -> bool:
    if relative == ".hermes" or relative.startswith(".hermes/"):
        return True
    if (
        relative == "install-stamp.json"
        or relative == MARKER_NAME
        or relative == MANIFEST_NAME
    ):
        return True
    return any(
        part in GENERATED_DIRECTORY_BASENAMES for part in PurePosixPath(relative).parts
    )


def _ignored_runtime_tree(relative: str) -> bool:
    parts = PurePosixPath(relative).parts
    return bool(parts and parts[0] == ".hermes")


def verify_payload(
    source: Path, destination: Path, *, version: str, commit: str
) -> int:
    """Verify manifest, source files, modes and exclusions for an existing install."""
    source = Path(os.path.abspath(source))
    if source.is_symlink() or not source.is_dir():
        raise PayloadError("source must be a real directory")
    source = source.resolve(strict=True)
    destination = Path(os.path.abspath(destination))
    if destination.is_symlink() or not destination.is_dir():
        raise PayloadError("installed payload must be a real directory")
    destination = destination.resolve(strict=True)
    try:
        destination.relative_to(source)
    except ValueError:
        pass
    else:
        raise PayloadError("installed payload must be outside the source tree")
    manifest, _ = _read_manifest(destination, version=version, commit=commit)
    policy = manifest.get("policy")
    if not isinstance(policy, dict):
        raise PayloadError("payload manifest exclusion policy is malformed")
    _source_files, source_node_manifests = _walk_source(source)
    files = manifest.get("files")
    directories = manifest.get("directories")
    if not isinstance(files, list) or not isinstance(directories, list):
        raise PayloadError("payload manifest file/directory inventories are malformed")
    expected_files: dict[str, dict[str, str]] = {}
    expected_directories: dict[str, dict[str, str]] = {}
    for item in files:
        if not isinstance(item, dict):
            raise PayloadError("payload manifest has a malformed file entry")
        relative = _validate_relpath(item.get("path"))
        if (
            _inside_excluded_directory(relative)
            or PurePosixPath(relative).name in NODE_MANIFEST_BASENAMES
        ):
            raise PayloadError(
                f"excluded source file is present in the payload manifest: {relative}"
            )
        if relative in expected_files or not re.fullmatch(
            r"[0-9a-f]{64}", str(item.get("sha256", ""))
        ):
            raise PayloadError(
                f"payload manifest has duplicate or malformed file entry: {relative}"
            )
        if not re.fullmatch(r"0[0-7]{3}", str(item.get("mode", ""))):
            raise PayloadError(f"payload manifest has malformed file mode: {relative}")
        expected_files[relative] = item
    for item in directories:
        if not isinstance(item, dict):
            raise PayloadError("payload manifest has a malformed directory entry")
        relative = _validate_relpath(item.get("path"))
        if _inside_excluded_directory(relative) or relative in expected_directories:
            raise PayloadError(
                f"payload manifest has duplicate or excluded directory: {relative}"
            )
        if not re.fullmatch(r"0[0-7]{3}", str(item.get("mode", ""))):
            raise PayloadError(
                f"payload manifest has malformed directory mode: {relative}"
            )
        expected_directories[relative] = item

    actual_files: set[str] = set()
    actual_directories: set[str] = set()
    for current, dirs, names in os.walk(destination, topdown=True, followlinks=False):
        current_path = Path(current)
        for dirname in list(dirs):
            path = current_path / dirname
            relative = _relative(path, destination)
            if _ignored_runtime_tree(relative):
                dirs.remove(dirname)
                continue
            if path.is_symlink():
                raise PayloadError(f"installed payload contains a symlink: {relative}")
            if _ignored_generated_path(relative):
                dirs.remove(dirname)
                continue
            actual_directories.add(relative)
        for filename in names:
            path = current_path / filename
            relative = _relative(path, destination)
            if _ignored_runtime_tree(relative):
                continue
            if path.is_symlink():
                raise PayloadError(f"installed payload contains a symlink: {relative}")
            if _ignored_generated_path(relative):
                continue
            if not path.is_file():
                raise PayloadError(
                    f"installed payload contains a non-regular file: {relative}"
                )
            if (
                _inside_excluded_directory(relative)
                or path.name in NODE_MANIFEST_BASENAMES
            ):
                raise PayloadError(
                    f"excluded source file remains in the payload: {relative}"
                )
            actual_files.add(relative)
    if actual_files != set(expected_files):
        missing = sorted(set(expected_files) - actual_files)
        extra = sorted(actual_files - set(expected_files))
        raise PayloadError(
            f"payload file inventory mismatch; missing={missing[:5]}, extra={extra[:5]}"
        )
    if actual_directories != set(expected_directories):
        missing = sorted(set(expected_directories) - actual_directories)
        extra = sorted(actual_directories - set(expected_directories))
        raise PayloadError(
            f"payload directory inventory mismatch; missing={missing[:5]}, extra={extra[:5]}"
        )
    for relative, expected in expected_files.items():
        path = destination / relative
        if _mode(path) != expected["mode"] or _sha256(path) != expected["sha256"]:
            raise PayloadError(f"installed source content or mode mismatch: {relative}")
    for relative, expected in expected_directories.items():
        if _mode(destination / relative) != expected["mode"]:
            raise PayloadError(f"installed source directory mode mismatch: {relative}")
    excluded_manifest_paths = policy.get("excludedNodeManifestPaths")
    if not isinstance(
        excluded_manifest_paths, list
    ) or excluded_manifest_paths != sorted(excluded_manifest_paths):
        raise PayloadError(
            "payload manifest's exact Node manifest exclusion list is malformed"
        )
    normalized_manifest_paths = [
        _validate_relpath(path) for path in excluded_manifest_paths
    ]
    if len(set(normalized_manifest_paths)) != len(normalized_manifest_paths) or any(
        PurePosixPath(path).name not in NODE_MANIFEST_BASENAMES
        for path in normalized_manifest_paths
    ):
        raise PayloadError(
            "payload manifest includes an unexpected Node manifest exclusion"
        )
    if normalized_manifest_paths != source_node_manifests:
        raise PayloadError(
            "payload manifest Node exclusions differ from the current pinned source tree"
        )
    return len(expected_files)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    create = subparsers.add_parser("create", help="stage the filtered runtime source")
    create.add_argument("--source", type=Path, required=True)
    create.add_argument("--destination", type=Path, required=True)
    create.add_argument("--version", required=True)
    create.add_argument("--commit", required=True)
    verify = subparsers.add_parser(
        "verify", help="validate an existing staged runtime source"
    )
    verify.add_argument("--source", type=Path, required=True)
    verify.add_argument("--destination", type=Path, required=True)
    verify.add_argument("--version", required=True)
    verify.add_argument("--commit", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "create":
            print(
                create_payload(
                    args.source,
                    args.destination,
                    version=args.version,
                    commit=args.commit,
                )
            )
            return 0
        count = verify_payload(
            args.source, args.destination, version=args.version, commit=args.commit
        )
        print(f"Verified filtered Hermes payload ({count} source files).")
        return 0
    except (OSError, PayloadError, ValueError) as exc:
        print(f"Hermes runtime payload error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

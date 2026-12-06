#!/usr/bin/env python3
"""Encrypted, path-validated backup and restore for ZAUR's three state roots."""

from __future__ import annotations

import argparse
import os
import posixpath
import secrets
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

ROOT_NAMES = ("data", "config", "credentials")
MAX_ARCHIVE_BYTES = 128 * 1024**3


def source_map(args: argparse.Namespace) -> dict[str, Path]:
    return {
        "data": Path(args.data_dir),
        "config": Path(args.config_dir),
        "credentials": Path(args.credentials_dir),
    }


def archive_tree_size(root: Path, archive_root: str) -> int:
    """Reject special files, excessive backups, and symlinks that escape their data root."""
    total = 0
    pending = [root]
    while pending:
        directory = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                path = Path(entry.path)
                relative = path.relative_to(root).as_posix()
                archive_path = PurePosixPath(archive_root, relative)
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                elif stat.S_ISREG(info.st_mode):
                    total += info.st_size
                elif stat.S_ISLNK(info.st_mode):
                    target = os.readlink(path)
                    if (
                        not target
                        or PurePosixPath(target).is_absolute()
                        or "\x00" in target
                    ):
                        raise RuntimeError(
                            f"unsupported symlink in {archive_root}: {relative}"
                        )
                    resolved = posixpath.normpath(
                        posixpath.join(str(archive_path.parent), target)
                    )
                    same_root = PurePosixPath(resolved).parts[:1] == (archive_root,)
                    allowed_cross_root = archive_root == "data" and (
                        str(archive_path),
                        target,
                    ) in {
                        ("data/config.yaml", "../config/config.yaml"),
                        ("data/.env", "../credentials/.env"),
                    }
                    if not same_root and not allowed_cross_root:
                        raise RuntimeError(
                            f"symlink escapes {archive_root}: {relative}"
                        )
                else:
                    raise RuntimeError(f"special file cannot be backed up: {path.name}")
                if total > MAX_ARCHIVE_BYTES:
                    raise RuntimeError("backup exceeds the 128 GiB safety limit")
    return total


def create_archive(args: argparse.Namespace) -> int:
    age = shutil.which("age")
    if not age:
        raise RuntimeError("age is required for encrypted backups")
    backup_dir = Path(args.backup_dir)
    if not backup_dir.is_dir() or backup_dir.is_symlink():
        raise RuntimeError("backup destination must be an existing real directory")
    sources = source_map(args)
    for name, path in sources.items():
        if not path.is_dir() or path.is_symlink():
            raise RuntimeError(f"{name} source must be an existing real directory")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = backup_dir / f"zaur-{stamp}-{secrets.token_hex(3)}.tar.gz.age"
    for name, path in sources.items():
        archive_tree_size(path, name)
    if output.exists() or output.is_symlink():
        raise RuntimeError("backup destination already exists")
    age_process: subprocess.Popen[bytes] | None = None
    try:
        previous_umask = os.umask(0o077)
        try:
            age_process = subprocess.Popen(
                [age, "--passphrase", "--output", str(output)], stdin=subprocess.PIPE
            )
        finally:
            os.umask(previous_umask)
        if age_process.stdin is None:
            raise RuntimeError("could not open encrypted backup stream")
        with tarfile.open(
            fileobj=age_process.stdin, mode="w|gz", compresslevel=6
        ) as archive:
            for name, path in sources.items():
                archive.add(path, arcname=name, recursive=True)
        age_process.stdin.close()
        result = age_process.wait()
        if result != 0:
            raise subprocess.CalledProcessError(result, age_process.args)
        os.chmod(output, 0o600)
    except Exception:
        if age_process is not None and age_process.poll() is None:
            if age_process.stdin is not None:
                age_process.stdin.close()
            age_process.terminate()
            age_process.wait()
        output.unlink(missing_ok=True)
        raise
    print(f"Encrypted backup created: {output.name}")
    return 0


def safe_member_path(name: str) -> PurePosixPath:
    member_path = PurePosixPath(name)
    if member_path.is_absolute() or not member_path.parts:
        raise ValueError(f"absolute or empty archive path: {name!r}")
    if any(part in {"", ".", ".."} for part in member_path.parts):
        raise ValueError(f"unsafe archive path: {name!r}")
    if member_path.parts[0] not in ROOT_NAMES:
        raise ValueError(f"unexpected archive root: {name!r}")
    return member_path


def chown_if_needed(
    path: Path, uid: int, gid: int, *, follow_symlinks: bool = True
) -> None:
    info = path.stat(follow_symlinks=follow_symlinks)
    if info.st_uid != uid or info.st_gid != gid:
        os.chown(path, uid, gid, follow_symlinks=follow_symlinks)


def validate_archive(archive: tarfile.TarFile) -> list[tarfile.TarInfo]:
    members = archive.getmembers()
    roots: set[str] = set()
    paths: set[PurePosixPath] = set()
    symlink_members: list[tuple[PurePosixPath, str]] = []
    total_size = 0
    for member in members:
        path = safe_member_path(member.name)
        if path in paths:
            raise ValueError(f"duplicate archive path: {member.name!r}")
        paths.add(path)
        roots.add(path.parts[0])
        if not (member.isdir() or member.isfile() or member.issym()):
            raise ValueError(f"special file type is not allowed: {member.name!r}")
        if member.islnk():
            raise ValueError(f"hard links are not allowed: {member.name!r}")
        if member.isfile():
            total_size += member.size
            if member.size < 0 or total_size > MAX_ARCHIVE_BYTES:
                raise ValueError("uncompressed archive exceeds the 128 GiB limit")
        if member.issym():
            if (
                not member.linkname
                or "\x00" in member.linkname
                or PurePosixPath(member.linkname).is_absolute()
            ):
                raise ValueError(f"absolute or empty symlink target: {member.name!r}")
            resolved = posixpath.normpath(
                posixpath.join(str(path.parent), member.linkname)
            )
            if resolved == ".." or resolved.startswith("../"):
                raise ValueError(f"symlink escapes backup roots: {member.name!r}")
            target_root = PurePosixPath(resolved).parts[0]
            allowed_cross_root = (str(path), member.linkname) in {
                ("data/config.yaml", "../config/config.yaml"),
                ("data/.env", "../credentials/.env"),
            }
            if target_root != path.parts[0] and not allowed_cross_root:
                raise ValueError(f"symlink crosses a backup root: {member.name!r}")
            symlink_members.append((path, member.linkname))
        if len(path.parts) == 1 and not member.isdir():
            raise ValueError(f"backup root must be a directory: {member.name!r}")
    symlink_paths = {path for path, _target in symlink_members}
    for root in ROOT_NAMES:
        if PurePosixPath(root) not in paths:
            raise ValueError(f"backup is missing its directory root: {root!r}")
    for path in paths:
        for parent_count in range(1, len(path.parts)):
            parent = PurePosixPath(*path.parts[:parent_count])
            if parent in symlink_paths:
                raise ValueError(f"archive writes through a symlink: {str(path)!r}")
    if roots != set(ROOT_NAMES):
        raise ValueError(
            "backup must contain exactly data, config, and credentials roots"
        )
    return members


def extract_validated(
    archive: tarfile.TarFile, stage: Path, members: list[tarfile.TarInfo]
) -> None:
    directories = [m for m in members if m.isdir()]
    files = [m for m in members if m.isfile()]
    symlinks = [m for m in members if m.issym()]
    for member in sorted(
        directories, key=lambda item: len(PurePosixPath(item.name).parts)
    ):
        target = stage.joinpath(*safe_member_path(member.name).parts)
        target.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(target, 0o700)
    for member in files:
        target = stage.joinpath(*safe_member_path(member.name).parts)
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        source = archive.extractfile(member)
        if source is None:
            raise ValueError(f"cannot read archive member {member.name!r}")
        with source, target.open("xb") as destination:
            shutil.copyfileobj(source, destination, length=1024 * 1024)
        os.chmod(target, 0o600)
    for member in symlinks:
        target = stage.joinpath(*safe_member_path(member.name).parts)
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.symlink(member.linkname, target)


def clear_directory(path: Path) -> None:
    for entry in path.iterdir():
        if entry.is_symlink() or entry.is_file():
            entry.unlink()
        elif entry.is_dir():
            shutil.rmtree(entry)
        else:
            raise RuntimeError(
                f"refusing to remove special file in restore target: {entry}"
            )


def copy_tree_contents(
    source: Path,
    destination: Path,
    *,
    owner_uid: int,
    owner_gid: int,
    directory_mode: int,
    file_mode: int,
) -> None:
    for entry in source.iterdir():
        target = destination / entry.name
        if entry.is_symlink():
            os.symlink(os.readlink(entry), target)
            chown_if_needed(target, owner_uid, owner_gid, follow_symlinks=False)
        elif entry.is_dir():
            target.mkdir(mode=directory_mode)
            copy_tree_contents(
                entry,
                target,
                owner_uid=owner_uid,
                owner_gid=owner_gid,
                directory_mode=directory_mode,
                file_mode=file_mode,
            )
            chown_if_needed(target, owner_uid, owner_gid)
            os.chmod(target, directory_mode)
        elif entry.is_file():
            shutil.copyfile(entry, target, follow_symlinks=False)
            chown_if_needed(target, owner_uid, owner_gid)
            os.chmod(target, file_mode)
        else:
            raise RuntimeError(f"refusing to restore special file: {entry}")


def restore_archive(args: argparse.Namespace) -> int:
    age = shutil.which("age")
    if not age:
        raise RuntimeError("age is required to decrypt backups")
    encrypted = Path(args.archive)
    if not encrypted.is_file() or encrypted.is_symlink() or encrypted.suffix != ".age":
        raise RuntimeError("restore source must be a regular .age file")
    targets = source_map(args)
    for name, path in targets.items():
        if not path.is_dir() or path.is_symlink():
            raise RuntimeError(
                f"{name} restore target must be an existing real directory"
            )
        if not args.replace and any(path.iterdir()):
            raise RuntimeError(
                f"{name} target is not empty; use the confirmed replace operation"
            )

    temporary_root = encrypted.parent.resolve(strict=True)
    if encrypted.parent.is_symlink():
        raise RuntimeError("backup directory must not be a symlink")
    fd, decrypted_name = tempfile.mkstemp(
        prefix=".zaur-restore-", suffix=".tar.gz", dir=temporary_root
    )
    os.close(fd)
    os.chmod(decrypted_name, 0o600)
    stage = Path(tempfile.mkdtemp(prefix=".zaur-restore-stage-", dir=temporary_root))
    try:
        subprocess.run(
            [age, "--decrypt", "--output", decrypted_name, str(encrypted)], check=True
        )
        if Path(decrypted_name).stat().st_size > MAX_ARCHIVE_BYTES:
            raise ValueError("decrypted backup exceeds the 128 GiB safety limit")
        with tarfile.open(decrypted_name, "r:gz") as archive:
            members = validate_archive(archive)
            extract_validated(archive, stage, members)
        for path in targets.values():
            clear_directory(path)
        ownerships = {
            name: (
                (
                    getattr(args, f"{name}_uid")
                    if getattr(args, f"{name}_uid") is not None
                    else os.geteuid()
                ),
                (
                    getattr(args, f"{name}_gid")
                    if getattr(args, f"{name}_gid") is not None
                    else os.getegid()
                ),
            )
            for name in ROOT_NAMES
        }
        for name, destination in targets.items():
            uid, gid = ownerships[name]
            directory_mode, file_mode = (
                (0o750, 0o640) if name == "config" else (0o700, 0o600)
            )
            copy_tree_contents(
                stage / name,
                destination,
                owner_uid=uid,
                owner_gid=gid,
                directory_mode=directory_mode,
                file_mode=file_mode,
            )
    finally:
        Path(decrypted_name).unlink(missing_ok=True)
        shutil.rmtree(stage, ignore_errors=True)
    print(
        "Encrypted backup restored. Review service logs before reconnecting any account."
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    for action in ("create", "restore"):
        sub = subparsers.add_parser(action)
        sub.add_argument("--data-dir", required=True)
        sub.add_argument("--config-dir", required=True)
        sub.add_argument("--credentials-dir", required=True)
        if action == "create":
            sub.add_argument("--backup-dir", required=True)
        else:
            sub.add_argument("--archive", required=True)
            sub.add_argument("--replace", action="store_true")
            for root in ROOT_NAMES:
                sub.add_argument(f"--{root}-uid", type=int)
                sub.add_argument(f"--{root}-gid", type=int)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return (
            create_archive(args) if args.action == "create" else restore_archive(args)
        )
    except (
        OSError,
        RuntimeError,
        ValueError,
        subprocess.CalledProcessError,
        tarfile.TarError,
    ) as error:
        print(f"backup operation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

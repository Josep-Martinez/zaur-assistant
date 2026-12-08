#!/usr/bin/env python3
"""Capture a bounded, locally ignored development command run.

This helper records repository identity and hashes, runs argv without a shell,
and stores redacted output below .zaur/dev-evidence/. It is not a sandbox and
must only be used with synthetic, non-secret test data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import signal
import shutil
import stat
import subprocess
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO, Sequence


ROOT = Path(__file__).resolve().parents[1]
ZAUR_STATE_ROOT = ROOT / ".zaur"
EVIDENCE_ROOT = ZAUR_STATE_ROOT / "dev-evidence"
DEFAULT_TIMEOUT_SECONDS = 1800
DEFAULT_MAX_OUTPUT_BYTES = 2_000_000

SECRET_ASSIGNMENT = re.compile(
    r"(?i)(?<![A-Za-z0-9])((?:[A-Za-z0-9]+[_-])*(?:api[_-]?key|access[_-]?token|"
    r"auth(?:orization)?|client[_-]?secret|cookie|credential|password|passwd|secret|token)"
    r"\s*[:=]\s*)([^\s,;]+)"
)
BEARER_TOKEN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]+=*")
JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
PRIVATE_KEY = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----.*?"
    r"-----END (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    re.DOTALL,
)
URL_CREDENTIALS = re.compile(r"(?i)(https?://)[^/@\s:]+:[^/@\s]+@")
COMMON_API_TOKENS = re.compile(
    r"\b(?:sk-(?:proj-)?[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16})\b"
)
CLI_SECRET = re.compile(
    r"(?i)(--(?:api[-_]?key|access[-_]?token|password|passwd|secret|token)\s+)(\S+)"
)


def redact_text(value: str) -> str:
    """Apply conservative common-secret redaction before persisting text."""
    value = PRIVATE_KEY.sub("[REDACTED PRIVATE KEY]", value)
    value = URL_CREDENTIALS.sub(r"\1[REDACTED]@", value)
    value = BEARER_TOKEN.sub("Bearer [REDACTED]", value)
    value = JWT.sub("[REDACTED JWT]", value)
    value = COMMON_API_TOKENS.sub("[REDACTED TOKEN]", value)
    value = SECRET_ASSIGNMENT.sub(r"\1[REDACTED]", value)
    value = CLI_SECRET.sub(r"\1[REDACTED]", value)
    return value


def run_git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        env=_safe_child_env(),
    )
    return result.stdout.strip()


def _safe_child_env(
    *, home: Path | None = None, temp: Path | None = None
) -> dict[str, str]:
    """Provide a small environment and optional synthetic home/temp paths."""
    allowed = ("PATH", "SYSTEMROOT")
    env = {key: os.environ[key] for key in allowed if key in os.environ}
    if home is not None:
        env["HOME"] = str(home)
    if temp is not None:
        env.update({"TMPDIR": str(temp), "TMP": str(temp), "TEMP": str(temp)})
    env.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    return env


def _hash_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _tracked_diff_hash() -> str:
    diff = subprocess.run(
        ["git", "diff", "HEAD", "--binary", "--no-ext-diff"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        env=_safe_child_env(),
    ).stdout
    return _hash_bytes(diff)


def _worktree_file_hashes() -> dict[str, str]:
    """Hash untracked files by repo-relative path, excluding local evidence."""
    raw = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        env=_safe_child_env(),
    ).stdout
    result: dict[str, str] = {}
    for raw_path in raw.split(b"\0"):
        if not raw_path:
            continue
        rel = raw_path.decode("utf-8", errors="surrogateescape")
        if rel == ".zaur/dev-evidence" or rel.startswith(".zaur/dev-evidence/"):
            continue
        path = ROOT / rel
        if path.is_symlink():
            result[rel] = _hash_bytes(
                os.readlink(path).encode("utf-8", errors="surrogateescape")
            )
        elif path.is_file():
            result[rel] = _hash_bytes(path.read_bytes())
    return dict(sorted(result.items()))


def _safe_artifact(path_arg: str) -> tuple[str, str]:
    candidate = ROOT / path_arg
    if candidate.is_symlink():
        raise ValueError(f"artifact must not be a symlink: {path_arg}")
    path = candidate.resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"artifact must be inside repository: {path_arg}")
    if not path.is_file():
        raise ValueError(f"artifact is not a regular file: {path_arg}")
    return path.relative_to(ROOT).as_posix(), _hash_bytes(path.read_bytes())


def _tool_versions(extra_commands: Sequence[str] = ()) -> dict[str, str]:
    versions: dict[str, str] = {
        "python": platform.python_version(),
        "platform": platform.platform(),
    }
    commands: list[tuple[str, list[str]]] = [("git", ["git", "--version"])]
    for specification in extra_commands:
        label, separator, command_text = specification.partition("=")
        argv = shlex.split(command_text) if separator else []
        if not label or not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", label) or not argv:
            raise ValueError("tool versions must use NAME=executable [args]")
        commands.append((label, argv))
    for label, argv in commands:
        try:
            code, stdout, stderr, _, _, timed_out, output_limited = _run_bounded(
                argv,
                timeout_seconds=5,
                max_output_bytes=4096,
                env=_safe_child_env(),
            )
        except OSError as exc:
            versions[label] = f"unavailable ({type(exc).__name__})"
        else:
            output = (stdout or stderr).decode("utf-8", errors="replace").strip()
            suffix = (
                " (timed out)"
                if timed_out
                else " (output limited)"
                if output_limited
                else ""
            )
            rendered = redact_text(output[:1000]) or f"exit {code} (no version output)"
            versions[label] = rendered + suffix
    return versions


def _slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip(".-_")
    if not slug:
        raise ValueError("name must contain at least one alphanumeric character")
    return slug[:60]


def _directory_flags() -> int:
    return os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)


def _open_absolute_directory(path: Path) -> int:
    """Open every component of an absolute directory path without following links."""
    absolute = path.absolute()
    if not absolute.is_absolute():
        raise ValueError("evidence path must be absolute")
    fd = os.open(absolute.anchor, _directory_flags())
    try:
        for component in absolute.parts[1:]:
            next_fd = os.open(component, _directory_flags(), dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


def _open_directory_chain(state_root: Path, run_id: str) -> tuple[int, int, int]:
    """Open state/evidence/run with no-follow descriptor-relative opens."""
    state_fd = _open_absolute_directory(state_root)
    try:
        evidence_fd = os.open(EVIDENCE_ROOT.name, _directory_flags(), dir_fd=state_fd)
    except BaseException:
        os.close(state_fd)
        raise
    try:
        run_fd = os.open(run_id, _directory_flags(), dir_fd=evidence_fd)
    except BaseException:
        os.close(evidence_fd)
        os.close(state_fd)
        raise
    return state_fd, evidence_fd, run_fd


def _directory_identity(fd: int) -> tuple[int, int]:
    info = os.fstat(fd)
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError("evidence path component is not a directory")
    return info.st_dev, info.st_ino


def _capture_directory_identities(
    state_root: Path, run_id: str
) -> tuple[tuple[int, int], ...]:
    descriptors = _open_directory_chain(state_root, run_id)
    try:
        return tuple(_directory_identity(fd) for fd in descriptors)
    finally:
        for fd in reversed(descriptors):
            os.close(fd)


def _open_verified_run_dir(
    state_root: Path, run_id: str, expected: tuple[tuple[int, int], ...]
) -> int:
    descriptors = _open_directory_chain(state_root, run_id)
    try:
        actual = tuple(_directory_identity(fd) for fd in descriptors)
        if actual != expected:
            raise ValueError(
                "evidence directory identity changed; refusing cleanup or write"
            )
        run_fd = descriptors[2]
        os.close(descriptors[0])
        os.close(descriptors[1])
        return run_fd
    except BaseException:
        for fd in reversed(descriptors):
            try:
                os.close(fd)
            except OSError:
                pass
        raise


def _remove_synthetic_dir(run_dir_fd: int, name: str) -> None:
    """Remove only a direct synthetic child through the verified run dirfd."""
    if name not in {"home", "tmp"}:
        raise ValueError("refusing to clean an unexpected evidence child")
    try:
        info = os.stat(name, dir_fd=run_dir_fd, follow_symlinks=False)
    except FileNotFoundError:
        return
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        os.unlink(name, dir_fd=run_dir_fd)
    else:
        shutil.rmtree(name, dir_fd=run_dir_fd)


def _write_new_run_file(run_dir_fd: int, filename: str, payload: bytes) -> None:
    """Create a run artifact exclusively beneath a no-follow directory fd."""
    if filename not in {"stdout.txt", "stderr.txt", "evidence.json"}:
        raise ValueError("unexpected evidence filename")
    file_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    file_fd: int | None = None
    try:
        file_fd = os.open(filename, file_flags, 0o600, dir_fd=run_dir_fd)
        view = memoryview(payload)
        while view:
            written = os.write(file_fd, view)
            if written <= 0:
                raise OSError("short write while storing evidence")
            view = view[written:]
    except BaseException:
        if file_fd is not None:
            try:
                os.unlink(filename, dir_fd=run_dir_fd)
            except FileNotFoundError:
                pass
        raise
    finally:
        if file_fd is not None:
            os.close(file_fd)


def _write_verified_run_file(
    state_root: Path,
    run_id: str,
    expected: tuple[tuple[int, int], ...],
    filename: str,
    payload: bytes,
) -> None:
    run_fd = _open_verified_run_dir(state_root, run_id, expected)
    try:
        _write_new_run_file(run_fd, filename, payload)
    finally:
        os.close(run_fd)


def _run_bounded(
    command: Sequence[str],
    timeout_seconds: int,
    max_output_bytes: int,
    env: dict[str, str],
) -> tuple[int, bytes, bytes, int, int, bool, bool]:
    """Run argv and terminate only its own process group when the timeout fires."""
    process = subprocess.Popen(
        list(command),
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        start_new_session=(os.name == "posix"),
    )
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    totals = {"stdout": 0, "stderr": 0}
    total_output = 0
    output_limit_exceeded = threading.Event()
    termination_sent = threading.Event()
    counter_lock = threading.Lock()
    termination_lock = threading.Lock()

    def terminate_group() -> None:
        if os.name == "posix":
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        else:
            process.terminate()

    def kill_group() -> None:
        if os.name == "posix":
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        elif process.poll() is None:
            process.kill()

    def reap_interrupted_group() -> None:
        """Stop and reap only this invocation's isolated process group."""
        terminate_group()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
        # A descendant can outlive the process leader or ignore TERM. The group
        # is private to this invocation because Popen starts a new session.
        kill_group()
        if process.poll() is None:
            process.wait()
        for reader in readers:
            reader.join(timeout=2)

    def drain(label: str, stream: BinaryIO) -> None:
        nonlocal total_output
        while True:
            chunk = stream.read(65536)
            if not chunk:
                return
            with counter_lock:
                totals[label] += len(chunk)
                total_output += len(chunk)
                available = max_output_bytes - sum(len(buf) for buf in buffers.values())
                if available > 0:
                    buffers[label].extend(chunk[:available])
                if (
                    total_output > max_output_bytes
                    and not output_limit_exceeded.is_set()
                ):
                    output_limit_exceeded.set()
            if output_limit_exceeded.is_set() and not termination_sent.is_set():
                # Only one reader sends the signal if both streams overflow together.
                with termination_lock:
                    if not termination_sent.is_set():
                        termination_sent.set()
                        terminate_group()

    assert process.stdout is not None and process.stderr is not None
    readers = [
        threading.Thread(target=drain, args=("stdout", process.stdout), daemon=True),
        threading.Thread(target=drain, args=("stderr", process.stderr), daemon=True),
    ]
    for reader in readers:
        reader.start()
    try:
        process.wait(timeout=timeout_seconds)
        timed_out = False
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        else:
            process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            if os.name == "posix":
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                process.kill()
            process.wait()
        timed_out = True
    except (KeyboardInterrupt, SystemExit):
        reap_interrupted_group()
        for stream in (process.stdout, process.stderr):
            stream.close()
        raise
    for reader in readers:
        reader.join(timeout=3)
    if any(reader.is_alive() for reader in readers):
        # A child may have inherited the pipe after its parent exited. Clean only
        # the isolated group created for this invocation.
        terminate_group()
        for reader in readers:
            reader.join(timeout=2)
        if any(reader.is_alive() for reader in readers) and os.name == "posix":
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            for reader in readers:
                reader.join(timeout=2)
    for stream in (process.stdout, process.stderr):
        stream.close()
    return (
        process.returncode,
        bytes(buffers["stdout"]),
        bytes(buffers["stderr"]),
        totals["stdout"],
        totals["stderr"],
        timed_out,
        output_limit_exceeded.is_set(),
    )


def capture(
    *,
    name: str,
    command: Sequence[str],
    timeout_seconds: int,
    max_output_bytes: int,
    artifacts: Sequence[str],
    tool_version_commands: Sequence[str] = (),
) -> tuple[Path, int]:
    if not command:
        raise ValueError("provide a command after --")
    if timeout_seconds < 1:
        raise ValueError("timeout must be positive")
    if max_output_bytes < 1024:
        raise ValueError("max-output-bytes must be at least 1024")

    state_root = EVIDENCE_ROOT.parent
    if state_root.is_symlink():
        raise ValueError(".zaur must not be a symlink")
    if EVIDENCE_ROOT.is_symlink():
        raise ValueError("evidence directory must not be a symlink")
    state_root.mkdir(mode=0o700, exist_ok=True)
    EVIDENCE_ROOT.mkdir(mode=0o700, exist_ok=True)
    if state_root.is_symlink() or EVIDENCE_ROOT.is_symlink():
        raise ValueError("evidence path must not contain a symlink")
    verified_state_root = state_root.resolve(strict=True)

    timestamp = datetime.now(timezone.utc)
    run_id = f"{timestamp.strftime('%Y%m%dT%H%M%S.%fZ')}-{_slug(name)}"
    run_dir = EVIDENCE_ROOT / run_id
    run_dir.mkdir(mode=0o700)
    synthetic_home = run_dir / "home"
    synthetic_tmp = run_dir / "tmp"
    synthetic_home.mkdir(mode=0o700)
    synthetic_tmp.mkdir(mode=0o700)
    directory_identities = _capture_directory_identities(verified_state_root, run_id)

    redacted_command = redact_text(shlex.join(list(command)))
    launch_error: str | None = None
    cleanup_results: dict[str, str] = {}
    try:
        try:
            (
                process_exit_code,
                stdout_bytes,
                stderr_bytes,
                stdout_total,
                stderr_total,
                timed_out,
                output_limit_exceeded,
            ) = _run_bounded(
                command,
                timeout_seconds,
                max_output_bytes,
                _safe_child_env(home=synthetic_home, temp=synthetic_tmp),
            )
        except OSError as exc:
            launch_error = f"{type(exc).__name__}: {redact_text(str(exc))}"
            process_exit_code = 127
            stdout_bytes = b""
            stderr_bytes = b""
            stdout_total = 0
            stderr_total = 0
            timed_out = False
            output_limit_exceeded = False
    finally:
        run_fd = _open_verified_run_dir(
            verified_state_root, run_id, directory_identities
        )
        try:
            for label, child_name in (("home", "home"), ("tmp", "tmp")):
                try:
                    _remove_synthetic_dir(run_fd, child_name)
                except OSError as exc:
                    cleanup_results[label] = f"failed ({type(exc).__name__})"
                except ValueError as exc:
                    cleanup_results[label] = (
                        f"failed ({type(exc).__name__}: {redact_text(str(exc))})"
                    )
                else:
                    cleanup_results[label] = "removed"
        finally:
            os.close(run_fd)
    cleanup_failed = any(result != "removed" for result in cleanup_results.values())
    exit_code = (
        126
        if cleanup_failed
        else 124
        if timed_out
        else 125
        if output_limit_exceeded
        else process_exit_code
    )

    output_meta = {}
    for label, raw, total_bytes in (
        ("stdout", stdout_bytes, stdout_total),
        ("stderr", stderr_bytes, stderr_total),
    ):
        decoded = raw.decode("utf-8", errors="replace")
        safe = redact_text(decoded)
        truncated = total_bytes > len(raw)
        suffix = f"\n[TRUNCATED; total_bytes={total_bytes}]\n" if truncated else ""
        safe_bytes = safe.encode("utf-8")
        max_body_bytes = max(0, max_output_bytes - len(suffix.encode("utf-8")))
        if len(safe_bytes) > max_body_bytes:
            truncated = True
            suffix = f"\n[TRUNCATED; total_bytes={total_bytes}]\n"
            max_body_bytes = max(0, max_output_bytes - len(suffix.encode("utf-8")))
        safe = safe_bytes[:max_body_bytes].decode("utf-8", errors="ignore") + suffix
        output_filename = f"{label}.txt"
        _write_verified_run_file(
            verified_state_root,
            run_id,
            directory_identities,
            output_filename,
            safe.encode("utf-8"),
        )
        output_meta[label] = {
            "path": output_filename,
            "captured_bytes_before_redaction": len(raw),
            "total_bytes": total_bytes,
            "sanitized_sha256": _hash_bytes(safe.encode("utf-8")),
            "stored_bytes": len(safe.encode("utf-8")),
            "redaction_applied": safe != decoded,
            "truncated": truncated,
        }

    artifact_hashes = dict(_safe_artifact(item) for item in artifacts)
    diff_hash = _tracked_diff_hash()
    untracked_hashes = _worktree_file_hashes()
    metadata = {
        "schema_version": 1,
        "run_id": run_id,
        "name": name,
        "started_at_utc": timestamp.isoformat(),
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "repository_root": ".",
        "branch": run_git("branch", "--show-current"),
        "head": run_git("rev-parse", "HEAD"),
        "head_tree": run_git("rev-parse", "HEAD^{tree}"),
        "tracked_worktree_diff_sha256": diff_hash,
        "tracked_change_paths": run_git("diff", "--name-status", "HEAD").splitlines(),
        "untracked_file_sha256": untracked_hashes,
        "platform_and_tools": _tool_versions(tool_version_commands),
        "working_directory": ".",
        "command_argv": [redact_text(arg) for arg in command],
        "command_display": redacted_command,
        "environment": "curated allowlist (PATH/HOME/temp paths); values not recorded",
        "timeout_seconds": timeout_seconds,
        "timed_out": timed_out,
        "output_limit_exceeded": output_limit_exceeded,
        "process_exit_code": process_exit_code,
        "launch_error": launch_error,
        "synthetic_directory_cleanup": cleanup_results,
        "cleanup_failed": cleanup_failed,
        "exit_code": exit_code,
        "outputs": output_meta,
        "artifacts_sha256": artifact_hashes,
        "notes": [
            "Output redaction covers common secret patterns; inspect before sharing.",
            "This helper is evidence capture, not a sandbox or secret detector.",
            "Use only synthetic data and commands whose output is safe to retain.",
        ],
    }
    _write_verified_run_file(
        verified_state_root,
        run_id,
        directory_identities,
        "evidence.json",
        (json.dumps(metadata, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
    )
    return run_dir, exit_code


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="short run label")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument(
        "--max-output-bytes", type=int, default=DEFAULT_MAX_OUTPUT_BYTES
    )
    parser.add_argument(
        "--artifact",
        action="append",
        default=[],
        help="repo-relative artifact to hash (repeatable; content is not copied)",
    )
    parser.add_argument(
        "--tool-version",
        action="append",
        default=[],
        metavar="NAME=COMMAND",
        help="run a short, safe version command (repeatable), e.g. uv='uv --version'",
    )
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if args.command and args.command[0] == "--":
        args.command = args.command[1:]
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    try:
        run_dir, exit_code = capture(
            name=args.name,
            command=args.command,
            timeout_seconds=args.timeout,
            max_output_bytes=args.max_output_bytes,
            artifacts=args.artifact,
            tool_version_commands=args.tool_version,
        )
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        print(f"evidence capture failed: {redact_text(str(exc))}", file=sys.stderr)
        return 2
    print(f"evidence_dir={run_dir.relative_to(ROOT)}")
    print(f"exit_code={exit_code}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

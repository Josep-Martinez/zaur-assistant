#!/usr/bin/env python3
"""Operator-only, synthetic memory approval helper for the isolated ZAUR runtime."""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from pathlib import Path
from typing import Any, Callable

RUNTIME_UID = 10001
HERMES_HOME = Path("/var/lib/zaur/hermes")
STATE_HOME = Path("/var/lib/zaur/hermes/state")
PROFILE_ENV = "ZAUR_TEST_MEMORY_PROFILE"
SYNC_ENV = "ZAUR_MEMORY_APPROVAL_SYNC"
PENDING_ID_RE = re.compile(r"^[a-f0-9]{8}$")
PENDING_DIGEST_RE = re.compile(r"^[a-f0-9]{64}$")
MAX_PENDING_IDS = 100
MAX_PREVIEW_BYTES = 6_000
MAX_PENDING_RECORD_BYTES = 65_536


class MemoryAdminError(Exception):
    """Sanitized operator-facing failure."""


def _validate_owned_directory(path: Path, *, label: str, uid: int) -> None:
    if path.is_symlink():
        raise MemoryAdminError(f"{label} must not be a symlink")
    try:
        resolved = path.resolve(strict=True)
        info = path.stat()
    except OSError:
        raise MemoryAdminError(f"{label} is unavailable") from None
    if (
        resolved != path
        or not stat.S_ISDIR(info.st_mode)
        or info.st_uid != uid
        or stat.S_IMODE(info.st_mode) & 0o077
    ):
        raise MemoryAdminError(f"{label} permissions or owner do not match policy")


def validate_runtime_environment(
    env: dict[str, str] | None = None, *, uid: int | None = None
) -> None:
    """Require the fixed isolated operator profile and service-owned state paths."""
    values = os.environ if env is None else env
    effective_uid = os.geteuid() if uid is None and hasattr(os, "geteuid") else uid
    if effective_uid != RUNTIME_UID:
        raise MemoryAdminError("memory admin requires the ZAUR service UID")
    if values.get(PROFILE_ENV) != "sqlite-approved" or values.get(SYNC_ENV) != "1":
        raise MemoryAdminError("sqlite-approved memory profile is not enabled")
    if values.get("HERMES_HOME") != str(HERMES_HOME):
        raise MemoryAdminError("Hermes home does not match the fixed runtime path")
    if values.get("XDG_STATE_HOME") != str(STATE_HOME):
        raise MemoryAdminError("ZAUR state home does not match the fixed runtime path")
    _validate_owned_directory(HERMES_HOME, label="Hermes home", uid=effective_uid)
    _validate_owned_directory(STATE_HOME, label="ZAUR state home", uid=effective_uid)


def _ensure_engine_import_path() -> None:
    """Resolve only the vendored runtime source or the pinned installed engine."""
    repository_engine = Path(__file__).resolve().parents[2] / "engine"
    for candidate in (Path("/opt/hermes-agent"), repository_engine):
        if candidate.is_dir() and str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
            return
    raise MemoryAdminError("vendored Hermes runtime is unavailable")


def _load_hermes_dependencies():
    _ensure_engine_import_path()
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from plugins.memory.zaur_sqlite.approval_bridge import (
        build_runtime_approved_add_mirror,
    )
    from tools.memory_tool import load_on_disk_store

    return (
        wa,
        handle_pending_subcommand,
        pending_record_digest,
        load_on_disk_store,
        build_runtime_approved_add_mirror,
    )


def _pending_directory(wa) -> Path:
    directory = HERMES_HOME / "pending" / wa.MEMORY
    if directory.is_symlink():
        raise MemoryAdminError("pending approval directory is unsafe")
    if not directory.exists():
        return directory
    _validate_owned_directory(
        directory, label="pending approval directory", uid=RUNTIME_UID
    )
    return directory


def _validate_pending_file(wa, pending_id: str) -> dict[str, Any] | None:
    if not PENDING_ID_RE.fullmatch(pending_id):
        raise MemoryAdminError(
            "pending ID must be exactly eight lowercase hexadecimal characters"
        )
    path = _pending_directory(wa) / f"{pending_id}.json"
    if path.is_symlink():
        raise MemoryAdminError("pending approval file is unsafe")
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    except OSError:
        raise MemoryAdminError("pending approval file is unavailable") from None
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != RUNTIME_UID
        or stat.S_IMODE(info.st_mode) & 0o077
    ):
        raise MemoryAdminError(
            "pending approval file permissions or owner do not match policy"
        )
    if info.st_size > MAX_PENDING_RECORD_BYTES:
        raise MemoryAdminError("pending approval file exceeds the review size limit")
    wa_record = wa.get_pending(wa.MEMORY, pending_id)
    if not isinstance(wa_record, dict):
        return None
    if wa_record.get("id") != pending_id or wa_record.get("subsystem") != wa.MEMORY:
        raise MemoryAdminError("pending approval identity is invalid")
    return wa_record


def _list_pending_ids(wa) -> list[str]:
    directory = _pending_directory(wa)
    if not directory.exists():
        return []
    ids: list[str] = []
    for path in sorted(directory.iterdir()):
        if path.suffix != ".json":
            continue
        pending_id = path.stem
        if not PENDING_ID_RE.fullmatch(pending_id):
            raise MemoryAdminError("pending approval store contains an invalid ID")
        record = _validate_pending_file(wa, pending_id)
        if record is not None:
            ids.append(pending_id)
            if len(ids) > MAX_PENDING_IDS:
                raise MemoryAdminError("pending approval list exceeds the review limit")
    return ids


def _preview_record(
    record: dict[str, Any],
    *,
    digest: str,
    extract_add_contents: Callable[..., list[str]],
) -> dict[str, Any]:
    payload = record.get("payload")
    if not isinstance(payload, dict):
        raise MemoryAdminError("pending memory record has no reviewable payload")
    if payload.get("target") not in {"memory", "user"} or any(
        key in payload for key in ("scope", "user_id", "identity")
    ):
        raise MemoryAdminError("pending memory record has an untrusted target")
    try:
        contents = extract_add_contents(payload)
    except (KeyError, TypeError, ValueError):
        operation = _single_destructive_preview(payload)
        preview = {
            "action": "preview",
            "id": record["id"],
            "digest": digest,
            "summary": str(record.get("summary", ""))[:512],
            "operation": operation["action"],
            "target": payload["target"],
            "before": operation["before"],
            "after": operation["after"],
        }
    else:
        preview = {
            "action": "preview",
            "id": record["id"],
            "digest": digest,
            "summary": str(record.get("summary", ""))[:512],
            "operation": payload.get("action"),
            "target": payload.get("target"),
            "contents": contents,
        }
    serialized = json.dumps(preview, ensure_ascii=True, separators=(",", ":"))
    if len(serialized.encode("ascii")) > MAX_PREVIEW_BYTES:
        raise MemoryAdminError("pending memory preview exceeds the review limit")
    return preview


def _single_destructive_preview(payload: dict[str, Any]) -> dict[str, str | None]:
    """Render exact pre/post text for one pinned patch/remove; never approve here."""
    allowed_payload = {
        "action",
        "target",
        "operations",
        "old_text",
        "content",
        "new_text",
        "matched_entry",
    }
    if set(payload) - allowed_payload:
        raise MemoryAdminError("pending memory record has unrecognized fields")
    if payload.get("action") in {"patch", "remove"}:
        operation = payload
    elif payload.get("action") == "batch" and set(payload) == {
        "action",
        "target",
        "operations",
    }:
        operations = payload.get("operations")
        if not isinstance(operations, list) or len(operations) != 1:
            raise MemoryAdminError("preview supports only one patch/remove operation")
        operation = operations[0]
    else:
        raise MemoryAdminError(
            "pending memory record is outside the approved add/patch/remove policy"
        )
    if not isinstance(operation, dict) or operation.get("action") not in {
        "patch",
        "remove",
    }:
        raise MemoryAdminError("preview supports only one patch/remove operation")
    if set(operation) - {
        "action",
        "target",
        "old_text",
        "content",
        "new_text",
        "matched_entry",
    }:
        raise MemoryAdminError("pending memory operation has unrecognized fields")
    before, old = operation.get("matched_entry"), operation.get("old_text")
    if (
        not isinstance(before, str)
        or not before
        or not isinstance(old, str)
        or not old.strip()
        or old not in before
    ):
        raise MemoryAdminError(
            "patch/remove preview is not pinned to an exact memory entry"
        )
    if operation["action"] == "remove":
        after = None
    else:
        new = operation.get("content") or operation.get("new_text")
        if not isinstance(new, str) or not new.strip():
            raise MemoryAdminError("patch preview replacement is invalid")
        occurrences = sum(
            before.startswith(old, index) for index in range(len(before) - len(old) + 1)
        )
        if occurrences != 1:
            raise MemoryAdminError("patch preview span is ambiguous")
        after = before.replace(old, new, 1)
        if after == before:
            raise MemoryAdminError("patch preview would not change the entry")
    return {"action": operation["action"], "before": before, "after": after}


def _run_command(
    command: str,
    pending_id: str | None,
    *,
    expected_digest: str | None = None,
    wa,
    handle_pending_subcommand: Callable[..., str | None],
    pending_record_digest: Callable[[dict[str, Any]], str],
    extract_add_contents: Callable[..., list[str]],
    load_on_disk_store: Callable[[], Any],
    build_runtime_approved_add_mirror: Callable[..., Any],
) -> int:
    if command == "pending":
        if pending_id is not None or expected_digest is not None:
            raise MemoryAdminError("pending does not accept an ID or digest")
        mirror = build_runtime_approved_add_mirror(platform="cli")
        prune = getattr(mirror, "prune_completed_journals", None)
        if callable(prune):
            prune(set(_list_pending_ids(wa)))
        ids = _list_pending_ids(wa)
        print(
            json.dumps(
                {"action": "pending", "count": len(ids), "ids": ids},
                separators=(",", ":"),
            )
        )
        return 0

    if command not in {"preview", "approve", "reject"}:
        raise MemoryAdminError("unsupported memory admin command")
    if pending_id is None:
        raise MemoryAdminError(f"{command} requires one pending ID")
    if not PENDING_ID_RE.fullmatch(pending_id):
        raise MemoryAdminError(
            "pending ID must be exactly eight lowercase hexadecimal characters"
        )
    record = _validate_pending_file(wa, pending_id)
    if record is None:
        print("No pending memory approval with that ID.")
        return 1

    callback = build_runtime_approved_add_mirror(platform="cli")
    prune = getattr(callback, "prune_completed_journals", None)
    if callable(prune):
        prune(set(_list_pending_ids(wa)))

    if command == "preview":
        if expected_digest is not None:
            raise MemoryAdminError("preview does not accept a digest")
        try:
            digest = pending_record_digest(record)
        except (TypeError, ValueError):
            raise MemoryAdminError(
                "pending memory record cannot be previewed safely"
            ) from None
        preview = _preview_record(
            record, digest=digest, extract_add_contents=extract_add_contents
        )
        print(json.dumps(preview, ensure_ascii=True, separators=(",", ":")))
        return 0

    if command == "reject":
        if expected_digest is not None:
            raise MemoryAdminError("reject does not accept a digest")
        native_result = handle_pending_subcommand(
            wa.MEMORY,
            ["reject", pending_id],
            memory_store=load_on_disk_store(),
            on_approved_memory_write=callback,
        )
        if (
            isinstance(native_result, str)
            and native_result.startswith(
                f"Rejected pending memory write '{pending_id}'."
            )
            and wa.get_pending(wa.MEMORY, pending_id) is None
        ):
            print(
                json.dumps(
                    {
                        "action": "reject",
                        "id": pending_id,
                        "status": "rejected",
                        "journal": (
                            "retained-ambiguous"
                            if "journal was retained" in native_result
                            or "journal could not be reconciled" in native_result
                            else "cleared-or-absent"
                        ),
                    },
                    separators=(",", ":"),
                )
            )
            return 0
        print(
            "Rejection was not completed; the native command did not confirm the requested rejection."
        )
        return 1

    if expected_digest is None or not PENDING_DIGEST_RE.fullmatch(expected_digest):
        raise MemoryAdminError("approve requires the SHA-256 digest shown by preview")
    # Compare only the fixed success string: other Hermes messages can include content.
    native_result = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", pending_id],
        memory_store=load_on_disk_store(),
        expected_pending_digest=expected_digest,
        on_approved_memory_write=callback,
    )
    if (
        isinstance(native_result, str)
        and native_result.startswith("Approved 1 memory write(s).")
        and wa.get_pending(wa.MEMORY, pending_id) is None
    ):
        print(
            json.dumps(
                {"action": "approve", "id": pending_id, "status": "approved"},
                separators=(",", ":"),
            )
        )
        return 0
    print(
        "Approval was not completed; the native command did not confirm one successful write."
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("pending", "preview", "approve", "reject"))
    parser.add_argument("pending_id", nargs="?")
    parser.add_argument("expected_digest", nargs="?")
    args = parser.parse_args(argv)
    try:
        validate_runtime_environment()
        wa, handler, digest, load_store, mirror = _load_hermes_dependencies()
        from plugins.memory.zaur_sqlite.approval_bridge import _add_operations

        return _run_command(
            args.command,
            args.pending_id,
            expected_digest=args.expected_digest,
            wa=wa,
            handle_pending_subcommand=handler,
            pending_record_digest=digest,
            extract_add_contents=_add_operations,
            load_on_disk_store=load_store,
            build_runtime_approved_add_mirror=mirror,
        )
    except MemoryAdminError as exc:
        print(f"zaur-memory-admin: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        # Never echo dependency exceptions; they may contain pending content or paths.
        print(
            f"zaur-memory-admin: operation failed ({type(exc).__name__})",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

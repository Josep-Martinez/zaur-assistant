#!/usr/bin/env python3
"""Shared handlers for the /memory and /skills write-approval subcommands."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections.abc import Callable
from typing import Any, List, Optional

from approval import write_approval as wa

logger = logging.getLogger(__name__)


def _fmt_state(subsystem: str) -> str:
    on = wa.write_approval_enabled(subsystem)
    return f"{subsystem}.write_approval = {'on' if on else 'off'}"


def _fmt_pending_list(subsystem: str) -> str:
    records = wa.list_pending(subsystem)
    if not records:
        return f"No pending {subsystem} writes."
    lines = [f"Pending {subsystem} writes ({len(records)}):"]
    for r in records:
        origin = r.get("origin", "foreground")
        tag = " [auto]" if origin == "background_review" else ""
        lines.append(f"  {r['id']}{tag}  {r.get('summary', '')}")
        if subsystem == wa.MEMORY:
            lines.extend(f"      {line}" for line in _matched_entries(r["payload"]))
    lines.append("")
    lines.append(f"Apply: /{subsystem} approve <id>   Reject: /{subsystem} reject <id>")
    if subsystem == wa.SKILLS:
        lines.append("Review full diff: /skills diff <id>")
    return "\n".join(lines)


def pending_record_digest(record: dict[str, Any]) -> str:
    """Stable digest used to bind an operator approval to the previewed pending record."""
    serialized = json.dumps(
        record,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def handle_pending_subcommand(
    subsystem: str,
    args: list[str],
    *,
    memory_store=None,
    set_mode_fn=None,
    expected_pending_digest: str | None = None,
    on_approved_memory_write: Optional[
        Callable[[dict[str, Any], dict[str, Any]], None]
    ] = None,
) -> Optional[str]:
    """Dispatch a /memory or /skills write-approval subcommand.

    ``memory_store`` applies approved memory writes (CLI passes its live store; gateway a freshly
    loaded one); ``set_mode_fn`` persists the write_approval boolean. The optional
    ``on_approved_memory_write`` callback is invoked only after an explicitly approved native
    memory write commits. Its failure leaves the pending record in place so the caller can retry
    an idempotent mirror. This hook is never used for skills or ordinary model tool calls.
    Returns text for the user, or None when the args are not a write-approval subcommand so the
    caller falls through to its other handling (e.g. /skills search).
    """
    if not args:
        return f"{_fmt_state(subsystem)}\n\n" + _fmt_pending_list(subsystem)
    sub, rest = args[0].lower(), args[1:]
    if sub == "pending":
        if subsystem == wa.MEMORY and on_approved_memory_write is not None:
            try:
                _prune_completed_memory_journals(
                    on_approved_memory_write, wa.list_pending(subsystem)
                )
            except Exception:
                return (
                    "Pending memory journal cleanup failed; no approvals were changed."
                )
        return _fmt_pending_list(subsystem)
    if sub in {"approve", "apply"}:
        if (
            subsystem == wa.MEMORY
            and on_approved_memory_write is not None
            and expected_pending_digest is None
        ):
            return "ZAUR memory sync requires the digest from an operator preview."
        if expected_pending_digest is not None and (
            subsystem != wa.MEMORY
            or not re.fullmatch(r"[a-f0-9]{64}", expected_pending_digest)
        ):
            return "Pending write approval digest is invalid."
        return _approve(
            subsystem,
            rest,
            memory_store,
            on_approved_memory_write,
            expected_pending_digest=expected_pending_digest,
        )
    if sub in {"reject", "deny", "drop"}:
        if subsystem == wa.MEMORY and on_approved_memory_write is not None:
            rejected_records = (
                wa.list_pending(subsystem)
                if rest and rest[0].lower() == "all"
                else [wa.get_pending(subsystem, rest[0])]
                if rest
                else []
            )
            rejected_records = [
                item for item in rejected_records if isinstance(item, dict)
            ]
            response = _reject(subsystem, rest)
            cleanup_notes = []
            discard_prepared = getattr(
                on_approved_memory_write, "discard_rejected_prepared", None
            )
            for record in rejected_records:
                if (
                    wa.get_pending(subsystem, str(record.get("id", ""))) is None
                    and callable(discard_prepared)
                    and _is_single_destructive_memory_payload(record.get("payload"))
                ):
                    try:
                        if not discard_prepared(record, memory_store):
                            cleanup_notes.append(
                                "An interrupted memory journal was retained because canonical or SQLite state was ambiguous."
                            )
                    except Exception:
                        cleanup_notes.append(
                            "An interrupted memory journal could not be reconciled and was retained."
                        )
            try:
                _prune_completed_memory_journals(
                    on_approved_memory_write, wa.list_pending(subsystem)
                )
            except Exception:
                cleanup_notes.append(
                    "Completed memory journal cleanup remains pending."
                )
            if cleanup_notes:
                return response + "\n" + "\n".join(cleanup_notes)
            return response
        return _reject(subsystem, rest)
    if sub == "diff" and subsystem == wa.SKILLS:
        return _diff(rest)
    if sub in {"approval", "mode"}:  # 'mode' kept as a back-compat alias
        return _set_approval(subsystem, rest, set_mode_fn)
    return None  # not ours — caller handles


def _usage(subsystem: str) -> str:
    return f"Usage: /{subsystem} approve|reject <id>  (or 'all')"


def _approve(
    subsystem: str,
    rest: list[str],
    memory_store,
    on_approved_memory_write=None,
    *,
    expected_pending_digest: str | None = None,
) -> str:
    if not rest:
        return _usage(subsystem)
    target = rest[0]
    records = wa.list_pending(subsystem)
    if subsystem == wa.MEMORY and on_approved_memory_write is not None:
        try:
            _prune_completed_memory_journals(on_approved_memory_write, records)
        except Exception:
            return "Pending memory journal cleanup failed; no approvals were changed."
    if not records:
        return f"No pending {subsystem} writes."
    if target.lower() == "all":
        if expected_pending_digest is not None:
            return "A reviewed memory write must be approved by its single ID."
        targets = list(records)
    else:
        rec = wa.get_pending(subsystem, target)
        if not rec:
            return f"No pending {subsystem} write with id '{target}'."
        if expected_pending_digest is not None:
            try:
                actual_digest = pending_record_digest(rec)
            except (TypeError, ValueError):
                return "Pending memory write cannot be safely matched to its preview."
            if actual_digest != expected_pending_digest:
                return "Pending memory write changed after preview; review it again."
        targets = [rec]

    applied, failed, overwritten, patched, removed = 0, [], [], [], []
    for rec in targets:
        transaction_managed = False
        # Destructive mirror writes require one exact operator preview and the locked
        # prepare/write/finalize hook. Multi-operation batches stay denied.
        if subsystem == wa.MEMORY and on_approved_memory_write is not None:
            destructive = _is_single_destructive_memory_payload(rec.get("payload"))
            if not _is_add_only_memory_payload(rec.get("payload")) and not destructive:
                failed.append(
                    f"{rec.get('id', '<unknown>')}: ZAUR memory sync accepts adds or one pinned patch/remove; nothing was applied."
                )
                continue
            if destructive and (
                not expected_pending_digest
                or not re.fullmatch(r"[a-f0-9]{64}", expected_pending_digest)
            ):
                failed.append(
                    f"{rec.get('id', '<unknown>')}: patch/remove requires the exact operator preview digest; nothing was applied."
                )
                continue
            locked_transaction = getattr(
                on_approved_memory_write, "transaction_callback", None
            )
            if destructive or callable(locked_transaction):
                try:
                    if destructive:
                        recovery = on_approved_memory_write.prepare(
                            rec, memory_store, expected_pending_digest
                        )
                        if recovery == "recover":
                            on_approved_memory_write.recover(
                                rec, memory_store, expected_pending_digest
                            )
                            ok, msg, result = (
                                True,
                                "",
                                {"success": True, "recovered": True},
                            )
                        elif recovery == "apply":
                            from tools.memory_tool_store import (
                                approved_sqlite_memory_sync,
                            )

                            callback = locked_transaction(rec, expected_pending_digest)
                            with approved_sqlite_memory_sync(callback):
                                ok, msg, result = _apply_one(
                                    subsystem, rec, memory_store
                                )
                            if ok and not on_approved_memory_write.is_finalized(
                                rec["id"]
                            ):
                                raise ValueError(
                                    "SQLite memory journal was not finalized"
                                )
                        else:
                            raise ValueError("invalid approved memory recovery state")
                    else:
                        from tools.memory_tool_store import approved_sqlite_memory_sync

                        callback = locked_transaction(rec, expected_pending_digest)
                        with approved_sqlite_memory_sync(callback):
                            ok, msg, result = _apply_one(subsystem, rec, memory_store)
                        if ok and not on_approved_memory_write.is_finalized(rec["id"]):
                            raise ValueError("SQLite memory journal was not finalized")
                    transaction_managed = True
                except Exception:
                    logger.warning(
                        "Approved Hermes memory write could not be synchronized to ZAUR SQLite"
                    )
                    failed.append(
                        f"{rec.get('id', '<unknown>')}: memory sync failed; the approval remains pending for retry or review."
                    )
                    continue
            elif not callable(locked_transaction):
                ok, msg, result = _apply_one(subsystem, rec, memory_store)
        else:
            ok, msg, result = _apply_one(subsystem, rec, memory_store)
        if ok:
            if (
                not transaction_managed
                and subsystem == wa.MEMORY
                and on_approved_memory_write is not None
                and _is_add_only_memory_payload(rec.get("payload"))
            ):
                try:
                    on_approved_memory_write(rec, result)
                except Exception:
                    # The Hermes write may already be committed. Keep the pending record so
                    # a retry can replay the idempotent add and complete its SQLite mirror.
                    logger.warning(
                        "Approved Hermes memory write could not be mirrored to ZAUR SQLite"
                    )
                    failed.append(
                        f"{rec.get('id', '<unknown>')}: Hermes write committed; ZAUR memory sync failed. The approval remains pending for retry."
                    )
                    continue
            wa.discard_pending(subsystem, rec["id"])
            if wa.get_pending(subsystem, rec["id"]) is not None:
                failed.append(
                    f"{rec['id']}: canonical and SQLite state are committed, but pending approval cleanup did not confirm; retry is safe."
                )
                continue
            if subsystem == wa.MEMORY and on_approved_memory_write is not None:
                try:
                    _prune_completed_memory_journals(
                        on_approved_memory_write, wa.list_pending(subsystem)
                    )
                except Exception:
                    failed.append(
                        f"{rec['id']}: approval completed; completed journal cleanup will retry on the next admin command."
                    )
            applied += 1
            overwritten.extend(
                f"  {rec['id']}: {text}"
                for text in _changed_entries(result, "replaced")
            )
            patched.extend(
                f"  {rec['id']}: {text}" for text in _changed_entries(result, "patched")
            )
            removed.extend(
                f"  {rec['id']}: {text}" for text in _changed_entries(result, "removed")
            )
        else:
            failed.append(f"{rec['id']}: {msg}")

    out = [f"Approved {applied} {subsystem} write(s)."]
    if overwritten:
        # A memory 'replace' overwrites the WHOLE matched entry (#117952); the approver
        # is the last person who can notice a clause went missing, so show what was lost.
        out.append("Overwrote entire entry (re-add anything you still need):")
        out.extend(overwritten)
    if patched:
        # A patch keeps the rest of the entry, so show it as it was, not as lost text.
        out.append("Patched entry (as it was before the edit):")
        out.extend(patched)
    if removed:
        out.append("Removed entry (re-add anything you still need):")
        out.extend(removed)
    if failed:
        out.append("Failed:")
        out.extend(f"  {f}" for f in failed)
    return "\n".join(out)


def _is_add_only_memory_payload(payload: Any) -> bool:
    """Whether the approved write can be mirrored idempotently by ZAUR's current bridge."""
    if not isinstance(payload, dict) or payload.get("target") not in {"memory", "user"}:
        return False
    if any(key in payload for key in ("scope", "user_id", "identity")):
        return False
    if payload.get("action") == "add":
        return isinstance(payload.get("content"), str) and bool(
            payload["content"].strip()
        )
    if payload.get("action") != "batch":
        return False
    operations = payload.get("operations")
    return (
        isinstance(operations, list)
        and bool(operations)
        and all(
            isinstance(operation, dict)
            and operation.get("action") == "add"
            and not any(key in operation for key in ("scope", "user_id", "identity"))
            and isinstance(operation.get("content") or operation.get("new_text"), str)
            and bool((operation.get("content") or operation.get("new_text")).strip())
            for operation in operations
        )
    )


def _prune_completed_memory_journals(mirror, pending_records) -> None:
    prune = getattr(mirror, "prune_completed_journals", None)
    if not callable(prune):
        return
    pending_ids = {str(record.get("id", "")) for record in pending_records}
    prune(pending_ids)


def _is_single_destructive_memory_payload(payload: Any) -> bool:
    if not isinstance(payload, dict) or payload.get("target") not in {"memory", "user"}:
        return False
    if any(key in payload for key in ("scope", "user_id", "identity")):
        return False
    allowed = {
        "action",
        "target",
        "operations",
        "old_text",
        "content",
        "new_text",
        "matched_entry",
    }
    if set(payload) - allowed:
        return False
    if payload.get("action") in {"patch", "remove"}:
        operation = payload
    elif payload.get("action") == "batch" and set(payload) == {
        "action",
        "target",
        "operations",
    }:
        operations = payload.get("operations")
        if not isinstance(operations, list) or len(operations) != 1:
            return False
        operation = operations[0]
    else:
        return False
    if not isinstance(operation, dict) or operation.get("action") not in {
        "patch",
        "remove",
    }:
        return False
    if set(operation) - {
        "action",
        "target",
        "old_text",
        "content",
        "new_text",
        "matched_entry",
    }:
        return False
    if (
        not isinstance(operation.get("matched_entry"), str)
        or not operation["matched_entry"]
        or not isinstance(operation.get("old_text"), str)
        or not operation["old_text"].strip()
    ):
        return False
    replacement = operation.get("content") or operation.get("new_text")
    return operation["action"] == "remove" or (
        isinstance(replacement, str) and bool(replacement.strip())
    )


def _changed_entries(result: dict, kind: str) -> list[str]:
    """Full text of every entry a memory write changed, single-op or batch shape."""
    single = result.get(f"{kind}_entry")
    if kind == "patched" and single is None:
        single = result.get("patched_entry_before")
    batch = result.get(f"{kind}_entries") or {}
    return ([single] if single else []) + [batch[k] for k in sorted(batch, key=int)]


def _matched_entries(payload) -> list[str]:
    """The full entry each staged memory replace/remove is pinned to: the summary shows only
    the old_text search string, and approval applies to this entry, not to that search."""
    from tools.memory_tool import destructive_ops

    return [
        f"{op['action']}s entry: {op['matched_entry']}"
        if op.get("matched_entry")
        else f"{op['action']}: unpinned legacy target \u2014 reject and recreate before approving"
        for op in destructive_ops(payload)
    ]


def _apply_one(subsystem: str, rec, memory_store):
    """``(ok, error, result)`` — *result* is the applier's full payload (empty on exceptions)."""
    payload = rec.get("payload", {})
    try:
        if subsystem == wa.MEMORY:
            if memory_store is None:
                return False, "memory store unavailable", {}
            from tools.memory_tool import apply_memory_pending

            result = apply_memory_pending(payload, memory_store)
        else:
            from tools.skill_manager_tool import apply_skill_pending

            result = json.loads(
                apply_skill_pending(payload, origin=rec.get("origin", "foreground"))
            )
        return bool(result.get("success")), result.get("error", ""), result
    except Exception as e:
        return False, str(e), {}


def _reject(subsystem: str, rest: list[str]) -> str:
    if not rest:
        return _usage(subsystem)
    target = rest[0]
    if target.lower() == "all":
        n = sum(
            1
            for rec in wa.list_pending(subsystem)
            if wa.discard_pending(subsystem, rec["id"])
        )
        return f"Rejected {n} pending {subsystem} write(s)."
    if wa.discard_pending(subsystem, target):
        return f"Rejected pending {subsystem} write '{target}'."
    return f"No pending {subsystem} write with id '{target}'."


def _diff(rest: list[str]) -> str:
    if not rest:
        return "Usage: /skills diff <id>"
    rec = wa.get_pending(wa.SKILLS, rest[0])
    if not rec:
        return f"No pending skill write with id '{rest[0]}'."
    return (
        f"# Pending skill write {rec['id']}: {rec.get('summary', '')}\n\n"
        + wa.skill_pending_diff(rec)
    )


_APPROVAL_VALUES = {
    **dict.fromkeys(("on", "true", "yes", "1", "enable", "enabled"), True),
    **dict.fromkeys(("off", "false", "no", "0", "disable", "disabled"), False),
}


def _set_approval(subsystem: str, rest: list[str], set_mode_fn) -> str:
    """Turn the approval gate on/off for a subsystem."""
    if not rest:
        return f"{_fmt_state(subsystem)}\nSet with: /{subsystem} approval <on|off>"
    arg = rest[0].strip().lower()
    enabled = _APPROVAL_VALUES.get(arg)
    if enabled is None:
        return f"Invalid value '{arg}'. Use: on or off."
    if set_mode_fn is None:
        val = "true" if enabled else "false"
        return (
            f"To change the {subsystem} approval gate, run:\n"
            f"  hermes config set {subsystem}.write_approval {val}"
        )
    try:
        set_mode_fn(enabled)
    except Exception as e:
        return f"Failed to set {subsystem}.write_approval: {e}"
    return f"{subsystem}.write_approval set to '{'on' if enabled else 'off'}'."

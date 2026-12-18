"""Mirror explicitly approved Hermes memory writes into ZAUR's SQLite store.

This is deliberately an approval-command callback, never a model-facing provider tool.
Adds are mirrored idempotently; one pinned patch/remove uses a durable journal. All
canonical-file and SQLite effects run under Hermes' canonical file lock.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent.zaur_memory_store import ZaurMemoryStore
from plugins.memory.zaur_sqlite import derive_memory_scope
from tools.memory_tool_store import _patch_entry

_PENDING_ID_RE = re.compile(r"^[a-f0-9]{8}$")
APPROVED_STATE_HOME = "/var/lib/zaur/hermes/state"


@dataclass(frozen=True)
class _MutationPlan:
    approval_id: str
    digest: str
    scope: str
    category: str
    action: str
    target: str
    before: str
    after: str | None
    before_hash: str
    after_hash: str


class ApprovedMemoryMirror:
    """Explicit-approval bridge with a durable one-operation crash journal."""

    def __init__(self, state_root: Path, scope: str):
        self.state_root, self.scope = state_root, scope
        self.finalized: set[str] = set()

    def _store(self, record, category, action):
        approval_id = str(record["id"])

        def authorize(scope, candidate_category, candidate_action):
            expected = "delete" if action == "remove" else "write"
            return (
                scope == self.scope
                and candidate_category == category
                and candidate_action == expected
                and approval_id == str(record.get("id"))
            )

        return ZaurMemoryStore.for_state_home(
            self.state_root, authorize_write=authorize
        )

    def prepare(self, record, memory_store, expected_digest):
        approval_id, digest, payload = _validated(record, expected_digest)
        if _is_add_only(payload):
            return "apply"
        if expected_digest is None or not re.fullmatch(
            r"[a-f0-9]{64}", expected_digest
        ):
            raise ValueError("patch/remove requires an exact operator preview digest")
        action, target, _op = _single_mutation(payload)
        category = "profile" if target == "user" else "note"
        store = self._store(record, category, action)

        def inspect(entries):
            journal = store.get_approved_mutation(
                approval_id=approval_id, payload_digest=digest
            )
            if journal is None:
                return "apply"
            if (
                journal["scope"] != self.scope
                or journal["category"] != category
                or journal["action"] != action
            ):
                raise ValueError("approved memory journal identity mismatch")
            current_hash = _snapshot_hash(target, entries)
            if (
                journal["state"] == "prepared"
                and current_hash == journal["before_snapshot_sha256"]
            ):
                return "apply"
            if current_hash == journal["after_snapshot_sha256"]:
                return "recover"
            raise ValueError(
                "canonical state matches neither journal preimage nor postimage"
            )

        return memory_store.with_target_lock(target, inspect)

    def transaction_callback(self, record, expected_digest):
        approval_id, digest, payload = _validated(record, expected_digest)
        add_only = _is_add_only(payload)
        if add_only:
            target = payload["target"]
            add_contents = _add_operations(payload)
            action, op = "add", None
        else:
            action, target, op = _single_mutation(payload)
            add_contents = []
        category = "profile" if target == "user" else "note"
        store = self._store(record, category, action)
        plan = None

        def callback(phase, locked_target, before, after, result):
            nonlocal plan
            if locked_target != target:
                raise ValueError("approved target changed")
            before_hash, after_hash = (
                _snapshot_hash(target, before),
                _snapshot_hash(target, after),
            )
            if phase == "prepare":
                if add_only:
                    expected = list(before)
                    for content in add_contents:
                        normalized = content.strip()
                        if normalized not in expected:
                            expected.append(normalized)
                    if expected != after:
                        raise ValueError(
                            "canonical postimage differs from the approved add operations"
                        )
                    store.preflight_put_many(
                        scope=self.scope,
                        category=category,
                        items=_add_items(approval_id, add_contents),
                    )
                    return
                if not isinstance(op, dict):
                    raise ValueError("approved memory mutation operation is invalid")
                journal = store.get_approved_mutation(
                    approval_id=approval_id, payload_digest=digest
                )
                expected_after = _expected_after(target, before, op)
                if expected_after != after:
                    raise ValueError(
                        "canonical postimage differs from the approved operation"
                    )
                if journal is None:
                    plan = _plan(
                        approval_id,
                        digest,
                        self.scope,
                        category,
                        action,
                        target,
                        op,
                        before,
                        after,
                    )
                    _require_preimage(store, plan)
                    store.prepare_approved_mutation(
                        approval_id=approval_id,
                        payload_digest=digest,
                        scope=self.scope,
                        category=category,
                        action=action,
                        before_content=plan.before,
                        after_content=plan.after,
                        before_snapshot_sha256=before_hash,
                        after_snapshot_sha256=after_hash,
                    )
                else:
                    plan = _from_journal(journal, target)
                    if (
                        journal["state"] != "prepared"
                        or before_hash != plan.before_hash
                        or after_hash != plan.after_hash
                        or plan.before != op["matched_entry"]
                    ):
                        raise ValueError(
                            "retry does not match the journaled exact snapshots"
                        )
                return
            if add_only:
                if phase != "finalize":
                    raise ValueError("approved add transaction phase is invalid")
                if not isinstance(result, dict) or result.get("success") is not True:
                    raise ValueError("Hermes did not confirm the add")
                store.put_many(
                    scope=self.scope,
                    category=category,
                    provenance="hermes-approved-add",
                    items=_add_items(approval_id, add_contents),
                )
                self.finalized.add(approval_id)
                return
            if phase != "finalize" or plan is None or after_hash != plan.after_hash:
                raise ValueError("canonical postimage is ambiguous")
            if not isinstance(result, dict) or result.get("success") is not True:
                raise ValueError("Hermes did not confirm the mutation")
            _validate_result(result, plan)
            store.apply_approved_mutation(
                approval_id=approval_id,
                payload_digest=digest,
                canonical_snapshot_sha256=after_hash,
            )
            self.finalized.add(approval_id)

        return callback

    def recover(self, record, memory_store, expected_digest):
        approval_id, digest, payload = _validated(record, expected_digest)
        action, target, _op = _single_mutation(payload)
        category = "profile" if target == "user" else "note"
        store = self._store(record, category, action)

        def reconcile(entries):
            journal = store.get_approved_mutation(
                approval_id=approval_id, payload_digest=digest
            )
            if (
                journal is None
                or journal["scope"] != self.scope
                or journal["category"] != category
                or journal["action"] != action
                or journal["state"] not in {"prepared", "applied"}
                or _snapshot_hash(target, entries) != journal["after_snapshot_sha256"]
            ):
                raise ValueError("canonical memory does not match journal postimage")
            store.apply_approved_mutation(
                approval_id=approval_id,
                payload_digest=digest,
                canonical_snapshot_sha256=journal["after_snapshot_sha256"],
            )
            self.finalized.add(approval_id)

        memory_store.with_target_lock(target, reconcile)

    def is_finalized(self, approval_id):
        return approval_id in self.finalized

    def prune_completed_journals(self, active_pending_ids: set[str]) -> int:
        store = ZaurMemoryStore.for_state_home(
            self.state_root, authorize_write=lambda *_args: False
        )
        return store.prune_completed_approval_journals(
            active_pending_ids=active_pending_ids
        )

    def discard_rejected_prepared(self, record, memory_store) -> bool:
        approval_id, digest, payload = _validated(record, None)
        action, target, _operation = _single_mutation(payload)
        category = "profile" if target == "user" else "note"
        store = self._store(record, category, action)
        journal = store.get_approved_mutation(
            approval_id=approval_id, payload_digest=digest
        )
        if journal is None:
            return True
        if journal["state"] != "prepared":
            return False

        def reconcile(entries):
            if _snapshot_hash(target, entries) != journal["before_snapshot_sha256"]:
                return False
            return store.discard_rejected_prepared_mutation(
                approval_id=approval_id,
                payload_digest=digest,
                scope=self.scope,
                category=category,
                action=action,
                memory_id=str(journal["memory_id"]),
                before_content=str(journal["before_content"]),
            )

        return bool(memory_store.with_target_lock(target, reconcile))

    def __call__(self, record, result):
        approval_id, _digest, payload = _validated(record, None)
        if not isinstance(result, dict) or result.get("success") is not True:
            raise ValueError("native memory approval did not commit")
        if not _is_add_only(payload):
            raise ValueError("patch/remove must use the locked transaction hook")
        category = "profile" if payload["target"] == "user" else "note"
        store = self._store(record, category, "patch")
        for index, content in enumerate(_add_operations(payload), start=1):
            store.put(
                scope=self.scope,
                category=category,
                content=content,
                provenance="hermes-approved-add",
                metadata={"approval_id": approval_id, "operation": index},
            )


def build_runtime_approved_add_mirror(*, platform: str, user_id: str | None = None):
    """Create the mirror only for the explicit locked test profile and local operator.

    This is used by Hermes' local CLI and its RPC slash-command handler. The supervisor
    pins these process-start environment values; the model and request payload cannot
    enable the profile or choose the state directory.
    """
    import os

    if os.environ.get("ZAUR_TEST_MEMORY_PROFILE") != "sqlite-approved":
        raise ValueError("approved memory profile is not enabled")
    if os.environ.get("ZAUR_MEMORY_APPROVAL_SYNC") != "1":
        raise ValueError("approved memory sync policy is not enabled")
    state_home = os.environ.get("XDG_STATE_HOME", "")
    state_path = Path(state_home).expanduser() if state_home else None
    if (
        state_path is None
        or not state_path.is_absolute()
        or state_path.is_symlink()
        or state_path != Path(APPROVED_STATE_HOME)
    ):
        raise ValueError("ZAUR state home does not match the fixed runtime path")
    from hermes_constants import get_hermes_home
    from hermes_cli.profiles import get_active_profile_name

    return build_approved_add_mirror(
        state_home=str(state_path),
        hermes_home=str(get_hermes_home()),
        agent_identity=str(get_active_profile_name()),
        platform=platform,
        user_id=user_id,
    )


def build_approved_add_mirror(
    *,
    state_home: str,
    hermes_home: str,
    agent_identity: str,
    platform: str,
    user_id: str | None,
):
    """Return a mirror callback bound to trusted runtime identity and approved state.

    Scope never comes from the staged model payload. Missing identity/state or unsafe
    paths fail closed before any write is approved by this callback.
    """
    state_path = Path(state_home).expanduser()
    if not state_path.is_absolute() or state_path.is_symlink():
        raise ValueError("ZAUR memory state home must be absolute and not a symlink")
    state_root = state_path.resolve(strict=True)
    if not state_root.is_dir():
        raise ValueError("ZAUR memory state home is not a directory")
    scope = derive_memory_scope(
        hermes_home=hermes_home,
        agent_identity=agent_identity,
        platform=platform,
        user_id=user_id,
    )
    if scope is None:
        raise ValueError("trusted identity is unavailable for ZAUR memory approval")
    return ApprovedMemoryMirror(state_root=state_root, scope=scope)


def _validated(record, expected_digest):
    if not isinstance(record, dict) or not _PENDING_ID_RE.fullmatch(
        str(record.get("id", ""))
    ):
        raise ValueError("approved memory record identity is invalid")
    from hermes_cli.write_approval_commands import pending_record_digest

    digest = pending_record_digest(record)
    if expected_digest is not None and digest != expected_digest:
        raise ValueError("approved memory preview digest changed")
    payload = record.get("payload")
    if not isinstance(payload, dict) or payload.get("target") not in {"memory", "user"}:
        raise ValueError("approved memory payload is invalid")
    if any(key in payload for key in ("scope", "user_id", "identity")):
        raise ValueError("model-supplied memory identity is not accepted")
    return str(record["id"]), digest, payload


def _snapshot_hash(target, entries):
    value = json.dumps(
        {"target": target, "entries": entries},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def _single_mutation(payload):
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
        raise ValueError("approved memory payload has unrecognized fields")
    target = payload["target"]
    if payload.get("action") in {"patch", "remove"}:
        operation = payload
    elif payload.get("action") == "batch" and set(payload) == {
        "action",
        "target",
        "operations",
    }:
        operations = payload.get("operations")
        if not isinstance(operations, list) or len(operations) != 1:
            raise ValueError("only one approved patch/remove operation is supported")
        operation = operations[0]
    else:
        raise ValueError("unsupported approved memory action")
    if not isinstance(operation, dict) or operation.get("action") not in {
        "patch",
        "remove",
    }:
        raise ValueError("only a single patch/remove operation is supported")
    if set(operation) - {
        "action",
        "target",
        "old_text",
        "content",
        "new_text",
        "matched_entry",
    }:
        raise ValueError("approved memory operation has unrecognized fields")
    if (
        not isinstance(operation.get("matched_entry"), str)
        or not operation["matched_entry"]
        or not isinstance(operation.get("old_text"), str)
        or not operation["old_text"].strip()
    ):
        raise ValueError("mutation must be pinned to a reviewed entry and span")
    if operation["action"] == "patch":
        replacement = operation.get("content") or operation.get("new_text")
        if not isinstance(replacement, str) or not replacement.strip():
            raise ValueError("approved patch replacement is invalid")
    return operation["action"], target, operation


def _expected_after(target, entries, operation):
    matched, old = operation["matched_entry"], operation["old_text"]
    if entries.count(matched) != 1 or old not in matched:
        raise ValueError("pinned memory entry/span is missing or ambiguous")
    index = entries.index(matched)
    if operation["action"] == "remove":
        return entries[:index] + entries[index + 1 :]
    new_text = operation.get("content") or operation.get("new_text")
    after, error, _failure = _patch_entry(matched, old, new_text)
    if after is None:
        raise ValueError(error or "approved patch is invalid")
    return entries[:index] + [after] + entries[index + 1 :]


def _plan(
    approval_id, digest, scope, category, action, target, operation, before, after
):
    if _expected_after(target, before, operation) != after:
        raise ValueError(
            "Hermes canonical postimage differs from the approved operation"
        )
    old = operation["matched_entry"]
    new = None if action == "remove" else after[before.index(old)]
    return _MutationPlan(
        approval_id,
        digest,
        scope,
        category,
        action,
        target,
        old,
        new,
        _snapshot_hash(target, before),
        _snapshot_hash(target, after),
    )


def _from_journal(journal, target):
    return _MutationPlan(
        str(journal["approval_id"]),
        str(journal["payload_digest"]),
        str(journal["scope"]),
        str(journal["category"]),
        str(journal["action"]),
        target,
        str(journal["before_content"]),
        journal["after_content"],
        str(journal["before_snapshot_sha256"]),
        str(journal["after_snapshot_sha256"]),
    )


def _require_preimage(store, plan):
    with store._connect() as db:
        rows = db.execute(
            "SELECT id FROM memories WHERE scope=? AND category=? AND content=? AND status='active'",
            (plan.scope, plan.category, plan.before),
        ).fetchall()
    if len(rows) != 1:
        raise ValueError("approved preimage does not identify one SQLite memory")


def _validate_result(result, plan):
    if plan.action == "patch":
        before = result.get("patched_entry_before")
        after = result.get("patched_entry_after")
        if before is None:
            before_map = result.get("patched_entries") or {}
            after_map = result.get("patched_entries_after") or {}
            before = before_map.get(1, before_map.get("1"))
            after = after_map.get(1, after_map.get("1"))
        if before != plan.before or after != plan.after:
            raise ValueError("Hermes patch result does not match the journal")
    elif result.get("removed_entry") != plan.before:
        removed = result.get("removed_entries") or {}
        if removed.get(1, removed.get("1")) != plan.before:
            raise ValueError("Hermes remove result does not match the journal")


def _add_operations(payload: dict[str, Any]) -> list[str]:
    """Validate the narrow, idempotent add-only subset supported by this bridge."""
    if not isinstance(payload, dict) or payload.get("target") not in {"memory", "user"}:
        raise ValueError("approved memory add payload is invalid")
    if any(key in payload for key in ("scope", "user_id", "identity")):
        raise ValueError("model-supplied memory identity is not accepted")
    action = payload.get("action")
    if action == "add":
        if set(payload) - {"action", "target", "content", "old_text"} or payload.get(
            "old_text", ""
        ) not in (None, ""):
            raise ValueError("approved memory add has unrecognized fields")
        content = payload.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("approved memory add content is invalid")
        return [content]
    if action != "batch":
        raise ValueError(
            "ZAUR SQLite approval sync currently supports add operations only"
        )
    if set(payload) != {"action", "target", "operations"}:
        raise ValueError("approved memory batch has unrecognized fields")
    operations = payload.get("operations")
    if not isinstance(operations, list) or not operations:
        raise ValueError("approved memory batch is invalid")
    contents: list[str] = []
    for operation in operations:
        if (
            not isinstance(operation, dict)
            or operation.get("action") != "add"
            or set(operation) - {"action", "content", "new_text"}
        ):
            raise ValueError(
                "ZAUR SQLite approval sync currently supports add operations only"
            )
        content = operation.get("content") or operation.get("new_text")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("approved memory add content is invalid")
        if any(key in operation for key in ("scope", "user_id", "identity")):
            raise ValueError("model-supplied memory identity is not accepted")
        contents.append(content)
    return contents


def _add_items(approval_id: str, contents: list[str]):
    return [
        (content, {"approval_id": approval_id, "operation": index})
        for index, content in enumerate(contents, start=1)
    ]


def _is_add_only(payload: Any) -> bool:
    try:
        _add_operations(payload)
        return True
    except (TypeError, ValueError):
        return False

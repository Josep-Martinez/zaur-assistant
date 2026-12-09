"""Mirror explicitly approved Hermes memory additions into ZAUR's SQLite store.

This is deliberately an approval-command callback, never a model-facing provider tool.
Only append-only writes are mirrored today: Hermes add operations are idempotent, which
lets a retained pending approval safely retry if SQLite fails after the Markdown write.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from agent.zaur_memory_store import ZaurMemoryStore
from plugins.memory.zaur_sqlite import derive_memory_scope

_PENDING_ID_RE = re.compile(r"^[a-f0-9]{8}$")
APPROVED_STATE_HOME = "/var/lib/zaur/hermes/state"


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

    def mirror(record: dict[str, Any], result: dict[str, Any]) -> None:
        if not isinstance(record, dict) or not _PENDING_ID_RE.fullmatch(
            str(record.get("id", ""))
        ):
            raise ValueError("approved memory record identity is invalid")
        if not isinstance(result, dict) or result.get("success") is not True:
            raise ValueError("native memory approval did not commit")
        payload = record.get("payload")
        if not isinstance(payload, dict) or payload.get("target") not in {
            "memory",
            "user",
        }:
            raise ValueError("approved memory payload is invalid")
        if "scope" in payload or "user_id" in payload or "identity" in payload:
            raise ValueError("model-supplied memory identity is not accepted")
        operations = _add_operations(payload)
        category = "profile" if payload["target"] == "user" else "note"
        approval_id = str(record["id"])

        def explicitly_approved(
            candidate_scope: str, candidate_category: str, action: str
        ) -> bool:
            # The only authorization supplied to the store is this exact post-approval
            # callback invocation, bound to the identity and approved target above.
            return (
                candidate_scope == scope
                and candidate_category == category
                and action == "write"
                and approval_id == str(record["id"])
            )

        store = ZaurMemoryStore.for_state_home(
            state_root, authorize_write=explicitly_approved
        )
        for index, content in enumerate(operations, start=1):
            store.put(
                scope=scope,
                category=category,
                content=content,
                provenance="hermes-approved-add",
                metadata={"approval_id": approval_id, "operation": index},
            )

    return mirror


def _add_operations(payload: dict[str, Any]) -> list[str]:
    """Validate the narrow, idempotent add-only subset supported by this bridge."""
    action = payload.get("action")
    if action == "add":
        content = payload.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("approved memory add content is invalid")
        return [content]
    if action != "batch":
        raise ValueError(
            "ZAUR SQLite approval sync currently supports add operations only"
        )
    operations = payload.get("operations")
    if not isinstance(operations, list) or not operations:
        raise ValueError("approved memory batch is invalid")
    contents: list[str] = []
    for operation in operations:
        if not isinstance(operation, dict) or operation.get("action") != "add":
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

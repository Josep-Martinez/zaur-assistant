from __future__ import annotations

import io
import json
import os
from pathlib import Path
from contextlib import redirect_stdout

import pytest

from scripts.macos import zaur_memory_admin as admin


class _WriteApproval:
    MEMORY = "memory"

    def __init__(self, record: dict | None = None):
        self.record = record

    def get_pending(self, subsystem: str, pending_id: str):
        assert subsystem == self.MEMORY
        if self.record and self.record.get("id") == pending_id:
            return self.record
        return None


def _runtime_dirs(tmp_path, monkeypatch):
    hermes_home = tmp_path / "hermes"
    state_home = hermes_home / "state"
    state_home.mkdir(parents=True)
    hermes_home.chmod(0o700)
    state_home.chmod(0o700)
    monkeypatch.setattr(admin, "HERMES_HOME", hermes_home)
    monkeypatch.setattr(admin, "STATE_HOME", state_home)
    monkeypatch.setattr(admin, "RUNTIME_UID", os.geteuid())
    env = {
        "HERMES_HOME": str(hermes_home),
        "XDG_STATE_HOME": str(state_home),
        admin.PROFILE_ENV: "sqlite-approved",
        admin.SYNC_ENV: "1",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    admin.validate_runtime_environment(env, uid=os.geteuid())
    return hermes_home, state_home, env


def _record(home: Path, pending_id: str = "ab12cd34"):
    pending_dir = home / "pending" / "memory"
    pending_dir.mkdir(parents=True)
    record = {
        "id": pending_id,
        "subsystem": "memory",
        "action": "add",
        "summary": "SENSITIVE-SYNTHETIC-SUMMARY",
        "payload": {
            "action": "add",
            "target": "user",
            "content": "SENSITIVE-SYNTHETIC-CONTENT",
        },
    }
    path = pending_dir / f"{pending_id}.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    path.chmod(0o600)
    pending_dir.chmod(0o700)
    return record, path


def _run(
    command,
    pending_id,
    *,
    home,
    wa,
    handler,
    expected_digest=None,
    store_loader=None,
    mirror_builder=None,
):
    return admin._run_command(
        command,
        pending_id,
        expected_digest=expected_digest,
        wa=wa,
        handle_pending_subcommand=handler,
        pending_record_digest=lambda _record: "a" * 64,
        extract_add_contents=lambda payload: [payload["content"]],
        load_on_disk_store=store_loader or (lambda: object()),
        build_runtime_approved_add_mirror=mirror_builder
        or (lambda **_kwargs: object()),
    )


def test_runtime_profile_requires_fixed_opt_in_paths_uid_and_safe_directory_modes(
    tmp_path, monkeypatch
):
    _runtime_dirs(tmp_path, monkeypatch)
    with pytest.raises(admin.MemoryAdminError, match="service UID"):
        admin.validate_runtime_environment(uid=admin.RUNTIME_UID + 1)

    env = {
        "HERMES_HOME": str(admin.HERMES_HOME),
        "XDG_STATE_HOME": str(admin.STATE_HOME),
        admin.PROFILE_ENV: "sqlite-readonly",
        admin.SYNC_ENV: "1",
    }
    with pytest.raises(admin.MemoryAdminError, match="profile is not enabled"):
        admin.validate_runtime_environment(env, uid=admin.RUNTIME_UID)

    admin.STATE_HOME.chmod(0o777)
    with pytest.raises(admin.MemoryAdminError, match="permissions or owner"):
        admin.validate_runtime_environment(uid=admin.RUNTIME_UID)


def test_runtime_profile_rejects_symlinked_state_directory(tmp_path, monkeypatch):
    hermes_home = tmp_path / "hermes"
    hermes_home.mkdir(mode=0o700)
    real_state = tmp_path / "real-state"
    real_state.mkdir(mode=0o700)
    link = hermes_home / "state"
    link.symlink_to(real_state, target_is_directory=True)
    monkeypatch.setattr(admin, "HERMES_HOME", hermes_home)
    monkeypatch.setattr(admin, "STATE_HOME", link)
    monkeypatch.setattr(admin, "RUNTIME_UID", os.geteuid())
    env = {
        "HERMES_HOME": str(hermes_home),
        "XDG_STATE_HOME": str(link),
        admin.PROFILE_ENV: "sqlite-approved",
        admin.SYNC_ENV: "1",
    }
    with pytest.raises(admin.MemoryAdminError, match="symlink"):
        admin.validate_runtime_environment(env, uid=os.geteuid())


def test_pending_lists_only_count_and_valid_ids_without_content(tmp_path, monkeypatch):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, _ = _record(home)
    wa = _WriteApproval(record)
    stdout = io.StringIO()
    with redirect_stdout(stdout):
        result = _run(
            "pending",
            None,
            home=home,
            wa=wa,
            handler=lambda *_args, **_kwargs: pytest.fail("pending must not apply"),
        )
    output = stdout.getvalue()
    assert result == 0
    assert json.loads(output) == {
        "action": "pending",
        "count": 1,
        "ids": ["ab12cd34"],
    }
    assert "SENSITIVE" not in output


def test_preview_shows_add_content_and_binds_an_exact_digest(tmp_path, monkeypatch):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, _ = _record(home)
    wa = _WriteApproval(record)
    stdout = io.StringIO()
    with redirect_stdout(stdout):
        result = _run(
            "preview",
            "ab12cd34",
            home=home,
            wa=wa,
            handler=lambda *_args, **_kwargs: pytest.fail("preview must not apply"),
        )
    preview = json.loads(stdout.getvalue())
    assert result == 0
    assert preview["action"] == "preview"
    assert preview["id"] == "ab12cd34"
    assert preview["digest"] == "a" * 64
    assert preview["contents"] == ["SENSITIVE-SYNTHETIC-CONTENT"]
    assert preview["summary"] == "SENSITIVE-SYNTHETIC-SUMMARY"


def test_preview_shows_pinned_patch_before_and_after():
    record = {
        "id": "ab12cd34",
        "summary": "synthetic patch",
        "payload": {
            "action": "batch",
            "target": "user",
            "operations": [
                {
                    "action": "patch",
                    "matched_entry": "Synthetic likes cobalt tea",
                    "old_text": "cobalt",
                    "content": "mint",
                }
            ],
        },
    }
    preview = admin._preview_record(
        record,
        digest="a" * 64,
        extract_add_contents=lambda _payload: (_ for _ in ()).throw(ValueError()),
    )
    assert preview["operation"] == "patch"
    assert preview["before"] == "Synthetic likes cobalt tea"
    assert preview["after"] == "Synthetic likes mint tea"


def test_preview_accepts_native_single_patch_with_target():
    record = {
        "id": "ab12cd34",
        "summary": "synthetic patch",
        "payload": {
            "action": "patch",
            "target": "user",
            "matched_entry": "Synthetic likes cobalt tea",
            "old_text": "cobalt",
            "content": "mint",
        },
    }
    preview = admin._preview_record(
        record,
        digest="a" * 64,
        extract_add_contents=lambda _payload: (_ for _ in ()).throw(ValueError()),
    )
    assert preview["operation"] == "patch"
    assert preview["target"] == "user"
    assert preview["before"] == "Synthetic likes cobalt tea"
    assert preview["after"] == "Synthetic likes mint tea"


def test_preview_rejects_world_readable_pending_file(tmp_path, monkeypatch):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, path = _record(home)
    path.chmod(0o644)
    wa = _WriteApproval(record)
    with pytest.raises(admin.MemoryAdminError, match="permissions or owner"):
        _run(
            "preview",
            "ab12cd34",
            home=home,
            wa=wa,
            handler=lambda *_args, **_kwargs: pytest.fail("preview must not apply"),
        )


def test_preview_rejects_oversized_pending_record(tmp_path, monkeypatch):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, path = _record(home)
    record["payload"]["content"] = "x" * (admin.MAX_PENDING_RECORD_BYTES + 1)
    path.write_text(json.dumps(record), encoding="utf-8")
    path.chmod(0o600)
    wa = _WriteApproval(record)
    with pytest.raises(admin.MemoryAdminError, match="size limit"):
        _run(
            "preview",
            "ab12cd34",
            home=home,
            wa=wa,
            handler=lambda *_args, **_kwargs: pytest.fail("preview must not apply"),
        )


def test_approve_requires_a_preview_digest(tmp_path, monkeypatch):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, _ = _record(home)
    wa = _WriteApproval(record)
    with pytest.raises(admin.MemoryAdminError, match="SHA-256 digest"):
        _run(
            "approve",
            "ab12cd34",
            home=home,
            wa=wa,
            handler=lambda *_args, **_kwargs: pytest.fail("approval must not run"),
        )


@pytest.mark.parametrize("pending_id", ["all", "AB12CD34", "1234567", "../abcd12"])
def test_approve_rejects_non_hex8_id_without_invoking_native_handler(
    tmp_path, monkeypatch, pending_id
):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    wa = _WriteApproval()
    with pytest.raises(admin.MemoryAdminError, match="eight lowercase hexadecimal"):
        _run(
            "approve",
            pending_id,
            home=home,
            wa=wa,
            handler=lambda *_args, **_kwargs: pytest.fail("invalid ID reached handler"),
        )


def test_approve_calls_native_handler_with_single_id_and_current_mirror(
    tmp_path, monkeypatch
):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, path = _record(home)
    wa = _WriteApproval(record)
    store = object()
    callback = object()
    calls = []

    def handler(subsystem, args, **kwargs):
        calls.append((subsystem, args, kwargs))
        assert kwargs["memory_store"] is store
        assert kwargs["on_approved_memory_write"] is callback
        assert kwargs["expected_pending_digest"] == "a" * 64
        path.unlink()
        wa.record = None
        return (
            "Approved 1 memory write(s).\n"
            "Patched entry (as it was before the edit):\n"
            "  ab12cd34: Synthetic likes cobalt tea"
        )

    stdout = io.StringIO()
    with redirect_stdout(stdout):
        result = _run(
            "approve",
            "ab12cd34",
            home=home,
            wa=wa,
            expected_digest="a" * 64,
            handler=handler,
            store_loader=lambda: store,
            mirror_builder=lambda **kwargs: (
                callback
                if kwargs == {"platform": "cli"}
                else pytest.fail("mirror identity must be local CLI")
            ),
        )

    assert result == 0
    assert len(calls) == 1
    assert calls[0][0:2] == ("memory", ["approve", "ab12cd34"])
    assert json.loads(stdout.getvalue()) == {
        "action": "approve",
        "id": "ab12cd34",
        "status": "approved",
    }
    assert "SENSITIVE" not in stdout.getvalue()


def test_approve_suppresses_handler_content_when_pending_record_remains(
    tmp_path, monkeypatch
):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, _ = _record(home)
    wa = _WriteApproval(record)
    stdout = io.StringIO()
    with redirect_stdout(stdout):
        result = _run(
            "approve",
            "ab12cd34",
            home=home,
            wa=wa,
            expected_digest="a" * 64,
            handler=lambda *_args, **_kwargs: "FAILED: SENSITIVE-SYNTHETIC-CONTENT",
        )
    assert result == 1
    assert (
        stdout.getvalue()
        == "Approval was not completed; the native command did not confirm one successful write.\n"
    )
    assert "SENSITIVE" not in stdout.getvalue()


def test_approve_does_not_infer_success_from_concurrent_pending_removal(
    tmp_path, monkeypatch
):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, path = _record(home)
    wa = _WriteApproval(record)

    def rejected_but_concurrently_removed(*_args, **_kwargs):
        path.unlink()
        wa.record = None
        return "Pending write approval digest is invalid."

    stdout = io.StringIO()
    with redirect_stdout(stdout):
        result = _run(
            "approve",
            "ab12cd34",
            home=home,
            wa=wa,
            expected_digest="a" * 64,
            handler=rejected_but_concurrently_removed,
        )
    assert result == 1
    assert 'status":"approved' not in stdout.getvalue()
    assert "SENSITIVE" not in stdout.getvalue()


def test_reject_does_not_infer_success_from_concurrent_pending_removal(
    tmp_path, monkeypatch
):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, path = _record(home)
    wa = _WriteApproval(record)

    def failed_but_concurrently_removed(*_args, **_kwargs):
        path.unlink()
        wa.record = None
        return "rejection failed"

    stdout = io.StringIO()
    with redirect_stdout(stdout):
        result = _run(
            "reject",
            "ab12cd34",
            home=home,
            wa=wa,
            handler=failed_but_concurrently_removed,
        )
    assert result == 1
    assert 'status":"rejected' not in stdout.getvalue()
    assert (
        stdout.getvalue()
        == "Rejection was not completed; the native command did not confirm the requested rejection.\n"
    )


def test_reject_uses_native_handler_for_one_id_only(tmp_path, monkeypatch):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, path = _record(home)
    wa = _WriteApproval(record)
    calls = []

    def handler(subsystem, args, **kwargs):
        calls.append((subsystem, args))
        path.unlink()
        wa.record = None
        return "Rejected pending memory write 'ab12cd34'."

    stdout = io.StringIO()
    with redirect_stdout(stdout):
        result = _run("reject", "ab12cd34", home=home, wa=wa, handler=handler)
    assert result == 0
    assert calls == [("memory", ["reject", "ab12cd34"])]
    assert json.loads(stdout.getvalue()) == {
        "action": "reject",
        "id": "ab12cd34",
        "status": "rejected",
        "journal": "cleared-or-absent",
    }


def test_pending_rejects_invalid_record_identity_without_listing_content(
    tmp_path, monkeypatch
):
    home, _, _ = _runtime_dirs(tmp_path, monkeypatch)
    record, _ = _record(home, pending_id="invalid1")
    wa = _WriteApproval(record)
    with pytest.raises(admin.MemoryAdminError, match="invalid ID"):
        admin._run_command(
            "pending",
            None,
            wa=wa,
            handle_pending_subcommand=lambda *_args, **_kwargs: None,
            pending_record_digest=lambda _record: "a" * 64,
            extract_add_contents=lambda _payload: [],
            load_on_disk_store=lambda: None,
            build_runtime_approved_add_mirror=lambda **_kwargs: None,
        )

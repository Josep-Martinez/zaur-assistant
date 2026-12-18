"""Tests for the memory/skill write-approval gate (approval/write_approval.py)
and the shared slash-command handlers (hermes_cli/write_approval_commands.py).

Covers the boolean write_approval gate (off by default = write freely; on =
require approval) for both subsystems, the foreground-vs-background staging
split, pending store CRUD, and the list/approve/reject/diff/approval
subcommand dispatch.
"""

import json
import os
import tempfile
import shutil
import stat

import pytest


@pytest.fixture
def hermes_home(monkeypatch):
    d = tempfile.mkdtemp(prefix="hermes_wa_test_")
    home = os.path.join(d, ".hermes")
    os.makedirs(home)
    monkeypatch.setenv("HERMES_HOME", home)
    yield home
    shutil.rmtree(d, ignore_errors=True)


def _set_approval(subsystem, enabled):
    import hermes_cli.config as cfg

    c = cfg.load_config()
    c.setdefault(subsystem, {})["write_approval"] = enabled
    cfg.save_config(c)


# ---------------------------------------------------------------------------
# Config resolution
# ---------------------------------------------------------------------------


def test_list_pending_skips_non_dict_record(hermes_home):
    """A parseable-but-non-object pending file must be skipped, not crash the sort."""
    from approval import write_approval as wa

    staged = wa.stage_write(
        "memory",
        {"action": "add", "target": "user", "content": "ok"},
        summary="ok",
        origin="foreground",
    )
    pending_dir = wa._pending_path("memory", "").parent
    pending_path = pending_dir / f"{staged['id']}.json"
    assert stat.S_IMODE(pending_path.stat().st_mode) == 0o600
    (pending_dir / "bad.json").write_text('"not a record"', encoding="utf-8")
    records = wa.list_pending("memory")
    assert len(records) == 1 and records[0]["payload"]["content"] == "ok"
    assert wa.get_pending("memory", "bad") is None


@pytest.mark.parametrize("reader", ["get", "list"])
def test_pending_reads_reject_symlink_swapped_at_open_time(
    hermes_home, monkeypatch, reader
):
    """A replacement between enumeration/check and open must not redirect approval reads."""
    from approval import write_approval as wa

    staged = wa.stage_write(
        "memory",
        {"action": "add", "target": "user", "content": "original synthetic fact"},
        summary="synthetic fact",
        origin="foreground",
    )
    filename = f"{staged['id']}.json"
    pending_path = wa._pending_path("memory", staged["id"])
    outside_path = os.path.join(hermes_home, "outside.json")
    outside_record = {
        **staged,
        "payload": {
            "action": "add",
            "target": "user",
            "content": "must not be read through a symlink",
        },
    }
    with open(outside_path, "w", encoding="utf-8") as outside:
        json.dump(outside_record, outside)

    real_open = os.open
    swapped = False

    def replace_before_open(path, flags, mode=0o777, *, dir_fd=None):
        nonlocal swapped
        if dir_fd is not None and path == filename and not swapped:
            pending_path.unlink()
            pending_path.symlink_to(outside_path)
            swapped = True
            assert flags & os.O_NOFOLLOW
        return real_open(path, flags, mode, dir_fd=dir_fd)

    monkeypatch.setattr(wa.os, "open", replace_before_open)
    if reader == "get":
        result = wa.get_pending("memory", staged["id"])
        assert result is None
    else:
        result = wa.list_pending("memory")
        assert result == []
    assert swapped is True


def test_pending_reads_reject_oversized_records(hermes_home):
    """A regular pending file is still bounded before JSON parsing."""
    from approval import write_approval as wa

    pending_dir = wa._pending_path("memory", "").parent
    pending_dir.mkdir(parents=True, exist_ok=True)
    pending_id = "deadbeef"
    (pending_dir / f"{pending_id}.json").write_bytes(
        b" " * (wa.MAX_PENDING_RECORD_BYTES + 1)
    )

    assert wa.get_pending("memory", pending_id) is None
    assert wa.list_pending("memory") == []


def test_list_pending_fails_closed_when_entry_limit_is_exceeded(hermes_home):
    """An oversized queue returns no partial list and enumerates only to the cap."""
    from approval import write_approval as wa

    staged = wa.stage_write(
        "memory",
        {"action": "add", "target": "user", "content": "synthetic"},
        summary="synthetic",
        origin="foreground",
    )
    pending_dir = wa._pending_path("memory", staged["id"]).parent
    for index in range(wa.MAX_PENDING_ENTRIES):
        (pending_dir / f"ignored-{index}.tmp").touch()

    assert wa.list_pending("memory") == []
    # The valid record remains available individually despite the queue cap.
    assert wa.get_pending("memory", staged["id"]) is not None


def test_discard_pending_uses_pinned_directory_when_path_is_replaced(
    hermes_home, monkeypatch
):
    """A parent-directory swap cannot redirect discard to a symlink target."""
    from approval import write_approval as wa

    staged = wa.stage_write(
        "memory",
        {"action": "add", "target": "user", "content": "synthetic"},
        summary="synthetic",
        origin="foreground",
    )
    filename = f"{staged['id']}.json"
    pending_dir = wa._pending_path("memory", staged["id"]).parent
    pinned_dir = pending_dir.with_name("memory-pinned")
    outside_dir = os.path.join(hermes_home, "outside")
    os.mkdir(outside_dir)
    outside_record = os.path.join(outside_dir, filename)
    with open(outside_record, "w", encoding="utf-8") as stream:
        json.dump({"synthetic": "must remain"}, stream)

    open_directory = wa._open_pending_directory
    replaced = False

    def replace_after_open(subsystem):
        nonlocal replaced
        directory_fd = open_directory(subsystem)
        if directory_fd is not None and not replaced:
            pending_dir.rename(pinned_dir)
            pending_dir.symlink_to(outside_dir, target_is_directory=True)
            replaced = True
        return directory_fd

    monkeypatch.setattr(wa, "_open_pending_directory", replace_after_open)
    assert wa.discard_pending("memory", staged["id"]) is True
    assert replaced is True
    assert not (pinned_dir / filename).exists()
    with open(outside_record, encoding="utf-8") as stream:
        assert json.load(stream) == {"synthetic": "must remain"}


def test_normalize_enabled_coerces_values():
    from approval import write_approval as wa

    # Real bools pass through.
    assert wa._normalize_enabled(True) is True
    assert wa._normalize_enabled(False) is False
    # Truthy strings → True (incl. legacy 'approve').
    assert wa._normalize_enabled("on") is True
    assert wa._normalize_enabled("approve") is True
    assert wa._normalize_enabled("true") is True
    # Everything else → False (gate off is the safe default).
    assert wa._normalize_enabled("off") is False
    assert wa._normalize_enabled("garbage") is False
    assert wa._normalize_enabled(None) is False


# ---------------------------------------------------------------------------
# Memory gate
# ---------------------------------------------------------------------------


def test_memory_gate_off_allows_write(hermes_home):
    # Default (gate off) → write straight through, no staging.
    from tools.memory_tool import memory_tool, MemoryStore
    from approval import write_approval as wa

    store = MemoryStore()
    store.load_from_disk()
    r = json.loads(memory_tool("add", "user", "save me", store=store))
    assert r["success"] is True
    assert r["entry_count"] == 1
    assert wa.pending_count("memory") == 0


def test_cli_memory_approve_without_live_agent_uses_fresh_store(hermes_home, capsys):
    """#46783: ``/memory approve`` from a context with no live agent (e.g. the
    Desktop GUI) passed ``memory_store=None`` into the shared handler, which
    returned "memory store unavailable" and applied nothing. The CLI handler must
    fall back to a freshly loaded on-disk store, like the gateway path does."""
    import json
    from tools.memory_tool import memory_tool, MemoryStore
    from approval import write_approval as wa
    from hermes_cli.cli_commands_mixin import CLICommandsMixin

    _set_approval("memory", True)
    staging = MemoryStore()
    staging.load_from_disk()
    r = json.loads(
        memory_tool("add", "memory", "remember the launch date", store=staging)
    )
    assert r.get("pending_id"), r
    assert wa.pending_count("memory") == 1

    # Bare CLI handler with no live agent → store resolves to None pre-fix.
    handler = CLICommandsMixin.__new__(CLICommandsMixin)
    handler.agent = None
    handler._handle_memory_command("/memory approve all")

    out = capsys.readouterr().out
    assert "memory store unavailable" not in out, out
    assert "Approved 1" in out, out
    assert wa.pending_count("memory") == 0
    # The approved write landed in a freshly loaded on-disk store (MEMORY.md).
    reloaded = MemoryStore()
    reloaded.load_from_disk()
    assert any("remember the launch date" in e for e in reloaded.memory_entries)


def test_load_on_disk_store_honors_configured_limits_and_permissions(
    hermes_home, monkeypatch
):
    """Fresh approval stores must match the live agent's limits and target gates."""
    from tools.memory_tool import MemoryStore, load_on_disk_store

    # Config override path: helper picks up configured limits and store flags.
    monkeypatch.setattr(
        "hermes_cli.config.load_config",
        lambda: {
            "memory": {
                "memory_char_limit": 999,
                "user_char_limit": 444,
                "memory_enabled": False,
                "user_profile_enabled": True,
            }
        },
    )
    store = load_on_disk_store()
    assert store.memory_char_limit == 999
    assert store.user_char_limit == 444
    assert store.memory_enabled is False
    assert store.user_profile_enabled is True

    # Failure path: config raises → defaults, never blows up.
    def _boom():
        raise RuntimeError("no config")

    monkeypatch.setattr("hermes_cli.config.load_config", _boom)
    fallback = load_on_disk_store()
    defaults = MemoryStore()
    assert fallback.memory_char_limit == defaults.memory_char_limit
    assert fallback.user_char_limit == defaults.user_char_limit
    assert fallback.memory_enabled is True
    assert fallback.user_profile_enabled is True


# ---------------------------------------------------------------------------
# Shared command handler
# ---------------------------------------------------------------------------


def test_handle_approve_all(hermes_home):
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from tools.memory_tool import MemoryStore
    from approval import write_approval as wa

    store = MemoryStore()
    store.load_from_disk()
    wa.stage_write(
        "memory",
        {"action": "add", "target": "user", "content": "a"},
        summary="a",
        origin="foreground",
    )
    wa.stage_write(
        "memory",
        {"action": "add", "target": "user", "content": "b"},
        summary="b",
        origin="foreground",
    )
    out = handle_pending_subcommand(wa.MEMORY, ["approve", "all"], memory_store=store)
    assert "Approved 2" in out
    assert wa.pending_count("memory") == 0
    assert len(store.user_entries) == 2


def test_approved_sqlite_sync_callback_runs_inside_canonical_file_lock(
    hermes_home, monkeypatch
):
    from tools.memory_tool import MemoryStore
    from tools.memory_tool_store import approved_sqlite_memory_sync

    store = MemoryStore()
    store.load_from_disk()
    events = []
    locked = False
    original_lock = store._file_lock
    original_write = store._write_file

    class LockProbe:
        def __enter__(self):
            nonlocal locked
            self.context = original_lock(store._path_for("memory"))
            self.context.__enter__()
            locked = True
            return self

        def __exit__(self, *exc):
            nonlocal locked
            locked = False
            return self.context.__exit__(*exc)

    monkeypatch.setattr(store, "_file_lock", lambda _path: LockProbe())

    def write(path, entries):
        events.append(("write", locked))
        return original_write(path, entries)

    monkeypatch.setattr(store, "_write_file", write)

    def callback(phase, target, before, after, _result):
        events.append((phase, target, tuple(before), tuple(after), locked))

    with approved_sqlite_memory_sync(callback):
        result = store.add("memory", "synthetic locked mutation")

    assert result["success"] is True
    assert [event[0] for event in events] == ["prepare", "write", "finalize"]
    assert all(event[-1] is True for event in events)


def _stage_pinned_sqlite_patch(
    hermes_home, tmp_path, entry="Synthetic likes cobalt tea", flat=False
):
    from approval import write_approval as wa
    from agent.zaur_memory_store import ZaurMemoryStore
    from plugins.memory.zaur_sqlite import derive_memory_scope
    from plugins.memory.zaur_sqlite.approval_bridge import build_approved_add_mirror
    from tools.memory_tool import MemoryStore

    state_home = tmp_path / "zaur-state"
    state_home.mkdir()
    canonical = MemoryStore()
    canonical.load_from_disk()
    assert canonical.add("user", entry)["success"]
    scope = derive_memory_scope(
        hermes_home=hermes_home, agent_identity="zaur-primary:cli", platform="cli"
    )
    assert scope
    sqlite = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    memory_id = sqlite.put(
        scope=scope, category="profile", content=entry, provenance="synthetic-test"
    )
    payload = {
        "action": "batch",
        "target": "user",
        "operations": [
            {
                "action": "patch",
                "old_text": "cobalt",
                "content": "mint",
                "matched_entry": entry,
            }
        ],
    }
    if flat:
        payload = {
            "action": "patch",
            "target": "user",
            "old_text": "cobalt",
            "content": "mint",
            "matched_entry": entry,
        }
    record = wa.stage_write(
        wa.MEMORY,
        payload,
        summary="synthetic patch",
        origin="foreground",
    )
    mirror = build_approved_add_mirror(
        state_home=str(state_home),
        hermes_home=hermes_home,
        agent_identity="zaur-primary:cli",
        platform="cli",
        user_id=None,
    )
    return canonical, sqlite, memory_id, scope, record, mirror


def test_approved_sqlite_flat_patch_commits_both_stores_under_lock(
    hermes_home, tmp_path
):
    from approval import write_approval as wa
    from agent.zaur_memory_store import ZaurMemoryStore
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )

    canonical, sqlite, memory_id, scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path, flat=True
    )
    output = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=pending_record_digest(record),
        on_approved_memory_write=mirror,
    )
    assert "Approved 1" in output
    assert canonical.user_entries == ["Synthetic likes mint tea"]
    reopened = ZaurMemoryStore.open_read_only_for_state_home(
        sqlite.database.parent.parent
    )
    assert (
        reopened.get(scope=scope, memory_id=memory_id).content
        == "Synthetic likes mint tea"
    )


def test_approved_sqlite_single_patch_commits_both_stores_under_lock(
    hermes_home, tmp_path
):
    from approval import write_approval as wa
    from agent.zaur_memory_store import ZaurMemoryStore
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )

    canonical, sqlite, memory_id, scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path
    )
    digest = pending_record_digest(record)
    output = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 1" in output
    assert wa.get_pending(wa.MEMORY, record["id"]) is None
    assert canonical.user_entries == ["Synthetic likes mint tea"]
    reopened = ZaurMemoryStore.open_read_only_for_state_home(
        sqlite.database.parent.parent
    )
    assert (
        reopened.get(scope=scope, memory_id=memory_id).content
        == "Synthetic likes mint tea"
    )
    with reopened._connect() as db:
        journal = db.execute(
            "SELECT state, before_content, after_content, after_content_sha256 FROM approved_mutations WHERE approval_id=?",
            (record["id"],),
        ).fetchone()
    # Once the native pending record is confirmed absent, completed journals are
    # pruned at the same admin boundary. Redaction itself is covered at store level.
    assert journal is None


def test_approved_sqlite_patch_collision_fails_before_hermes_write(
    hermes_home, tmp_path
):
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from tools.memory_tool import MemoryStore

    canonical, sqlite, memory_id, scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path
    )
    conflicting_id = sqlite.put(
        scope=scope,
        category="profile",
        content="Synthetic likes mint tea",
        provenance="test",
    )
    result = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=pending_record_digest(record),
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in result
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    restarted = MemoryStore()
    restarted.load_from_disk()
    assert restarted.user_entries == ["Synthetic likes cobalt tea"]
    assert (
        sqlite.get(scope=scope, memory_id=memory_id).content
        == "Synthetic likes cobalt tea"
    )
    assert (
        sqlite.get(scope=scope, memory_id=conflicting_id).content
        == "Synthetic likes mint tea"
    )
    with sqlite._connect() as db:
        assert db.execute("SELECT COUNT(*) FROM approved_mutations").fetchone()[0] == 0


def test_approved_sqlite_patch_recovers_when_finalize_fails_after_canonical_write(
    hermes_home, tmp_path, monkeypatch
):
    from approval import write_approval as wa
    from agent.zaur_memory_store import ZaurMemoryStore
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from plugins.memory.zaur_sqlite.approval_bridge import build_approved_add_mirror

    canonical, sqlite, memory_id, scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path
    )
    digest = pending_record_digest(record)
    original = ZaurMemoryStore.apply_approved_mutation
    failed = False

    def fail_before_sqlite_commit(self, **kwargs):
        nonlocal failed
        if not failed:
            failed = True
            raise OSError("synthetic interruption after canonical write")
        return original(self, **kwargs)

    monkeypatch.setattr(
        ZaurMemoryStore, "apply_approved_mutation", fail_before_sqlite_commit
    )
    first = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in first
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    assert canonical.user_entries == ["Synthetic likes mint tea"]
    from tools.memory_tool import MemoryStore

    restarted_canonical = MemoryStore()
    restarted_canonical.load_from_disk()
    second = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=restarted_canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=build_approved_add_mirror(
            state_home=str(sqlite.database.parent.parent),
            hermes_home=hermes_home,
            agent_identity="zaur-primary:cli",
            platform="cli",
            user_id=None,
        ),
    )
    assert "Approved 1" in second
    assert wa.get_pending(wa.MEMORY, record["id"]) is None
    reopened = ZaurMemoryStore.open_read_only_for_state_home(
        sqlite.database.parent.parent
    )
    assert (
        reopened.get(scope=scope, memory_id=memory_id).content
        == "Synthetic likes mint tea"
    )


def test_approved_sqlite_patch_journal_prepare_failure_does_not_write_hermes(
    hermes_home, tmp_path, monkeypatch
):
    from approval import write_approval as wa
    from agent.zaur_memory_store import ZaurMemoryStore
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from plugins.memory.zaur_sqlite.approval_bridge import build_approved_add_mirror

    canonical, sqlite, _memory_id, _scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path
    )
    digest = pending_record_digest(record)
    original = ZaurMemoryStore.prepare_approved_mutation

    def fail_prepare(self, **kwargs):
        raise OSError("synthetic journal preparation failure")

    monkeypatch.setattr(ZaurMemoryStore, "prepare_approved_mutation", fail_prepare)
    result = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in result
    assert canonical.user_entries == ["Synthetic likes cobalt tea"]
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    monkeypatch.setattr(ZaurMemoryStore, "prepare_approved_mutation", original)
    retry = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=build_approved_add_mirror(
            state_home=str(sqlite.database.parent.parent),
            hermes_home=hermes_home,
            agent_identity="zaur-primary:cli",
            platform="cli",
            user_id=None,
        ),
    )
    assert "Approved 1" in retry


def test_approved_sqlite_patch_write_failure_retries_from_exact_preimage(
    hermes_home, tmp_path, monkeypatch
):
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )

    canonical, _sqlite, _memory_id, _scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path
    )
    digest = pending_record_digest(record)
    original = canonical._write_file
    failed = False

    def fail_once(path, entries):
        nonlocal failed
        if not failed:
            failed = True
            raise OSError("synthetic canonical write failure")
        return original(path, entries)

    monkeypatch.setattr(canonical, "_write_file", fail_once)
    first = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in first
    assert canonical.user_entries == ["Synthetic likes cobalt tea"]
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    second = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 1" in second
    assert canonical.user_entries == ["Synthetic likes mint tea"]


def test_approved_sqlite_patch_retains_pending_on_ambiguous_snapshot(
    hermes_home, tmp_path, monkeypatch
):
    from approval import write_approval as wa
    from agent.zaur_memory_store import ZaurMemoryStore
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )

    canonical, sqlite, memory_id, scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path
    )
    digest = pending_record_digest(record)
    original = ZaurMemoryStore.apply_approved_mutation
    failed = False

    def fail_before_sqlite_commit(self, **kwargs):
        nonlocal failed
        if not failed:
            failed = True
            raise OSError("synthetic interruption after canonical write")
        return original(self, **kwargs)

    monkeypatch.setattr(
        ZaurMemoryStore, "apply_approved_mutation", fail_before_sqlite_commit
    )
    first = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in first
    assert canonical.user_entries == ["Synthetic likes mint tea"]
    assert canonical.add("user", "Unrelated synthetic concurrent change")["success"]
    second = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in second
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    reopened = ZaurMemoryStore.open_read_only_for_state_home(
        sqlite.database.parent.parent
    )
    assert (
        reopened.get(scope=scope, memory_id=memory_id).content
        == "Synthetic likes cobalt tea"
    )


def test_approved_sqlite_patch_reconciles_pending_after_sqlite_commit(
    hermes_home, tmp_path, monkeypatch
):
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )

    canonical, _sqlite, _memory_id, _scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path
    )
    digest = pending_record_digest(record)
    original = wa.discard_pending
    failed = False

    def retain_once(subsystem, pending_id):
        nonlocal failed
        if not failed:
            failed = True
            return False
        return original(subsystem, pending_id)

    monkeypatch.setattr(wa, "discard_pending", retain_once)
    first = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in first
    assert "cleanup did not confirm" in first
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    second = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 1" in second
    assert wa.get_pending(wa.MEMORY, record["id"]) is None
    with _sqlite._connect() as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM approved_mutations WHERE state='applied'"
            ).fetchone()[0]
            == 0
        )
    handle_pending_subcommand(wa.MEMORY, ["pending"], on_approved_memory_write=mirror)
    with _sqlite._connect() as db:
        assert db.execute("SELECT COUNT(*) FROM approved_mutations").fetchone()[0] == 0


def test_recovery_keeps_pending_if_applied_sqlite_postimage_changed(
    hermes_home, tmp_path, monkeypatch
):
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )

    canonical, sqlite, memory_id, scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path
    )
    digest = pending_record_digest(record)
    original_discard = wa.discard_pending
    retain_once = True

    def retain(subsystem, pending_id):
        nonlocal retain_once
        if retain_once:
            retain_once = False
            return False
        return original_discard(subsystem, pending_id)

    monkeypatch.setattr(wa, "discard_pending", retain)
    first = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "cleanup did not confirm" in first
    assert sqlite.delete(scope=scope, memory_id=memory_id)
    retry = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in retry
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None


@pytest.mark.parametrize("destructive_action", ["patch", "remove"])
def test_approved_add_mirror_serializes_with_destructive_preflight(
    hermes_home, tmp_path, monkeypatch, destructive_action
):
    import threading

    from approval import write_approval as wa
    from agent.zaur_memory_store import ZaurMemoryStore
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from plugins.memory.zaur_sqlite import derive_memory_scope
    from plugins.memory.zaur_sqlite.approval_bridge import build_approved_add_mirror
    from tools.memory_tool import MemoryStore

    state_home = tmp_path / "zaur-state"
    state_home.mkdir()
    canonical = MemoryStore()
    canonical.load_from_disk()
    before = "Synthetic prefers cobalt tea"
    assert canonical.add("user", before)["success"]
    scope = derive_memory_scope(
        hermes_home=hermes_home, agent_identity="zaur-primary:cli", platform="cli"
    )
    assert scope
    sqlite = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    sqlite.put(scope=scope, category="profile", content=before, provenance="test")
    destructive_operation = {
        "action": destructive_action,
        "old_text": "cobalt",
        "matched_entry": before,
    }
    if destructive_action == "patch":
        destructive_operation["content"] = "mint"
    destructive_record = wa.stage_write(
        wa.MEMORY,
        {"action": "batch", "target": "user", "operations": [destructive_operation]},
        summary=f"synthetic {destructive_action}",
        origin="foreground",
    )
    add_record = wa.stage_write(
        wa.MEMORY,
        {"action": "add", "target": "user", "content": "Synthetic meeting is Tuesday"},
        summary="synthetic add",
        origin="foreground",
    )
    mirror = build_approved_add_mirror(
        state_home=str(state_home),
        hermes_home=hermes_home,
        agent_identity="zaur-primary:cli",
        platform="cli",
        user_id=None,
    )
    add_finalize_entered = threading.Event()
    release_add_finalize = threading.Event()
    destructive_started = threading.Event()
    destructive_finished = threading.Event()
    original_put_many = ZaurMemoryStore.put_many

    def pause_add_mirror(self, **kwargs):
        if any(
            metadata.get("approval_id") == add_record["id"]
            for _content, metadata in kwargs["items"]
        ):
            add_finalize_entered.set()
            assert release_add_finalize.wait(timeout=5)
        return original_put_many(self, **kwargs)

    monkeypatch.setattr(ZaurMemoryStore, "put_many", pause_add_mirror)
    outputs = {}

    def approve_add():
        outputs["add"] = handle_pending_subcommand(
            wa.MEMORY,
            ["approve", add_record["id"]],
            memory_store=canonical,
            expected_pending_digest=pending_record_digest(add_record),
            on_approved_memory_write=mirror,
        )

    def approve_destructive():
        destructive_started.set()
        outputs["destructive"] = handle_pending_subcommand(
            wa.MEMORY,
            ["approve", destructive_record["id"]],
            memory_store=canonical,
            expected_pending_digest=pending_record_digest(destructive_record),
            on_approved_memory_write=mirror,
        )
        destructive_finished.set()

    add_thread = threading.Thread(target=approve_add, daemon=True)
    destructive_thread = threading.Thread(target=approve_destructive, daemon=True)
    add_thread.start()
    try:
        assert add_finalize_entered.wait(timeout=5)
        destructive_thread.start()
        assert destructive_started.wait(timeout=5)
        assert not destructive_finished.wait(timeout=0.1)
    finally:
        release_add_finalize.set()
    add_thread.join(timeout=5)
    destructive_thread.join(timeout=5)
    assert not add_thread.is_alive() and not destructive_thread.is_alive()
    assert "Approved 1" in outputs["add"]
    assert "Approved 1" in outputs["destructive"]
    assert wa.get_pending(wa.MEMORY, add_record["id"]) is None
    assert wa.get_pending(wa.MEMORY, destructive_record["id"]) is None
    expected_canonical = (
        ["Synthetic prefers mint tea", "Synthetic meeting is Tuesday"]
        if destructive_action == "patch"
        else ["Synthetic meeting is Tuesday"]
    )
    assert canonical.user_entries == expected_canonical
    with sqlite._connect() as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM memories WHERE scope=? AND content=?",
                (scope, "Synthetic meeting is Tuesday"),
            ).fetchone()[0]
            == 1
        )


@pytest.mark.parametrize("canonical_state", ["preimage", "diverged"])
def test_reject_clears_prepared_journal_only_for_exact_canonical_preimage(
    hermes_home, tmp_path, monkeypatch, canonical_state
):
    from approval import write_approval as wa
    from agent.zaur_memory_store import ZaurMemoryStore
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )

    canonical, sqlite, _memory_id, _scope, record, mirror = _stage_pinned_sqlite_patch(
        hermes_home, tmp_path
    )
    original_write = canonical._write_file
    failed = False

    def fail_before_canonical_write(path, entries):
        nonlocal failed
        if not failed:
            failed = True
            raise OSError("synthetic interruption after journal prepare")
        return original_write(path, entries)

    monkeypatch.setattr(canonical, "_write_file", fail_before_canonical_write)
    approval_digest = pending_record_digest(record)
    failed_approval = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=approval_digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in failed_approval
    with sqlite._connect() as db:
        prepared = db.execute(
            "SELECT state, before_content, after_content FROM approved_mutations WHERE approval_id=?",
            (record["id"],),
        ).fetchone()
    assert prepared["state"] == "prepared"
    assert prepared["before_content"] == "Synthetic likes cobalt tea"
    assert prepared["after_content"] == "Synthetic likes mint tea"

    if canonical_state == "diverged":
        assert canonical.add("user", "Unrelated synthetic concurrent entry")["success"]
    rejected = handle_pending_subcommand(
        wa.MEMORY,
        ["reject", record["id"]],
        memory_store=canonical,
        on_approved_memory_write=mirror,
    )
    assert "Rejected 1" in rejected or "Rejected pending memory write" in rejected
    assert wa.get_pending(wa.MEMORY, record["id"]) is None
    assert canonical.user_entries[0] == "Synthetic likes cobalt tea"
    with sqlite._connect() as db:
        remaining = db.execute(
            "SELECT state, before_content, after_content FROM approved_mutations WHERE approval_id=?",
            (record["id"],),
        ).fetchone()
    if canonical_state == "preimage":
        assert remaining is None
    else:
        assert remaining is not None
        assert remaining["state"] == "prepared"
        assert remaining["before_content"] == "Synthetic likes cobalt tea"
        assert remaining["after_content"] == "Synthetic likes mint tea"


def _stage_approved_add_batch(hermes_home, tmp_path):
    from approval import write_approval as wa
    from plugins.memory.zaur_sqlite.approval_bridge import build_approved_add_mirror
    from tools.memory_tool import MemoryStore

    state_home = tmp_path / "zaur-state"
    state_home.mkdir()
    canonical = MemoryStore()
    canonical.load_from_disk()
    contents = ["Synthetic batch memory one", "Synthetic batch memory two"]
    record = wa.stage_write(
        wa.MEMORY,
        {
            "action": "batch",
            "target": "user",
            "operations": [
                {"action": "add", "content": content} for content in contents
            ],
        },
        summary="synthetic approved add batch",
        origin="foreground",
    )
    mirror = build_approved_add_mirror(
        state_home=str(state_home),
        hermes_home=hermes_home,
        agent_identity="zaur-primary:cli",
        platform="cli",
        user_id=None,
    )
    return canonical, state_home, contents, record, mirror


def test_approved_add_batch_preflights_scope_limit_before_canonical_write(
    hermes_home, tmp_path, monkeypatch
):
    from approval import write_approval as wa
    import agent.zaur_memory_store as memory_module
    from agent.zaur_memory_store import ZaurMemoryStore
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )

    canonical, state_home, contents, record, mirror = _stage_approved_add_batch(
        hermes_home, tmp_path
    )
    scope = mirror.scope
    sqlite = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    metadata = {"approval_id": record["id"], "operation": 1}
    first_bytes = len(contents[0].encode("utf-8")) + len(
        sqlite._serialize_metadata(metadata).encode("utf-8")
    )
    monkeypatch.setattr(memory_module, "_MAX_SCOPE_BYTES", first_bytes)
    result = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=pending_record_digest(record),
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in result
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    assert canonical.user_entries == []
    with sqlite._connect() as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM memories WHERE scope=?", (scope,)
            ).fetchone()[0]
            == 0
        )


def test_approved_add_batch_second_sqlite_insert_failure_has_no_partial_mirror(
    hermes_home, tmp_path
):
    from approval import write_approval as wa
    from agent.zaur_memory_store import ZaurMemoryStore
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )

    canonical, state_home, contents, record, mirror = _stage_approved_add_batch(
        hermes_home, tmp_path
    )
    sqlite = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    with sqlite._connect() as db:
        db.execute(
            """CREATE TRIGGER reject_second_approved_add BEFORE INSERT ON memories
               WHEN new.content='Synthetic batch memory two'
               BEGIN SELECT RAISE(ABORT, 'synthetic second insertion failure'); END"""
        )
    digest = pending_record_digest(record)
    first = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 0" in first
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    assert canonical.user_entries == contents
    with sqlite._connect() as db:
        assert db.execute("SELECT COUNT(*) FROM memories").fetchone()[0] == 0

    with sqlite._connect() as db:
        db.execute("DROP TRIGGER reject_second_approved_add")
    retry = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=canonical,
        expected_pending_digest=digest,
        on_approved_memory_write=mirror,
    )
    assert "Approved 1" in retry
    assert wa.get_pending(wa.MEMORY, record["id"]) is None
    with sqlite._connect() as db:
        assert db.execute("SELECT COUNT(*) FROM memories").fetchone()[0] == 2


def test_reviewed_memory_approval_rejects_changed_pending_record(
    hermes_home, monkeypatch
):
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from tools.memory_tool import MemoryStore

    record = wa.stage_write(
        wa.MEMORY,
        {"action": "add", "target": "memory", "content": "synthetic original"},
        summary="synthetic review",
        origin="foreground",
    )
    expected = pending_record_digest(record)
    original_get = wa.get_pending

    def changed_get(subsystem, pending_id):
        current = original_get(subsystem, pending_id)
        if current is None:
            return None
        current["payload"]["content"] = "synthetic changed after preview"
        return current

    monkeypatch.setattr(wa, "get_pending", changed_get)
    store = MemoryStore()
    store.load_from_disk()
    result = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=store,
        expected_pending_digest=expected,
    )
    assert result == "Pending memory write changed after preview; review it again."
    assert original_get(wa.MEMORY, record["id"]) is not None
    assert store.memory_entries == []


def test_reviewed_memory_approval_applies_only_the_record_matching_digest(hermes_home):
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from tools.memory_tool import MemoryStore

    record = wa.stage_write(
        wa.MEMORY,
        {"action": "add", "target": "memory", "content": "synthetic approved fact"},
        summary="synthetic approval",
        origin="foreground",
    )
    store = MemoryStore()
    store.load_from_disk()
    result = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=store,
        expected_pending_digest=pending_record_digest(record),
    )
    assert "Approved 1 memory write" in result
    assert wa.get_pending(wa.MEMORY, record["id"]) is None
    reloaded = MemoryStore()
    reloaded.load_from_disk()
    assert any("synthetic approved fact" in item for item in reloaded.memory_entries)


def test_sqlite_mirror_refuses_memory_approval_without_preview_digest(hermes_home):
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from tools.memory_tool import MemoryStore

    record = wa.stage_write(
        wa.MEMORY,
        {"action": "add", "target": "memory", "content": "synthetic gated fact"},
        summary="synthetic gated review",
        origin="foreground",
    )
    store = MemoryStore()
    store.load_from_disk()
    callback = lambda *_args: pytest.fail("SQLite mirror ran without a review digest")
    result = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=store,
        on_approved_memory_write=callback,
    )
    assert result == "ZAUR memory sync requires the digest from an operator preview."
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    assert store.memory_entries == []


def test_explicit_hermes_approval_mirrors_add_to_trusted_sqlite_scope(
    hermes_home, tmp_path, monkeypatch
):
    """Only the slash-approval callback writes; scope comes from authenticated runtime identity."""
    from types import SimpleNamespace

    from approval import write_approval as wa
    from agent.agent_init_memory_provider import _memory_provider_init_kwargs
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from hermes_cli.profiles import get_active_profile_name
    from plugins.memory.zaur_sqlite import ZaurSQLiteMemoryProvider, derive_memory_scope
    from plugins.memory.zaur_sqlite import approval_bridge
    from agent.zaur_memory_store import ZaurMemoryStore
    from tools.memory_tool import MemoryStore

    state_home = tmp_path / "zaur-state"
    state_home.mkdir()
    monkeypatch.setenv("ZAUR_TEST_MEMORY_PROFILE", "sqlite-approved")
    monkeypatch.setenv("ZAUR_MEMORY_APPROVAL_SYNC", "1")
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.setattr(approval_bridge, "APPROVED_STATE_HOME", str(state_home))
    native_store = MemoryStore()
    native_store.load_from_disk()
    # Match the runtime callers: both the approved-write bridge and provider kwargs
    # derive the identity from Hermes' active profile for the current HERMES_HOME.
    agent_identity = get_active_profile_name()
    agent_kwargs = _memory_provider_init_kwargs(
        SimpleNamespace(
            session_id="synthetic-session",
            _session_db=None,
            _parent_session_id=None,
            session_cwd=None,
            _emit_warning=lambda _message: None,
            _emit_status=lambda _message: None,
            **{
                f"_{name}": None
                for name in (
                    "user_id",
                    "user_id_alt",
                    "user_name",
                    "chat_id",
                    "chat_name",
                    "chat_type",
                    "thread_id",
                    "gateway_session_key",
                )
            },
        ),
        "cli",
    )
    assert agent_kwargs["agent_identity"] == agent_identity
    record = wa.stage_write(
        wa.MEMORY,
        {
            "action": "add",
            "target": "user",
            "content": "Synthetic user likes cobalt tea",
        },
        summary="synthetic preference",
        origin="foreground",
    )
    mirror = approval_bridge.build_runtime_approved_add_mirror(
        platform=agent_kwargs["platform"], user_id=agent_kwargs.get("user_id")
    )

    out = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=native_store,
        expected_pending_digest=pending_record_digest(record),
        on_approved_memory_write=mirror,
    )

    assert "Approved 1" in out
    scope = derive_memory_scope(
        hermes_home=hermes_home,
        agent_identity=agent_kwargs["agent_identity"],
        platform=agent_kwargs["platform"],
        user_id=agent_kwargs.get("user_id"),
    )
    assert scope and scope.startswith("identity:")
    reopened = ZaurMemoryStore.open_read_only_for_state_home(state_home)
    matches = reopened.search(scope=scope, query="cobalt tea")
    assert len(matches) == 1
    assert matches[0].content == "Synthetic user likes cobalt tea"
    assert matches[0].category == "profile"
    assert matches[0].metadata["approval_id"] == record["id"]
    assert wa.get_pending(wa.MEMORY, record["id"]) is None
    provider = ZaurSQLiteMemoryProvider()
    provider.initialize(
        state_home=str(state_home),
        **agent_kwargs,
    )
    recalled = provider.prefetch("prefers cobalt tea", session_id="second-session")
    assert "Synthetic user likes cobalt tea" in recalled
    provider.shutdown()


def test_local_cli_memory_approve_mirrors_only_after_native_approval(
    hermes_home, tmp_path, monkeypatch, capsys
):
    """The real local CLI command mirrors after Hermes approval in the explicit test profile."""
    from approval import write_approval as wa
    from hermes_cli.cli_commands_mixin import CLICommandsMixin
    from hermes_cli.profiles import get_active_profile_name
    from hermes_cli.write_approval_commands import pending_record_digest
    from plugins.memory.zaur_sqlite import derive_memory_scope, approval_bridge
    from agent.zaur_memory_store import ZaurMemoryStore
    from tools.memory_tool import MemoryStore, memory_tool

    state_home = tmp_path / "zaur-cli-state"
    state_home.mkdir()
    monkeypatch.setenv("ZAUR_TEST_MEMORY_PROFILE", "sqlite-approved")
    monkeypatch.setenv("ZAUR_MEMORY_APPROVAL_SYNC", "1")
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.setattr(approval_bridge, "APPROVED_STATE_HOME", str(state_home))
    _set_approval("memory", True)
    staging = MemoryStore()
    staging.load_from_disk()
    staged = json.loads(
        memory_tool(
            "add", "user", "Synthetic CLI operator prefers mint tea", store=staging
        )
    )
    assert staged.get("pending_id")

    handler = CLICommandsMixin.__new__(CLICommandsMixin)
    handler.agent = None
    pending = wa.get_pending(wa.MEMORY, staged["pending_id"])
    assert pending is not None
    digest = pending_record_digest(pending)
    handler._handle_memory_command(f"/memory approve {staged['pending_id']}")
    assert "preview-sha256" in capsys.readouterr().out
    assert wa.get_pending(wa.MEMORY, staged["pending_id"]) is not None
    handler._handle_memory_command(f"/memory approve {staged['pending_id']} {digest}")

    assert "Approved 1" in capsys.readouterr().out
    assert wa.get_pending(wa.MEMORY, staged["pending_id"]) is None
    scope = derive_memory_scope(
        hermes_home=hermes_home,
        agent_identity=get_active_profile_name(),
        platform="cli",
    )
    assert scope
    store = ZaurMemoryStore.open_read_only_for_state_home(state_home)
    rows = store.search(scope=scope, query="mint tea")
    assert [row.content for row in rows] == ["Synthetic CLI operator prefers mint tea"]


def test_approved_sqlite_mirror_retry_is_idempotent_after_partial_failure(
    hermes_home, tmp_path
):
    """A failed callback retains approval; retry replays Hermes add and deduplicates SQLite."""
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from plugins.memory.zaur_sqlite.approval_bridge import build_approved_add_mirror
    from plugins.memory.zaur_sqlite import derive_memory_scope
    from agent.zaur_memory_store import ZaurMemoryStore
    from tools.memory_tool import MemoryStore

    state_home = tmp_path / "zaur-state"
    state_home.mkdir()
    native_store = MemoryStore()
    native_store.load_from_disk()
    record = wa.stage_write(
        wa.MEMORY,
        {
            "action": "add",
            "target": "memory",
            "content": "Synthetic meeting is on Tuesday",
        },
        summary="synthetic meeting",
        origin="foreground",
    )
    mirror = build_approved_add_mirror(
        state_home=str(state_home),
        hermes_home=hermes_home,
        agent_identity="zaur-primary:cli",
        platform="cli",
        user_id=None,
    )
    calls = 0

    def fail_once_after_commit(approved_record, result):
        nonlocal calls
        calls += 1
        mirror(approved_record, result)
        if calls == 1:
            raise OSError("synthetic failure after mirror commit")

    first = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=native_store,
        expected_pending_digest=pending_record_digest(record),
        on_approved_memory_write=fail_once_after_commit,
    )
    assert "sync failed" in first
    assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    assert native_store.memory_entries == ["Synthetic meeting is on Tuesday"]

    second = handle_pending_subcommand(
        wa.MEMORY,
        ["approve", record["id"]],
        memory_store=native_store,
        expected_pending_digest=pending_record_digest(record),
        on_approved_memory_write=fail_once_after_commit,
    )
    assert "Approved 1" in second
    assert wa.get_pending(wa.MEMORY, record["id"]) is None
    scope = derive_memory_scope(
        hermes_home=hermes_home,
        agent_identity="zaur-primary:cli",
        platform="cli",
    )
    assert scope
    reopened = ZaurMemoryStore.open_read_only_for_state_home(state_home)
    with reopened._connect() as db:
        rows = db.execute(
            "SELECT scope, category, content FROM memories WHERE scope=?", (scope,)
        ).fetchall()
    assert len(rows) == 1
    assert rows[0]["content"] == "Synthetic meeting is on Tuesday"


def test_sqlite_bridge_rejects_non_add_and_model_scope_before_native_apply(hermes_home):
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import (
        handle_pending_subcommand,
        pending_record_digest,
    )
    from tools.memory_tool import MemoryStore

    store = MemoryStore()
    store.load_from_disk()
    unsupported = wa.stage_write(
        wa.MEMORY,
        {
            "action": "add",
            "target": "user",
            "content": "bad scope",
            "scope": "model-chosen",
        },
        summary="invalid scope",
        origin="foreground",
    )
    edits = wa.stage_write(
        wa.MEMORY,
        {
            "action": "batch",
            "target": "user",
            "operations": [
                {"action": "add", "content": "first"},
                {"action": "remove", "old_text": "prior"},
            ],
        },
        summary="mixed operations",
        origin="foreground",
    )
    callback = lambda *_: pytest.fail("unsupported write reached SQLite callback")

    for record in (unsupported, edits):
        out = handle_pending_subcommand(
            wa.MEMORY,
            ["approve", record["id"]],
            memory_store=store,
            expected_pending_digest=pending_record_digest(record),
            on_approved_memory_write=callback,
        )
        assert "Approved 0" in out
        assert "accepts adds" in out
        assert wa.get_pending(wa.MEMORY, record["id"]) is not None
    assert store.user_entries == []


def test_approval_without_operator_sqlite_profile_does_not_create_sqlite_store(
    hermes_home, tmp_path
):
    from approval import write_approval as wa
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from tools.memory_tool import MemoryStore

    state_home = tmp_path / "zaur-state"
    state_home.mkdir()
    store = MemoryStore()
    store.load_from_disk()
    record = wa.stage_write(
        wa.MEMORY,
        {"action": "add", "target": "memory", "content": "Synthetic ordinary approval"},
        summary="ordinary approved write",
        origin="foreground",
    )
    out = handle_pending_subcommand(
        wa.MEMORY, ["approve", record["id"]], memory_store=store
    )
    assert "Approved 1" in out
    assert not (state_home / "memory" / "structured.sqlite3").exists()


def test_handle_approve_surfaces_overwritten_entry(hermes_home):
    """#117952: on the /memory approve surface a partial-entry replace must show the
    approver the FULL entry it overwrote — the store's replaced_entries field used to be
    dropped by _apply_one, so the incident path stayed silent."""
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from tools.memory_tool import MemoryStore
    from approval import write_approval as wa

    store = MemoryStore()
    store.load_from_disk()
    entry = "RULE A: gate merges. RULE B: ci per HEAD. RULE C: never squash."
    store.add("memory", entry)
    wa.stage_write(
        "memory",
        {
            "action": "batch",
            "target": "memory",
            "operations": [
                {
                    "action": "replace",
                    "old_text": "RULE B: ci per HEAD.",
                    "content": "RULE B: CI is per-head.",
                    "matched_entry": entry,
                }
            ],
        },
        summary="batch",
        origin="background_review",
    )
    out = handle_pending_subcommand(wa.MEMORY, ["approve", "all"], memory_store=store)
    assert "Approved 1" in out and entry in out
    assert store.memory_entries == ["RULE B: CI is per-head."]


def test_handle_approve_lists_a_patch_as_the_entry_before_the_edit(hermes_home):
    """An approved patch keeps the rest of its entry; the approve output called it an
    overwrite and told the user to re-add text they had deliberately changed."""
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from tools.memory_tool import MemoryStore
    from approval import write_approval as wa

    store = MemoryStore()
    store.load_from_disk()
    entry = "RULE A: gate merges. RULE B: ci per HEAD. RULE C: never squash."
    store.add("memory", entry)
    wa.stage_write(
        "memory",
        {
            "action": "batch",
            "target": "memory",
            "operations": [
                {
                    "action": "patch",
                    "old_text": "ci per HEAD",
                    "content": "CI is per-head",
                    "matched_entry": entry,
                }
            ],
        },
        summary="batch",
        origin="background_review",
    )
    out = handle_pending_subcommand(wa.MEMORY, ["approve", "all"], memory_store=store)
    assert "Patched entry (as it was before the edit):" in out and entry in out
    assert "Overwrote" not in out
    assert store.memory_entries == [
        "RULE A: gate merges. RULE B: CI is per-head. RULE C: never squash."
    ]


_KEPT = "Repo lives in ~/src/app; tests via make test"
_REVIEWED = "Staging DB: pg-staging-2 (old cluster, retiring)"


def _review_stages_remove(shape):
    """Seed memory, then stage a remove the way the unattended background review does."""
    from tools.memory_tool import MemoryStore, memory_tool
    from tools.skill_provenance import (
        reset_current_write_origin,
        reset_review_attended,
        set_current_write_origin,
        set_review_attended,
    )

    store = MemoryStore()
    store.load_from_disk()
    for entry in (_KEPT, _REVIEWED):
        assert store.add("memory", entry)["success"]
    op = {"action": "remove", "old_text": "Staging DB"}
    kwargs = (
        op
        if shape == "single"
        else {"operations": [op, {"action": "add", "content": "Deploys via make ship"}]}
    )
    origin, attended = (
        set_current_write_origin("background_review"),
        set_review_attended(False),
    )
    try:
        staged = json.loads(memory_tool(target="memory", store=store, **kwargs))
    finally:
        reset_review_attended(attended)
        reset_current_write_origin(origin)
    assert staged["staged"] is True, staged
    return store, staged["pending_id"]


@pytest.mark.parametrize("shape", ["single", "batch"])
def test_approve_refuses_staged_remove_whose_entry_changed(hermes_home, shape):
    """Approval re-ran the staged old_text search against the file as it is THEN, so it
    deleted the newer entry the live agent had written in place, which the approver never saw."""
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from tools.memory_tool import load_on_disk_store, memory_tool
    from approval import write_approval as wa

    store, pid = _review_stages_remove(shape)
    newer = "Staging DB: pg-staging-3 (migrated 2026-09-20, creds in vault 'stg')"
    assert json.loads(
        memory_tool(action="patch", old_text=_REVIEWED, content=newer, store=store)
    )["success"]

    out = handle_pending_subcommand(
        wa.MEMORY, ["approve", pid], memory_store=load_on_disk_store()
    )

    assert load_on_disk_store().memory_entries == [_KEPT, newer], out
    assert "changed since it was staged" in out
    assert wa.get_pending(wa.MEMORY, pid) is not None
    # The pending list shows the whole entry the write targets, not just its search string.
    assert _REVIEWED in handle_pending_subcommand(wa.MEMORY, ["pending"])


@pytest.mark.parametrize("shape", ["single", "batch"])
def test_approve_names_the_entry_a_remove_deleted(hermes_home, shape):
    """Approve listed what a replace overwrote but was silent about what a remove deleted."""
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from tools.memory_tool import load_on_disk_store
    from approval import write_approval as wa

    _store, pid = _review_stages_remove(shape)
    out = handle_pending_subcommand(
        wa.MEMORY, ["approve", pid], memory_store=load_on_disk_store()
    )
    assert _REVIEWED not in load_on_disk_store().memory_entries, out
    assert _REVIEWED in out


def test_approve_refuses_unpinned_legacy_remove(hermes_home):
    """A record staged before removes were pinned to their full entry has no verifiable target,
    so approve refuses it (keeping the record) instead of replaying its old_text search."""
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from tools.memory_tool import load_on_disk_store
    from approval import write_approval as wa

    _store, pid = _review_stages_remove("single")
    path = wa._pending_path(wa.MEMORY, pid)
    record = json.loads(path.read_text(encoding="utf-8"))
    record["payload"].pop("matched_entry", None)
    path.write_text(json.dumps(record), encoding="utf-8")
    assert "unpinned legacy target" in handle_pending_subcommand(wa.MEMORY, ["pending"])

    out = handle_pending_subcommand(
        wa.MEMORY, ["approve", pid], memory_store=load_on_disk_store()
    )

    assert "Approved 0" in out and "predates entry pinning" in out, out
    assert _REVIEWED in load_on_disk_store().memory_entries
    assert wa.get_pending(wa.MEMORY, pid) is not None


def test_handle_approval_on(hermes_home):
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from approval import write_approval as wa

    captured = {}
    out = handle_pending_subcommand(
        wa.MEMORY,
        ["approval", "on"],
        set_mode_fn=lambda enabled: captured.update(enabled=enabled),
    )
    assert captured["enabled"] is True
    assert "on" in out


def test_handle_approval_off(hermes_home):
    from hermes_cli.write_approval_commands import handle_pending_subcommand
    from approval import write_approval as wa

    captured = {}
    out = handle_pending_subcommand(
        wa.SKILLS,
        ["approval", "off"],
        set_mode_fn=lambda enabled: captured.update(enabled=enabled),
    )
    assert captured["enabled"] is False
    assert "off" in out


# ---------------------------------------------------------------------------
# Inline (interactive CLI) approval path — regression for the bug where the
# per-thread approval callback was never passed to prompt_dangerous_approval,
# so every gated foreground memory write was silently denied.
# ---------------------------------------------------------------------------


@pytest.fixture
def approval_callback_cleanup():
    yield
    from tools.terminal_tool import set_approval_callback

    set_approval_callback(None)


def test_memory_inline_approve_writes(hermes_home, approval_callback_cleanup):
    from tools.memory_tool import memory_tool, MemoryStore
    from tools.terminal_tool import set_approval_callback
    from approval import write_approval as wa

    _set_approval("memory", True)

    calls = []

    def approve_cb(command, description, **kw):
        calls.append((command, description))
        return "once"

    set_approval_callback(approve_cb)

    store = MemoryStore()
    store.load_from_disk()
    r = json.loads(memory_tool("add", "memory", "approved fact", store=store))
    assert r["success"] is True
    assert r.get("staged") is None  # real write, not staged
    assert store.memory_entries == ["approved fact"]
    assert wa.pending_count("memory") == 0
    # The registered callback must actually be invoked (not the input() path).
    assert len(calls) == 1
    assert "approved fact" in calls[0][0]


def test_memory_inline_deny_blocks(hermes_home, approval_callback_cleanup):
    from tools.memory_tool import memory_tool, MemoryStore
    from tools.terminal_tool import set_approval_callback
    from approval import write_approval as wa

    _set_approval("memory", True)
    set_approval_callback(lambda command, description, **kw: "deny")

    store = MemoryStore()
    store.load_from_disk()
    r = json.loads(memory_tool("add", "memory", "denied fact", store=store))
    assert r["success"] is False
    assert "denied" in r["error"].lower()
    assert store.memory_entries == []
    assert wa.pending_count("memory") == 0  # denied, not staged


@pytest.mark.parametrize("context", ["single_query", "cron", "webhook"])
def test_headless_memory_write_stages_without_inline_prompt(
    hermes_home, approval_callback_cleanup, monkeypatch, context
):
    """`hermes chat -q`, cron and unattended platforms can register the CLI callback but have no human to answer
    it: the write stages at once instead of waiting the approval timeout."""
    from tools.memory_tool import memory_tool, MemoryStore
    from tools.terminal_tool import set_approval_callback
    from approval import write_approval as wa

    _set_approval("memory", True)
    monkeypatch.setenv(
        *{
            "single_query": ("HERMES_SINGLE_QUERY_SESSION", "1"),
            "cron": ("HERMES_CRON_SESSION", "1"),
            "webhook": ("HERMES_SESSION_PLATFORM", "webhook"),
        }[context]
    )

    calls = []

    def approve_if_prompted(*args, **kwargs):
        calls.append((args, kwargs))
        return "once"

    set_approval_callback(approve_if_prompted)
    store = MemoryStore()
    store.load_from_disk()

    r = json.loads(memory_tool("add", "memory", "headless fact", store=store))

    assert calls == []
    assert r["success"] is True
    assert r["staged"] is True
    assert store.memory_entries == []
    assert wa.pending_count("memory") == 1


def test_memory_invalid_params_rejected_before_staging(hermes_home):
    # Param validation must run BEFORE the gate so a broken write is rejected
    # immediately instead of staged and failing at approve time.
    from tools.memory_tool import memory_tool, MemoryStore
    from approval import write_approval as wa

    _set_approval("memory", True)
    store = MemoryStore()
    store.load_from_disk()
    r = json.loads(memory_tool("add", "memory", None, store=store))
    assert r["success"] is False
    assert wa.pending_count("memory") == 0


# ---------------------------------------------------------------------------
# Staged-write review hint is surface-aware (#98330)
# ---------------------------------------------------------------------------


def _stage_one_memory_write():
    from tools.memory_tool import memory_tool, MemoryStore

    store = MemoryStore()
    store.load_from_disk()
    r = json.loads(memory_tool("add", "memory", "surface hint fact", store=store))
    assert r.get("staged") is True, r
    return r


def test_staged_hint_names_the_review_command_on_slash_surfaces(hermes_home):
    from approval import write_approval as wa

    _set_approval("memory", True)
    r = _stage_one_memory_write()
    # No headless markers bound (plain foreground turn) → the slash hint stands.
    assert "/memory pending" in r["message"], r["message"]
    assert wa.pending_count("memory") == 1


def test_staged_hint_names_the_pending_dir_on_headless_surfaces(
    hermes_home, monkeypatch
):
    from approval import write_approval as wa

    _set_approval("memory", True)
    monkeypatch.setenv("HERMES_CRON_SESSION", "1")
    r = _stage_one_memory_write()
    assert "review with /memory pending" not in r["message"], r["message"]
    assert "pending records live in" in r["message"]
    assert str(wa._pending_path(wa.MEMORY, "").parent) in r["message"]
    monkeypatch.delenv("HERMES_CRON_SESSION")

    monkeypatch.setenv("HERMES_KANBAN_TASK", "task-7")
    r = _stage_one_memory_write()
    assert "review with /memory pending" not in r["message"], r["message"]
    monkeypatch.delenv("HERMES_KANBAN_TASK")

    monkeypatch.setenv("HERMES_SESSION_PLATFORM", "api_server")
    r = _stage_one_memory_write()
    assert "review with /memory pending" not in r["message"], r["message"]
    assert "pending records live in" in r["message"]
    monkeypatch.delenv("HERMES_SESSION_PLATFORM")
    assert wa.pending_count("memory") == 3


def test_staged_hint_keeps_command_for_chat_gateway_platform(hermes_home, monkeypatch):
    _set_approval("memory", True)
    monkeypatch.setenv("HERMES_SESSION_PLATFORM", "telegram")
    r = _stage_one_memory_write()
    assert "/memory pending" in r["message"], r["message"]

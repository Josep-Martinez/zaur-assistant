"""ZAUR's bundled SQLite recall provider remains read-only and profile-scoped."""

from __future__ import annotations

import hashlib
import os
from types import SimpleNamespace

from agent.agent_init import _init_memory
from agent.zaur_memory_store import ZaurMemoryStore
from plugins.memory.zaur_sqlite import derive_memory_scope


class _FakeOpenAI:
    def __init__(self, **_kwargs):
        pass

    def close(self):
        pass


def _agent():
    return SimpleNamespace(
        _memory_manager=None,
        _memory_store=None,
        _memory_enabled=False,
        _user_profile_enabled=False,
        _memory_nudge_interval=10,
        _turns_since_memory=0,
        _iters_since_skill=0,
        enabled_toolsets=["memory"],
        disabled_toolsets=[],
        _emit_startup_warning=lambda _message: None,
        session_id="synthetic-session",
    )


def test_locked_sqlite_test_profile_injects_scoped_read_only_provider(
    tmp_path, monkeypatch
):
    import agent.agent_init as module
    import agent.agent_init_memory_provider as provider_init
    import agent.safe_worker_policy as safe_worker
    from hermes_cli import zaur_policy
    from agent import memory_caller_scope
    from tools import context
    from tools import memory_tool

    hermes_home = tmp_path / "hermes"
    state_home = tmp_path / "zaur-state"
    hermes_home.mkdir()
    state_home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(hermes_home))
    monkeypatch.setenv("ZAUR_TEST_MEMORY_PROFILE", "sqlite-readonly")
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.setattr(safe_worker, "safe_worker_enabled", lambda: False)
    monkeypatch.setattr(context, "host_feature_enabled", lambda _feature: True)
    monkeypatch.setattr(zaur_policy, "is_locked_mode", lambda: True)
    monkeypatch.setattr(
        memory_caller_scope, "_explicit_caller_home", lambda: str(hermes_home)
    )
    builtin_store_reads = []
    monkeypatch.setattr(
        memory_tool,
        "get_builtin_memory_config",
        lambda _config: (
            builtin_store_reads.append("config") or {"memory_enabled": True}
        ),
    )
    monkeypatch.setattr(
        memory_tool,
        "get_builtin_memory_store_flags",
        lambda _config: builtin_store_reads.append("flags") or (True, True),
    )
    monkeypatch.setattr(
        provider_init,
        "_memory_provider_init_kwargs",
        lambda _agent, _platform: {
            "session_id": "synthetic-session",
            "hermes_home": str(hermes_home),
            "agent_identity": "synthetic-profile",
            "platform": "cli",
            "user_id": "synthetic-session-user",
        },
    )
    scope = derive_memory_scope(
        hermes_home=str(hermes_home),
        agent_identity="synthetic-profile",
        platform="cli",
    )
    store = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    store.put(
        scope=scope,
        category="preference",
        content="Synthetic user likes cobalt tea",
        provenance="explicit-test-approval",
    )
    store.put(
        scope=scope,
        category="profile",
        content="Prefiero sentarme junto a la ventana cuando viajo.",
        provenance="hermes-approved-add",
    )

    agent = _agent()
    module._init_memory(agent, {}, True, "cli")

    assert agent._memory_manager is not None
    assert agent._memory_store is None
    assert agent._memory_enabled is False
    assert agent._user_profile_enabled is False
    assert builtin_store_reads == []
    assert [provider.name for provider in agent._memory_manager.providers] == [
        "zaur_sqlite"
    ]
    assert agent._memory_manager.get_all_tool_schemas() == []
    assert agent._memory_manager.get_all_tool_names() == set()
    assert "cobalt tea" in agent._memory_manager.prefetch_all(
        "What tea does the synthetic user like?", session_id="other-session"
    )
    assert agent._memory_manager.resolve_supported_question(
        "¿Qué asiento debería elegir para mi próximo viaje?"
    ) == (
        "Según mi perfil, la preferencia de asiento guardada es: "
        "Prefiero sentarme junto a la ventana cuando viajo."
    )
    provider = agent._memory_manager.providers[0]
    assert provider._scope == scope
    assert provider._store._authorize_write(scope, "preference", "write") is False
    agent._memory_manager.shutdown_all()


def test_locked_config_activates_only_bundled_readonly_sqlite_recall(
    tmp_path, monkeypatch
):
    import agent.agent_init as module
    import agent.agent_init_memory_provider as provider_init
    import agent.safe_worker_policy as safe_worker
    from hermes_cli import zaur_policy
    from tools import context

    hermes_home = tmp_path / "hermes-runtime"
    state_home = tmp_path / "zaur-runtime-state"
    hermes_home.mkdir()
    state_home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(hermes_home))
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.delenv("ZAUR_TEST_MEMORY_PROFILE", raising=False)
    monkeypatch.setattr(safe_worker, "safe_worker_enabled", lambda: False)
    monkeypatch.setattr(context, "host_feature_enabled", lambda _feature: True)
    monkeypatch.setattr(zaur_policy, "is_locked_mode", lambda *_args: True)
    monkeypatch.setattr(
        provider_init,
        "_memory_provider_init_kwargs",
        lambda _agent, _platform: {
            "session_id": "synthetic-runtime-session",
            "hermes_home": str(hermes_home),
            "agent_identity": "synthetic-runtime-profile",
            "platform": "cli",
        },
    )
    scope = derive_memory_scope(
        hermes_home=str(hermes_home),
        agent_identity="synthetic-runtime-profile",
        platform="cli",
    )
    store = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    store.put(
        scope=scope,
        category="preference",
        content="La persona ficticia prefiere té de azafrán.",
        provenance="synthetic-approved-memory",
    )

    agent = _agent()
    agent.enabled_toolsets = []
    agent.disabled_toolsets = ["memory"]
    module._init_memory(
        agent,
        {
            "zaur": {"security_profile": "locked-v1"},
            "memory": {"provider": "zaur_sqlite"},
        },
        False,
        "cli",
    )

    assert agent._memory_manager is not None
    assert [provider.name for provider in agent._memory_manager.providers] == [
        "zaur_sqlite"
    ]
    assert agent._memory_manager.get_all_tool_schemas() == []
    recalled = agent._memory_manager.prefetch_all(
        "¿Qué infusión prefiere la persona ficticia?",
        session_id="new-synthetic-session",
    )
    assert "té de azafrán" in recalled
    assert agent._memory_manager.providers[0]._store._read_only is True
    agent._memory_manager.shutdown_all()


def test_locked_local_gateway_reuses_owner_memory_scope(tmp_path, monkeypatch):
    import agent.agent_init as module
    import agent.agent_init_memory_provider as provider_init
    import agent.safe_worker_policy as safe_worker
    from hermes_cli import zaur_policy
    from tools import context

    hermes_home = tmp_path / "hermes-local-gateway"
    state_home = tmp_path / "state-local-gateway"
    hermes_home.mkdir()
    state_home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(hermes_home))
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.delenv("ZAUR_TEST_MEMORY_PROFILE", raising=False)
    monkeypatch.setattr(safe_worker, "safe_worker_enabled", lambda: False)
    monkeypatch.setattr(context, "host_feature_enabled", lambda _feature: True)
    monkeypatch.setattr(zaur_policy, "is_locked_mode", lambda *_args: True)
    monkeypatch.setattr(
        provider_init,
        "_memory_provider_init_kwargs",
        lambda _agent, platform: {
            "session_id": "synthetic-local-session",
            "hermes_home": str(hermes_home),
            "agent_identity": "synthetic-local-profile",
            "platform": platform,
            "user_id": "synthetic-transient-local-user",
        },
    )
    cli_scope = derive_memory_scope(
        hermes_home=str(hermes_home),
        agent_identity="synthetic-local-profile",
        platform="cli",
    )
    assert (
        derive_memory_scope(
            hermes_home=str(hermes_home),
            agent_identity="synthetic-local-profile",
            platform="local",
        )
        == cli_scope
    )
    store = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    store.put(
        scope=cli_scope,
        category="preference",
        content="La persona ficticia prefiere sentarse junto a la ventana cuando viaja.",
        provenance="synthetic-approved-memory",
    )

    agent = _agent()
    agent.enabled_toolsets = []
    agent.disabled_toolsets = ["memory"]
    module._init_memory(
        agent,
        {
            "zaur": {"security_profile": "locked-v1"},
            "memory": {"provider": "zaur_sqlite"},
        },
        True,
        "cli",
    )

    assert agent._memory_manager is not None
    provider = agent._memory_manager.providers[0]
    assert provider._scope == cli_scope
    assert "ventana" in agent._memory_manager.prefetch_all(
        "¿Qué tipo de plaza suelo preferir cuando viajo?",
        session_id="fresh-local-session",
    )
    assert agent._memory_manager.get_all_tool_schemas() == []
    agent._memory_manager.shutdown_all()


def test_locked_sqlite_approved_profile_keeps_native_pending_store(
    tmp_path, monkeypatch
):
    import agent.agent_init as module
    import agent.agent_init_memory_provider as provider_init
    import agent.safe_worker_policy as safe_worker
    from agent import memory_caller_scope
    from hermes_cli import zaur_policy
    from tools import context

    hermes_home = tmp_path / "hermes-approved"
    state_home = tmp_path / "state-approved"
    hermes_home.mkdir()
    state_home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(hermes_home))
    monkeypatch.setenv("ZAUR_TEST_MEMORY_PROFILE", "sqlite-approved")
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.setattr(safe_worker, "safe_worker_enabled", lambda: False)
    monkeypatch.setattr(context, "host_feature_enabled", lambda _feature: True)
    monkeypatch.setattr(zaur_policy, "is_locked_mode", lambda: True)
    monkeypatch.setattr(
        memory_caller_scope, "_explicit_caller_home", lambda: str(hermes_home)
    )
    monkeypatch.setattr(
        provider_init,
        "_memory_provider_init_kwargs",
        lambda _agent, platform: {
            "session_id": "synthetic-approved-session",
            "hermes_home": str(hermes_home),
            "agent_identity": "synthetic-approved-profile",
            "platform": platform,
            "user_id": "synthetic-session-user",
        },
    )

    scope = derive_memory_scope(
        hermes_home=str(hermes_home),
        agent_identity="synthetic-approved-profile",
        platform="cli",
    )
    store = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    store.put(
        scope=scope,
        category="preference",
        content="Synthetic user prefers short Spanish reports",
        provenance="explicit-test-approval",
    )

    agent = _agent()
    module._init_memory(agent, {}, True, "gateway")

    assert agent._memory_store is not None
    assert agent._memory_store.memory_enabled is True
    assert agent._memory_store.user_profile_enabled is True
    assert agent._memory_enabled is False
    assert agent._user_profile_enabled is False
    assert agent._memory_manager is not None
    assert [provider.name for provider in agent._memory_manager.providers] == [
        "zaur_sqlite"
    ]
    assert agent._memory_manager.providers[0]._scope == scope
    assert agent._memory_manager.get_all_tool_schemas() == []
    assert "short Spanish reports" in agent._memory_manager.prefetch_all(
        "What style does the synthetic user prefer for reports?",
        session_id="new-gateway-session",
    )
    agent._memory_manager.shutdown_all()


def test_locked_agent_turn_prefetch_reaches_sqlite_with_skip_memory(
    tmp_path, monkeypatch
):
    """Exercise AIAgent initialization and its normal turn-prefetch seam, not only _init_memory."""
    import agent.agent_init_memory_provider as provider_init
    from agent import memory_caller_scope
    import agent.safe_worker_policy as safe_worker
    from hermes_cli import zaur_policy
    from tools import context, memory_tool
    from run_agent import AIAgent
    from agent.turn_context import _memory_turn_start_and_prefetch

    hermes_home = tmp_path / "hermes-live"
    state_home = tmp_path / "state-live"
    hermes_home.mkdir()
    state_home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(hermes_home))
    monkeypatch.setenv("ZAUR_TEST_MEMORY_PROFILE", "sqlite-readonly")
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.setattr(safe_worker, "safe_worker_enabled", lambda: False)
    monkeypatch.setattr(context, "host_feature_enabled", lambda _feature: True)
    monkeypatch.setattr(zaur_policy, "is_locked_mode", lambda: True)
    monkeypatch.setattr(zaur_policy, "apply_locked_output_token_limit", lambda *_: None)
    monkeypatch.setattr(
        memory_caller_scope, "_explicit_caller_home", lambda: str(hermes_home)
    )
    monkeypatch.setattr(
        memory_tool,
        "get_builtin_memory_config",
        lambda _config: (_ for _ in ()).throw(
            AssertionError(
                "locked SQLite profile must not inspect built-in memory config"
            )
        ),
    )
    monkeypatch.setattr(
        memory_tool,
        "get_builtin_memory_store_flags",
        lambda _config: (_ for _ in ()).throw(
            AssertionError(
                "locked SQLite profile must not inspect built-in memory flags"
            )
        ),
    )
    monkeypatch.setattr(
        provider_init,
        "_memory_provider_init_kwargs",
        lambda _agent, _platform: {
            "session_id": "synthetic-live-session",
            "hermes_home": str(hermes_home),
            "agent_identity": "synthetic-live-profile",
            "platform": "cli",
        },
    )
    monkeypatch.setattr("tools.schemas.get_tool_definitions", lambda **_kwargs: [])
    monkeypatch.setattr(
        "tools.schemas.check_toolset_requirements", lambda *_args, **_kwargs: {}
    )
    monkeypatch.setattr("agent.process_bootstrap.OpenAI", _FakeOpenAI)

    scope = derive_memory_scope(
        hermes_home=str(hermes_home),
        agent_identity="synthetic-live-profile",
        platform="cli",
    )
    store = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    store.put(
        scope=scope,
        category="preference",
        content="Synthetic user likes amber tea",
        provenance="explicit-test-approval",
    )

    agent = AIAgent(
        api_key="fixture-key",
        base_url="http://127.0.0.1:9/v1",
        provider="custom",
        api_mode="chat_completions",
        model="synthetic-local-model",
        max_iterations=1,
        quiet_mode=True,
        skip_context_files=True,
        skip_memory=True,
        enabled_toolsets=[],
        disabled_toolsets=["memory"],
        session_id="synthetic-live-session",
    )
    try:
        assert agent._memory_store is None
        assert agent._memory_manager is not None
        assert [p.name for p in agent._memory_manager.providers] == ["zaur_sqlite"]
        assert agent._memory_manager.get_all_tool_schemas() == []
        recalled = _memory_turn_start_and_prefetch(
            agent, "What tea does the synthetic user like?", None, ""
        )
        assert "amber tea" in recalled
    finally:
        agent.close()


def test_sqlite_memory_profile_does_not_activate_without_operator_opt_in(
    monkeypatch,
):
    import agent.agent_init as module
    import agent.safe_worker_policy as safe_worker
    from tools import context
    from tools import memory_tool

    monkeypatch.delenv("ZAUR_TEST_MEMORY_PROFILE", raising=False)
    monkeypatch.setattr(safe_worker, "safe_worker_enabled", lambda: False)
    monkeypatch.setattr(context, "host_feature_enabled", lambda _feature: True)
    monkeypatch.setattr(
        memory_tool,
        "get_builtin_memory_config",
        lambda _config: {"memory_enabled": False, "user_profile_enabled": False},
    )
    monkeypatch.setattr(
        memory_tool,
        "get_builtin_memory_store_flags",
        lambda _config: (False, False),
    )

    agent = _agent()
    module._init_memory(agent, {}, False, "cli")

    assert agent._memory_manager is None


def _initialize_readonly_provider(provider, *, state_home, hermes_home):
    provider.initialize(
        session_id="synthetic-session",
        state_home=str(state_home),
        hermes_home=str(hermes_home),
        agent_identity="synthetic-profile",
        platform="cli",
    )


def test_readonly_provider_does_not_create_missing_database_or_memory_directory(
    tmp_path,
):
    from plugins.memory.zaur_sqlite import ZaurSQLiteMemoryProvider

    state_home = tmp_path / "state"
    hermes_home = tmp_path / "hermes"
    state_home.mkdir(mode=0o750)
    hermes_home.mkdir()
    before_mode = os.stat(state_home).st_mode

    provider = ZaurSQLiteMemoryProvider()
    _initialize_readonly_provider(
        provider, state_home=state_home, hermes_home=hermes_home
    )

    assert provider._store is None
    assert "disabled" in provider.unavailable_reason().lower()
    assert not (state_home / "memory").exists()
    assert list(state_home.iterdir()) == []
    assert os.stat(state_home).st_mode == before_mode


def test_readonly_provider_queries_existing_database_without_mutating_it(tmp_path):
    from plugins.memory.zaur_sqlite import ZaurSQLiteMemoryProvider

    state_home = tmp_path / "state"
    hermes_home = tmp_path / "hermes"
    state_home.mkdir()
    hermes_home.mkdir()
    scope = derive_memory_scope(
        hermes_home=str(hermes_home),
        agent_identity="synthetic-profile",
        platform="cli",
    )
    writer = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    writer.put(
        scope=scope,
        category="preference",
        content="Synthetic user likes saffron tea",
        provenance="explicit-test-approval",
    )
    writer = None

    memory_dir = state_home / "memory"
    database = memory_dir / "structured.sqlite3"

    def snapshot():
        return (
            hashlib.sha256(database.read_bytes()).hexdigest(),
            database.stat().st_mode,
            database.stat().st_mtime_ns,
            sorted(path.name for path in memory_dir.iterdir()),
        )

    before = snapshot()
    provider = ZaurSQLiteMemoryProvider()
    _initialize_readonly_provider(
        provider, state_home=state_home, hermes_home=hermes_home
    )

    assert provider._store is not None
    assert provider._store._read_only is True
    recalled = provider.prefetch("Which tea does the user like?")
    assert "saffron tea" in recalled
    assert snapshot() == before
    provider.shutdown()


def test_readonly_store_rejects_mutation_even_if_writer_callback_would_allow(
    tmp_path,
):
    from agent.zaur_memory_store import MemoryAuthorizationError

    state_home = tmp_path / "state"
    state_home.mkdir()
    writer = ZaurMemoryStore.for_state_home(state_home, authorize_write=lambda *_: True)
    database = writer.database
    readonly = ZaurMemoryStore(
        database, authorize_write=lambda *_: True, _read_only=True
    )

    import pytest

    with pytest.raises(MemoryAuthorizationError, match="read-only"):
        readonly.put(
            scope="identity:synthetic",
            category="preference",
            content="No write from read-only store",
            provenance="explicit-test-approval",
        )

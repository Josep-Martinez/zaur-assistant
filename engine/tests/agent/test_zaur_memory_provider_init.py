"""The synthetic SQLite recall provider is injected only by its locked test profile."""

from __future__ import annotations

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
    provider = agent._memory_manager.providers[0]
    assert provider._store._authorize_write(scope, "preference", "write") is False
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

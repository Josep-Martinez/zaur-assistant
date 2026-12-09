"""The synthetic SQLite recall provider is injected only by its locked test profile."""

from __future__ import annotations

from types import SimpleNamespace

from agent.agent_init import _init_memory
from agent.zaur_memory_store import ZaurMemoryStore
from plugins.memory.zaur_sqlite import derive_memory_scope


def _agent():
    return SimpleNamespace(
        _memory_manager=None,
        _memory_store=None,
        _memory_enabled=False,
        _user_profile_enabled=False,
        _memory_nudge_interval=10,
        _turns_since_memory=0,
        _iters_since_skill=0,
        enabled_toolsets=[],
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
    module._init_memory(agent, {}, False, "cli")

    assert agent._memory_manager is not None
    assert [provider.name for provider in agent._memory_manager.providers] == [
        "zaur_sqlite"
    ]
    assert "cobalt tea" in agent._memory_manager.prefetch_all(
        "What tea does the synthetic user like?", session_id="other-session"
    )
    provider = agent._memory_manager.providers[0]
    assert provider._store._authorize_write(scope, "preference", "write") is False
    agent._memory_manager.shutdown_all()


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

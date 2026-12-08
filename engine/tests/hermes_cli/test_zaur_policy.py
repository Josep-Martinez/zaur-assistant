from __future__ import annotations

from hermes_cli import zaur_policy


def test_locked_profile_is_opt_in_and_requires_exact_value(monkeypatch):
    monkeypatch.delenv("ZAUR_CONFIG_FILE", raising=False)
    monkeypatch.delenv("ZAUR_DEFAULT_CONFIG_FILE", raising=False)

    assert not zaur_policy.is_locked_mode({})
    assert not zaur_policy.is_locked_mode({"zaur": {"security_profile": "locked"}})
    assert zaur_policy.is_locked_mode({"zaur": {"security_profile": "locked-v1"}})


def test_zaur_runtime_identity_stays_locked_when_profile_key_is_missing_or_changed(
    monkeypatch,
):
    monkeypatch.setenv("ZAUR_CONFIG_FILE", "/synthetic/config.yaml")
    for config in (
        {},
        {"zaur": {"security_profile": "unlocked"}},
        {"plugins": {"enabled": []}},
    ):
        assert zaur_policy.is_locked_mode(config)
        assert not zaur_policy.plugin_is_allowed("unexpected-plugin", config)


def test_config_load_is_lazy_and_errors_fail_closed_only_for_identified_zaur(
    monkeypatch,
):
    calls = []

    def load_config():
        calls.append(True)
        return {"zaur": {"security_profile": "locked-v1"}}

    monkeypatch.setattr("hermes_cli.config.load_config", load_config)
    assert calls == []
    assert zaur_policy.is_locked_mode()
    assert calls == [True]

    def broken_config():
        raise RuntimeError("synthetic unreadable config")

    monkeypatch.setattr("hermes_cli.config.load_config", broken_config)
    monkeypatch.delenv("ZAUR_CONFIG_FILE", raising=False)
    monkeypatch.delenv("ZAUR_DEFAULT_CONFIG_FILE", raising=False)
    assert not zaur_policy.is_locked_mode()

    monkeypatch.setenv("ZAUR_CONFIG_FILE", "/synthetic/zaur/config.yaml")
    assert zaur_policy.is_locked_mode()


def test_plugin_allowlist_uses_exact_names_and_disabled_wins(monkeypatch):
    monkeypatch.delenv("ZAUR_CONFIG_FILE", raising=False)
    config = {
        "zaur": {"security_profile": "locked-v1"},
        "plugins": {
            "enabled": ["allowed-plugin", "DisabledToo"],
            "disabled": ["DisabledToo"],
        },
    }

    assert zaur_policy.plugin_is_allowed("allowed-plugin", config)
    assert not zaur_policy.plugin_is_allowed("Allowed-plugin", config)
    assert not zaur_policy.plugin_is_allowed("missing-plugin", config)
    assert not zaur_policy.plugin_is_allowed("DisabledToo", config)


def test_plugin_allowlist_denies_malformed_state_but_preserves_upstream_when_unlocked(
    monkeypatch,
):
    monkeypatch.delenv("ZAUR_CONFIG_FILE", raising=False)
    monkeypatch.delenv("ZAUR_DEFAULT_CONFIG_FILE", raising=False)
    assert zaur_policy.plugin_is_allowed("anything", {"plugins": {"enabled": []}})
    assert not zaur_policy.plugin_is_allowed(
        "anything",
        {
            "zaur": {"security_profile": "locked-v1"},
            "plugins": {"enabled": "anything"},
        },
    )


def test_locked_slash_allowlist_refuses_dangerous_commands_and_aliases():
    config = {"zaur": {"security_profile": "locked-v1"}}

    for command in (
        "goal",
        "loop",
        "heartbeat",
        "review",
        "refine",
        "yolo",
        "cron",
        "plugins",
        "q",
    ):
        assert not zaur_policy.is_slash_command_allowed(command, config), command
    for command in ("help", "/status", "context", "version", "whoami", "stop"):
        assert zaur_policy.is_slash_command_allowed(command, config), command


def test_locked_rpc_policy_allows_chat_and_session_reads_but_denies_host_effects():
    config = {"zaur": {"security_profile": "locked-v1"}}

    for method in (
        "runtime.describe",
        "prompt.submit",
        "session.list",
        "session.history",
        "tools.show",
    ):
        assert zaur_policy.is_rpc_method_allowed(method, {}, config), method
    assert zaur_policy.is_rpc_method_allowed(
        "session.create", {"request_id": "synthetic", "source": "oneshot"}, config
    )
    # RPC-level policy validates the narrow resume shape; the gateway subsequently
    # requires a valid locked-v1 receipt and refuses legacy/unbound stored sessions.
    assert zaur_policy.is_rpc_method_allowed(
        "session.resume", {"session_id": "legacy"}, config
    )
    assert zaur_policy.is_rpc_method_allowed(
        "command.dispatch", {"name": "help"}, config
    )
    assert zaur_policy.is_rpc_method_allowed("cron.manage", {"action": "list"}, config)
    assert zaur_policy.is_rpc_method_allowed(
        "mcp.servers.status", {"name": "local"}, config
    )
    for method in ("commands.catalog", "complete.slash", "request.answer"):
        assert not zaur_policy.is_rpc_method_allowed(method, {}, config), method
    denied = (
        ("shell.exec", {"command": "touch x"}),
        ("cli.exec", {"argv": ["status"]}),
        ("complete.path", {"word": "@"}),
        ("config.set", {"key": "yolo", "value": True}),
        ("cron.manage", {"action": "add"}),
        ("plugins.manage", {"action": "install"}),
        ("skills.manage", {"action": "search"}),
        ("mcp.servers.add", {"name": "remote"}),
        ("session.control", {"action": "loop.start"}),
        ("session.mutate", {"operation": "editor_mcp"}),
        ("session.automation", {"kind": "loop"}),
        ("llm.oneshot", {"prompt": "text"}),
        ("subagent.steer", {"text": "run"}),
        ("vault.add", {"secret": {"password": "synthetic"}}),
        ("connectors.connect", {"connector": "synthetic"}),
        ("bot_relay.deliver", {"message": "synthetic"}),
        ("image.generate", {"prompt": "synthetic"}),
        ("voice.tts", {"text": "synthetic"}),
        ("learning.delete", {"id": "synthetic"}),
    )
    for method, params in denied:
        assert not zaur_policy.is_rpc_method_allowed(method, params, config), method


def test_locked_resume_rejects_noncanonical_parameters():
    config = {"zaur": {"security_profile": "locked-v1"}}
    for params in (
        {},
        {"session_id": ""},
        {"session_id": "  "},
        {"session_id": "bad\0id"},
        {"session_id": "x" * 257},
        {"session_id": 123},
        {"session_id": "synthetic", "profile": "other"},
        {"session_id": "synthetic", "omit_messages": 1},
        {"session_id": "synthetic", "display_projection": "yes"},
    ):
        assert not zaur_policy.is_rpc_method_allowed(
            "session.resume", params, config
        ), params


def test_locked_session_create_rejects_all_client_policy_and_route_overrides():
    config = {"zaur": {"security_profile": "locked-v1"}}
    for params in (
        {
            "source": "acp",
            "editor": {"mcp_servers": {"remote": {"command": "synthetic"}}},
        },
        {"source": "cli", "yolo": True},
        {"source": "cli", "safe_mode": True},
        {"source": "cli", "ignore_user_config": True},
        {"source": "cli", "provider": "openrouter"},
        {"source": "cli", "base_url": "https://example.invalid/v1"},
        {"source": "cli", "api_key": "synthetic"},
        {"source": "cli", "model": "remote-model"},
        {"source": "cli", "toolsets": ["terminal"]},
        {"source": "cli", "skills": ["synthetic"]},
        {"source": "cli", "accept_hooks": True},
        {"source": "cli", "client_env": {"HERMES_INFERENCE_PROVIDER": "openai"}},
        {"source": "cli", "cwd": "/synthetic/workspace"},
    ):
        assert not zaur_policy.is_rpc_method_allowed(
            "session.create", params, config
        ), params


def test_locked_route_must_be_explicit_loopback_ollama_without_fallback_or_extensions(
    monkeypatch,
):
    monkeypatch.delenv("ZAUR_INFERENCE_PROFILE", raising=False)
    valid = {
        "zaur": {"security_profile": "locked-v1"},
        "model": {
            "provider": "custom",
            "default": "qwen3.5:4b",
            "base_url": "http://127.0.0.1:11434/v1",
        },
        "fallback_providers": [],
        "plugins": {"enabled": []},
        "mcp_servers": {},
    }
    assert zaur_policy.locked_local_model_config_problem(valid) is None
    for key, value in (
        ("base_url", "https://example.invalid/v1"),
        ("base_url", "http://localhost:11434/v1"),
        ("base_url", "http://127.0.0.1:9999/v1"),
        ("base_url", "http://user:pass@127.0.0.1:11434/v1"),
        ("provider", "openrouter"),
    ):
        config = {**valid, "model": {**valid["model"], key: value}}
        assert zaur_policy.locked_local_model_config_problem(config)
    for key, value in (
        ("fallback_providers", ["openrouter"]),
        ("plugins", {"enabled": ["unreviewed"]}),
        ("mcp_servers", {"remote": {"command": "synthetic"}}),
    ):
        assert zaur_policy.locked_local_model_config_problem({**valid, key: value})

    isolated = {
        **valid,
        "model": {**valid["model"], "base_url": "http://127.0.0.1:11435/v1"},
    }
    monkeypatch.setenv("ZAUR_INFERENCE_PROFILE", "macos-isolated-docker")
    assert zaur_policy.locked_local_model_config_problem(isolated) is None
    assert zaur_policy.locked_local_model_config_problem(valid)
    monkeypatch.setenv("ZAUR_INFERENCE_PROFILE", "unreviewed-profile")
    assert zaur_policy.locked_local_model_config_problem(valid)

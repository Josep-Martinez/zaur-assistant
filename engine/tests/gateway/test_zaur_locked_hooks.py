"""Locked-v1 never registers user shell hooks or outbound webhooks."""

from __future__ import annotations

from types import SimpleNamespace

import pytest


@pytest.fixture
def locked_profile(tmp_path, monkeypatch):
    from hermes_cli import plugins
    from agent import outbound_webhooks, shell_hooks

    home = tmp_path / "hermes-home"
    home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.delenv("ZAUR_CONFIG_FILE", raising=False)
    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", str(tmp_path / "locked.yaml"))
    monkeypatch.delenv("HERMES_ACCEPT_HOOKS", raising=False)
    monkeypatch.setattr(plugins, "_plugin_manager", plugins.PluginManager())
    shell_hooks.reset_for_tests()
    outbound_webhooks.reset_for_tests()
    yield plugins.get_plugin_manager(), home
    shell_hooks.reset_for_tests()
    outbound_webhooks.reset_for_tests()


def _configured_hooks(tmp_path):
    script = tmp_path / "hook.sh"
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    return {
        "hooks": {
            "on_session_start": [{"command": str(script)}],
            "outbound": [{"url": "https://example.invalid/hook", "events": ["on_session_end"]}],
        },
        "hooks_auto_accept": True,
    }


def test_locked_central_registrars_refuse_and_unwire_both_hook_types(locked_profile, tmp_path):
    from agent import outbound_webhooks, shell_hooks

    manager, _home = locked_profile
    config = _configured_hooks(tmp_path)

    assert shell_hooks.register_from_config(config, accept_hooks=True, interactive=True) == []
    assert shell_hooks.record_consent_from_config(config, accept_hooks=True) == []
    assert outbound_webhooks.register_from_config(config) == []
    assert not any(
        getattr(callback, "shell_hook_key", None)
        or getattr(callback, "outbound_webhook_key", None)
        for callbacks in manager._hooks.values()
        for callback in callbacks
    )


def test_first_locked_gate_does_not_initialize_plugin_manager(locked_profile, tmp_path, monkeypatch):
    from agent import outbound_webhooks, shell_hooks
    from hermes_cli import plugins

    config = _configured_hooks(tmp_path)
    monkeypatch.setattr(plugins, "get_plugin_manager",
                        lambda: pytest.fail("locked gate must not initialize plugin manager"))

    assert shell_hooks.register_from_config(config, accept_hooks=True) == []
    assert shell_hooks.record_consent_from_config(config, accept_hooks=True) == []
    shell_hooks.sync_from_config(lambda: pytest.fail("locked sync must not read hook config"))
    assert outbound_webhooks.register_from_config(config) == []


def test_locked_sync_unhooks_previously_registered_shell_and_webhook_callbacks(
    locked_profile, tmp_path, monkeypatch,
):
    from agent import outbound_webhooks, shell_hooks
    from hermes_cli.zaur_policy import is_locked_mode

    manager, _home = locked_profile
    monkeypatch.delenv("ZAUR_DEFAULT_CONFIG_FILE")
    config = _configured_hooks(tmp_path)
    assert not is_locked_mode(config)
    assert len(shell_hooks.register_from_config(config, accept_hooks=True)) == 1
    assert len(outbound_webhooks.register_from_config(config)) == 1
    assert manager._hooks

    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", str(tmp_path / "locked.yaml"))
    shell_hooks.sync_from_config(lambda: pytest.fail("locked sync must not read user hook config"))
    outbound_webhooks.register_from_config(config)

    assert not any(
        getattr(callback, "shell_hook_key", None)
        or getattr(callback, "outbound_webhook_key", None)
        for callbacks in manager._hooks.values()
        for callback in callbacks
    )


def test_cli_and_gateway_startup_hook_paths_remain_closed(locked_profile, tmp_path, monkeypatch):
    from agent import outbound_webhooks, shell_hooks
    from hermes_cli import main
    from hermes_cli import config as hermes_config
    from hermes_cli import plugins, mcp_startup, profiles_run_elsewhere
    from gateway.run_startup import GatewayStartupMixin

    manager, _home = locked_profile
    config = _configured_hooks(tmp_path)
    monkeypatch.setattr(hermes_config, "load_config", lambda: config)
    monkeypatch.setattr(plugins, "start_background_plugin_discovery", lambda: None)
    monkeypatch.setattr(mcp_startup, "set_mcp_server_filter", lambda _toolsets: None)
    monkeypatch.setattr(profiles_run_elsewhere, "run_elsewhere_for_home", lambda _home: None)
    monkeypatch.setattr(profiles_run_elsewhere, "exit_if_profile_runs_elsewhere", lambda _command: None)

    args = SimpleNamespace(
        command="gateway", gateway_command="run", yolo=False, accept_hooks=False,
        safe_mode=False, ignore_user_config=False, oneshot=None, query=None, tui=False,
        toolsets=None,
    )
    main._prepare_agent_startup(args)
    GatewayStartupMixin._register_config_hooks("synthetic startup hook registration failure")

    assert shell_hooks.register_from_config(config, accept_hooks=True) == []
    assert outbound_webhooks.register_from_config(config) == []
    assert not any(
        getattr(callback, "shell_hook_key", None)
        or getattr(callback, "outbound_webhook_key", None)
        for callbacks in manager._hooks.values()
        for callback in callbacks
    )


def test_locked_session_resume_refresh_does_not_read_or_register_hooks(locked_profile, tmp_path, monkeypatch):
    from agent import outbound_webhooks, shell_hooks
    from gateway import run, session_policy

    manager, _home = locked_profile
    config = _configured_hooks(tmp_path)
    monkeypatch.delenv("ZAUR_DEFAULT_CONFIG_FILE")
    assert len(shell_hooks.register_from_config(config, accept_hooks=True)) == 1
    assert len(outbound_webhooks.register_from_config(config)) == 1
    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", str(tmp_path / "locked.yaml"))
    monkeypatch.setattr(run, "_load_gateway_config", lambda: pytest.fail("locked resume must not load hooks"))

    session_policy.refresh_profile_hooks(SimpleNamespace(ignore_user_config=False))

    assert not any(
        getattr(callback, "shell_hook_key", None)
        or getattr(callback, "outbound_webhook_key", None)
        for callbacks in manager._hooks.values()
        for callback in callbacks
    )

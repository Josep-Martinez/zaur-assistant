"""The operator calculator test grant reaches AIAgent only in its locked process profile."""

from __future__ import annotations

import os
import sys
from types import SimpleNamespace

from hermes_cli.zaur_policy import TEST_TOOLSET
from tui_gateway import server


def _capture_enabled_toolsets(
    monkeypatch, *, calculator_profile: bool
) -> list[str] | None:
    captured = {}
    monkeypatch.setenv("ZAUR_CONFIG_FILE", "/opt/zaur/config/hermes.yaml")
    monkeypatch.delenv("ZAUR_DEFAULT_CONFIG_FILE", raising=False)
    if calculator_profile:
        monkeypatch.setenv("ZAUR_TEST_TOOL_PROFILE", "calculator")
    else:
        monkeypatch.delenv("ZAUR_TEST_TOOL_PROFILE", raising=False)

    monkeypatch.setattr(server, "_load_cfg", lambda: {"agent": {}})
    monkeypatch.setattr(
        server, "_resolve_agent_model_runtime", lambda *_args: ("local-test", {})
    )
    monkeypatch.setattr(server, "_load_provider_routing", dict)
    monkeypatch.setattr(server, "_resolve_agent_platform", lambda _platform: "cli")
    monkeypatch.setattr(server, "_startup_system_prompt", lambda *_args: "")
    monkeypatch.setattr(server, "_cfg_max_turns", lambda _cfg: 2)
    monkeypatch.setattr(server, "_load_reasoning_config", lambda _model: None)
    monkeypatch.setattr(server, "_load_service_tier", lambda: None)
    monkeypatch.setattr(server, "_load_enabled_toolsets", lambda _platform: [])
    monkeypatch.setattr(server, "_load_disabled_toolsets", list)
    monkeypatch.setattr(server, "_get_db", lambda: object())
    monkeypatch.setattr(server, "_launch_persistence", lambda: None)
    monkeypatch.setattr(server, "_resolve_checkpoints_enabled", lambda _cfg: False)
    monkeypatch.setattr(server, "_load_fallback_model", lambda: None)
    monkeypatch.setattr(server, "_load_prefill_messages", lambda: None)
    monkeypatch.setattr(server, "_agent_cbs", lambda _sid: {})
    monkeypatch.setattr(server, "_session_auth_user_id", lambda _session: None)
    monkeypatch.setattr(
        server, "_context_cwd_is_launch_artifact", lambda _session: False
    )

    from agent import onboarding_session, shell_hooks

    # Model the upstream onboarding fold-in: the ZAUR test grant must be applied after it.
    def fold_onboarding(enabled, *_args, **_kwargs):
        if os.environ.get("ZAUR_TEST_TOOL_PROFILE") == "calculator":
            return ["onboarding"]
        return enabled

    monkeypatch.setattr(
        onboarding_session,
        "onboarding_toolsets",
        fold_onboarding,
    )
    monkeypatch.setattr(shell_hooks, "register_from_config", lambda _cfg: None)
    monkeypatch.setitem(
        sys.modules,
        "run_agent",
        SimpleNamespace(
            AIAgent=lambda **kwargs: (
                captured.update(kwargs) or SimpleNamespace(model=kwargs["model"])
            )
        ),
    )
    monkeypatch.setattr(
        server.importlib,
        "import_module",
        lambda _name: SimpleNamespace(wait_for_mcp_discovery=lambda: None),
    )

    server._make_agent("synthetic-sid", "synthetic-key")
    return captured["enabled_toolsets"]


def test_locked_operator_profile_gets_only_calculator_after_onboarding_fold_in(
    monkeypatch,
):
    assert _capture_enabled_toolsets(monkeypatch, calculator_profile=True) == [
        TEST_TOOLSET
    ]


def test_locked_ordinary_profile_keeps_empty_toolsets_after_onboarding_fold_in(
    monkeypatch,
):
    assert _capture_enabled_toolsets(monkeypatch, calculator_profile=False) == []

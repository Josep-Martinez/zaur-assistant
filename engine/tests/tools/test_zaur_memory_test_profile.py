"""The approved synthetic SQLite profile exposes Hermes memory alone."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace


ENGINE_ROOT = Path(__file__).resolve().parents[2]

_PROBE = r"""
import json
from hermes_cli.zaur_policy import (
    TEST_MEMORY_TOOLSET,
    locked_session_create_problem,
    locked_test_memory_tool_call_allowed,
    locked_test_toolsets,
)
from tools.schemas import get_tool_definitions
from hermes_cli.zaur_policy import is_locked_mode, locked_test_memory_profile_enabled
from tools.toolsets import _select_tool_names

toolsets = locked_test_toolsets()
schemas = get_tool_definitions(enabled_toolsets=toolsets, quiet_mode=True,
                               skip_tool_search_assembly=True)
memory_schema = schemas[0]["function"] if schemas else {}
memory_properties = memory_schema.get("parameters", {}).get("properties", {})
result = {
    "locked": is_locked_mode(),
    "approved_profile": locked_test_memory_profile_enabled(),
    "toolsets": toolsets,
    "schemas": [item["function"]["name"] for item in schemas],
    "memory_description": memory_schema.get("description", ""),
    "schema_chars": len(json.dumps(schemas, ensure_ascii=False, separators=(",", ":"))),
    "operation_description": memory_schema.get("parameters", {}).get(
        "properties", {}
    ).get("operations", {}).get("description", ""),
    "memory_properties": sorted(memory_properties),
    "default_has_memory": "memory" in _select_tool_names([], None, quiet_mode=True),
    "memory_allowed": locked_test_memory_tool_call_allowed([TEST_MEMORY_TOOLSET]),
    "memory_plus_web_denied": not locked_test_memory_tool_call_allowed(
        [TEST_MEMORY_TOOLSET, "web"]
    ),
    "memory_disabled_denied": not locked_test_memory_tool_call_allowed(
        [TEST_MEMORY_TOOLSET], [TEST_MEMORY_TOOLSET]
    ),
    "external_caller_cannot_select": locked_session_create_problem(
        {"source": "cli", "toolsets": [TEST_MEMORY_TOOLSET]}
    ) is not None,
    "internal_grant_accepted": locked_session_create_problem(
        {"source": "cli", "toolsets": [TEST_MEMORY_TOOLSET]}, internal=True
    ) is None,
}
print(json.dumps(result))
"""


def _probe(tmp_path: Path, profile: str | None) -> dict:
    home = tmp_path / "synthetic-home"
    home.mkdir(exist_ok=True)
    config_path = tmp_path / "synthetic-config.yaml"
    config_path.write_text(
        "zaur:\n  security_profile: locked-v1\nmemory:\n"
        "  memory_enabled: true\n  user_profile_enabled: true\n",
        encoding="utf-8",
    )
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(ENGINE_ROOT),
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "ZAUR_CONFIG_FILE": str(config_path),
    }
    if profile:
        env["ZAUR_TEST_MEMORY_PROFILE"] = profile
    run = subprocess.run(
        [sys.executable, "-c", _PROBE],
        cwd=ENGINE_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert run.returncode == 0, (
        f"memory profile probe failed ({run.returncode}): {run.stderr[-2000:]}"
    )
    return json.loads(run.stdout)


def test_ordinary_and_readonly_profiles_keep_model_memory_tool_hidden(tmp_path):
    ordinary = _probe(tmp_path, None)
    readonly = _probe(tmp_path, "sqlite-readonly")
    assert ordinary["locked"] is True
    assert ordinary["approved_profile"] is False
    assert ordinary["schemas"] == []
    assert readonly["schemas"] == []
    assert readonly["approved_profile"] is False


def test_sqlite_approved_profile_grants_only_memory_to_server_created_sessions(
    tmp_path,
):
    result = _probe(tmp_path, "sqlite-approved")
    assert result["toolsets"] == ["memory"]
    assert result["schemas"] == ["memory"]
    assert result["locked"] is True
    assert result["approved_profile"] is True
    assert "operator approval" in result["memory_description"]
    assert len(result["memory_description"]) < 200
    assert result["operation_description"] == ""
    assert result["memory_properties"] == ["action", "content", "old_text", "target"]
    assert result["schema_chars"] < 1200
    assert result["default_has_memory"] is False
    assert result["memory_allowed"] is True
    assert result["memory_plus_web_denied"] is True
    assert result["memory_disabled_denied"] is True
    assert result["external_caller_cannot_select"] is True
    assert result["internal_grant_accepted"] is True


def test_approved_profile_keeps_native_store_but_hides_file_memory_from_prompt(
    tmp_path,
    monkeypatch,
):
    from agent import agent_init, agent_init_memory_provider, safe_worker_policy
    from hermes_cli import zaur_policy
    from tools import context, memory_tool

    captured = {}

    class Store:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def load_from_disk(self):
            captured["loaded"] = True

    hermes_home = tmp_path / "hermes-home"
    state_home = tmp_path / "state-home"
    hermes_home.mkdir()
    state_home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(hermes_home))
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.setenv("ZAUR_TEST_MEMORY_PROFILE", "sqlite-approved")
    monkeypatch.setattr(safe_worker_policy, "safe_worker_enabled", lambda: False)
    monkeypatch.setattr(context, "host_feature_enabled", lambda _feature: True)
    monkeypatch.setattr(zaur_policy, "is_locked_mode", lambda: True)
    monkeypatch.setattr(
        agent_init_memory_provider,
        "_memory_provider_init_kwargs",
        lambda _agent, _platform: {
            "session_id": "synthetic-approved-session",
            "hermes_home": str(hermes_home),
            "agent_identity": "synthetic-approved-profile",
            "platform": "cli",
        },
    )
    monkeypatch.setattr(memory_tool, "get_builtin_memory_config", lambda _cfg: {})
    monkeypatch.setattr(
        memory_tool, "get_builtin_memory_store_flags", lambda _cfg: (True, True)
    )
    monkeypatch.setattr(memory_tool, "MemoryStore", Store)
    agent = SimpleNamespace(
        enabled_toolsets=["memory"],
        disabled_toolsets=[],
        memory_agent_context=None,
        _emit_startup_warning=lambda _message: None,
    )

    agent_init._init_memory(agent, {}, False, "cli")

    assert agent._memory_store is not None
    assert captured["loaded"] is True
    assert captured["memory_enabled"] is True
    assert captured["user_profile_enabled"] is True
    assert agent._memory_enabled is False
    assert agent._user_profile_enabled is False
    if agent._memory_manager is not None:
        agent._memory_manager.shutdown_all()


def test_memory_schema_guides_natural_user_preference_updates(monkeypatch):
    from hermes_cli import zaur_policy
    from tools import memory_tool

    description = memory_tool.MEMORY_SCHEMA["description"]
    assert "patch the existing USER entry" in description
    assert "do not add a second contradictory fact" in description
    assert "ask one short clarification" in description

    monkeypatch.setenv("ZAUR_TEST_MEMORY_PROFILE", "sqlite-approved")
    monkeypatch.setattr(zaur_policy, "is_locked_mode", lambda: True)
    token = memory_tool._memory_surface_flags.set((True, True))
    try:
        test_profile_description = memory_tool._build_memory_schema_overrides()[
            "description"
        ]
    finally:
        memory_tool._memory_surface_flags.reset(token)

    assert "Change a saved fact with patch" in test_profile_description
    assert "never add a conflict" in test_profile_description
    assert "ask if unclear" in test_profile_description
    assert "target='user'" in test_profile_description

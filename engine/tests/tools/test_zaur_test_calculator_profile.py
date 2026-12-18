"""The synthetic addition tool exists only behind the explicit locked test profile."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


ENGINE_ROOT = Path(__file__).resolve().parents[2]


_PROBE = r"""
from dataclasses import asdict, replace
import json
from types import SimpleNamespace
from hermes_cli.zaur_policy import TEST_TOOLSET, locked_session_create_problem
from gateway import session_controls
from gateway.session_policy import build_policy
from persistence.core.errors import AuthorityRefusal
from tools.calls import handle_function_call
from tools.registry import registry
from tools.schemas import get_tool_definitions
from tools.toolsets import _select_tool_names

schemas = get_tool_definitions(enabled_toolsets=[TEST_TOOLSET], quiet_mode=True,
                               skip_tool_search_assembly=True)
default_tool_names = _select_tool_names(None, None, quiet_mode=True)
result = registry.dispatch("zaur_test_add", {"a": 19, "b": 23},
                           enabled_toolsets=[TEST_TOOLSET])
loop_result = handle_function_call("zaur_test_add", {"a": 19, "b": 23},
                                   enabled_toolsets=[TEST_TOOLSET])
loop_denied = handle_function_call("zaur_test_add", {"a": 19, "b": 23}, enabled_toolsets=[])
denied = registry.dispatch("zaur_test_add", {"a": 19, "b": 23}, enabled_toolsets=[])
disabled = registry.dispatch("zaur_test_add", {"a": 19, "b": 23},
                              enabled_toolsets=[TEST_TOOLSET], disabled_toolsets=[TEST_TOOLSET])
extra_grant = registry.dispatch("zaur_test_add", {"a": 19, "b": 23},
                                enabled_toolsets=[TEST_TOOLSET, "web"])
unknown_arg = registry.dispatch("zaur_test_add", {"a": 19, "b": 23, "c": 1},
                                enabled_toolsets=[TEST_TOOLSET])
bool_arg = registry.dispatch("zaur_test_add", {"a": True, "b": 23},
                             enabled_toolsets=[TEST_TOOLSET])
out_of_range = registry.dispatch("zaur_test_add", {"a": 1_000_000_001, "b": 23},
                                 enabled_toolsets=[TEST_TOOLSET])
external = locked_session_create_problem({"source": "cli", "toolsets": [TEST_TOOLSET]})
internal = locked_session_create_problem({"source": "cli", "toolsets": [TEST_TOOLSET]}, internal=True)
registry.register(
    name="zaur_test_extra",
    toolset=TEST_TOOLSET,
    schema={"name": "zaur_test_extra", "description": "synthetic extra", "parameters": {"type": "object"}},
    handler=lambda _args: "must not execute",
)
extra_tool = registry.dispatch(
    "zaur_test_extra", {}, enabled_toolsets=[TEST_TOOLSET]
)
bridge_authorized = registry.dispatch(
    "tool_call", {}, enabled_toolsets=[TEST_TOOLSET]
)
bridge_denied = registry.dispatch("tool_call", {}, enabled_toolsets=[])
locked_config = {
    "zaur": {"security_profile": "locked-v1"},
    "model": {"provider": "custom", "default": "qwen3.5:4b", "base_url": "http://127.0.0.1:11434/v1"},
    "fallback_providers": [], "plugins": {"enabled": []}, "mcp_servers": {},
    "agent": {"disabled_toolsets": []}, "platform_toolsets": {"cli": ["terminal"]},
}
server_params = {"source": "oneshot"}
if internal is None:
    server_params["toolsets"] = [TEST_TOOLSET]
policy = build_policy(server_params, locked_config)
record = {"policy": asdict(policy)}

class Bindings:
    def receipt(self, _session_id):
        return type("Receipt", (), {"policy": record["policy"]})()

session_controls.authority_persistence = lambda _authority: type("Store", (), {"bindings": Bindings()})()
connection = object.__new__(session_controls.AuthorityConnection)
connection.authority = SimpleNamespace()
ref = SimpleNamespace(session_id="synthetic-test-session")
session_controls.AuthorityConnection._require_locked_chat_session(connection, ref)
record["policy"] = asdict(replace(policy, toolsets=("web",)))
forged_session_rejected = False
try:
    session_controls.AuthorityConnection._require_locked_chat_session(connection, ref)
except AuthorityRefusal:
    forged_session_rejected = True
print(json.dumps({
    "schema_names": [item["function"]["name"] for item in schemas],
    "default_has_test_tool": "zaur_test_add" in default_tool_names,
    "result": result,
    "loop_result": loop_result,
    "loop_denied": loop_denied,
    "denied": denied,
    "disabled": disabled,
    "extra_grant": extra_grant,
    "unknown_arg": unknown_arg,
    "bool_arg": bool_arg,
    "out_of_range": out_of_range,
    "external_create_rejected": external is not None,
    "internal_create_accepted": internal is None,
    "policy_toolsets": list(policy.toolsets),
    "extra_tool": extra_tool,
    "bridge_authorized": bridge_authorized,
    "bridge_denied": bridge_denied,
    "forged_session_rejected": forged_session_rejected,
}))
"""


def _probe(tmp_path: Path, *, test_profile: bool) -> dict:
    home = tmp_path / "synthetic-home"
    home.mkdir(exist_ok=True)
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(ENGINE_ROOT),
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        # Launcher identity makes the policy locked without reading any user config.
        "ZAUR_CONFIG_FILE": str(tmp_path / "synthetic-config.yaml"),
    }
    if test_profile:
        env["ZAUR_TEST_TOOL_PROFILE"] = "calculator"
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
        f"profile probe failed ({run.returncode}): {run.stderr[-2000:]}"
    )
    return json.loads(run.stdout)


def test_ordinary_locked_profile_has_no_tool_schema_and_denies_dispatch(tmp_path):
    result = _probe(tmp_path, test_profile=False)
    assert result["schema_names"] == []
    assert "explicitly granted" in result["denied"]
    assert result["external_create_rejected"] is True


def test_explicit_calculator_profile_exposes_only_exact_tool_and_validates_args(
    tmp_path,
):
    result = _probe(tmp_path, test_profile=True)
    assert result["schema_names"] == ["zaur_test_add"]
    assert result["default_has_test_tool"] is False
    assert json.loads(result["result"]) == {"result": 42}
    assert json.loads(result["loop_result"]) == {"result": 42}
    assert "not authorized" in result["loop_denied"]
    assert "explicitly granted" in result["denied"]
    assert "explicitly granted" in result["disabled"]
    assert "explicitly granted" in result["extra_grant"]
    assert "Only the explicitly granted" not in result["bridge_authorized"]
    assert "Only the explicitly granted" in result["bridge_denied"]
    assert "exactly integer" in result["unknown_arg"]
    assert "integers" in result["bool_arg"]
    assert "between" in result["out_of_range"]
    assert result["external_create_rejected"] is True
    assert result["internal_create_accepted"] is True
    assert result["policy_toolsets"] == ["zaur-test-calculator"]
    assert "Only the explicitly granted" in result["extra_tool"]
    assert result["forged_session_rejected"] is True

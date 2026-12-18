"""One deterministic, side-effect-free tool for explicitly enabled ZAUR tests."""

from __future__ import annotations

import json
from typing import Any

from hermes_cli.zaur_policy import locked_test_tool_profile_enabled
from tools.registry import registry, tool_error


_LIMIT = 1_000_000_000


def _check_profile() -> bool:
    return locked_test_tool_profile_enabled()


def handle(args: dict[str, Any]) -> str:
    """Return a bounded integer sum; reject every shape outside the strict test contract."""
    if not _check_profile():
        return tool_error("The ZAUR calculator test profile is not enabled.")
    if not isinstance(args, dict) or set(args) != {"a", "b"}:
        return tool_error("Expected exactly integer arguments 'a' and 'b'.")
    a, b = args["a"], args["b"]
    # bool is an int subclass in Python; require exact integers to match JSON Schema semantics.
    if type(a) is not int or type(b) is not int:
        return tool_error("Arguments 'a' and 'b' must be integers.")
    if not (-_LIMIT <= a <= _LIMIT and -_LIMIT <= b <= _LIMIT):
        return tool_error(f"Arguments must be between {-_LIMIT} and {_LIMIT}.")
    return json.dumps({"result": a + b}, separators=(",", ":"))


registry.register(
    name="zaur_test_add",
    toolset="zaur-test-calculator",
    schema={
        "name": "zaur_test_add",
        "description": "Add two bounded integers (ZAUR test profile only).",
        "parameters": {
            "type": "object",
            "properties": {
                "a": {"type": "integer", "minimum": -_LIMIT, "maximum": _LIMIT},
                "b": {"type": "integer", "minimum": -_LIMIT, "maximum": _LIMIT},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
    },
    handler=handle,
    check_fn=_check_profile,
    description="Synthetic addition for ZAUR tool-call tests.",
    max_result_size_chars=64,
    execution_timeout=1.0,
)

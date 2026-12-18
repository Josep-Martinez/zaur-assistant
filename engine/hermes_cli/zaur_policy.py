"""Small, fail-closed policy switches used by the ZAUR integration.

The upstream Hermes runtime remains unchanged when no ZAUR locked profile is active. Importing
this module is cheap; the configuration loader is imported only when a policy check runs.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Mapping
from ipaddress import ip_address
from typing import Any
from urllib.parse import urlsplit


LOCKED_PROFILE = "locked-v1"
TEST_TOOL_PROFILE_ENV = "ZAUR_TEST_TOOL_PROFILE"
TEST_TOOL_PROFILE_NAME = "calculator"
TEST_TOOLSET = "zaur-test-calculator"
TEST_MEMORY_PROFILE_ENV = "ZAUR_TEST_MEMORY_PROFILE"
TEST_MEMORY_PROFILE_NAME = "sqlite-approved"
TEST_MEMORY_TOOLSET = "memory"


def locked_test_tool_profile_enabled() -> bool:
    """Whether this process has the explicit calculator-only test profile.

    This operator launch setting is not a session-create field and is valid only for a locked
    ZAUR runtime.
    """
    return (
        os.environ.get(TEST_TOOL_PROFILE_ENV) == TEST_TOOL_PROFILE_NAME
        and is_locked_mode()
    )


def locked_test_toolsets() -> list[str]:
    """The server-derived selection for an exact operator-started test profile."""
    if locked_test_tool_profile_enabled():
        return [TEST_TOOLSET]
    if locked_test_memory_profile_enabled():
        return [TEST_MEMORY_TOOLSET]
    return []


def locked_test_memory_profile_enabled() -> bool:
    """Whether the isolated, approval-backed synthetic SQLite test profile is active."""
    return (
        os.environ.get(TEST_MEMORY_PROFILE_ENV) == TEST_MEMORY_PROFILE_NAME
        and is_locked_mode()
    )


def locked_test_memory_tool_call_allowed(
    enabled_toolsets: Any, disabled_toolsets: Any = None
) -> bool:
    """Require the operator-started memory profile and its exact single-tool grant."""
    return (
        locked_test_memory_profile_enabled()
        and isinstance(enabled_toolsets, list)
        and enabled_toolsets == [TEST_MEMORY_TOOLSET]
        and (
            disabled_toolsets is None
            or isinstance(disabled_toolsets, list)
            and TEST_MEMORY_TOOLSET not in disabled_toolsets
        )
    )


def locked_test_tool_call_allowed(enabled_toolsets: Any, disabled_toolsets: Any = None) -> bool:
    """Require both explicit process opt-in and the exact frozen session grant at dispatch."""
    return (
        locked_test_tool_profile_enabled()
        and isinstance(enabled_toolsets, list)
        and enabled_toolsets == [TEST_TOOLSET]
        and (disabled_toolsets is None or
             isinstance(disabled_toolsets, list) and TEST_TOOLSET not in disabled_toolsets)
    )

# These are informational or stop controls with no tool, connector, configuration, or host-write
# effect. ZAUR surfaces use this exact allowlist in addition to hiding unsupported commands.
LOCKED_SLASH_COMMANDS = frozenset(
    {"help", "status", "context", "version", "whoami", "stop"}
)

# The only remote turn entry under locked-v1 is a fresh, local CLI/one-shot session. Creation
# options come from the server's config, never from a renderer, shell environment, or RPC caller.
_LOCKED_CREATE_FIELDS = frozenset({"request_id", "source"})
_LOCKED_INTERNAL_CREATE_FIELDS = frozenset({"ignore_rules", "toolsets"})
_LOCKED_CREATE_SOURCES = frozenset({"cli", "oneshot"})

_LOCKED_RPC_METHODS = frozenset(
    {
        # Chat and transport lifecycle.
        "ping",
        "gateway.capabilities",
        "client.capabilities",
        "client.activity",
        "prompt.submit",
        "prompt.receipt",
        "prompt.cancel",
        "prompt.resolve_unknown",
        "approval.pending",
        "approval.respond",
        "clarify.respond",
        "clarify.lock",
        # Session read, navigation and preservation.
        "runtime.describe",
        "session.create",
        "session.branch_stored",
        "session.list",
        "session.most_recent",
        "session.active_list",
        "session.info",
        "session.title",
        "session.archive",
        "session.set_hidden",
        "session.events.since",
        "session.events.stats",
        "session.usage",
        "session.context_breakdown",
        "session.stats",
        "session.account_usage",
        "session.history",
        "session.status",
        "session.export",
        "session.close",
        "session.detach",
        "session.interrupt",
        "session.steer",
        "session.redirect",
        "session.undo",
        "message.react",
        "session.foreign.list",
        "session.foreign.preview",
        "session.control.read",
        # Read-only capabilities that do not enumerate disabled commands or host paths.
        "plugins.list",
        "tools.show",
        "i18n.languages",
        "i18n.catalog",
        "setup.status",
    }
)

_LOCKED_RPC_DENY = frozenset(
    {
        "session.delete",
        "session.prune",
        "session.workspace.move",
        "session.cwd.set",
        "session.automation",
        "session.control",
        "session.foreign.import",
        "shell.exec",
        "complete.path",
        "llm.oneshot",
        "cron.submit",
        "cron.recover",
        "cron.cancel",
        "a2a.forward",
        "kanban.run",
    }
)

_LOCKED_SESSION_MUTATIONS = frozenset(
    {
        "rename",
        "archive",
        "sidebar",
        "branch",
        "rewind",
        "reset",
        "compress",
    }
)


def refuse_locked_launcher(operation: str) -> None:
    """Stop a launcher that exposes an interactive host or administrative surface in locked mode."""
    if is_locked_mode():
        print(
            f"ZAUR locked security profile: {operation} is disabled.",
            file=sys.stderr,
        )
        raise SystemExit(78)


def _runtime_identifies_zaur() -> bool:
    """Whether an installed/runtime launcher has explicitly identified itself as ZAUR."""
    return any(
        os.environ.get(key, "").strip()
        for key in (
            "ZAUR_CONFIG_FILE",
            "ZAUR_DEFAULT_CONFIG_FILE",
        )
    )


def _read_config(
    config: dict[str, Any] | None,
) -> tuple[Mapping[str, Any] | None, bool]:
    """Return ``(config, failed)``; import/load lazily so plain Hermes does not pay for this module."""
    from hermes_cli.config_read_errors import FailedConfigRead

    if config is not None:
        if isinstance(config, FailedConfigRead):
            return None, True
        return (config, False) if isinstance(config, Mapping) else (None, True)
    try:
        from hermes_cli.config import load_config

        loaded = load_config()
    except (Exception, SystemExit):
        return None, True
    if isinstance(loaded, FailedConfigRead):
        return None, True
    return (loaded, False) if isinstance(loaded, Mapping) else (None, True)


def is_locked_mode(config: dict | None = None) -> bool:
    """Return whether the active profile or ZAUR launcher identifies the locked policy.

    Configuration is loaded only on demand. The exact profile key opts an ordinary Hermes runtime
    into locked mode. ZAUR launchers identify themselves with ``ZAUR_CONFIG_FILE`` or
    ``ZAUR_DEFAULT_CONFIG_FILE`` and stay locked even if their profile key is missing or malformed.
    A normal Hermes install with a broken/missing config keeps its upstream behavior.
    """
    # Launcher identity is authoritative: removing or corrupting the profile key must not turn a
    # ZAUR runtime back into the more permissive upstream mode. The managed config audit separately
    # requires the explicit key as a deployment invariant.
    if _runtime_identifies_zaur():
        return True
    resolved, failed = _read_config(config)
    if failed or resolved is None:
        return False
    zaur = resolved.get("zaur")
    return isinstance(zaur, Mapping) and zaur.get("security_profile") == LOCKED_PROFILE


def locked_output_token_limit(config: dict | None = None) -> int | None:
    """Return ZAUR's validated response-token ceiling, or fail closed for bad locked config."""
    runtime_zaur = _runtime_identifies_zaur()
    resolved, failed = _read_config(config)
    zaur = resolved.get("zaur") if isinstance(resolved, Mapping) else None
    locked = runtime_zaur or (
        isinstance(zaur, Mapping) and zaur.get("security_profile") == LOCKED_PROFILE
    )
    if not locked:
        return None
    if failed or not isinstance(zaur, Mapping):
        raise ValueError("locked ZAUR configuration is unavailable")

    raw = zaur.get("max_output_tokens")
    if type(raw) is int:
        limit = raw
    elif isinstance(raw, str) and re.fullmatch(r"[1-9][0-9]{0,4}", raw):
        limit = int(raw)
    else:
        raise ValueError("locked ZAUR output token limit is missing or invalid")
    if not 16 <= limit <= 8192:
        raise ValueError("locked ZAUR output token limit is outside policy")
    return limit


def apply_locked_output_token_limit(agent: Any, config: dict | None = None) -> int | None:
    """Bind the locked profile's output ceiling to every primary request and retry."""
    limit = locked_output_token_limit(config)
    if limit is None:
        return None

    current = getattr(agent, "max_tokens", None)
    effective = min(current, limit) if type(current) is int and current > 0 else limit
    agent._zaur_output_token_limit = limit
    agent.max_tokens = effective
    session_config = getattr(agent, "_session_init_model_config", None)
    if isinstance(session_config, dict):
        session_config["max_tokens"] = effective
    return effective


def clamp_locked_output_tokens(agent: Any, request: dict[str, Any]) -> dict[str, Any]:
    """Clamp the final provider payload after request overrides have been applied."""
    limit = getattr(agent, "_zaur_output_token_limit", None)
    if limit is None:
        return request
    return clamp_output_token_budget(
        limit,
        request,
        default=getattr(agent, "max_tokens", None),
    )


def clamp_output_token_budget(
    limit: int, request: dict[str, Any], *, default: int | None = None
) -> dict[str, Any]:
    """Clamp a payload using a validated output ceiling carried across Relay middleware."""
    if type(limit) is not int or not 16 <= limit <= 8192:
        raise ValueError("locked ZAUR output token limit is invalid")
    if not isinstance(request, dict):
        raise ValueError("locked ZAUR request payload is invalid")

    result = dict(request)
    output_fields = ("max_tokens", "max_completion_tokens", "max_output_tokens")
    present = [field for field in output_fields if field in result]
    if not present:
        result["max_tokens"] = min(default, limit) if type(default) is int and default > 0 else limit
        present = ["max_tokens"]
    for field in present:
        value = result[field]
        if type(value) is not int or value < 1:
            raise ValueError("locked ZAUR request output limit is invalid")
        result[field] = min(value, limit)
    return result


def plugin_is_allowed(name: str, config: dict | None = None) -> bool:
    """Apply ZAUR's exact plugin allowlist while leaving upstream plugin policy untouched otherwise.

    In locked mode, ``plugins.enabled`` must contain the exact plugin identity. An exact identity in
    ``plugins.disabled`` always wins. A broken config on a ZAUR-identified runtime denies loading.
    """
    runtime_zaur = _runtime_identifies_zaur()
    resolved, failed = _read_config(config)
    if failed or resolved is None:
        return not runtime_zaur
    zaur = resolved.get("zaur")
    locked = runtime_zaur or (
        isinstance(zaur, Mapping) and zaur.get("security_profile") == LOCKED_PROFILE
    )
    if not locked:
        return True
    if not isinstance(name, str) or not name:
        return False
    plugins = resolved.get("plugins")
    if not isinstance(plugins, Mapping):
        return False
    enabled = plugins.get("enabled")
    disabled = plugins.get("disabled", [])
    if (
        not isinstance(enabled, list)
        or not all(isinstance(item, str) for item in enabled)
        or not isinstance(disabled, list)
        or not all(isinstance(item, str) for item in disabled)
    ):
        return False
    return name not in disabled and name in enabled


def is_slash_command_allowed(name: str, config: dict | None = None) -> bool:
    """Return whether a slash command can execute under the locked ZAUR profile."""
    if not is_locked_mode(config):
        return True
    return (
        isinstance(name, str)
        and name.strip().lstrip("/").lower() in LOCKED_SLASH_COMMANDS
    )


def locked_session_create_problem(params: Any, *, internal: bool = False) -> str | None:
    """Explain why a session.create request is outside the locked-v1 chat contract.

    ``internal`` is only for the gateway's deterministic policy builder, which adds the safe
    ``ignore_rules`` and server-derived toolsets after validating the wire request. Non-empty
    locked selections are limited to the exact operator-started calculator or approval-backed
    memory test profile.
    """
    if not isinstance(params, Mapping):
        return "creation parameters must be an object"
    allowed = _LOCKED_CREATE_FIELDS | (
        _LOCKED_INTERNAL_CREATE_FIELDS if internal else frozenset()
    )
    unknown = sorted(set(params) - allowed)
    if unknown:
        return f"creation field {unknown[0]!r} is disabled"
    source = params.get("source", "cli")
    if not isinstance(source, str) or source not in _LOCKED_CREATE_SOURCES:
        return "only local cli/oneshot sessions are enabled"
    request_id = params.get("request_id")
    if request_id is not None and (
        not isinstance(request_id, str) or not request_id or len(request_id) > 256
    ):
        return "request_id must be a non-empty string of at most 256 characters"
    if internal:
        if "ignore_rules" in params and params["ignore_rules"] is not True:
            return "ignore_rules is fixed on for locked sessions"
        if "toolsets" in params and params["toolsets"] != locked_test_toolsets():
            return "locked sessions cannot enable caller-selected toolsets"
    return None


def locked_local_model_config_problem(config: Any) -> str | None:
    """Require the live ZAUR route to remain explicit, credential-free, and loopback-only."""
    if not isinstance(config, Mapping):
        return "configuration is not an object"
    model = config.get("model")
    if not isinstance(model, Mapping):
        return "model configuration is missing"
    if str(model.get("provider") or "").strip().lower() != "custom":
        return "model.provider must be custom"
    if not isinstance(model.get("default"), str) or not model["default"].strip():
        return "model.default must name a local model"
    for key in ("api_key", "api_key_from", "key_env", "api_key_env"):
        if model.get(key):
            return f"model.{key} is not permitted"
    raw_url = model.get("base_url")
    if not isinstance(raw_url, str) or not raw_url.strip():
        return "model.base_url is missing"
    inference_profile = os.environ.get("ZAUR_INFERENCE_PROFILE", "")
    if inference_profile == "":
        expected_port = 11434
    elif inference_profile == "macos-isolated-docker":
        # This fixed profile is injected only by ZAUR's network-none macOS test
        # container; its loopback relay is fed through the host's docker-exec stdio broker.
        expected_port = 11435
    else:
        return "ZAUR_INFERENCE_PROFILE is not an authorized locked profile"
    parsed = None
    try:
        parsed = urlsplit(raw_url.strip())
        address = ip_address(parsed.hostname or "")
        local = address.is_loopback
        port = parsed.port
    except (ValueError, TypeError):
        local, port = False, None
    if (
        parsed is None
        or parsed.scheme != "http"
        or not local
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or port != expected_port
    ):
        return f"model.base_url must use the locked loopback inference endpoint on port {expected_port}"
    if config.get("fallback_providers") != []:
        return "fallback_providers must be explicitly empty"
    plugins = config.get("plugins")
    if not isinstance(plugins, Mapping) or plugins.get("enabled") != []:
        return "plugins.enabled must be explicitly empty"
    if config.get("mcp_servers") != {}:
        return "mcp_servers must be explicitly empty"
    return None


def is_rpc_method_allowed(
    name: str, params: dict | None = None, config: dict | None = None
) -> bool:
    """Apply a deny-by-default method policy to both JSON-RPC transports in locked mode.

    Session persistence/navigation and the primary chat admission path stay usable. Host access,
    extension/provider setup, external catalogs/connectors, scheduling, and autonomous control are
    absent from the allowlist so a renderer cannot reach them by calling a hidden RPC directly.
    """
    if not is_locked_mode(config):
        return True
    if not isinstance(name, str) or name in _LOCKED_RPC_DENY:
        return False
    if not isinstance(params, dict):
        if name == "session.create":
            return False
        params = {}
    if name == "session.create":
        return locked_session_create_problem(params) is None
    if name == "session.resume":
        session_id = params.get("session_id")
        return (
            set(params) <= {"session_id", "omit_messages", "display_projection"}
            and isinstance(session_id, str)
            and bool(session_id.strip())
            and len(session_id) <= 256
            and "\0" not in session_id
            and all(
                type(params[key]) is bool
                for key in ("omit_messages", "display_projection")
                if key in params
            )
        )
    if name == "session.branch_stored":
        return False
    if name in {"command.dispatch", "slash.exec"}:
        command = params.get("name") or params.get("command") or ""
        return is_slash_command_allowed(str(command), config)
    if name == "session.mutate":
        return str(params.get("operation") or "") in _LOCKED_SESSION_MUTATIONS
    if name in {"cron.manage", "plugins.manage", "skills.manage"}:
        return str(params.get("action") or "list").strip().lower() == "list"
    if name.startswith("mcp.servers."):
        return name.rsplit(".", 1)[-1] in {"list", "status"}
    # No general permission for session-prefixed methods: new methods must be reviewed before they
    # are exposed in locked mode. Exact session operations above remain available.
    return name in _LOCKED_RPC_METHODS

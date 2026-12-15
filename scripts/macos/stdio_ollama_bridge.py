#!/usr/bin/env python3
"""Experimental, fixed-policy Ollama transport over ``docker exec -i`` stdio.

Run ``broker --container-id <full-id>`` on the Mac. It starts one fixed command in
the already-running ZAUR container and proxies only validated chat requests to the
host's Ollama loopback listener. The in-container ``bridge`` mode exposes a tiny
HTTP endpoint on the container namespace's IPv4 loopback only.

This module is a transport prototype. Its presence does not configure Docker, prove
network isolation, or make an otherwise unconfined runtime safe.
"""

from __future__ import annotations

import argparse
import base64
import binascii
from dataclasses import dataclass, field
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import math
import os
import queue
import re
import select
import signal
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import IO, Any, Mapping, cast


PROTOCOL_VERSION = 1
UPSTREAM_HOST = "127.0.0.1"
UPSTREAM_PORT = 11434
UPSTREAM_PATH = "/api/chat"
UPSTREAM_STREAM_CONTENT_TYPE = "application/x-ndjson"
BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 11435
BRIDGE_PATH = "/v1/chat/completions"
HEALTH_PATH = "/health"
CONTAINER_BRIDGE_PATH = "/opt/zaur/scripts/macos/stdio_ollama_bridge.py"
MAX_BODY_BYTES = 2 * 1024 * 1024
MAX_FRAME_BYTES = MAX_BODY_BYTES + 64 * 1024
MAX_RESPONSE_BYTES = 16 * 1024 * 1024
MAX_NDJSON_LINE_BYTES = 64 * 1024
MAX_STRUCTURED_SCHEMA_BYTES = 8 * 1024
MAX_STRUCTURED_RESPONSE_BYTES = 256 * 1024
MAX_STRUCTURED_SCHEMA_DEPTH = 8
MAX_STRUCTURED_JSON_DEPTH = 24
MAX_STRUCTURED_SCHEMA_NODES = 128
MAX_STRUCTURED_VALUE_NODES = 2048
MAX_STRUCTURED_PROPERTIES = 64
MAX_STRUCTURED_ARRAY_ITEMS = 256
MAX_STRUCTURED_STRING_CHARS = 16_384
MAX_STRUCTURED_NUMBER_ABS = 1_000_000_000_000_000
MAX_TOOL_SCHEMA_BYTES = 8 * 1024
MAX_TOOL_ARGUMENT_BYTES = 2 * 1024
MAX_TOOL_RESULT_CHARS = 512
TEST_TOOL_PROFILE_ENV = "ZAUR_TEST_TOOL_PROFILE"
TEST_TOOL_PROFILE = "calculator"
TEST_MEMORY_PROFILE_ENV = "ZAUR_TEST_MEMORY_PROFILE"
TEST_MEMORY_PROFILE = "sqlite-approved"
TEST_TOOL_NAME = "zaur_test_add"
TEST_MEMORY_TOOL_NAME = "memory"
TEST_TOOL_LIMIT = 1_000_000_000
MAX_MEMORY_ARGUMENT_TEXT_CHARS = 1_024
FRAME_CHUNK_BYTES = 24 * 1024
HTTP_TIMEOUT_SECONDS = 180.0
HTTP_REQUEST_READ_TIMEOUT_SECONDS = 30.0
HEALTH_TIMEOUT_SECONDS = 4.0
MAX_MODEL_OUTPUT_TOKENS = 768
HANDSHAKE_TIMEOUT_SECONDS = 10.0
PARTIAL_FRAME_TIMEOUT_SECONDS = 30.0
MAX_MESSAGES = 64
MAX_MESSAGE_CHARS = 256_000
CONTAINER_ID_RE = re.compile(r"^[0-9a-f]{64}$")
REQUEST_ID_RE = re.compile(r"^[0-9a-f]{32}$")
MODEL_NAME_RE = re.compile(
    r"^[a-zA-Z0-9][a-zA-Z0-9._/-]{0,127}:[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$"
)

ALLOWED_CHAT_FIELDS = {
    "model",
    "messages",
    "stream",
    "stream_options",
    "options",
    "max_tokens",
    "temperature",
    "top_p",
    "stop",
    "presence_penalty",
    "frequency_penalty",
    "seed",
    "response_format",
    "reasoning_effort",
    "reasoning",
    "tools",
}
ALLOWED_ROLES = {"system", "user", "assistant"}
POLICY_REASON_CODES = {
    "body size outside limit": "body_limit",
    "body must be valid JSON": "body_json",
    "body must be a JSON object": "body_shape",
    "unsupported chat field": "unsupported_field",
    "only the configured local model is allowed": "model_rejected",
    "only the configured Ollama context is allowed": "context_rejected",
    "messages outside allowed limits": "messages_limit",
    "message shape is not allowed": "message_shape",
    "message role is not allowed": "message_role",
    "message content must be plain text": "message_content",
    "message content exceeds limit": "message_limit",
    "total message content exceeds limit": "content_limit",
    "stream must be boolean": "stream_type",
    "max_tokens outside allowed range": "max_tokens_range",
    "response_format is not allowed": "response_format",
    "response schema is invalid": "response_schema_invalid",
    "structured response exceeds size limit": "structured_response_limit",
    "structured response is invalid JSON": "structured_response_json",
    "structured response does not match schema": "structured_response_schema",
    "tools are not allowed": "tools_rejected",
    "tool schema is invalid": "tool_schema_invalid",
    "tool call is invalid": "tool_call_invalid",
    "tool call shape is invalid": "tool_call_shape",
    "tool call contains content": "tool_call_content",
    "tool call arguments are invalid": "tool_call_arguments",
    "tool call arguments exceed limit": "tool_call_arguments_limit",
    "tool action is invalid": "tool_action_invalid",
    "tool target is invalid": "tool_target_invalid",
    "tool arguments text types are invalid": "tool_arguments_types",
    "tool arguments text is missing": "tool_arguments_missing_text",
    "tool arguments fields are inconsistent": "tool_arguments_inconsistent",
    "tool call conflicts with preceding content or another call": "tool_call_conflict",
    "assistant content followed a tool call": "tool_call_after_call",
    "tool arguments shape is invalid": "tool_arguments_shape",
    "tool arguments types are invalid": "tool_arguments_types",
    "tool arguments are outside allowed bounds": "tool_arguments_bounds",
    "tool result is invalid": "tool_result_invalid",
    "native Ollama event size is outside limits": "ollama_event_size",
    "native Ollama event is invalid JSON": "ollama_event_json",
    "native Ollama event is not an object": "ollama_event_shape",
    "native Ollama response has unexpected fields": "ollama_response_fields",
    "native Ollama response used an unexpected model": "ollama_response_model",
    "native Ollama response timestamp is invalid": "ollama_response_timestamp",
    "native Ollama assistant message is invalid": "ollama_response_message",
    "native Ollama completion flag is invalid": "ollama_completion_flag",
    "native Ollama completion reason is invalid": "ollama_completion_reason",
    "native Ollama usage metric is invalid": "ollama_usage_metric",
    "native Ollama completion usage is missing": "ollama_usage_missing",
    "native Ollama cached usage is invalid": "ollama_usage_cached",
    "native Ollama output exceeded the configured limit": "ollama_output_limit",
    "native Ollama emitted final metadata before completion": "ollama_early_final_metadata",
    "native Ollama stream was incomplete": "ollama_stream_incomplete",
    "native Ollama sent data after completion": "ollama_stream_after_done",
    "native Ollama event exceeds limit": "ollama_event_limit",
    "inference response exceeds limit": "response_limit",
    "native Ollama response is invalid JSON": "ollama_response_json",
    "native Ollama response is not an object": "ollama_response_shape",
    "native Ollama response is incomplete": "ollama_response_incomplete",
    "reasoning_effort must be none": "reasoning_effort",
    "reasoning config is not allowed": "reasoning_rejected",
    "request route is not allowed": "route_rejected",
    "request body must be text": "body_type",
    "unexpected request frame fields": "frame_fields",
    "unexpected frame type": "frame_type",
    "invalid request id": "request_id",
    "request body must be valid UTF-8": "body_encoding",
}


def selected_test_tool_profile(env: Mapping[str, str] | None = None) -> str | None:
    """Return one explicitly selected isolated test tool profile, if unambiguous."""
    source = os.environ if env is None else env
    calculator = source.get(TEST_TOOL_PROFILE_ENV, "")
    memory = source.get(TEST_MEMORY_PROFILE_ENV, "")
    if calculator == TEST_TOOL_PROFILE and not memory:
        return TEST_TOOL_PROFILE
    if memory == TEST_MEMORY_PROFILE and not calculator:
        return TEST_MEMORY_PROFILE
    return None


def test_tool_profile_enabled(env: Mapping[str, str] | None = None) -> bool:
    """Whether one explicitly selected isolated test tool profile is active."""
    return selected_test_tool_profile(env) is not None


def _test_tool_schema() -> dict[str, Any]:
    """Server-owned canonical schema; caller descriptions and schemas are never trusted."""
    limit = TEST_TOOL_LIMIT
    return {
        "type": "function",
        "function": {
            "name": TEST_TOOL_NAME,
            "description": "Add two bounded integers (ZAUR test profile only).",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {"type": "integer", "minimum": -limit, "maximum": limit},
                    "b": {"type": "integer", "minimum": -limit, "maximum": limit},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        },
    }


def _test_memory_tool_schema() -> dict[str, Any]:
    """Canonical schema copied from the narrowly gated Hermes memory profile."""
    return {
        "type": "function",
        "function": {
            "name": TEST_MEMORY_TOOL_NAME,
            "description": (
                "Proposal only; operator approval required. New preference: target='user'. "
                "Change a saved fact with patch; never add a conflict. Copy exact old_text; "
                "ask if unclear. «Ventana» → «pasillo» = patch."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["add", "patch", "remove"],
                        "description": "Add, replace, or remove an entry.",
                    },
                    "target": {
                        "type": "string",
                        "enum": ["memory", "user"],
                        "description": "The enabled memory store.",
                    },
                    "content": {
                        "type": "string",
                        "description": "New text for add or replacement text for patch.",
                    },
                    "old_text": {
                        "type": "string",
                        "description": "Exact existing text to patch or remove.",
                    },
                },
                "required": ["action", "target"],
                "additionalProperties": False,
            },
        },
    }


def _selected_tool_schema(profile: str | None) -> dict[str, Any]:
    if profile == TEST_TOOL_PROFILE:
        return _test_tool_schema()
    if profile == TEST_MEMORY_PROFILE:
        return _test_memory_tool_schema()
    raise ProtocolError("tools are not allowed")


def _validate_test_tool_request(
    tools: Any, *, profile: str | None
) -> list[dict[str, Any]]:
    if profile is None:
        raise ProtocolError("tools are not allowed")
    canonical = _selected_tool_schema(profile)
    try:
        raw = json.dumps(tools, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    except (TypeError, ValueError, UnicodeEncodeError):
        raise ProtocolError("tool schema is invalid") from None
    if len(raw) > MAX_TOOL_SCHEMA_BYTES or tools != [canonical]:
        raise ProtocolError("tool schema is invalid")
    return [canonical]


def _validate_test_tool_arguments(arguments: Any) -> dict[str, int]:
    if not isinstance(arguments, dict) or set(arguments) != {"a", "b"}:
        raise ProtocolError("tool arguments shape is invalid")
    if any(type(arguments[key]) is not int for key in ("a", "b")):
        raise ProtocolError("tool arguments types are invalid")
    if any(abs(arguments[key]) > TEST_TOOL_LIMIT for key in ("a", "b")):
        raise ProtocolError("tool arguments are outside allowed bounds")
    return {"a": arguments["a"], "b": arguments["b"]}


def _validate_memory_tool_arguments(arguments: Any) -> dict[str, str]:
    if (
        not isinstance(arguments, dict)
        or not {"action", "target"}.issubset(arguments)
        or set(arguments) - {"action", "target", "content", "old_text"}
    ):
        raise ProtocolError("tool arguments shape is invalid")
    action = arguments["action"]
    target = arguments["target"]
    if not isinstance(action, str) or action not in {"add", "patch", "remove"}:
        raise ProtocolError("tool action is invalid")
    if not isinstance(target, str) or target not in {"memory", "user"}:
        raise ProtocolError("tool target is invalid")
    content = arguments.get("content", "")
    old_text = arguments.get("old_text", "")
    if (
        not isinstance(content, str)
        or not isinstance(old_text, str)
    ):
        raise ProtocolError("tool arguments text types are invalid")
    if (
        len(content) > MAX_MEMORY_ARGUMENT_TEXT_CHARS
        or len(old_text) > MAX_MEMORY_ARGUMENT_TEXT_CHARS
    ):
        raise ProtocolError("tool call arguments exceed limit")
    if (action in {"add", "patch"} and not content.strip()) or (
        action in {"patch", "remove"} and not old_text.strip()
    ):
        raise ProtocolError("tool arguments text is missing")
    if (action == "add" and old_text) or (action == "remove" and content):
        raise ProtocolError("tool arguments fields are inconsistent")
    result = {"action": action, "target": target}
    if "content" in arguments:
        result["content"] = content
    if "old_text" in arguments:
        result["old_text"] = old_text
    return result


def _validate_selected_tool_arguments(
    arguments: Any, profile: str | None = None
) -> dict[str, Any]:
    selected = selected_test_tool_profile() if profile is None else profile
    if selected == TEST_TOOL_PROFILE:
        return _validate_test_tool_arguments(arguments)
    if selected == TEST_MEMORY_PROFILE:
        return _validate_memory_tool_arguments(arguments)
    raise ProtocolError("tool call shape is invalid")


def _selected_tool_name(profile: str | None = None) -> str:
    selected = selected_test_tool_profile() if profile is None else profile
    if selected == TEST_TOOL_PROFILE:
        return TEST_TOOL_NAME
    if selected == TEST_MEMORY_PROFILE:
        return TEST_MEMORY_TOOL_NAME
    raise ProtocolError("tool call shape is invalid")


def _validate_tool_history(messages: list[dict[str, Any]]) -> None:
    """Validate the single-tool request/result pair Hermes replays on the next turn."""
    profile = selected_test_tool_profile()
    pending: str | None = None
    for message in messages:
        role = message.get("role")
        if role == "assistant" and "tool_calls" in message:
            if pending is not None or set(message) != {"role", "content", "tool_calls"}:
                raise ProtocolError("tool call is invalid")
            if message.get("content") not in (None, ""):
                raise ProtocolError("tool call is invalid")
            calls = message.get("tool_calls")
            if not isinstance(calls, list) or len(calls) != 1:
                raise ProtocolError("tool call is invalid")
            call = calls[0]
            if (
                not isinstance(call, dict)
                or set(call) != {"id", "type", "function"}
                or call.get("type") != "function"
                or not isinstance(call.get("id"), str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", call["id"])
                or not isinstance(call.get("function"), dict)
                or set(call["function"]) != {"name", "arguments"}
                or call["function"].get("name") != _selected_tool_name(profile)
                or not isinstance(call["function"].get("arguments"), str)
            ):
                raise ProtocolError("tool call is invalid")
            encoded = call["function"]["arguments"].encode("utf-8")
            if len(encoded) > MAX_TOOL_ARGUMENT_BYTES:
                raise ProtocolError("tool call is invalid")
            try:
                args = json.loads(
                    encoded.decode("utf-8"),
                    parse_constant=_reject_json_constant,
                    object_pairs_hook=_unique_object,
                )
            except (UnicodeDecodeError, json.JSONDecodeError, ProtocolError):
                raise ProtocolError("tool call is invalid") from None
            _validate_selected_tool_arguments(args, profile)
            pending = call["id"]
        elif role == "tool":
            if (
                pending is None
                or set(message) != {"role", "tool_call_id", "content"}
                or message.get("tool_call_id") != pending
                or not isinstance(message.get("content"), str)
                or len(message["content"]) > MAX_TOOL_RESULT_CHARS
            ):
                raise ProtocolError("tool result is invalid")
            content = message["content"]
            try:
                result = json.loads(content, parse_constant=_reject_json_constant)
            except (json.JSONDecodeError, ProtocolError):
                if not content.startswith("Error:"):
                    raise ProtocolError("tool result is invalid") from None
            else:
                if profile == TEST_TOOL_PROFILE:
                    if (
                        not isinstance(result, dict)
                        or set(result) != {"result"}
                        or type(result["result"]) is not int
                        or abs(result["result"]) > TEST_TOOL_LIMIT * 2
                    ):
                        raise ProtocolError("tool result is invalid")
                elif profile == TEST_MEMORY_PROFILE:
                    if not isinstance(result, dict):
                        raise ProtocolError("tool result is invalid")
                else:
                    raise ProtocolError("tool result is invalid")
            pending = None
        elif pending is not None:
            raise ProtocolError("tool result is invalid")
    if pending is not None:
        raise ProtocolError("tool result is invalid")


class ProtocolError(ValueError):
    """Invalid or out-of-policy transport input."""


class BrokerShutdown(Exception):
    """Bounded signal-driven shutdown of the host transport broker."""


def _apply_request_deadline(
    connection: http.client.HTTPConnection, deadline: float
) -> None:
    """Apply the remaining total request budget to connects, headers, and body reads."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("inference deadline exceeded")
    connection.timeout = remaining
    sock = getattr(connection, "sock", None)
    if sock is not None:
        sock.settimeout(remaining)


def _policy_reason_code(error: ProtocolError) -> str:
    """Return a fixed diagnostic label without copying request data into logs."""
    return POLICY_REASON_CODES.get(str(error), "unclassified")


def _client_policy_error(error: ProtocolError) -> str:
    """Return a sanitized response that cannot be mistaken for context overflow."""
    code = _policy_reason_code(error)
    if code in {
        "tools_rejected",
        "tool_schema_invalid",
        "tool_call_invalid",
        "tool_call_shape",
        "tool_call_content",
        "tool_call_arguments",
        "tool_call_arguments_limit",
        "tool_call_conflict",
        "tool_call_after_call",
        "tool_arguments_shape",
        "tool_arguments_types",
        "tool_arguments_bounds",
        "tool_action_invalid",
        "tool_target_invalid",
        "tool_arguments_missing_text",
        "tool_arguments_inconsistent",
        "tool_result_invalid",
    }:
        return "unsupported parameter: tools"
    if code == "unsupported_field":
        return "unsupported parameter: request"
    return "invalid request field"


def _record_container_rejection(error: ProtocolError, body: bytes = b"") -> None:
    """Record only a fixed reason code in the ZAUR-owned state volume."""
    root = Path(os.environ.get("HERMES_HOME", "/var/lib/zaur/hermes"))
    path = root / "logs" / "zaur-inference-policy.log"
    fields = ""
    if str(error) == "unsupported chat field":
        try:
            value = json.loads(body)
            if isinstance(value, dict):
                names = sorted(
                    key
                    for key in value
                    if isinstance(key, str)
                    and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", key)
                )
                fields = " fields=" + ",".join(names[:16])
        except (UnicodeDecodeError, json.JSONDecodeError):
            fields = " fields=unparseable"
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(
            path,
            os.O_CREAT | os.O_APPEND | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        try:
            os.fchmod(descriptor, 0o600)
            os.write(
                descriptor,
                (
                    f"component=container-http reason={_policy_reason_code(error)}"
                    f"{fields}\n"
                ).encode("ascii"),
            )
        finally:
            os.close(descriptor)
    except OSError:
        pass


def _record_context_metrics(
    body: bytes,
    *,
    actual_prompt_tokens: int | None = None,
    actual_completion_tokens: int | None = None,
) -> None:
    """Append numeric-only context accounting; prompt and response text never leave memory."""
    try:
        payload = json.loads(body.decode("utf-8"))
        messages = payload["messages"]
        system_text = "\n".join(
            message["content"]
            for message in messages
            if message.get("role") == "system"
        )
        non_system_text = "\n".join(
            message["content"]
            for message in messages
            if message.get("role") != "system"
        )
        last_user_text = next(
            (
                message["content"]
                for message in reversed(messages)
                if message.get("role") == "user"
            ),
            "",
        )
        memory_text_chars = sum(
            len(match.group(1))
            for match in re.finditer(
                r"<memory-context>\s*(.*?)\s*</memory-context>",
                "\n".join(message["content"] for message in messages),
                flags=re.DOTALL,
            )
        )
        schemas = payload.get("tools", [])
        schema_bytes = len(
            json.dumps(schemas, ensure_ascii=False, separators=(",", ":")).encode(
                "utf-8"
            )
        )
        context = configured_context()
        output_reserve = payload.get("max_tokens", configured_max_output_tokens())
        # This is deliberately labelled an estimate; Qwen/Ollama tokenization differs
        # from a character heuristic. Ollama's prompt_eval_count is recorded separately.
        system_est = math.ceil(len(system_text) / 4)
        history_est = math.ceil(len(non_system_text) / 4)
        user_est = math.ceil(len(last_user_text) / 4)
        memory_est = math.ceil(memory_text_chars / 4)
        schema_est = math.ceil(schema_bytes / 4)
        estimated_total = system_est + history_est + schema_est
        safety_margin = 256
        fields = {
            "context_configured": context,
            "context_sent": context,
            "context_effective": -1,
            "system_prompt_tokens_estimate": system_est,
            "personality_tokens_estimate": -1,
            "permanent_instructions_tokens_estimate": -1,
            "history_tokens_estimate": history_est,
            "latest_user_tokens_estimate": user_est,
            "memory_tokens_estimate": memory_est,
            "tool_count": len(schemas),
            "tool_schema_bytes": schema_bytes,
            "tool_schema_tokens_estimate": schema_est,
            "output_reserved_tokens": output_reserve,
            "reasoning_budget_tokens": 0,
            "safety_margin_tokens": safety_margin,
            "total_tokens_estimate": estimated_total,
            "available_after_reserve_estimate": context
            - output_reserve
            - safety_margin
            - estimated_total,
            "ollama_prompt_eval_tokens": (
                actual_prompt_tokens if actual_prompt_tokens is not None else -1
            ),
            "ollama_eval_tokens": (
                actual_completion_tokens if actual_completion_tokens is not None else -1
            ),
        }
        record = "event=context_budget " + " ".join(
            f"{name}={value}" for name, value in fields.items()
        )
    except (KeyError, TypeError, ValueError, UnicodeDecodeError, ProtocolError):
        return
    root = Path(os.environ.get("HERMES_HOME", "/var/lib/zaur/hermes"))
    path = root / "logs" / "zaur-context-budget.log"
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(
            path,
            os.O_CREAT | os.O_APPEND | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        try:
            os.fchmod(descriptor, 0o600)
            os.write(descriptor, (record + "\n").encode("ascii"))
        finally:
            os.close(descriptor)
    except OSError:
        pass


def _sse_usage_metrics(chunk: bytes) -> tuple[int, int] | None:
    """Extract token counters from one bounded OpenAI usage SSE event only."""
    if b'"usage"' not in chunk or not chunk.startswith(b"data: "):
        return None
    for line in chunk.splitlines():
        if not line.startswith(b"data: "):
            continue
        try:
            event = json.loads(line[6:])
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        usage = event.get("usage") if isinstance(event, dict) else None
        if not isinstance(usage, dict):
            continue
        prompt = usage.get("prompt_tokens")
        completion = usage.get("completion_tokens")
        if (
            type(prompt) is int
            and prompt >= 0
            and type(completion) is int
            and completion >= 0
        ):
            return prompt, completion
    return None


def configured_model(env: Mapping[str, str] | None = None) -> str:
    """Read the model name injected by the trusted central runtime configuration."""
    source = os.environ if env is None else env
    model = source.get("ZAUR_MODEL_NAME", "").strip()
    if not MODEL_NAME_RE.fullmatch(model):
        raise ProtocolError("ZAUR_MODEL_NAME is missing or invalid")
    return model


def configured_context(env: Mapping[str, str] | None = None) -> int:
    """Read and validate the fixed context size injected by ZAUR's trusted runtime."""
    source = os.environ if env is None else env
    raw = source.get("ZAUR_MODEL_CONTEXT", "")
    if raw != "4096":
        raise ProtocolError("ZAUR_MODEL_CONTEXT is missing or invalid")
    return 4096


def configured_max_output_tokens(env: Mapping[str, str] | None = None) -> int:
    """Read the fixed, bounded output budget injected by ZAUR's trusted runtime."""
    source = os.environ if env is None else env
    raw = source.get("ZAUR_MODEL_MAX_OUTPUT_TOKENS", "")
    if raw != str(MAX_MODEL_OUTPUT_TOKENS):
        raise ProtocolError("ZAUR_MODEL_MAX_OUTPUT_TOKENS is missing or invalid")
    return MAX_MODEL_OUTPUT_TOKENS


def _read_exact(
    stream: IO[bytes], count: int, *, deadline: float | None = None
) -> bytes:
    parts: list[bytes] = []
    remaining = count
    while remaining:
        if deadline is not None:
            try:
                descriptor = stream.fileno()
            except (AttributeError, OSError):
                raise ProtocolError(
                    "frame deadline requires a selectable pipe"
                ) from None
            timeout = deadline - time.monotonic()
            if timeout <= 0 or not select.select([descriptor], [], [], timeout)[0]:
                raise ProtocolError("frame read deadline exceeded")
        read_once = getattr(stream, "read1", stream.read)
        part = read_once(remaining)
        if not part:
            if remaining == count:
                return b""
            raise EOFError("truncated frame")
        parts.append(part)
        remaining -= len(part)
    return b"".join(parts)


def read_frame(
    stream: IO[bytes],
    *,
    max_bytes: int = MAX_FRAME_BYTES,
    partial_timeout: float | None = None,
) -> dict[str, Any] | None:
    """Read one frame; bound a frame after its first byte without timing out idle pipes."""
    first = _read_exact(stream, 1)
    if not first:
        return None
    deadline = (
        time.monotonic() + partial_timeout if partial_timeout is not None else None
    )
    try:
        header = first + _read_exact(stream, 3, deadline=deadline)
    except EOFError:
        raise ProtocolError("truncated frame header") from None
    size = int.from_bytes(header, "big")
    if size < 2 or size > max_bytes:
        raise ProtocolError("frame size outside limit")
    try:
        raw = _read_exact(stream, size, deadline=deadline)
    except EOFError:
        raise ProtocolError("truncated frame payload") from None
    if not raw:
        raise EOFError("truncated frame payload")
    try:
        value = json.loads(
            raw.decode("utf-8"),
            parse_constant=_reject_json_constant,
            object_pairs_hook=_unique_object,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ProtocolError):
        raise ProtocolError("invalid frame JSON") from None
    if not isinstance(value, dict):
        raise ProtocolError("frame must be a JSON object")
    return value


def _reject_json_constant(value: str) -> None:
    raise ProtocolError(f"invalid JSON constant: {value}")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ProtocolError("duplicate JSON object key")
        value[key] = item
    return value


def _json_nesting_exceeds(raw: str, limit: int) -> bool:
    """Bound JSON parser nesting without counting delimiters inside strings."""
    depth = 0
    quoted = False
    escaped = False
    for char in raw:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > limit:
                return True
        elif char in "]}":
            depth -= 1
    return False


def _is_json_number(value: Any) -> bool:
    if type(value) is int:
        return abs(value) <= MAX_STRUCTURED_NUMBER_ABS
    return type(value) is float and math.isfinite(value)


def _matches_json_type(value: Any, schema_type: str) -> bool:
    if schema_type == "object":
        return isinstance(value, dict)
    if schema_type == "array":
        return isinstance(value, list)
    if schema_type == "string":
        return isinstance(value, str)
    if schema_type == "integer":
        return type(value) is int
    if schema_type == "number":
        return _is_json_number(value)
    if schema_type == "boolean":
        return type(value) is bool
    return schema_type == "null" and value is None


def _validate_schema_node(schema: Any, *, depth: int, state: dict[str, int]) -> None:
    """Validate the deliberately small, recursive JSON Schema subset accepted here."""
    state["nodes"] += 1
    if (
        depth > MAX_STRUCTURED_SCHEMA_DEPTH
        or state["nodes"] > MAX_STRUCTURED_SCHEMA_NODES
        or not isinstance(schema, dict)
    ):
        raise ProtocolError("response schema is invalid")
    common = {"type", "enum", "title", "description"}
    schema_type = schema.get("type")
    if not isinstance(schema_type, str) or schema_type not in {
        "object",
        "array",
        "string",
        "integer",
        "number",
        "boolean",
        "null",
    }:
        raise ProtocolError("response schema is invalid")
    for metadata in ("title", "description"):
        value = schema.get(metadata)
        if metadata in schema and (not isinstance(value, str) or len(value) > 256):
            raise ProtocolError("response schema is invalid")

    allowed = set(common)
    if schema_type == "object":
        allowed.update({"properties", "required", "additionalProperties"})
        properties = schema.get("properties")
        required = schema.get("required")
        if (
            not isinstance(properties, dict)
            or len(properties) > MAX_STRUCTURED_PROPERTIES
            or schema.get("additionalProperties") is not False
            or not isinstance(required, list)
            or any(not isinstance(key, str) for key in required)
            or len(required) != len(set(required))
            or not set(required).issubset(properties)
            or any(not isinstance(key, str) or len(key) > 128 for key in properties)
        ):
            raise ProtocolError("response schema is invalid")
        for child in properties.values():
            _validate_schema_node(child, depth=depth + 1, state=state)
    elif schema_type == "array":
        allowed.update({"items", "minItems", "maxItems"})
        if "items" not in schema:
            raise ProtocolError("response schema is invalid")
        minimum = schema.get("minItems", 0)
        maximum = schema.get("maxItems", MAX_STRUCTURED_ARRAY_ITEMS)
        if (
            type(minimum) is not int
            or type(maximum) is not int
            or not 0 <= minimum <= maximum <= MAX_STRUCTURED_ARRAY_ITEMS
        ):
            raise ProtocolError("response schema is invalid")
        _validate_schema_node(schema["items"], depth=depth + 1, state=state)
    elif schema_type == "string":
        allowed.update({"minLength", "maxLength"})
        minimum = schema.get("minLength", 0)
        maximum = schema.get("maxLength", MAX_STRUCTURED_STRING_CHARS)
        if (
            type(minimum) is not int
            or type(maximum) is not int
            or not 0 <= minimum <= maximum <= MAX_STRUCTURED_STRING_CHARS
        ):
            raise ProtocolError("response schema is invalid")
    elif schema_type in {"integer", "number"}:
        allowed.update({"minimum", "maximum"})
        minimum = schema.get("minimum", -MAX_STRUCTURED_NUMBER_ABS)
        maximum = schema.get("maximum", MAX_STRUCTURED_NUMBER_ABS)
        if (
            not _is_json_number(minimum)
            or not _is_json_number(maximum)
            or not -MAX_STRUCTURED_NUMBER_ABS
            <= minimum
            <= maximum
            <= MAX_STRUCTURED_NUMBER_ABS
        ):
            raise ProtocolError("response schema is invalid")
    if set(schema) - allowed:
        raise ProtocolError("response schema is invalid")

    if "enum" in schema:
        values = schema["enum"]
        if (
            not isinstance(values, list)
            or not 1 <= len(values) <= 64
            or any(isinstance(value, (dict, list)) for value in values)
            or any(not _matches_json_type(value, schema_type) for value in values)
        ):
            raise ProtocolError("response schema is invalid")


def validate_response_format(value: Any) -> dict[str, Any]:
    """Accept only strict named JSON Schema responses from a bounded keyword subset."""
    if (
        not isinstance(value, dict)
        or set(value) != {"type", "json_schema"}
        or value.get("type") != "json_schema"
    ):
        raise ProtocolError("response_format is not allowed")
    spec = value.get("json_schema")
    if (
        not isinstance(spec, dict)
        or set(spec) != {"name", "strict", "schema"}
        or not isinstance(spec.get("name"), str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", spec["name"])
        or spec.get("strict") is not True
    ):
        raise ProtocolError("response schema is invalid")
    schema = spec.get("schema")
    try:
        encoded = json.dumps(
            schema, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError):
        raise ProtocolError("response schema is invalid") from None
    if len(encoded) > MAX_STRUCTURED_SCHEMA_BYTES or _json_nesting_exceeds(
        encoded.decode("utf-8"), MAX_STRUCTURED_JSON_DEPTH
    ):
        raise ProtocolError("response schema is invalid")
    _validate_schema_node(schema, depth=0, state={"nodes": 0})
    return schema


def _validate_json_value(
    value: Any, schema: Mapping[str, Any], *, depth: int, state: dict[str, int]
) -> None:
    state["nodes"] += 1
    if (
        depth > MAX_STRUCTURED_SCHEMA_DEPTH
        or state["nodes"] > MAX_STRUCTURED_VALUE_NODES
    ):
        raise ProtocolError("structured response does not match schema")
    schema_type = schema["type"]
    if not _matches_json_type(value, schema_type):
        raise ProtocolError("structured response does not match schema")
    if "enum" in schema and not any(
        type(value) is type(item) and value == item for item in schema["enum"]
    ):
        raise ProtocolError("structured response does not match schema")
    if schema_type == "object":
        properties = schema["properties"]
        required = schema["required"]
        if (
            len(value) > MAX_STRUCTURED_PROPERTIES
            or set(value) - set(properties)
            or set(required) - set(value)
        ):
            raise ProtocolError("structured response does not match schema")
        for key, child in value.items():
            _validate_json_value(child, properties[key], depth=depth + 1, state=state)
    elif schema_type == "array":
        if (
            not schema.get("minItems", 0)
            <= len(value)
            <= schema.get("maxItems", MAX_STRUCTURED_ARRAY_ITEMS)
        ):
            raise ProtocolError("structured response does not match schema")
        for item in value:
            _validate_json_value(item, schema["items"], depth=depth + 1, state=state)
    elif schema_type == "string":
        if (
            not schema.get("minLength", 0)
            <= len(value)
            <= schema.get("maxLength", MAX_STRUCTURED_STRING_CHARS)
        ):
            raise ProtocolError("structured response does not match schema")
    elif schema_type in {"integer", "number"}:
        if (
            abs(value) > MAX_STRUCTURED_NUMBER_ABS
            or value < schema.get("minimum", -MAX_STRUCTURED_NUMBER_ABS)
            or value > schema.get("maximum", MAX_STRUCTURED_NUMBER_ABS)
        ):
            raise ProtocolError("structured response does not match schema")


def validate_structured_response(content: str, schema: Mapping[str, Any]) -> Any:
    """Parse and deterministically validate the complete, bounded JSON response."""
    try:
        raw = content.encode("utf-8")
    except UnicodeEncodeError:
        raise ProtocolError("structured response is invalid JSON") from None
    if (
        not raw
        or len(raw) > MAX_STRUCTURED_RESPONSE_BYTES
        or _json_nesting_exceeds(content, MAX_STRUCTURED_JSON_DEPTH)
    ):
        raise ProtocolError("structured response exceeds size limit")
    try:
        value = json.loads(
            content,
            parse_constant=_reject_json_constant,
            object_pairs_hook=_unique_object,
        )
    except (json.JSONDecodeError, ProtocolError, RecursionError):
        raise ProtocolError("structured response is invalid JSON") from None
    _validate_json_value(value, schema, depth=0, state={"nodes": 0})
    return value


def write_frame(
    stream: IO[bytes], value: Mapping[str, Any], *, lock: threading.Lock | None = None
) -> None:
    """Write one canonical JSON frame with a four-byte network-order length."""
    try:
        payload = json.dumps(
            dict(value), separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError):
        raise ProtocolError("frame is not serializable JSON") from None
    if not 2 <= len(payload) <= MAX_FRAME_BYTES:
        raise ProtocolError("frame size outside limit")
    frame = len(payload).to_bytes(4, "big") + payload
    if lock is None:
        stream.write(frame)
        stream.flush()
    else:
        with lock:
            stream.write(frame)
            stream.flush()


def _expect_number(
    payload: Mapping[str, Any], key: str, minimum: float, maximum: float
) -> None:
    if key not in payload:
        return
    value = payload[key]
    if type(value) not in (int, float) or not math.isfinite(float(value)):
        raise ProtocolError(f"{key} must be a finite number")
    if not minimum <= float(value) <= maximum:
        raise ProtocolError(f"{key} outside allowed range")


def validate_chat_body(
    body: bytes | str, *, model_name: str | None = None
) -> dict[str, Any]:
    """Validate the narrow chat request accepted by both ends of the bridge."""
    if isinstance(body, bytes):
        if not 1 <= len(body) <= MAX_BODY_BYTES:
            raise ProtocolError("body size outside limit")
        try:
            raw = body.decode("utf-8")
        except UnicodeDecodeError:
            raise ProtocolError("body must be UTF-8 JSON") from None
    else:
        raw = body
        if not raw or len(raw.encode("utf-8")) > MAX_BODY_BYTES:
            raise ProtocolError("body size outside limit")
    if _json_nesting_exceeds(raw, MAX_STRUCTURED_JSON_DEPTH):
        raise ProtocolError("body nesting exceeds limit")
    try:
        payload = json.loads(
            raw,
            parse_constant=_reject_json_constant,
            object_pairs_hook=_unique_object,
        )
    except (json.JSONDecodeError, ProtocolError, RecursionError):
        raise ProtocolError("body must be valid JSON") from None
    if not isinstance(payload, dict):
        raise ProtocolError("body must be a JSON object")
    unknown = set(payload) - ALLOWED_CHAT_FIELDS
    if unknown:
        raise ProtocolError("unsupported chat field")
    expected_model = configured_model() if model_name is None else model_name
    if (
        not MODEL_NAME_RE.fullmatch(expected_model)
        or payload.get("model") != expected_model
    ):
        raise ProtocolError("only the configured local model is allowed")
    tool_profile = selected_test_tool_profile()
    tool_enabled = tool_profile is not None
    if "tools" in payload:
        _validate_test_tool_request(payload["tools"], profile=tool_profile)
        if "response_format" in payload:
            raise ProtocolError("tool schema is invalid")
    messages = payload.get("messages")
    if not isinstance(messages, list) or not 1 <= len(messages) <= MAX_MESSAGES:
        raise ProtocolError("messages outside allowed limits")
    total_chars = 0
    for message in messages:
        if not isinstance(message, dict):
            raise ProtocolError("message shape is not allowed")
        role = message.get("role")
        if role not in ALLOWED_ROLES | ({"tool"} if tool_enabled else set()):
            raise ProtocolError("message role is not allowed")
        if role == "assistant" and "tool_calls" in message and tool_enabled:
            # The sequence validator checks the complete call/result pair below.
            if set(message) != {"role", "content", "tool_calls"}:
                raise ProtocolError("message shape is not allowed")
            content = message.get("content")
            if content not in (None, ""):
                raise ProtocolError("message content must be plain text")
            total_chars += len(content or "")
            continue
        if role == "tool" and tool_enabled:
            if set(message) != {"role", "tool_call_id", "content"}:
                raise ProtocolError("message shape is not allowed")
            content = message.get("content")
            if not isinstance(content, str):
                raise ProtocolError("message content must be plain text")
            if len(content) > MAX_TOOL_RESULT_CHARS:
                raise ProtocolError("message content exceeds limit")
            total_chars += len(content)
            continue
        if set(message) != {"role", "content"}:
            raise ProtocolError("message shape is not allowed")
        content = message.get("content")
        if not isinstance(content, str):
            raise ProtocolError("message content must be plain text")
        if len(content) > MAX_MESSAGE_CHARS:
            raise ProtocolError("message content exceeds limit")
        total_chars += len(content)
    if total_chars > MAX_BODY_BYTES:
        raise ProtocolError("total message content exceeds limit")
    if any(
        isinstance(message, dict)
        and ("tool_calls" in message or message.get("role") == "tool")
        for message in messages
    ):
        if not tool_enabled or "tools" not in payload:
            raise ProtocolError("tools are not allowed")
        _validate_tool_history(messages)
    if "stream" in payload and type(payload["stream"]) is not bool:
        raise ProtocolError("stream must be boolean")
    if "stream_options" in payload:
        options = payload["stream_options"]
        if (
            payload.get("stream") is not True
            or not isinstance(options, dict)
            or set(options) != {"include_usage"}
            or type(options["include_usage"]) is not bool
            or options["include_usage"] is not True
        ):
            raise ProtocolError("stream_options is not allowed")
    if "options" in payload:
        options = payload["options"]
        if (
            not isinstance(options, dict)
            or set(options) != {"num_ctx"}
            or type(options["num_ctx"]) is not int
            or options["num_ctx"] != configured_context()
        ):
            raise ProtocolError("only the configured Ollama context is allowed")
    if "max_tokens" in payload:
        value = payload["max_tokens"]
        if type(value) is not int or not 1 <= value <= configured_max_output_tokens():
            raise ProtocolError("max_tokens outside allowed range")
    _expect_number(payload, "temperature", 0.0, 2.0)
    _expect_number(payload, "top_p", 0.0, 1.0)
    _expect_number(payload, "presence_penalty", -2.0, 2.0)
    _expect_number(payload, "frequency_penalty", -2.0, 2.0)
    if "seed" in payload and (
        type(payload["seed"]) is not int or not 0 <= payload["seed"] <= 2**31 - 1
    ):
        raise ProtocolError("seed outside allowed range")
    if "stop" in payload:
        stop = payload["stop"]
        if isinstance(stop, str):
            if len(stop) > 256:
                raise ProtocolError("stop value exceeds limit")
        elif (
            not isinstance(stop, list)
            or len(stop) > 4
            or any(not isinstance(item, str) or len(item) > 256 for item in stop)
        ):
            raise ProtocolError("stop value outside allowed shape")
    if "response_format" in payload:
        validate_response_format(payload["response_format"])
    if payload.get("stream") is True and "response_format" in payload:
        raise ProtocolError("structured responses must be non-streaming")
    if "reasoning_effort" in payload and payload["reasoning_effort"] != "none":
        raise ProtocolError("reasoning_effort must be none")
    if "reasoning" in payload:
        reasoning = payload["reasoning"]
        # Hermes auxiliary structured-output calls carry this exact disabled marker.
        # Do not accept enabled reasoning, effort selection, or arbitrary options.
        if (
            not isinstance(reasoning, dict)
            or set(reasoning) != {"enabled"}
            or reasoning["enabled"] is not False
        ):
            raise ProtocolError("reasoning config is not allowed")
    return payload


def ollama_native_chat_body(
    body: bytes | str, *, model_name: str | None = None
) -> tuple[bytes, dict[str, Any]]:
    """Translate the narrow OpenAI chat envelope into fixed Ollama-native fields."""
    payload = validate_chat_body(body, model_name=model_name)
    options: dict[str, Any] = {
        "num_ctx": configured_context(),
        "num_predict": payload.get("max_tokens", configured_max_output_tokens()),
    }
    for key in (
        "temperature",
        "top_p",
        "stop",
        "presence_penalty",
        "frequency_penalty",
        "seed",
    ):
        if key in payload:
            options[key] = payload[key]
    if isinstance(options.get("stop"), str):
        options["stop"] = [options["stop"]]
    native_messages = _native_tool_history(payload["messages"])
    native: dict[str, Any] = {
        "model": payload["model"],
        "messages": native_messages,
        "stream": payload.get("stream", False),
        "think": False,
        "options": options,
    }
    if "response_format" in payload:
        native["format"] = validate_response_format(payload["response_format"])
    if "tools" in payload:
        native["tools"] = _test_tool_schema_list()
    return (
        json.dumps(native, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
        payload,
    )


def _test_tool_schema_list() -> list[dict[str, Any]]:
    return [_selected_tool_schema(selected_test_tool_profile())]


def _native_tool_history(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert the OpenAI-shaped single-tool transcript to Ollama native messages."""
    output: list[dict[str, Any]] = []
    for message in messages:
        if "tool_calls" not in message:
            if message.get("role") == "tool":
                output.append({"role": "tool", "content": message["content"]})
            else:
                output.append(message)
            continue
        call = message["tool_calls"][0]
        args = json.loads(call["function"]["arguments"])
        output.append(
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "function": {
                            "name": _selected_tool_name(),
                            "arguments": args,
                        }
                    }
                ],
            }
        )
    return output


_OLLAMA_CHAT_EVENT_FIELDS = {
    "model",
    "created_at",
    "message",
    "done",
    "done_reason",
    "total_duration",
    "load_duration",
    "prompt_eval_count",
    "prompt_eval_cached_count",
    "prompt_eval_duration",
    "eval_count",
    "eval_duration",
}
_OLLAMA_CHAT_MESSAGE_FIELDS = {"role", "content", "thinking", "tool_calls"}
_OLLAMA_CHAT_METRIC_FIELDS = {
    "total_duration",
    "load_duration",
    "prompt_eval_count",
    "prompt_eval_cached_count",
    "prompt_eval_duration",
    "eval_count",
    "eval_duration",
}


def validate_ollama_chat_event(
    event: Mapping[str, Any],
    *,
    model_name: str,
    max_output_tokens: int | None = None,
    allow_tool_calls: bool = False,
) -> dict[str, Any]:
    """Validate one native Ollama chat response object without retaining its text."""
    if set(event) - _OLLAMA_CHAT_EVENT_FIELDS:
        raise ProtocolError("native Ollama response has unexpected fields")
    if event.get("model") != model_name:
        raise ProtocolError("native Ollama response used an unexpected model")
    if not isinstance(event.get("created_at"), str):
        raise ProtocolError("native Ollama response timestamp is invalid")
    message = event.get("message")
    if (
        not isinstance(message, dict)
        or set(message) - _OLLAMA_CHAT_MESSAGE_FIELDS
        or message.get("role") != "assistant"
        or not isinstance(message.get("content"), str)
        or ("thinking" in message and message.get("thinking") != "")
    ):
        raise ProtocolError("native Ollama assistant message is invalid")
    if "tool_calls" in message:
        calls = message["tool_calls"]
        if not allow_tool_calls or not isinstance(calls, list) or len(calls) != 1:
            raise ProtocolError("tool call shape is invalid")
        if message["content"] != "":
            raise ProtocolError("tool call contains content")
        call = calls[0]
        function = call.get("function") if isinstance(call, dict) else None
        if (
            not isinstance(call, dict)
            or set(call) - {"id", "function"}
            or "function" not in call
            or (
                "id" in call
                and (
                    not isinstance(call["id"], str)
                    or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", call["id"])
                )
            )
            or not isinstance(function, dict)
            or set(function) - {"index", "name", "arguments"}
            or not {"name", "arguments"}.issubset(function)
            or ("index" in function and type(function["index"]) is not int)
            or ("index" in function and function["index"] != 0)
            or function.get("name") != _selected_tool_name()
        ):
            raise ProtocolError("tool call shape is invalid")
        validated_arguments = _validate_selected_tool_arguments(function["arguments"])
        # Inspect the compact, schema-validated values. Dumping the raw model object first can
        # classify an extra NaN/Infinity property as a generic serialization failure, obscuring
        # the actual fail-closed schema refusal while still handling attacker-controlled data.
        try:
            arguments_size = len(
                json.dumps(
                    validated_arguments,
                    separators=(",", ":"),
                    ensure_ascii=False,
                    allow_nan=False,
                ).encode("utf-8")
            )
        except (TypeError, ValueError, UnicodeEncodeError):
            raise ProtocolError("tool call arguments are invalid") from None
        if arguments_size > MAX_TOOL_ARGUMENT_BYTES:
            raise ProtocolError("tool call arguments exceed limit")
        if event.get("done") and event.get("done_reason") not in (None, "stop"):
            raise ProtocolError("tool call is invalid")
        message = dict(message)
        message["tool_calls"] = [
            {
                "function": {
                    "name": _selected_tool_name(),
                    "arguments": validated_arguments,
                }
            }
        ]
    if type(event.get("done")) is not bool:
        raise ProtocolError("native Ollama completion flag is invalid")
    if "done_reason" in event and event["done_reason"] not in {"stop", "length"}:
        raise ProtocolError("native Ollama completion reason is invalid")
    for key in _OLLAMA_CHAT_METRIC_FIELDS & event.keys():
        if type(event[key]) is not int or event[key] < 0:
            raise ProtocolError("native Ollama usage metric is invalid")
    normalized_event = dict(event)
    normalized_event["message"] = message
    if event["done"]:
        if "eval_count" not in event:
            raise ProtocolError("native Ollama completion usage is missing")
        prompt_eval_count = event.get("prompt_eval_count", 0)
        cached = event.get("prompt_eval_cached_count", 0)
        if cached > prompt_eval_count:
            raise ProtocolError("native Ollama cached usage is invalid")
        output_limit = (
            configured_max_output_tokens()
            if max_output_tokens is None
            else max_output_tokens
        )
        if event.get("eval_count", 0) > output_limit:
            raise ProtocolError("native Ollama output exceeded the configured limit")
    elif "done_reason" in event or _OLLAMA_CHAT_METRIC_FIELDS.intersection(event):
        raise ProtocolError("native Ollama emitted final metadata before completion")
    return normalized_event


def parse_ollama_chat_event(
    raw: bytes,
    *,
    model_name: str,
    max_output_tokens: int | None = None,
    allow_tool_calls: bool = False,
) -> dict[str, Any]:
    """Decode one bounded native Ollama JSON object with duplicate-key rejection."""
    if not raw or len(raw) > MAX_NDJSON_LINE_BYTES:
        raise ProtocolError("native Ollama event size is outside limits")
    try:
        value = json.loads(
            raw.decode("utf-8"),
            parse_constant=_reject_json_constant,
            object_pairs_hook=_unique_object,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ProtocolError):
        raise ProtocolError("native Ollama event is invalid JSON") from None
    if not isinstance(value, dict):
        raise ProtocolError("native Ollama event is not an object")
    return validate_ollama_chat_event(
        value,
        model_name=model_name,
        max_output_tokens=max_output_tokens,
        allow_tool_calls=allow_tool_calls,
    )


def _ollama_usage(event: Mapping[str, Any]) -> dict[str, int]:
    prompt_tokens = event.get("prompt_eval_count", 0)
    completion_tokens = event.get("eval_count", 0)
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
    }


def ollama_chat_event_to_sse(
    event: Mapping[str, Any],
    *,
    request_id: str,
    model_name: str,
    created: int,
    include_usage: bool,
    tool_call_id: str | None = None,
) -> list[bytes]:
    """Convert one validated Ollama NDJSON object to bounded OpenAI SSE events."""
    message = event["message"]
    output: list[bytes] = []

    def emit(payload: Mapping[str, Any]) -> None:
        encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(
            "utf-8"
        )
        output.append(b"data: " + encoded + b"\n\n")

    base = {
        "id": f"chatcmpl-{request_id}",
        "object": "chat.completion.chunk",
        "created": created,
        "model": model_name,
    }
    content = message["content"]
    tool_calls = message.get("tool_calls")
    if tool_calls:
        if not tool_call_id:
            raise ProtocolError("tool call is invalid")
        function = tool_calls[0]["function"]
        arguments = json.dumps(
            function["arguments"], separators=(",", ":"), ensure_ascii=False
        )
        emit(
            {
                **base,
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": tool_call_id,
                                    "type": "function",
                                    "function": {
                                        "name": _selected_tool_name(),
                                        "arguments": arguments,
                                    },
                                }
                            ]
                        },
                        "finish_reason": None,
                    }
                ],
            }
        )
    if content:
        emit(
            {
                **base,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": content},
                        "finish_reason": None,
                    }
                ],
            }
        )
    if event["done"]:
        emit(
            {
                **base,
                "choices": [
                    {
                        "index": 0,
                        "delta": {},
                        "finish_reason": (
                            "tool_calls"
                            if tool_calls
                            else event.get("done_reason", "stop")
                        ),
                    }
                ],
            }
        )
        if include_usage:
            emit({**base, "choices": [], "usage": _ollama_usage(event)})
        output.append(b"data: [DONE]\n\n")
    return output


def ollama_chat_event_to_openai_response(
    event: Mapping[str, Any],
    *,
    request_id: str,
    model_name: str,
    created: int,
    tool_call_id: str | None = None,
) -> bytes:
    """Convert one validated native final object into OpenAI chat JSON."""
    message: dict[str, Any] = {
        "role": "assistant",
        "content": event["message"]["content"],
    }
    tool_calls = event["message"].get("tool_calls")
    if tool_calls:
        if not tool_call_id:
            raise ProtocolError("tool call is invalid")
        function = tool_calls[0]["function"]
        message["tool_calls"] = [
            {
                "id": tool_call_id,
                "type": "function",
                "function": {
                    "name": _selected_tool_name(),
                    "arguments": json.dumps(
                        function["arguments"],
                        separators=(",", ":"),
                        ensure_ascii=False,
                    ),
                },
            }
        ]
    payload = {
        "id": f"chatcmpl-{request_id}",
        "object": "chat.completion",
        "created": created,
        "model": model_name,
        "choices": [
            {
                "index": 0,
                "message": message,
                "finish_reason": "tool_calls"
                if tool_calls
                else event.get("done_reason", "stop"),
            }
        ],
        "usage": _ollama_usage(event),
    }
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def validate_request_frame(
    frame: Mapping[str, Any], *, model_name: str | None = None
) -> tuple[str, bytes]:
    """Validate a container-originated inference request; return id and body."""
    if set(frame) != {"type", "id", "method", "path", "body"}:
        raise ProtocolError("unexpected request frame fields")
    if frame.get("type") != "request":
        raise ProtocolError("unexpected frame type")
    request_id, method, path, body = (
        frame.get("id"),
        frame.get("method"),
        frame.get("path"),
        frame.get("body"),
    )
    if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
        raise ProtocolError("invalid request id")
    if method != "POST" or path != UPSTREAM_PATH:
        raise ProtocolError("request route is not allowed")
    if not isinstance(body, str):
        raise ProtocolError("request body must be text")
    try:
        body_bytes = body.encode("utf-8")
    except UnicodeEncodeError:
        raise ProtocolError("request body must be valid UTF-8") from None
    validate_chat_body(body_bytes, model_name=model_name)
    return request_id, body_bytes


def validate_cancel_frame(frame: Mapping[str, Any]) -> str:
    if set(frame) != {"type", "id"} or frame.get("type") != "cancel":
        raise ProtocolError("invalid cancellation frame")
    request_id = frame.get("id")
    if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
        raise ProtocolError("invalid cancellation id")
    return request_id


def validate_health_frame(frame: Mapping[str, Any]) -> str:
    if set(frame) != {"type", "id"} or frame.get("type") != "health":
        raise ProtocolError("invalid health frame")
    request_id = frame.get("id")
    if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
        raise ProtocolError("invalid health id")
    return request_id


def validate_response_frame(frame: Mapping[str, Any]) -> None:
    kind = frame.get("type")
    if kind == "health_result":
        if set(frame) != {"type", "id", "healthy"}:
            raise ProtocolError("invalid health response fields")
        if type(frame.get("healthy")) is not bool:
            raise ProtocolError("invalid health response value")
    elif kind == "response_start":
        if set(frame) != {"type", "id", "status", "content_type"}:
            raise ProtocolError("invalid response header frame")
    elif kind == "response_chunk":
        if set(frame) != {"type", "id", "data"}:
            raise ProtocolError("invalid response chunk frame")
    elif kind in {"response_end", "response_abort"}:
        if set(frame) != {"type", "id"}:
            raise ProtocolError("invalid response terminal frame")
    else:
        raise ProtocolError("unexpected response frame type")
    request_id = frame.get("id")
    if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
        raise ProtocolError("invalid response id")


def validate_nonstream_response(
    body: bytes,
    *,
    model_name: str,
    response_schema: Mapping[str, Any] | None = None,
    allow_tool_calls: bool = False,
) -> None:
    """Reject malformed or unexpected OpenAI-compatible Ollama chat responses."""
    if not 1 <= len(body) <= MAX_RESPONSE_BYTES:
        raise ProtocolError("upstream response size outside limit")
    try:
        payload = json.loads(
            body.decode("utf-8"),
            parse_constant=_reject_json_constant,
            object_pairs_hook=_unique_object,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ProtocolError):
        raise ProtocolError("upstream returned invalid JSON") from None
    if not isinstance(payload, dict):
        raise ProtocolError("upstream response must be an object")
    model = payload.get("model")
    if not isinstance(model, str) or model != model_name:
        raise ProtocolError("upstream returned an unexpected model")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ProtocolError("upstream response has no choices")
    for choice in choices:
        if not isinstance(choice, dict) or type(choice.get("index")) is not int:
            raise ProtocolError("upstream choice has an invalid shape")
        message = choice.get("message")
        if not isinstance(message, dict) or message.get("role") != "assistant":
            raise ProtocolError("upstream assistant message is invalid")
        calls = message.get("tool_calls")
        if "function_call" in message:
            raise ProtocolError("upstream tool calls are not allowed")
        if calls is not None:
            if not allow_tool_calls or set(message) != {
                "role",
                "content",
                "tool_calls",
            }:
                raise ProtocolError("tool call is invalid")
            if (
                choice.get("finish_reason") != "tool_calls"
                or not isinstance(calls, list)
                or len(calls) != 1
                or message.get("content") not in ("", None)
            ):
                raise ProtocolError("tool call is invalid")
            call = calls[0]
            if (
                not isinstance(call, dict)
                or set(call) != {"id", "type", "function"}
                or call.get("type") != "function"
                or not isinstance(call.get("id"), str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", call["id"])
                or not isinstance(call.get("function"), dict)
                or set(call["function"]) != {"name", "arguments"}
                or call["function"].get("name") != _selected_tool_name()
                or not isinstance(call["function"].get("arguments"), str)
            ):
                raise ProtocolError("tool call is invalid")
            argument_text = call["function"]["arguments"]
            if len(argument_text.encode("utf-8")) > MAX_TOOL_ARGUMENT_BYTES:
                raise ProtocolError("tool call is invalid")
            try:
                arguments = json.loads(
                    argument_text,
                    parse_constant=_reject_json_constant,
                    object_pairs_hook=_unique_object,
                )
            except (json.JSONDecodeError, ProtocolError):
                raise ProtocolError("tool call is invalid") from None
            _validate_selected_tool_arguments(arguments)
        else:
            if choice.get("finish_reason") == "tool_calls":
                raise ProtocolError("tool call is invalid")
            if set(message) != {"role", "content"} or not isinstance(
                message.get("content"), str
            ):
                raise ProtocolError("upstream assistant content is invalid")
        if response_schema is not None:
            validate_structured_response(message["content"], response_schema)


def _fixed_docker_argv(container_id: str) -> list[str]:
    if not CONTAINER_ID_RE.fullmatch(container_id):
        raise ProtocolError("container id must be a full lowercase Docker ID")
    return [
        "docker",
        "exec",
        "--interactive",
        "--user",
        "10001:10001",
        container_id,
        "python3",
        CONTAINER_BRIDGE_PATH,
        "bridge",
    ]


@dataclass
class _Inflight:
    connection: http.client.HTTPConnection
    response: http.client.HTTPResponse | None = None
    cancelled: threading.Event = field(default_factory=threading.Event)


class HostBroker:
    """Fixed local Ollama broker attached to one isolated Docker container."""

    def __init__(self, process: subprocess.Popen[bytes], *, model_name: str) -> None:
        if process.stdin is None or process.stdout is None:
            raise ValueError("broker process requires stdin and stdout pipes")
        self.process = process
        self.stdin = process.stdin
        self.stdout = process.stdout
        self.model_name = model_name
        self.write_lock = threading.Lock()
        self.inflight_lock = threading.Lock()
        self.inflight: dict[str, _Inflight] = {}
        self.workers: list[threading.Thread] = []

    def _send(self, frame: Mapping[str, Any]) -> None:
        write_frame(self.stdin, frame, lock=self.write_lock)

    def run(self) -> int:
        ready, _, _ = select.select([self.stdout], [], [], HANDSHAKE_TIMEOUT_SECONDS)
        if not ready:
            print("inference bridge handshake timed out", file=sys.stderr)
            return 70
        hello = read_frame(self.stdout, partial_timeout=PARTIAL_FRAME_TIMEOUT_SECONDS)
        if hello != {"type": "hello", "version": PROTOCOL_VERSION}:
            print("inference bridge handshake failed", file=sys.stderr)
            return 70
        self._send({"type": "hello_ack", "version": PROTOCOL_VERSION})
        while True:
            frame = read_frame(
                self.stdout, partial_timeout=PARTIAL_FRAME_TIMEOUT_SECONDS
            )
            if frame is None:
                return 0
            kind = frame.get("type")
            if kind == "request":
                self._accept_request(frame)
            elif kind == "cancel":
                try:
                    self._cancel(frame)
                except ProtocolError:
                    print(
                        "inference bridge sent an invalid cancellation", file=sys.stderr
                    )
                    return 70
            elif kind == "health":
                try:
                    self._health(frame)
                except ProtocolError:
                    print(
                        "inference bridge sent an invalid health request",
                        file=sys.stderr,
                    )
                    return 70
            else:
                print("inference bridge protocol violation", file=sys.stderr)
                return 70

    def _health(self, frame: Mapping[str, Any]) -> None:
        request_id = validate_health_frame(frame)
        healthy = False
        connection = http.client.HTTPConnection(
            UPSTREAM_HOST, UPSTREAM_PORT, timeout=HEALTH_TIMEOUT_SECONDS
        )
        try:
            connection.request(
                "GET",
                "/api/tags",
                headers={"Accept": "application/json", "Connection": "close"},
            )
            response = connection.getresponse()
            content_type = (
                response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
            )
            if response.status == 200 and content_type == "application/json":
                body = response.read(1024 * 1024 + 1)
                if len(body) <= 1024 * 1024:
                    try:
                        payload = json.loads(
                            body.decode("utf-8"),
                            parse_constant=_reject_json_constant,
                            object_pairs_hook=_unique_object,
                        )
                    except (UnicodeDecodeError, json.JSONDecodeError, ProtocolError):
                        payload = None
                    models = (
                        payload.get("models") if isinstance(payload, dict) else None
                    )
                    healthy = isinstance(models, list) and any(
                        isinstance(model, dict)
                        and model.get("name", model.get("model")) == self.model_name
                        for model in models
                    )
        except (OSError, http.client.HTTPException, TimeoutError, ProtocolError):
            healthy = False
        finally:
            connection.close()
        self._send({"type": "health_result", "id": request_id, "healthy": healthy})

    def _accept_request(self, frame: Mapping[str, Any]) -> None:
        request_id = frame.get("id")
        if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
            print("inference bridge sent an invalid request id", file=sys.stderr)
            return
        try:
            request_id, body = validate_request_frame(frame, model_name=self.model_name)
        except ProtocolError as error:
            print(
                f"inference bridge refused a request: reason={_policy_reason_code(error)}",
                file=sys.stderr,
                flush=True,
            )
            self._send_error(request_id, 400, _client_policy_error(error))
            return
        with self.inflight_lock:
            if self.inflight:
                self._send_error(request_id, 429, "inference is busy")
                return
            connection = http.client.HTTPConnection(
                UPSTREAM_HOST, UPSTREAM_PORT, timeout=HTTP_TIMEOUT_SECONDS
            )
            job = _Inflight(connection)
            self.inflight[request_id] = job
            worker = threading.Thread(
                target=self._proxy_request,
                args=(request_id, body, job),
                name="zaur-local-inference",
                daemon=True,
            )
            self.workers.append(worker)
            try:
                worker.start()
            except RuntimeError:
                self.workers.remove(worker)
                self.inflight.pop(request_id, None)
                connection.close()
                self._send_error(request_id, 503, "local inference unavailable")

    def shutdown(self) -> None:
        """Cancel upstream work and close stdin so the in-container relay sees EOF."""
        with self.inflight_lock:
            jobs = list(self.inflight.values())
            workers = list(self.workers)
        for job in jobs:
            job.cancelled.set()
            if job.response is not None:
                try:
                    job.response.close()
                except OSError:
                    pass
            try:
                job.connection.close()
            except (OSError, AttributeError):
                pass
        try:
            self.stdin.close()
        except OSError:
            pass
        for worker in workers:
            if worker is not threading.current_thread():
                worker.join(timeout=1.0)

    def _send_error(self, request_id: str, status: int, message: str) -> None:
        body = json.dumps({"error": message}, separators=(",", ":")).encode("utf-8")
        self._send(
            {
                "type": "response_start",
                "id": request_id,
                "status": status,
                "content_type": "application/json",
            }
        )
        self._send(
            {
                "type": "response_chunk",
                "id": request_id,
                "data": base64.b64encode(body).decode("ascii"),
            }
        )
        self._send({"type": "response_end", "id": request_id})

    def _cancel(self, frame: Mapping[str, Any]) -> None:
        request_id = validate_cancel_frame(frame)
        with self.inflight_lock:
            job = self.inflight.get(request_id)
        if job is not None:
            job.cancelled.set()
            if job.response is not None:
                try:
                    job.response.close()
                except OSError:
                    pass
            job.connection.close()

    def _proxy_request(self, request_id: str, body: bytes, job: _Inflight) -> None:
        total = 0
        forwarded_total = 0
        deadline = time.monotonic() + HTTP_TIMEOUT_SECONDS
        response_started = False
        stage = "request_validation"
        try:
            native_body, input_payload = ollama_native_chat_body(
                body, model_name=self.model_name
            )
            expected_stream = bool(input_payload.get("stream", False))
            include_usage = bool(
                (input_payload.get("stream_options") or {}).get("include_usage")
            )
            client_type = "text/event-stream" if expected_stream else "application/json"
            upstream_type = (
                UPSTREAM_STREAM_CONTENT_TYPE if expected_stream else "application/json"
            )
            stage = "upstream_request"
            _apply_request_deadline(job.connection, deadline)
            job.connection.request(
                "POST",
                UPSTREAM_PATH,
                body=native_body,
                headers={
                    "Accept": "application/json, application/x-ndjson",
                    "Content-Type": "application/json",
                    "Connection": "close",
                    "User-Agent": "zaur-local-stdio-relay/1",
                },
            )
            _apply_request_deadline(job.connection, deadline)
            response = job.connection.getresponse()
            with self.inflight_lock:
                job.response = response
                cancelled = job.cancelled.is_set()
            if cancelled:
                response.close()
                return
            content_type = (
                response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
            )
            if response.status != 200 or content_type != upstream_type:
                status = 503 if response.status == 404 else 502
                message = (
                    "local model unavailable"
                    if response.status == 404
                    else "local inference failed"
                )
                self._send_error(request_id, status, message)
                return
            if expected_stream:
                stage = "stream_validation"
                pending = bytearray()
                saw_done = False
                saw_content = False
                pending_tool_call: dict[str, Any] | None = None
                created = int(time.time())
                while True:
                    if job.cancelled.is_set():
                        return
                    _apply_request_deadline(job.connection, deadline)
                    chunk = response.read1(FRAME_CHUNK_BYTES)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_RESPONSE_BYTES:
                        raise ProtocolError("inference response exceeds limit")
                    pending.extend(chunk)
                    while True:
                        line_end = pending.find(b"\n")
                        if line_end < 0:
                            if len(pending) > MAX_NDJSON_LINE_BYTES:
                                raise ProtocolError("native Ollama event exceeds limit")
                            break
                        line = bytes(pending[:line_end]).rstrip(b"\r")
                        del pending[: line_end + 1]
                        if not line.strip():
                            continue
                        if saw_done:
                            raise ProtocolError(
                                "native Ollama sent data after completion"
                            )
                        event = parse_ollama_chat_event(
                            line,
                            model_name=self.model_name,
                            allow_tool_calls=bool(input_payload.get("tools")),
                        )
                        current_calls = event["message"].get("tool_calls")
                        current_content = event["message"]["content"]
                        if current_calls:
                            if saw_content or pending_tool_call is not None:
                                raise ProtocolError(
                                    "tool call conflicts with preceding content or another call"
                                )
                            if event["done"]:
                                pass
                            else:
                                # Ollama may emit a complete function call before its
                                # terminal usage event. Hold it locally and expose it to
                                # Hermes only after the terminal event validates.
                                pending_tool_call = current_calls[0]
                                continue
                        elif pending_tool_call is not None:
                            if current_content:
                                raise ProtocolError(
                                    "assistant content followed a tool call"
                                )
                            if event["done"]:
                                event = dict(event)
                                message = dict(event["message"])
                                message["tool_calls"] = [pending_tool_call]
                                event["message"] = message
                        saw_content = saw_content or bool(current_content)
                        call_id = (
                            f"call_{request_id[:24]}"
                            if event["message"].get("tool_calls")
                            else None
                        )
                        for output_event in ollama_chat_event_to_sse(
                            event,
                            request_id=request_id,
                            model_name=self.model_name,
                            created=created,
                            include_usage=include_usage,
                            tool_call_id=call_id,
                        ):
                            forwarded_total += len(output_event)
                            if forwarded_total > MAX_RESPONSE_BYTES:
                                raise ProtocolError("inference response exceeds limit")
                            if not response_started:
                                self._send(
                                    {
                                        "type": "response_start",
                                        "id": request_id,
                                        "status": 200,
                                        "content_type": client_type,
                                    }
                                )
                                response_started = True
                            self._send(
                                {
                                    "type": "response_chunk",
                                    "id": request_id,
                                    "data": base64.b64encode(output_event).decode(
                                        "ascii"
                                    ),
                                }
                            )
                        saw_done = event["done"]
                if pending.strip() or not saw_done:
                    raise ProtocolError("native Ollama stream was incomplete")
                if not response_started:
                    self._send(
                        {
                            "type": "response_start",
                            "id": request_id,
                            "status": 200,
                            "content_type": client_type,
                        }
                    )
                    response_started = True
            else:
                stage = "response_validation"
                chunks: list[bytes] = []
                while True:
                    if job.cancelled.is_set():
                        return
                    _apply_request_deadline(job.connection, deadline)
                    chunk = response.read1(FRAME_CHUNK_BYTES)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_RESPONSE_BYTES:
                        raise ProtocolError("inference response exceeds limit")
                    chunks.append(chunk)
                raw_response = b"".join(chunks)
                try:
                    native_response = json.loads(
                        raw_response.decode("utf-8"),
                        parse_constant=_reject_json_constant,
                        object_pairs_hook=_unique_object,
                    )
                except (UnicodeDecodeError, json.JSONDecodeError, ProtocolError):
                    raise ProtocolError(
                        "native Ollama response is invalid JSON"
                    ) from None
                if not isinstance(native_response, dict):
                    raise ProtocolError("native Ollama response is not an object")
                event = validate_ollama_chat_event(
                    native_response,
                    model_name=self.model_name,
                    allow_tool_calls=bool(input_payload.get("tools")),
                )
                if not event["done"]:
                    raise ProtocolError("native Ollama response is incomplete")
                response_body = ollama_chat_event_to_openai_response(
                    event,
                    request_id=request_id,
                    model_name=self.model_name,
                    created=int(time.time()),
                    tool_call_id=(
                        f"call_{request_id[:24]}"
                        if event["message"].get("tool_calls")
                        else None
                    ),
                )
                response_schema = (
                    validate_response_format(input_payload["response_format"])
                    if "response_format" in input_payload
                    else None
                )
                validate_nonstream_response(
                    response_body,
                    model_name=self.model_name,
                    response_schema=response_schema,
                    allow_tool_calls=bool(input_payload.get("tools")),
                )
                self._send(
                    {
                        "type": "response_start",
                        "id": request_id,
                        "status": 200,
                        "content_type": client_type,
                    }
                )
                response_started = True
                for offset in range(0, len(response_body), FRAME_CHUNK_BYTES):
                    output_chunk = response_body[offset : offset + FRAME_CHUNK_BYTES]
                    forwarded_total += len(output_chunk)
                    if forwarded_total > MAX_RESPONSE_BYTES:
                        raise ProtocolError("inference response exceeds limit")
                    self._send(
                        {
                            "type": "response_chunk",
                            "id": request_id,
                            "data": base64.b64encode(output_chunk).decode("ascii"),
                        }
                    )
            self._send({"type": "response_end", "id": request_id})
        except (
            OSError,
            http.client.HTTPException,
            TimeoutError,
            ProtocolError,
        ) as error:
            if not job.cancelled.is_set():
                # The host log is mode 0600. Keep diagnostics useful without ever
                # recording request/response bodies, exception messages, or URLs.
                print(
                    "ZAUR local inference failed: "
                    f"stage={stage} error_type={type(error).__name__}"
                    + (
                        f" reason={_policy_reason_code(error)}"
                        if isinstance(error, ProtocolError)
                        else ""
                    ),
                    file=sys.stderr,
                    flush=True,
                )
                try:
                    if response_started:
                        self._send({"type": "response_abort", "id": request_id})
                    else:
                        self._send_error(request_id, 503, "local inference unavailable")
                except (OSError, ProtocolError, BrokenPipeError):
                    pass
        except AttributeError:
            # Python's HTTPResponse can race close() against read1() and clear its
            # internal file pointer. Suppress only that cancellation teardown race;
            # an unrelated AttributeError still surfaces for diagnosis.
            if not job.cancelled.is_set():
                raise
        finally:
            if job.response is not None:
                try:
                    job.response.close()
                except OSError:
                    pass
            job.connection.close()
            with self.inflight_lock:
                self.inflight.pop(request_id, None)
                current = threading.current_thread()
                try:
                    self.workers.remove(current)
                except ValueError:
                    pass

    @staticmethod
    def _discard_stderr_pipe(pipe: IO[bytes]) -> None:
        while pipe.read(4096):
            pass


class BridgeChannel:
    """In-container multiplexing state for the exec stdio connection."""

    def __init__(self, *, model_name: str) -> None:
        self.model_name = model_name
        self.pending: dict[str, queue.Queue[dict[str, Any] | None]] = {}
        self.pending_lock = threading.Lock()
        self.write_lock = threading.Lock()
        self.ready = threading.Event()
        self.closed = threading.Event()

    def start(self) -> None:
        write_frame(
            sys.stdout.buffer,
            {"type": "hello", "version": PROTOCOL_VERSION},
            lock=self.write_lock,
        )
        reader = threading.Thread(
            target=self._read_host, name="zaur-stdio-reader", daemon=True
        )
        reader.start()
        if not self.ready.wait(HANDSHAKE_TIMEOUT_SECONDS):
            raise TimeoutError("host broker handshake timed out")
        if self.closed.is_set():
            raise ConnectionError("host broker closed the transport")

    def _read_host(self) -> None:
        try:
            while True:
                frame = read_frame(
                    sys.stdin.buffer,
                    partial_timeout=PARTIAL_FRAME_TIMEOUT_SECONDS,
                )
                if frame is None:
                    break
                if frame == {"type": "hello_ack", "version": PROTOCOL_VERSION}:
                    self.ready.set()
                    continue
                request_id = frame.get("id")
                if not isinstance(request_id, str):
                    raise ProtocolError("invalid response id")
                validate_response_frame(frame)
                if frame.get("type") == "health_result":
                    with self.pending_lock:
                        target = self.pending.get(request_id)
                    if target is not None:
                        target.put(frame)
                    continue
                with self.pending_lock:
                    target = self.pending.get(request_id)
                if target is not None:
                    target.put(frame)
        except (OSError, EOFError, ProtocolError):
            pass
        finally:
            self.closed.set()
            self.ready.set()
            with self.pending_lock:
                queues = list(self.pending.values())
            for target in queues:
                target.put(None)

    def request(self, body: bytes) -> tuple[str, queue.Queue[dict[str, Any] | None]]:
        validate_chat_body(body, model_name=self.model_name)
        request_id = uuid.uuid4().hex
        result_queue: queue.Queue[dict[str, Any] | None] = queue.Queue()
        with self.pending_lock:
            if self.closed.is_set() or not self.ready.is_set():
                raise ConnectionError("host inference broker is unavailable")
            self.pending[request_id] = result_queue
        try:
            write_frame(
                sys.stdout.buffer,
                {
                    "type": "request",
                    "id": request_id,
                    "method": "POST",
                    "path": UPSTREAM_PATH,
                    "body": body.decode("utf-8"),
                },
                lock=self.write_lock,
            )
        except (OSError, ProtocolError):
            with self.pending_lock:
                self.pending.pop(request_id, None)
            raise
        return request_id, result_queue

    def finish(self, request_id: str) -> None:
        with self.pending_lock:
            self.pending.pop(request_id, None)

    def health(self) -> bool:
        if self.closed.is_set() or not self.ready.is_set():
            return False
        request_id = uuid.uuid4().hex
        result_queue: queue.Queue[dict[str, Any] | None] = queue.Queue(maxsize=1)
        with self.pending_lock:
            self.pending[request_id] = result_queue
        try:
            write_frame(
                sys.stdout.buffer,
                {"type": "health", "id": request_id},
                lock=self.write_lock,
            )
            response = result_queue.get(timeout=HEALTH_TIMEOUT_SECONDS)
            return bool(
                response
                and response.get("type") == "health_result"
                and response.get("id") == request_id
                and response.get("healthy") is True
            )
        except (OSError, ProtocolError, queue.Empty):
            return False
        finally:
            self.finish(request_id)

    def cancel(self, request_id: str) -> None:
        try:
            write_frame(
                sys.stdout.buffer,
                {"type": "cancel", "id": request_id},
                lock=self.write_lock,
            )
        except (OSError, ProtocolError):
            pass


def _decode_response_chunk(frame: Mapping[str, Any]) -> bytes:
    data = frame.get("data")
    if not isinstance(data, str) or len(data) > 4 * FRAME_CHUNK_BYTES:
        raise ProtocolError("invalid response chunk")
    try:
        chunk = base64.b64decode(data, validate=True)
    except (ValueError, binascii.Error):
        raise ProtocolError("invalid response chunk encoding") from None
    if len(chunk) > FRAME_CHUNK_BYTES:
        raise ProtocolError("response chunk exceeds limit")
    return chunk


class _BridgeHTTPServer(HTTPServer):
    request_queue_size = 8

    def __init__(self, address: tuple[str, int], channel: BridgeChannel) -> None:
        self.channel = channel
        super().__init__(address, BridgeHandler)


class _HTTPRequestReadTimeout(Exception):
    """Raised when a request line, header block, or body exceeds its deadline."""


class _DeadlineSocketReader:
    """Minimal socket reader that applies one absolute deadline across reads."""

    def __init__(self, connection: socket.socket) -> None:
        self.connection = connection
        self.buffer = bytearray()
        self.deadline: float | None = None
        self.eof = False
        self.closed = False

    def set_deadline(self, deadline: float | None) -> None:
        self.deadline = deadline

    def _receive(self) -> None:
        if self.eof or self.closed:
            self.eof = True
            return
        deadline = self.deadline
        if deadline is None:
            raise RuntimeError("HTTP request reader has no active deadline")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise _HTTPRequestReadTimeout
        try:
            readable, _, _ = select.select([self.connection], [], [], remaining)
            if not readable:
                raise _HTTPRequestReadTimeout
            data = self.connection.recv(64 * 1024)
        except TimeoutError:
            raise _HTTPRequestReadTimeout from None
        if data:
            self.buffer.extend(data)
        else:
            self.eof = True

    def readline(self, size: int = -1) -> bytes:
        if size == 0:
            return b""
        while True:
            newline = self.buffer.find(b"\n")
            if newline >= 0:
                end = newline + 1
                if size >= 0:
                    end = min(end, size)
                break
            if size >= 0 and len(self.buffer) >= size:
                end = size
                break
            if self.eof:
                end = len(self.buffer)
                break
            self._receive()
        result = bytes(self.buffer[:end])
        del self.buffer[:end]
        return result

    def read(self, size: int = -1) -> bytes:
        if size == 0:
            return b""
        if size < 0:
            while not self.eof:
                self._receive()
            size = len(self.buffer)
        while len(self.buffer) < size and not self.eof:
            self._receive()
        count = min(size, len(self.buffer))
        result = bytes(self.buffer[:count])
        del self.buffer[:count]
        return result

    def close(self) -> None:
        self.closed = True


class BridgeHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "zaur-stdio-bridge"
    sys_version = ""
    timeout = HTTP_TIMEOUT_SECONDS

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(30.0)
        self.rfile.close()
        # BaseHTTPRequestHandler declares rfile as BufferedIOBase; this bounded
        # reader implements only the read/readline interface its parser consumes.
        self.rfile = cast(Any, _DeadlineSocketReader(self.connection))

    def handle_one_request(self) -> None:
        reader = cast(_DeadlineSocketReader, self.rfile)
        reader.set_deadline(time.monotonic() + HTTP_REQUEST_READ_TIMEOUT_SECONDS)
        try:
            super().handle_one_request()
        except _HTTPRequestReadTimeout:
            self.close_connection = True
            try:
                self._reply_json(408, "request headers timed out")
            except OSError:
                pass
        finally:
            reader.set_deadline(None)

    @property
    def channel(self) -> BridgeChannel:
        return cast(_BridgeHTTPServer, self.server).channel

    def log_message(self, format: str, *args: Any) -> None:
        # Request paths are fixed and payloads are never logged.
        return

    def _reply_json(self, status: int, message: str) -> None:
        body = json.dumps({"error": message}, separators=(",", ":")).encode("utf-8")
        self._reply_body(status, body)

    def _reply_body(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def do_GET(self) -> None:
        if self.path != HEALTH_PATH:
            self._reply_json(404, "route not allowed")
            return
        if self.channel.health():
            body = json.dumps(
                {"status": "ok", "model": self.channel.model_name},
                separators=(",", ":"),
            ).encode("utf-8")
            self._reply_body(200, body)
        else:
            self._reply_json(503, "local inference unavailable")

    def do_POST(self) -> None:
        if self.path != BRIDGE_PATH:
            self._reply_json(404, "route not allowed")
            return
        if self.headers.get("Transfer-Encoding"):
            self._reply_json(400, "transfer encoding is not accepted")
            return
        if self.headers.get_content_type() != "application/json":
            self._reply_json(415, "application/json is required")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._reply_json(400, "invalid content length")
            return
        if not 1 <= size <= MAX_BODY_BYTES:
            self._reply_json(
                413 if size > MAX_BODY_BYTES else 400, "body size outside limit"
            )
            return
        reader = cast(_DeadlineSocketReader, self.rfile)
        reader.set_deadline(time.monotonic() + HTTP_REQUEST_READ_TIMEOUT_SECONDS)
        try:
            body = reader.read(size)
        except _HTTPRequestReadTimeout:
            self._reply_json(408, "request body timed out")
            return
        finally:
            reader.set_deadline(None)
        if len(body) != size:
            self._reply_json(400, "request body is incomplete")
            return
        try:
            validate_chat_body(body, model_name=self.channel.model_name)
            request_id, result_queue = self.channel.request(body)
            _record_context_metrics(body)
        except ProtocolError as error:
            _record_container_rejection(error, body)
            self._reply_json(400, _client_policy_error(error))
            return
        self.close_connection = True
        started = False
        total = 0
        try:
            deadline = time.monotonic() + HTTP_TIMEOUT_SECONDS
            while time.monotonic() < deadline:
                readable, _, _ = select.select([self.connection], [], [], 0)
                if readable:
                    try:
                        self.connection.recv(1, socket.MSG_PEEK)
                    except OSError:
                        pass
                    raise ConnectionError("chat client disconnected or pipelined")
                try:
                    frame = result_queue.get(
                        timeout=min(1.0, max(0.01, deadline - time.monotonic()))
                    )
                except queue.Empty:
                    if self.channel.closed.is_set():
                        raise ConnectionError("host inference broker stopped")
                    continue
                if frame is None:
                    raise ConnectionError("host inference broker stopped")
                kind = frame.get("type")
                if kind == "response_start":
                    status = frame.get("status")
                    content_type = frame.get("content_type")
                    if type(status) is not int or not 200 <= status <= 599:
                        raise ProtocolError("invalid response status")
                    if content_type not in {"application/json", "text/event-stream"}:
                        raise ProtocolError("invalid response content type")
                    self.send_response(status)
                    self.send_header("Content-Type", content_type)
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.send_header("Transfer-Encoding", "chunked")
                    self.end_headers()
                    started = True
                elif kind == "response_chunk" and started:
                    chunk = _decode_response_chunk(frame)
                    total += len(chunk)
                    if total > MAX_RESPONSE_BYTES:
                        raise ProtocolError("response exceeds limit")
                    usage = _sse_usage_metrics(chunk)
                    if usage is not None:
                        _record_context_metrics(
                            body,
                            actual_prompt_tokens=usage[0],
                            actual_completion_tokens=usage[1],
                        )
                    if chunk:
                        self.wfile.write(f"{len(chunk):X}\r\n".encode("ascii"))
                        self.wfile.write(chunk + b"\r\n")
                        self.wfile.flush()
                elif kind == "response_end" and started:
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
                    return
                elif kind == "response_abort" and started:
                    return
                else:
                    raise ProtocolError("unexpected response frame")
            raise TimeoutError("local inference timed out")
        except (OSError, ConnectionError, ProtocolError, TimeoutError):
            self.channel.cancel(request_id)
            if not started:
                try:
                    self._reply_json(503, "local inference unavailable")
                except OSError:
                    pass
        finally:
            self.channel.finish(request_id)

    def do_PUT(self) -> None:
        self._reply_json(405, "method not allowed")

    def do_DELETE(self) -> None:
        self._reply_json(405, "method not allowed")

    def do_PATCH(self) -> None:
        self._reply_json(405, "method not allowed")

    def do_OPTIONS(self) -> None:
        self._reply_json(405, "method not allowed")


def run_bridge() -> int:
    try:
        model_name = configured_model()
    except ProtocolError:
        print("ZAUR_MODEL_NAME is missing or invalid", file=sys.stderr, flush=True)
        return 64
    channel = BridgeChannel(model_name=model_name)
    try:
        server = _BridgeHTTPServer((BRIDGE_HOST, BRIDGE_PORT), channel)
        channel.start()
    except (OSError, TimeoutError, ConnectionError, ProtocolError):
        print(
            "local inference bridge could not initialize", file=sys.stderr, flush=True
        )
        return 70
    watcher = threading.Thread(
        target=lambda: server.shutdown() if channel.closed.wait() else None,
        name="zaur-stdio-shutdown-watch",
        daemon=True,
    )
    watcher.start()
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def run_broker(container_id: str) -> int:
    try:
        model_name = configured_model()
    except ProtocolError:
        print("ZAUR_MODEL_NAME is missing or invalid", file=sys.stderr)
        return 64
    try:
        argv = _fixed_docker_argv(container_id)
    except ProtocolError as error:
        print(str(error), file=sys.stderr)
        return 64
    process: subprocess.Popen[bytes] | None = None
    broker: HostBroker | None = None
    stderr_thread: threading.Thread | None = None
    previous_handlers: dict[int, Any] = {}
    shutdown_requested = threading.Event()

    def request_shutdown(_signum: int, _frame: Any) -> None:
        shutdown_requested.set()
        if process is not None:
            raise BrokerShutdown

    try:
        previous_handlers[signal.SIGTERM] = signal.signal(
            signal.SIGTERM, request_shutdown
        )
        previous_handlers[signal.SIGINT] = signal.signal(
            signal.SIGINT, request_shutdown
        )
        if shutdown_requested.is_set():
            return 0
        process = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            close_fds=True,
        )
        broker = HostBroker(process, model_name=model_name)
        assert process.stderr is not None
        stderr_thread = threading.Thread(
            target=HostBroker._discard_stderr_pipe,
            args=(process.stderr,),
            name="zaur-docker-stderr-drain",
            daemon=True,
        )
        stderr_thread.start()
        if shutdown_requested.is_set():
            raise BrokerShutdown
        try:
            result = broker.run()
        except BrokerShutdown:
            result = 0
    except BrokerShutdown:
        # A termination signal can arrive after Popen returns but before the
        # handshake loop is entered; the same finally block closes and reaps exec.
        result = 0
    except OSError:
        print("could not start the fixed Docker inference bridge", file=sys.stderr)
        result = 69
    except (EOFError, ProtocolError, BrokenPipeError):
        print("local inference transport ended unexpectedly", file=sys.stderr)
        result = 70
    finally:
        for signum in previous_handlers:
            signal.signal(signum, signal.SIG_IGN)
        try:
            if broker is not None:
                broker.shutdown()
            elif process is not None and process.stdin is not None:
                process.stdin.close()
            if process is not None and process.poll() is None:
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            print(
                "inference exec did not stop within the bounded cleanup",
                file=sys.stderr,
            )
            result = 70
        finally:
            if process is not None:
                for pipe in (process.stdin, process.stdout, process.stderr):
                    if pipe is not None:
                        try:
                            pipe.close()
                        except OSError:
                            pass
            if stderr_thread is not None:
                stderr_thread.join(timeout=1.0)
            for signum, handler in previous_handlers.items():
                signal.signal(signum, handler)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="mode", required=True)
    subparsers.add_parser("bridge", help="run inside the isolated container")
    broker_parser = subparsers.add_parser("broker", help="run on the macOS host")
    broker_parser.add_argument("--container-id", required=True)
    args = parser.parse_args(argv)
    if args.mode == "bridge":
        return run_bridge()
    return run_broker(args.container_id)


if __name__ == "__main__":
    raise SystemExit(main())

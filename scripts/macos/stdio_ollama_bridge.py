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
UPSTREAM_PATH = "/v1/chat/completions"
BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 11435
BRIDGE_PATH = "/v1/chat/completions"
HEALTH_PATH = "/health"
CONTAINER_BRIDGE_PATH = "/opt/zaur/scripts/macos/stdio_ollama_bridge.py"
MAX_BODY_BYTES = 2 * 1024 * 1024
MAX_FRAME_BYTES = MAX_BODY_BYTES + 64 * 1024
MAX_RESPONSE_BYTES = 16 * 1024 * 1024
FRAME_CHUNK_BYTES = 24 * 1024
HTTP_TIMEOUT_SECONDS = 180.0
HEALTH_TIMEOUT_SECONDS = 4.0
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
    "reasoning_effort must be none": "reasoning_effort",
    "request route is not allowed": "route_rejected",
    "request body must be text": "body_type",
    "unexpected request frame fields": "frame_fields",
    "unexpected frame type": "frame_type",
    "invalid request id": "request_id",
    "request body must be valid UTF-8": "body_encoding",
}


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
    if raw != "65536":
        raise ProtocolError("ZAUR_MODEL_CONTEXT is missing or invalid")
    return 65536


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
    try:
        payload = json.loads(
            raw,
            parse_constant=_reject_json_constant,
            object_pairs_hook=_unique_object,
        )
    except (json.JSONDecodeError, ProtocolError):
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
    messages = payload.get("messages")
    if not isinstance(messages, list) or not 1 <= len(messages) <= MAX_MESSAGES:
        raise ProtocolError("messages outside allowed limits")
    total_chars = 0
    for message in messages:
        if not isinstance(message, dict) or set(message) != {"role", "content"}:
            raise ProtocolError("message shape is not allowed")
        if message.get("role") not in ALLOWED_ROLES:
            raise ProtocolError("message role is not allowed")
        content = message.get("content")
        if not isinstance(content, str):
            raise ProtocolError("message content must be plain text")
        if len(content) > MAX_MESSAGE_CHARS:
            raise ProtocolError("message content exceeds limit")
        total_chars += len(content)
    if total_chars > MAX_BODY_BYTES:
        raise ProtocolError("total message content exceeds limit")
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
        if type(value) is not int or not 1 <= value <= 8192:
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
    if "response_format" in payload and payload["response_format"] != {
        "type": "json_object"
    }:
        raise ProtocolError("response_format is not allowed")
    if "reasoning_effort" in payload and payload["reasoning_effort"] != "none":
        raise ProtocolError("reasoning_effort must be none")
    return payload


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


def validate_nonstream_response(body: bytes, *, model_name: str) -> None:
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
        if "tool_calls" in message or "function_call" in message:
            raise ProtocolError("upstream tool calls are not allowed")
        if choice.get("finish_reason") == "tool_calls":
            raise ProtocolError("upstream tool-call completion is not allowed")
        if not isinstance(message.get("content"), str):
            raise ProtocolError("upstream assistant content is invalid")


class SSEValidator:
    """Incremental validator for OpenAI-compatible streaming response events."""

    def __init__(self, *, model_name: str) -> None:
        self.model_name = model_name
        self.pending = bytearray()
        self.saw_done = False
        self.total_bytes = 0

    def feed(self, chunk: bytes) -> list[bytes]:
        self.total_bytes += len(chunk)
        if self.total_bytes > MAX_RESPONSE_BYTES:
            raise ProtocolError("upstream stream exceeds limit")
        self.pending.extend(chunk)
        accepted: list[bytes] = []
        while True:
            lf_end = self.pending.find(b"\n\n")
            crlf_end = self.pending.find(b"\r\n\r\n")
            candidates = [(lf_end, 2), (crlf_end, 4)]
            candidates = [(index, width) for index, width in candidates if index >= 0]
            if not candidates:
                if len(self.pending) > 64 * 1024:
                    raise ProtocolError("upstream SSE event exceeds limit")
                break
            index, width = min(candidates)
            event = bytes(self.pending[: index + width])
            del self.pending[: index + width]
            if self._validate_event(event):
                accepted.append(event)
        return accepted

    def finish(self) -> None:
        if self.pending.strip():
            raise ProtocolError("upstream ended inside an SSE event")
        if not self.saw_done:
            raise ProtocolError("upstream SSE response was incomplete")

    def _validate_event(self, event: bytes) -> bool:
        if self.saw_done and event.strip():
            raise ProtocolError("upstream sent data after SSE completion")
        try:
            decoded = event.decode("utf-8")
        except UnicodeDecodeError:
            raise ProtocolError("upstream SSE event is not UTF-8") from None
        data_lines = [
            line[5:].lstrip(" ")
            for line in decoded.replace("\r\n", "\n").splitlines()
            if line.startswith("data:")
        ]
        if not data_lines:
            return True
        data = "\n".join(data_lines)
        if data == "[DONE]":
            self.saw_done = True
            return True
        try:
            payload = json.loads(
                data,
                parse_constant=_reject_json_constant,
                object_pairs_hook=_unique_object,
            )
        except (json.JSONDecodeError, ProtocolError):
            raise ProtocolError("upstream SSE data is invalid JSON") from None
        if not isinstance(payload, dict):
            raise ProtocolError("upstream SSE data must be an object")
        model = payload.get("model")
        if not isinstance(model, str) or model != self.model_name:
            raise ProtocolError("upstream stream used an unexpected model")
        choices = payload.get("choices")
        if not isinstance(choices, list):
            raise ProtocolError("upstream stream has no choices")
        if not choices:
            usage = payload.get("usage")
            if (
                not isinstance(usage, dict)
                or set(usage) != {"prompt_tokens", "completion_tokens", "total_tokens"}
                or any(type(usage[key]) is not int or usage[key] < 0 for key in usage)
                or usage["total_tokens"]
                != usage["prompt_tokens"] + usage["completion_tokens"]
            ):
                raise ProtocolError("upstream usage chunk is invalid")
            return True
        for choice in choices:
            if (
                not isinstance(choice, dict)
                or type(choice.get("index")) is not int
                or not isinstance(choice.get("delta"), dict)
            ):
                raise ProtocolError("upstream stream choice is invalid")
            delta = choice["delta"]
            if "tool_calls" in delta or "function_call" in delta:
                raise ProtocolError("upstream tool calls are not allowed")
            if choice.get("finish_reason") == "tool_calls":
                raise ProtocolError("upstream tool-call completion is not allowed")
            if "content" in delta and not isinstance(delta["content"], str):
                raise ProtocolError("upstream stream content is invalid")
        return True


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
            self._send_error(request_id, 400, "invalid inference request")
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
        worker.start()

    def shutdown(self) -> None:
        """Cancel upstream work and close stdin so the in-container relay sees EOF."""
        with self.inflight_lock:
            jobs = list(self.inflight.values())
            workers = list(self.workers)
        for job in jobs:
            job.cancelled.set()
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
            job.connection.close()

    def _proxy_request(self, request_id: str, body: bytes, job: _Inflight) -> None:
        total = 0
        deadline = time.monotonic() + HTTP_TIMEOUT_SECONDS
        response_started = False
        try:
            _apply_request_deadline(job.connection, deadline)
            job.connection.request(
                "POST",
                UPSTREAM_PATH,
                body=body,
                headers={
                    "Accept": "application/json, text/event-stream",
                    "Content-Type": "application/json",
                    "Connection": "close",
                    "User-Agent": "zaur-local-stdio-relay/1",
                },
            )
            _apply_request_deadline(job.connection, deadline)
            response = job.connection.getresponse()
            expected_stream = bool(
                validate_chat_body(body, model_name=self.model_name).get(
                    "stream", False
                )
            )
            content_type = (
                response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
            )
            expected_type = (
                "text/event-stream" if expected_stream else "application/json"
            )
            if response.status != 200 or content_type != expected_type:
                status = 503 if response.status == 404 else 502
                message = (
                    "local model unavailable"
                    if response.status == 404
                    else "local inference failed"
                )
                self._send_error(request_id, status, message)
                return
            self._send(
                {
                    "type": "response_start",
                    "id": request_id,
                    "status": 200,
                    "content_type": expected_type,
                }
            )
            response_started = True
            if expected_stream:
                validator = SSEValidator(model_name=self.model_name)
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
                    for event in validator.feed(chunk):
                        self._send(
                            {
                                "type": "response_chunk",
                                "id": request_id,
                                "data": base64.b64encode(event).decode("ascii"),
                            }
                        )
                validator.finish()
            else:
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
                response_body = b"".join(chunks)
                validate_nonstream_response(response_body, model_name=self.model_name)
                for offset in range(0, len(response_body), FRAME_CHUNK_BYTES):
                    self._send(
                        {
                            "type": "response_chunk",
                            "id": request_id,
                            "data": base64.b64encode(
                                response_body[offset : offset + FRAME_CHUNK_BYTES]
                            ).decode("ascii"),
                        }
                    )
            self._send({"type": "response_end", "id": request_id})
        except (OSError, http.client.HTTPException, TimeoutError, ProtocolError):
            if not job.cancelled.is_set():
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
            job.connection.close()
            with self.inflight_lock:
                self.inflight.pop(request_id, None)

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


class BridgeHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "zaur-stdio-bridge"
    sys_version = ""
    timeout = HTTP_TIMEOUT_SECONDS

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(30.0)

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
        body = self.rfile.read(size)
        try:
            validate_chat_body(body, model_name=self.channel.model_name)
            request_id, result_queue = self.channel.request(body)
        except ProtocolError as error:
            _record_container_rejection(error, body)
            self._reply_json(400, "invalid inference request")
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

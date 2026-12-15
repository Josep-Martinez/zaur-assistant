#!/usr/bin/env python3
"""Small developer client for ZAUR's locked Hermes gateway chat path.

This is a transport client, not an agent loop. It obtains the gateway's single-use ticket with
``hermes gateway attach --json`` and speaks the canonical ``hermes-gateway-v1`` RPC wire.
Live use is deliberately opt-in and refuses to submit text unless the configured loopback endpoint,
central model selection, and effective locked session policy agree.
"""

from __future__ import annotations

import argparse
import asyncio
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import BinaryIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback
from typing import Any, AsyncGenerator, Callable, Mapping, Protocol, Sequence, cast
from urllib.parse import urlsplit
import uuid


EXPECTED_PROVIDER = "custom"
TEST_TOOL_PROFILE_ENV = "ZAUR_TEST_TOOL_PROFILE"
TEST_TOOL_PROFILE = "calculator"
TEST_TOOLSET = "zaur-test-calculator"
TEST_TOOL_NAME = "zaur_test_add"
TEST_TOOL_DESCRIPTION = "Add two bounded integers (ZAUR test profile only)."
TEST_MEMORY_PROFILE_ENV = "ZAUR_TEST_MEMORY_PROFILE"
TEST_MEMORY_PROFILES = {"", "sqlite-readonly", "sqlite-approved"}
TEST_MEMORY_TOOLSET = "memory"
TEST_MEMORY_TOOL_NAME = "memory"
# Hermes' tools.show discovery surface intentionally exposes only the first
# sentence of a tool description. Keep this value aligned with that projection.
TEST_MEMORY_TOOL_DESCRIPTION = "Proposal only; operator approval required."
GATEWAY_PROTOCOL = "hermes-gateway-v1"
TICKET_PROTOCOL_PREFIX = "hermes-gateway-ticket."
MAX_PROMPT_CHARS = 20_000
MAX_PROMPT_BYTES = 20_000
MAX_RESPONSE_CHARS = 200_000
MAX_EVENT_BACKLOG = 512
MAX_FRAME_BYTES = 2 * 1024 * 1024
START_TIMEOUT_SECONDS = 90
RPC_TIMEOUT_SECONDS = 15
# Must stay at or below stdio_ollama_bridge.HTTP_TIMEOUT_SECONDS. The relay's
# total-request deadline is 180 seconds and does not accept a caller override.
MAX_TURN_TIMEOUT_SECONDS = 180
TURN_TIMEOUT_SECONDS = MAX_TURN_TIMEOUT_SECONDS
CANCEL_CONFIRM_TIMEOUT_SECONDS = 5
CANCEL_CLEANUP_TIMEOUT_SECONDS = 15
CANCEL_SUBMIT_RECOVERY_TIMEOUT_SECONDS = 5
ISOLATED_INFERENCE_PROFILE = "macos-isolated-docker"
NORMAL_INFERENCE_PORT = 11434
ISOLATED_INFERENCE_PORT = 11435


class ZaurChatError(Exception):
    """An intentionally sanitized client-side failure."""


class ReplayGapError(ZaurChatError):
    """The gateway's event stream lost continuity; inspect history before retrying."""


class WebSocketLike(Protocol):
    @property
    def subprotocol(self) -> str | None: ...

    async def send(self, message: str) -> None: ...

    async def recv(self) -> str | bytes: ...


@dataclass(frozen=True)
class AttachInfo:
    # Do not expose ticket-bearing values in reprs, diagnostics, or logs.
    url: str = field(repr=False)
    ticket: str = field(repr=False)
    protocols: tuple[str, ...] = field(repr=False)
    protocol: str = GATEWAY_PROTOCOL


def _safe_attach(stdout: str, returncode: int) -> AttachInfo:
    """Parse the public CLI result without including its credential in any failure."""
    if returncode != 0:
        raise ZaurChatError(f"gateway attach failed (exit {returncode})")
    try:
        payload = json.loads(stdout)
    except (TypeError, ValueError):
        raise ZaurChatError("gateway attach returned invalid JSON") from None
    if not isinstance(payload, dict):
        raise ZaurChatError("gateway attach returned an invalid result")
    url, ticket, protocol, protocols = (
        payload.get("url"),
        payload.get("ticket"),
        payload.get("protocol"),
        payload.get("protocols"),
    )
    if (
        not isinstance(url, str)
        or not isinstance(ticket, str)
        or not ticket
        or protocol != GATEWAY_PROTOCOL
        or not isinstance(protocols, list)
        or len(protocols) != 2
        or protocols[0] != GATEWAY_PROTOCOL
        or not isinstance(protocols[1], str)
        or not protocols[1].startswith(TICKET_PROTOCOL_PREFIX)
        or protocols[1] != TICKET_PROTOCOL_PREFIX + ticket
    ):
        raise ZaurChatError(
            "gateway attach returned an invalid ticketed protocol result"
        )
    _validate_local_ws_url(url)
    return AttachInfo(
        url=url, ticket=ticket, protocols=tuple(protocols), protocol=protocol
    )


def _validate_local_ws_url(url: str) -> None:
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise ZaurChatError("gateway URL is invalid") from None
    if (
        parts.scheme != "ws"
        or parts.hostname != "127.0.0.1"
        or port is None
        or not 1 <= port <= 65535
        or parts.username is not None
        or parts.password is not None
        or parts.path != "/api/ws"
        or parts.query
        or parts.fragment
    ):
        raise ZaurChatError("gateway must use the ticketed WebSocket on 127.0.0.1")


def _validate_local_inference_config(env: Mapping[str, str]) -> str:
    model = env.get("ZAUR_MODEL_NAME", "").strip()
    if not model or len(model) > 160:
        raise ZaurChatError(
            "ZAUR_MODEL_NAME must name the model selected in central ZAUR configuration"
        )
    endpoint = env.get("ZAUR_LLM_BASE_URL", "").strip()
    profile = env.get("ZAUR_INFERENCE_PROFILE", "").strip()
    if profile == "":
        expected_port = NORMAL_INFERENCE_PORT
    elif profile == ISOLATED_INFERENCE_PROFILE:
        expected_port = ISOLATED_INFERENCE_PORT
    else:
        raise ZaurChatError("ZAUR_INFERENCE_PROFILE is not an authorized local profile")
    try:
        parts = urlsplit(endpoint)
        port = parts.port
    except ValueError:
        raise ZaurChatError("ZAUR_LLM_BASE_URL is invalid") from None
    if (
        parts.scheme != "http"
        or parts.hostname != "127.0.0.1"
        or port != expected_port
        or parts.username is not None
        or parts.password is not None
        or parts.path != "/v1"
        or parts.query
        or parts.fragment
    ):
        raise ZaurChatError(
            f"ZAUR_LLM_BASE_URL must use the authorized loopback endpoint on 127.0.0.1:{expected_port}/v1"
        )
    return model


def _expected_test_tool_policy(
    env: Mapping[str, str],
) -> dict[str, Any]:
    """Return effective operator schemas; session.info tool metadata is not authority."""
    tool_profile = env.get(TEST_TOOL_PROFILE_ENV, "")
    memory_profile = env.get(TEST_MEMORY_PROFILE_ENV, "")
    if tool_profile and memory_profile:
        raise ZaurChatError("ZAUR test tool profiles cannot be combined")
    if tool_profile not in {"", TEST_TOOL_PROFILE}:
        raise ZaurChatError(
            "ZAUR_TEST_TOOL_PROFILE is not an authorized operator profile"
        )
    if memory_profile not in TEST_MEMORY_PROFILES:
        raise ZaurChatError(
            "ZAUR_TEST_MEMORY_PROFILE is not an authorized operator profile"
        )
    if tool_profile == TEST_TOOL_PROFILE:
        section = {
            "name": TEST_TOOLSET,
            "tools": [{"name": TEST_TOOL_NAME, "description": TEST_TOOL_DESCRIPTION}],
        }
    elif memory_profile == "sqlite-approved":
        section = {
            "name": TEST_MEMORY_TOOLSET,
            "tools": [
                {
                    "name": TEST_MEMORY_TOOL_NAME,
                    "description": TEST_MEMORY_TOOL_DESCRIPTION,
                }
            ],
        }
    else:
        return {"total": 0, "sections": []}
    return {"total": 1, "sections": [section]}


def _validate_attach_info(attach: AttachInfo) -> None:
    if (
        attach.protocol != GATEWAY_PROTOCOL
        or not isinstance(attach.ticket, str)
        or not attach.ticket
        or attach.protocols
        != (GATEWAY_PROTOCOL, TICKET_PROTOCOL_PREFIX + attach.ticket)
    ):
        raise ZaurChatError(
            "gateway attach returned an invalid ticketed protocol result"
        )
    _validate_local_ws_url(attach.url)


def _validate_resume_snapshot(snapshot: Mapping[str, Any]) -> None:
    """Require an idle canonical resume snapshot before accepting another prompt.

    A nonempty transcript is expected and safe to resume. Live-turn, queued-prompt, approval,
    or open-request state is not: this client does not implement approval/recovery UX and must
    not accidentally submit a second prompt into that state.
    """
    if "running" in snapshot and type(snapshot["running"]) is not bool:
        raise ZaurChatError("gateway returned an invalid session running state")
    if snapshot.get("running") is True:
        raise ZaurChatError(
            "stored session has unresolved work or approval; review session history before retrying"
        )

    unresolved_fields = (
        "pending",
        "prompts",
        "inflight",
        "queued",
        "pending_approval",
        "open_requests",
        "pending_connection",
        "auto_continue",
    )
    if any(
        snapshot.get(field) not in (None, False, [], {}) for field in unresolved_fields
    ):
        raise ZaurChatError(
            "stored session has unresolved work or approval; review session history before retrying"
        )

    messages = snapshot.get("messages")
    count = snapshot.get("message_count")
    if (
        not isinstance(messages, list)
        or type(count) is not int
        or count < len(messages)
    ):
        raise ZaurChatError("gateway returned an invalid resumed session transcript")


def _run_attach(timeout_seconds: float = START_TIMEOUT_SECONDS) -> AttachInfo:
    """Run the official attach command using argv only; never surface its raw output."""
    configured = os.environ.get("ZAUR_HERMES_BIN", "").strip()
    if not configured:
        raise ZaurChatError("set ZAUR_HERMES_BIN to the pinned ZAUR Hermes launcher")
    executable_path = Path(configured).expanduser()
    if (
        not executable_path.is_absolute()
        or not executable_path.is_file()
        or not os.access(executable_path, os.X_OK)
    ):
        raise ZaurChatError(
            "ZAUR_HERMES_BIN must identify an executable pinned Hermes launcher"
        )
    executable = str(executable_path)
    # Never auto-start through this client: the gateway must be started by the operator's
    # confined launcher so a missing owner cannot silently fall back to an unconfined process.
    argv = [
        executable,
        "gateway",
        "attach",
        "--json",
        "--timeout",
        str(timeout_seconds),
    ]
    try:
        completed = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout_seconds + 10,
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        raise ZaurChatError("gateway attach timed out") from None
    except OSError:
        raise ZaurChatError("gateway attach could not be started") from None
    if completed.returncode != 0:
        # The canonical CLI returns a small verdict JSON on expected refusals. Do not relay
        # its free-form detail, stderr, or any stdout that might contain credential material.
        try:
            verdict = json.loads(completed.stdout)
        except (TypeError, ValueError):
            verdict = None
        if isinstance(verdict, dict):
            state = verdict.get("state")
            reason = verdict.get("reason_code")
            safe_state = (
                state
                if isinstance(state, str) and re.fullmatch(r"[a-z_]{1,32}", state)
                else None
            )
            safe_reason = (
                reason
                if isinstance(reason, str) and re.fullmatch(r"[a-z_]{1,64}", reason)
                else None
            )
            detail = "; ".join(part for part in (safe_state, safe_reason) if part)
        else:
            # Exception class only: tracebacks can contain profile paths, local values, or tickets.
            match = re.search(
                r"\b([A-Za-z][A-Za-z0-9_]*(?:Error|Exception))(?::|$)", completed.stderr
            )
            detail = match.group(1) if match else "process error"
        suffix = f"; {detail}" if detail else ""
        raise ZaurChatError(
            f"gateway attach failed (exit {completed.returncode}{suffix})"
        )
    return _safe_attach(completed.stdout, completed.returncode)


@asynccontextmanager
async def _connect_websocket(attach: AttachInfo) -> AsyncGenerator[WebSocketLike, None]:
    """Open the canonical local socket, bypassing ambient proxy settings."""
    _validate_attach_info(attach)
    try:
        from websockets import Subprotocol
        from websockets.asyncio.client import connect
    except ImportError:
        raise ZaurChatError(
            "the pinned Hermes environment does not provide websockets"
        ) from None
    yielded = False
    try:
        async with connect(
            attach.url,
            subprotocols=cast(list[Subprotocol], list(attach.protocols)),
            origin=None,
            open_timeout=10,
            close_timeout=2,
            max_size=MAX_FRAME_BYTES,
            proxy=None,
        ) as websocket:
            if websocket.subprotocol != GATEWAY_PROTOCOL:
                raise ZaurChatError("gateway selected an unexpected WebSocket protocol")
            yielded = True
            yield websocket
    except ZaurChatError:
        raise
    except Exception as exc:
        # Handshake exceptions may include the ticket-bearing subprotocol. Do not propagate them.
        if yielded:
            raise
        frames = traceback.extract_tb(exc.__traceback__)[-3:]
        where = ",".join(
            f"{frame.name}@{Path(frame.filename).name}:{frame.lineno}"
            for frame in frames
        )
        location = f" at {where}" if where else ""
        raise ZaurChatError(
            f"could not connect to the local ZAUR gateway ({type(exc).__name__}{location})"
        ) from None


class GatewayRpc:
    """Sequential canonical JSON-RPC client with bounded event buffering."""

    def __init__(
        self, websocket: WebSocketLike, timeout_seconds: float = RPC_TIMEOUT_SECONDS
    ):
        self._ws = websocket
        self._timeout = timeout_seconds
        self._next_id = 0
        self._events: deque[dict[str, Any]] = deque()
        self._pre_session_events: deque[dict[str, Any]] = deque()
        self._replay_gap = False
        self.session_id: str | None = None

    async def receive(self, timeout_seconds: float | None = None) -> dict[str, Any]:
        try:
            raw = await asyncio.wait_for(
                self._ws.recv(), timeout=timeout_seconds or self._timeout
            )
        except TimeoutError:
            raise ZaurChatError("gateway response timed out") from None
        except Exception:
            raise ZaurChatError("gateway connection ended unexpectedly") from None
        if isinstance(raw, bytes):
            if len(raw) > MAX_FRAME_BYTES:
                raise ZaurChatError("gateway frame exceeded the client limit")
            try:
                raw = raw.decode("utf-8")
            except UnicodeDecodeError:
                raise ZaurChatError("gateway returned an invalid frame") from None
        if (
            not isinstance(raw, str)
            or len(raw.encode("utf-8", errors="replace")) > MAX_FRAME_BYTES
        ):
            raise ZaurChatError("gateway frame exceeded the client limit")
        try:
            frame = json.loads(raw)
        except (TypeError, ValueError):
            raise ZaurChatError("gateway returned invalid JSON") from None
        if not isinstance(frame, dict) or frame.get("jsonrpc") != "2.0":
            raise ZaurChatError("gateway returned an invalid JSON-RPC frame")
        return frame

    async def ready(self) -> None:
        frame = await self.receive()
        params = frame.get("params")
        if (
            frame.get("method") != "event"
            or not isinstance(params, dict)
            or params.get("type") != "gateway.ready"
        ):
            raise ZaurChatError("gateway did not send its ready event first")
        payload = params.get("payload")
        if (
            not isinstance(payload, dict)
            or payload.get("session_authority") is not True
        ):
            raise ZaurChatError("gateway does not expose canonical session authority")

    async def call(
        self,
        method: str,
        params: Mapping[str, Any],
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        self._next_id += 1
        request_id = self._next_id
        frame = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": dict(params),
        }
        try:
            await self._ws.send(
                json.dumps(frame, ensure_ascii=False, separators=(",", ":"))
            )
        except Exception:
            raise ZaurChatError(
                "could not send a request to the local gateway"
            ) from None
        deadline = timeout_seconds or self._timeout
        try:
            async with asyncio.timeout(deadline):
                while True:
                    incoming = await self.receive(timeout_seconds=deadline)
                    if incoming.get("id") == request_id:
                        if "error" in incoming:
                            raise ZaurChatError(f"gateway refused {method}")
                        result = incoming.get("result")
                        if not isinstance(result, dict):
                            raise ZaurChatError(
                                "gateway returned an invalid RPC result"
                            )
                        return result
                    if incoming.get("method") == "event":
                        self._keep_event(incoming)
        except TimeoutError:
            raise ZaurChatError(f"gateway {method} timed out") from None

    def _keep_event(self, frame: dict[str, Any]) -> None:
        params = frame.get("params")
        if not isinstance(params, dict) or not isinstance(
            params.get("session_id"), str
        ):
            return
        if self.session_id is None:
            if len(self._pre_session_events) >= MAX_EVENT_BACKLOG:
                raise ZaurChatError("gateway pre-session event buffer limit reached")
            self._pre_session_events.append(frame)
            return
        if params.get("session_id") != self.session_id:
            return
        self._queue_session_event(frame)

    def _queue_session_event(self, frame: dict[str, Any]) -> None:
        params = frame.get("params")
        if not isinstance(params, dict):
            return
        if params.get("type") == "session.replay_gap":
            self._replay_gap = True
        if len(self._events) >= MAX_EVENT_BACKLOG:
            raise ZaurChatError("gateway event buffer limit reached")
        self._events.append(frame)

    def bind_session_id(self, session_id: str) -> None:
        if not isinstance(session_id, str) or not session_id:
            raise ZaurChatError("gateway returned an invalid runtime session id")
        self.session_id = session_id
        while self._pre_session_events:
            frame = self._pre_session_events.popleft()
            params = frame.get("params")
            if isinstance(params, dict) and params.get("session_id") == session_id:
                self._queue_session_event(frame)
        self.raise_if_replay_gap()

    def raise_if_replay_gap(self) -> None:
        if self._replay_gap:
            raise ReplayGapError(
                "gateway event replay gap detected; review session history before retrying"
            )

    async def next_session_event(
        self, timeout_seconds: float, admission_id: str
    ) -> tuple[str, dict[str, Any]]:
        async with asyncio.timeout(timeout_seconds):
            while True:
                if self._events:
                    frame = self._events.popleft()
                else:
                    frame = await self.receive(timeout_seconds=timeout_seconds)
                if frame.get("method") != "event":
                    continue
                params = frame.get("params")
                if (
                    not isinstance(params, dict)
                    or params.get("session_id") != self.session_id
                ):
                    continue
                if params.get("type") == "session.replay_gap":
                    self._replay_gap = True
                    self.raise_if_replay_gap()
                if (
                    params.get("admission_id") != admission_id
                    or not isinstance(params.get("type"), str)
                    or not isinstance(params.get("payload"), dict)
                ):
                    continue
                return params["type"], params["payload"]


class LiveSession:
    def __init__(
        self,
        rpc: GatewayRpc,
        runtime_session_id: str,
        session_key: str,
        expected_model: str,
    ):
        self._rpc = rpc
        self.runtime_session_id = runtime_session_id
        self.session_key = session_key
        self._expected_model = expected_model

    async def _verify_local_route(self) -> None:
        stats = await self.stats()
        self._rpc.raise_if_replay_gap()
        if (
            stats.get("model") != self._expected_model
            or stats.get("provider") != EXPECTED_PROVIDER
            or stats.get("fallback_model") is not None
        ):
            raise ZaurChatError(
                "completed inference did not report the configured local model without fallback"
            )

    async def history(self) -> dict[str, Any]:
        """Read the durable display transcript through the session authority."""
        return await self._rpc.call(
            "session.history", {"session_id": self.runtime_session_id}
        )

    async def stats(self) -> dict[str, Any]:
        """Read effective model/provider and token counters through the session authority."""
        return await self._rpc.call(
            "session.stats", {"session_id": self.runtime_session_id}
        )

    async def submit(
        self,
        text: str,
        on_delta: Callable[[str], None] | None = None,
        on_complete: Callable[[], None] | None = None,
        turn_timeout: float = TURN_TIMEOUT_SECONDS,
    ) -> Any:
        if (
            not isinstance(text, str)
            or not text.strip()
            or len(text) > MAX_PROMPT_CHARS
        ):
            raise ZaurChatError("prompt must contain 1 to 20000 characters")
        input_id = str(uuid.uuid4())
        try:
            receipt = await self._rpc.call(
                "prompt.submit",
                {
                    "session_id": self.runtime_session_id,
                    "input_id": input_id,
                    "text": text,
                },
                timeout_seconds=RPC_TIMEOUT_SECONDS,
            )
        except asyncio.CancelledError:
            # The gateway may have committed the submission before its receipt reached
            # this client. Replaying the same idempotency key and payload recovers that
            # admission (or admits it once if the original send never arrived), so it
            # can be cancelled by its canonical admission id.
            try:
                await asyncio.wait_for(
                    self._recover_and_cancel_submission(input_id, text),
                    timeout=CANCEL_CLEANUP_TIMEOUT_SECONDS,
                )
            except (TimeoutError, ZaurChatError):
                pass
            raise
        admission_id = receipt.get("admission_id")
        if not isinstance(admission_id, str) or not admission_id:
            raise ZaurChatError("gateway returned an invalid admission receipt")
        parts: list[str] = []
        response_chars = 0
        try:
            self._rpc.raise_if_replay_gap()
            async with asyncio.timeout(turn_timeout):
                while True:
                    event_type, payload = await self._rpc.next_session_event(
                        turn_timeout, admission_id
                    )
                    if event_type == "message.delta":
                        delta = payload.get("text")
                        if isinstance(delta, str):
                            response_chars += len(delta)
                            if response_chars > MAX_RESPONSE_CHARS:
                                await self._cancel_admission(admission_id)
                                raise ZaurChatError(
                                    "ZAUR response exceeded the client output limit"
                                )
                            parts.append(delta)
                            if on_delta is not None:
                                on_delta(delta)
                    elif event_type == "message.complete":
                        if payload.get("status") not in (
                            None,
                            "complete",
                        ) or payload.get("error"):
                            safe_diagnostics = []
                            status = payload.get("status")
                            if isinstance(status, str) and re.fullmatch(
                                r"[a-z_]{1,32}", status
                            ):
                                safe_diagnostics.append(f"status={status}")
                            error_surface = payload.get("error_surface")
                            if isinstance(error_surface, dict):
                                for field in ("layer", "code"):
                                    value = error_surface.get(field)
                                    if isinstance(value, str) and re.fullmatch(
                                        r"[a-z_]{1,64}", value
                                    ):
                                        safe_diagnostics.append(f"{field}={value}")
                            failure_reason = payload.get("failure_reason")
                            if isinstance(failure_reason, str) and re.fullmatch(
                                r"[a-z_]{1,64}", failure_reason
                            ):
                                safe_diagnostics.append(
                                    f"failure_reason={failure_reason}"
                                )
                            suffix = (
                                f" ({', '.join(safe_diagnostics)})"
                                if safe_diagnostics
                                else ""
                            )
                            raise ZaurChatError(
                                "ZAUR inference turn failed; see sanitized runtime logs"
                                f"{suffix}"
                            )
                        if on_complete is not None:
                            on_complete()
                        final_text = payload.get("text")
                        await self._verify_local_route()
                        if final_text is not None:
                            return final_text
                        return "".join(parts)
        except ReplayGapError:
            await self._cancel_admission(admission_id)
            raise
        except TimeoutError:
            cancelled = await self._cancel_admission(admission_id)
            suffix = (
                "; cancellation acknowledged"
                if cancelled
                else "; cancellation not confirmed"
            )
            raise ZaurChatError(f"ZAUR inference turn timed out{suffix}") from None
        except asyncio.CancelledError:
            try:
                await asyncio.wait_for(
                    self._cancel_admission(admission_id),
                    timeout=CANCEL_CLEANUP_TIMEOUT_SECONDS,
                )
            except (TimeoutError, ZaurChatError):
                pass
            raise

    async def _recover_and_cancel_submission(self, input_id: str, text: str) -> bool:
        """Idempotently recover an uncertain submit receipt, then cancel its admission."""
        receipt = await self._rpc.call(
            "prompt.submit",
            {
                "session_id": self.runtime_session_id,
                "input_id": input_id,
                "text": text,
            },
            timeout_seconds=min(
                RPC_TIMEOUT_SECONDS, CANCEL_SUBMIT_RECOVERY_TIMEOUT_SECONDS
            ),
        )
        admission_id = receipt.get("admission_id")
        if not isinstance(admission_id, str) or not admission_id:
            return False
        return await self._cancel_admission(admission_id)

    async def _cancel_admission(self, admission_id: str) -> bool:
        def terminal_cancel(receipt: Mapping[str, Any]) -> bool:
            return receipt.get("status") == "terminal" and receipt.get("outcome") in {
                "cancelled",
                "interrupted",
            }

        try:
            result = await self._rpc.call(
                "prompt.cancel",
                {
                    "session_id": self.runtime_session_id,
                    "admission_id": admission_id,
                },
                timeout_seconds=5,
            )
        except ZaurChatError:
            # Cancellation is best-effort; retain the original timeout/cancel result.
            return False
        if terminal_cancel(result):
            return True
        if result.get("status") not in {"queued", "started"}:
            return False

        # A started admission's cancel RPC first requests interruption; Hermes then
        # settles the admission asynchronously as terminal/interrupted. Confirm that
        # durable receipt instead of reporting an accepted stop as unconfirmed.
        deadline = asyncio.get_running_loop().time() + CANCEL_CONFIRM_TIMEOUT_SECONDS
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(0.1)
            remaining = deadline - asyncio.get_running_loop().time()
            try:
                receipt = await self._rpc.call(
                    "prompt.receipt",
                    {
                        "session_id": self.runtime_session_id,
                        "admission_id": admission_id,
                    },
                    timeout_seconds=min(1, max(0.1, remaining)),
                )
            except ZaurChatError:
                return False
            if terminal_cancel(receipt):
                return True
            if receipt.get("status") == "terminal":
                return False
        return False


@asynccontextmanager
async def open_live_session(
    *,
    env: Mapping[str, str] | None = None,
    attach_fn: Callable[[float], AttachInfo] = _run_attach,
    connect_fn: Callable[[AttachInfo], Any] = _connect_websocket,
    timeout_seconds: float = START_TIMEOUT_SECONDS,
    resume_session_key: str | None = None,
) -> AsyncGenerator[LiveSession, None]:
    """Start/attach and create a locked chat session after the required live opt-in."""
    selected_env = os.environ if env is None else env
    if selected_env.get("ZAUR_LIVE_OLLAMA") != "1":
        raise ZaurChatError(
            "live inference is disabled; set ZAUR_LIVE_OLLAMA=1 explicitly"
        )
    configured_model = _validate_local_inference_config(selected_env)
    expected_tool_schemas = _expected_test_tool_policy(selected_env)
    attach = attach_fn(timeout_seconds)
    _validate_attach_info(attach)
    stage = "connect"
    yielded = False
    try:
        async with connect_fn(attach) as websocket:
            stage = "gateway-ready"
            if getattr(websocket, "subprotocol", None) != GATEWAY_PROTOCOL:
                raise ZaurChatError("gateway selected an unexpected WebSocket protocol")
            rpc = GatewayRpc(websocket)
            await rpc.ready()
            stage = "runtime-description"
            description = await rpc.call(
                "runtime.describe", {}, timeout_seconds=RPC_TIMEOUT_SECONDS
            )
            create_contract = description.get("session_create")
            parameters = (
                create_contract.get("parameters")
                if isinstance(create_contract, dict)
                else None
            )
            if not isinstance(parameters, list) or not {
                "request_id",
                "source",
            }.issubset(parameters):
                raise ZaurChatError(
                    "gateway does not expose the locked canonical session contract"
                )
            stage = "gateway-ping"
            await rpc.call("ping", {}, timeout_seconds=RPC_TIMEOUT_SECONDS)
            stage = (
                "session-resume" if resume_session_key is not None else "session-create"
            )
            if resume_session_key is not None:
                if not resume_session_key.strip() or len(resume_session_key) > 256:
                    raise ZaurChatError("stored ZAUR session key is invalid")
                snapshot = await rpc.call(
                    "session.resume",
                    {"session_id": resume_session_key.strip()},
                    timeout_seconds=timeout_seconds,
                )
                _validate_resume_snapshot(snapshot)
            else:
                snapshot = await rpc.call(
                    "session.create",
                    {
                        "request_id": str(uuid.uuid4()),
                        "source": "cli",
                    },
                    timeout_seconds=timeout_seconds,
                )
            info = snapshot.get("info")
            runtime_session_id = snapshot.get("session_id")
            session_key = snapshot.get("stored_session_id")
            if (
                not isinstance(runtime_session_id, str)
                or not runtime_session_id
                or not isinstance(session_key, str)
                or not session_key
                or not isinstance(info, dict)
            ):
                raise ZaurChatError("gateway returned an invalid session snapshot")
            if (
                info.get("model") != configured_model
                or info.get("provider") != EXPECTED_PROVIDER
            ):
                raise ZaurChatError(
                    "session route does not match ZAUR_MODEL_NAME via the local custom provider"
                )
            policy_state = {
                "yolo_false": info.get("yolo") is False,
                "mcp_empty": info.get("mcp_servers") == [],
            }
            if not all(policy_state.values()):
                raise ZaurChatError(
                    "effective session yolo/MCP state does not match ZAUR locked-v1 policy "
                    f"({', '.join(f'{key}={value}' for key, value in policy_state.items())})"
                )
            rpc.bind_session_id(runtime_session_id)
            stage = "session-policy-verification"
            stats = await rpc.call(
                "session.stats",
                {"session_id": runtime_session_id},
                timeout_seconds=RPC_TIMEOUT_SECONDS,
            )
            rpc.raise_if_replay_gap()
            if stats.get("fallback_model") is not None:
                raise ZaurChatError(
                    "session stats report a fallback model before inference"
                )
            stage = "tool-schema-verification"
            tool_schemas = await rpc.call(
                "tools.show",
                {"session_id": runtime_session_id},
                timeout_seconds=RPC_TIMEOUT_SECONDS,
            )
            rpc.raise_if_replay_gap()
            if (
                type(tool_schemas.get("total")) is not int
                or tool_schemas != expected_tool_schemas
            ):
                sections = tool_schemas.get("sections")
                section_count = len(sections) if isinstance(sections, list) else -1
                tool_count = (
                    sum(
                        len(section.get("tools", []))
                        for section in sections
                        if isinstance(section, dict)
                        and isinstance(section.get("tools", []), list)
                    )
                    if isinstance(sections, list)
                    else -1
                )
                total = tool_schemas.get("total")
                safe_total = total if type(total) is int else type(total).__name__
                expected_by_name = {
                    tool["name"]: tool.get("description")
                    for section in expected_tool_schemas["sections"]
                    for tool in section["tools"]
                }
                observed = []
                if isinstance(sections, list):
                    for section in sections[:16]:
                        if not isinstance(section, dict):
                            observed.append({"section_type": type(section).__name__})
                            continue
                        section_name = section.get("name")
                        section_name = (
                            section_name
                            if isinstance(section_name, str)
                            and re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", section_name)
                            else "<invalid>"
                        )
                        observed_tools = []
                        section_tools = section.get("tools", [])
                        if not isinstance(section_tools, list):
                            section_tools = []
                        for tool in section_tools[:32]:
                            if not isinstance(tool, dict):
                                observed_tools.append(
                                    {"tool_type": type(tool).__name__}
                                )
                                continue
                            name = tool.get("name")
                            safe_name = (
                                name
                                if isinstance(name, str)
                                and re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", name)
                                else "<invalid>"
                            )
                            observed_tools.append(
                                {
                                    "name": safe_name,
                                    "expected_description_matches": (
                                        isinstance(name, str)
                                        and name in expected_by_name
                                        and tool.get("description")
                                        == expected_by_name[name]
                                    ),
                                }
                            )
                        observed.append({"name": section_name, "tools": observed_tools})
                raise ZaurChatError(
                    "effective tool schemas do not match the operator profile "
                    f"(total={safe_total}, sections={section_count}, tools={tool_count}, "
                    f"top_level_keys={sorted(str(key)[:64] for key in tool_schemas)[:16]}, "
                    f"observed={json.dumps(observed, separators=(',', ':'))})"
                )
            yielded = True
            yield LiveSession(rpc, runtime_session_id, session_key, configured_model)
    except ZaurChatError:
        raise
    except Exception as exc:
        # Transport/library errors can carry the ticket in a subprotocol or peer diagnostic.
        if yielded:
            raise
        frames = traceback.extract_tb(exc.__traceback__)[-4:]
        where = ",".join(
            f"{frame.name}@{Path(frame.filename).name}:{frame.lineno}"
            for frame in frames
        )
        location = f" at {where}" if where else ""
        raise ZaurChatError(
            f"local ZAUR gateway session failed during {stage} ({type(exc).__name__}{location})"
        ) from None


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Temporary local ZAUR-to-Hermes chat client"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prompt", help="send one prompt through ZAUR Engine")
    mode.add_argument(
        "--prompt-stdin",
        action="store_true",
        help="read one prompt from stdin without exposing it in process arguments",
    )
    mode.add_argument(
        "--interactive", action="store_true", help="keep one session for multiple turns"
    )
    parser.add_argument(
        "--resume-session", help="resume an existing stored ZAUR session key"
    )
    parser.add_argument(
        "--show-session-key",
        action="store_true",
        help="print the persistent session key to stderr for explicit reuse",
    )
    parser.add_argument(
        "--timeout",
        type=_parse_turn_timeout,
        default=TURN_TIMEOUT_SECONDS,
        help=f"per-turn timeout in seconds (1..{MAX_TURN_TIMEOUT_SECONDS})",
    )
    parser.add_argument(
        "--metrics-json",
        action="store_true",
        help="print per-turn timing and token counters to stderr without prompt text",
    )
    return parser.parse_args(argv)


def _parse_turn_timeout(value: str) -> float:
    """Parse the public timeout without advertising more than the relay can serve."""
    try:
        timeout = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("timeout must be a number") from None
    if not 1 <= timeout <= MAX_TURN_TIMEOUT_SECONDS:
        raise argparse.ArgumentTypeError(
            f"timeout must be between 1 and {MAX_TURN_TIMEOUT_SECONDS} seconds"
        )
    return timeout


async def _main_async(args: argparse.Namespace) -> int:
    if (
        isinstance(args.timeout, bool)
        or not isinstance(args.timeout, (int, float))
        or not 1 <= args.timeout <= MAX_TURN_TIMEOUT_SECONDS
    ):
        raise ZaurChatError(
            f"timeout must be between 1 and {MAX_TURN_TIMEOUT_SECONDS} seconds"
        )
    if not os.environ.get("ZAUR_LIVE_OLLAMA") == "1":
        raise ZaurChatError(
            "live inference is disabled; set ZAUR_LIVE_OLLAMA=1 explicitly"
        )
    prompt = args.prompt
    if args.prompt_stdin:
        prompt = read_prompt_stdin(sys.stdin.buffer)
    async with open_live_session(
        timeout_seconds=min(START_TIMEOUT_SECONDS, args.timeout),
        resume_session_key=args.resume_session,
    ) as session:
        _announce_session_key(session, args.show_session_key)

        async def run_prompt(prompt: str) -> tuple[Any, list[str]]:
            before = await session.stats() if args.metrics_json else {}
            started = time.perf_counter()
            first_delta: float | None = None
            last_delta: float | None = None
            delta_count = 0
            message_complete: float | None = None
            streamed: list[str] = []

            def show_delta(chunk: str) -> None:
                nonlocal first_delta, last_delta, delta_count
                now = time.perf_counter() - started
                if first_delta is None:
                    first_delta = now
                last_delta = now
                delta_count += 1
                streamed.append(chunk)
                print(chunk, end="", flush=True)

            def mark_message_complete() -> None:
                nonlocal message_complete
                message_complete = time.perf_counter() - started

            answer = await session.submit(
                prompt,
                on_delta=show_delta,
                on_complete=mark_message_complete,
                turn_timeout=args.timeout,
            )
            if args.metrics_json:
                after = await session.stats()
                metrics: dict[str, Any] = {
                    "stream_delta_count": delta_count,
                    "first_text_delta_seconds": round(first_delta, 4)
                    if first_delta is not None
                    else None,
                    "last_text_delta_seconds": round(last_delta, 4)
                    if last_delta is not None
                    else None,
                    "message_complete_seconds": round(message_complete, 4)
                    if message_complete is not None
                    else None,
                    "turn_with_stats_seconds": round(time.perf_counter() - started, 4),
                    "model": after.get("model"),
                    "provider": after.get("provider"),
                    "fallback_model": after.get("fallback_model"),
                    "input_tokens_delta": _numeric_delta(before, after, "input_tokens"),
                    "output_tokens_delta": _numeric_delta(
                        before, after, "output_tokens"
                    ),
                    "session_avg_latency_seconds": after.get("avg_latency_s"),
                    "session_tokens_per_second": after.get("tokens_per_s"),
                    "model_metadata_context_length": after.get("context_length"),
                }
                print(
                    "zaur-metrics "
                    + json.dumps(metrics, ensure_ascii=False, separators=(",", ":")),
                    file=sys.stderr,
                    flush=True,
                )
            return answer, streamed

        if args.interactive:
            while True:
                try:
                    line = await asyncio.to_thread(input, "you> ")
                except EOFError:
                    break
                if line.strip().lower() in {"/quit", "/exit"}:
                    break
                if not line.strip():
                    continue
                print("zaur> ", end="", flush=True)
                answer, streamed = await run_prompt(line)
                if not streamed:
                    print(_format_answer(answer), end="", flush=True)
                print()
        else:
            print("zaur> ", end="", flush=True)
            answer, streamed = await run_prompt(prompt)
            if not streamed:
                print(_format_answer(answer), end="", flush=True)
            print()
    return 0


def read_prompt_stdin(stream: BinaryIO) -> str:
    """Read one bounded UTF-8 prompt from stdin; never echo it on errors."""
    try:
        payload = stream.read(MAX_PROMPT_BYTES + 1)
    except OSError:
        raise ZaurChatError("could not read prompt from stdin") from None
    if len(payload) > MAX_PROMPT_BYTES:
        raise ZaurChatError("stdin prompt exceeds the 20000-byte limit")
    try:
        prompt = payload.decode("utf-8")
    except UnicodeDecodeError:
        raise ZaurChatError("stdin prompt must be UTF-8") from None
    if not prompt.strip() or "\0" in prompt or len(prompt) > MAX_PROMPT_CHARS:
        raise ZaurChatError("stdin prompt must contain 1..20000 characters")
    return prompt


def _announce_session_key(session: LiveSession, show: bool, *, stream=None) -> None:
    """Expose the durable resume key only when the caller explicitly requests it."""
    if show:
        print(
            f"zaur-session-key {session.session_key}",
            file=stream or sys.stderr,
            flush=True,
        )


def _format_answer(answer: Any) -> str:
    if answer is None:
        return ""
    if isinstance(answer, str):
        return answer
    return json.dumps(answer, ensure_ascii=False, separators=(",", ":"))


def _numeric_delta(
    before: Mapping[str, Any], after: Mapping[str, Any], key: str
) -> int | None:
    start, end = before.get(key), after.get(key)
    if type(start) is int and type(end) is int:
        return max(0, end - start)
    return None


def main(argv: Sequence[str] | None = None) -> int:
    try:
        return asyncio.run(_main_async(_parse_args(argv)))
    except ZaurChatError as exc:
        print(f"zaur-live-chat: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("zaur-live-chat: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

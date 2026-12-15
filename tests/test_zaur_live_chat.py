from __future__ import annotations

import asyncio
import json
from io import BytesIO, StringIO
from types import SimpleNamespace
import sys
import unittest
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "macos"))
import zaur_live_chat as chat
import stdio_ollama_bridge as bridge

LOCAL_ENV = {
    "ZAUR_MODEL_NAME": "qwen3.5:4b",
    "ZAUR_LLM_BASE_URL": "http://127.0.0.1:11434/v1",
}


class FakeWebSocket:
    def __init__(
        self,
        *,
        model: str = "qwen3.5:4b",
        provider: str = "custom",
        subprotocol: str = chat.GATEWAY_PROTOCOL,
        completion: Any = "respuesta sintética",
        complete_on_submit: bool = True,
        completion_payload_extra: dict[str, Any] | None = None,
        fallback_model: str | None = None,
        tools: dict[str, list[str]] | None = None,
        yolo: bool = False,
        mcp_servers: list[str] | None = None,
        schema_total: int = 0,
        schema_sections: list[dict[str, Any]] | None = None,
        stale_event_on_submit: bool = False,
        resume_snapshot_overrides: dict[str, Any] | None = None,
        pre_resume_events: list[dict[str, Any]] | None = None,
        cancel_result: dict[str, Any] | None = None,
        receipt_results: list[dict[str, Any]] | None = None,
    ):
        self.subprotocol = subprotocol
        self.model = model
        self.provider = provider
        self.completion = completion
        self.complete_on_submit = complete_on_submit
        self.completion_payload_extra = completion_payload_extra or {}
        self.fallback_model = fallback_model
        self.post_turn_fallback_model: str | None = None
        self.stats_calls = 0
        self.tools = tools or {}
        self.yolo = yolo
        self.mcp_servers = mcp_servers or []
        self.schema_total = schema_total
        self.schema_sections = schema_sections or []
        self.stale_event_on_submit = stale_event_on_submit
        self.resume_snapshot_overrides = resume_snapshot_overrides or {}
        self.pre_resume_events = pre_resume_events or []
        self.cancel_result = cancel_result or {
            "status": "terminal",
            "outcome": "cancelled",
        }
        self.receipt_results = deque(receipt_results or [])
        self.sent: list[dict[str, Any]] = []
        self.incoming: deque[str] = deque(
            [
                self._frame(
                    {
                        "jsonrpc": "2.0",
                        "method": "event",
                        "params": {
                            "type": "gateway.ready",
                            "payload": {"session_authority": True},
                        },
                    }
                )
            ]
        )
        self.session_id = "runtime-session-id"
        self.stored_session_id = "persistent-session-key"

    @staticmethod
    def _frame(value: dict[str, Any]) -> str:
        return json.dumps(value, ensure_ascii=False)

    def _reply(self, request: dict[str, Any], result: dict[str, Any]) -> None:
        self.incoming.append(
            self._frame({"jsonrpc": "2.0", "id": request["id"], "result": result})
        )

    async def send(self, data: str) -> None:
        request = json.loads(data)
        self.sent.append(request)
        method = request["method"]
        if method == "runtime.describe":
            self._reply(
                request, {"session_create": {"parameters": ["request_id", "source"]}}
            )
        elif method == "ping":
            self._reply(request, {"pong": True})
        elif method in {"session.create", "session.resume"}:
            if method == "session.resume":
                for params in self.pre_resume_events:
                    self.incoming.append(
                        self._frame(
                            {"jsonrpc": "2.0", "method": "event", "params": params}
                        )
                    )
            snapshot = {
                "session_id": self.session_id,
                "stored_session_id": self.stored_session_id,
                "info": {
                    "model": self.model,
                    "provider": self.provider,
                    "yolo": self.yolo,
                    "tools": self.tools,
                    "mcp_servers": self.mcp_servers,
                },
            }
            if method == "session.resume":
                snapshot.update(
                    {
                        "messages": [],
                        "message_count": 0,
                        "running": False,
                        "inflight": None,
                    }
                )
                snapshot.update(self.resume_snapshot_overrides)
            self._reply(request, snapshot)
        elif method == "session.stats":
            self.stats_calls += 1
            self._reply(
                request,
                {
                    "model": self.model,
                    "provider": self.provider,
                    "fallback_model": (
                        self.post_turn_fallback_model
                        if self.stats_calls > 1
                        else self.fallback_model
                    ),
                },
            )
        elif method == "session.history":
            self._reply(request, {"count": 0, "messages": []})
        elif method == "tools.show":
            self._reply(
                request, {"total": self.schema_total, "sections": self.schema_sections}
            )
        elif method == "prompt.submit":
            if self.complete_on_submit:
                if self.stale_event_on_submit:
                    self.incoming.append(
                        self._frame(
                            {
                                "jsonrpc": "2.0",
                                "method": "event",
                                "params": {
                                    "type": "message.complete",
                                    "session_id": self.session_id,
                                    "admission_id": "previous-admission",
                                    "payload": {
                                        "text": "respuesta anterior",
                                        "status": "complete",
                                    },
                                },
                            }
                        )
                    )
                self.incoming.extend(
                    [
                        self._frame(
                            {
                                "jsonrpc": "2.0",
                                "method": "event",
                                "params": {
                                    "type": "message.delta",
                                    "session_id": self.session_id,
                                    "admission_id": "synthetic-admission",
                                    "payload": {"text": "respuesta "},
                                },
                            }
                        ),
                        self._frame(
                            {
                                "jsonrpc": "2.0",
                                "method": "event",
                                "params": {
                                    "type": "message.delta",
                                    "session_id": self.session_id,
                                    "admission_id": "synthetic-admission",
                                    "payload": {"text": "sintética"},
                                },
                            }
                        ),
                        self._frame(
                            {
                                "jsonrpc": "2.0",
                                "method": "event",
                                "params": {
                                    "type": "message.complete",
                                    "session_id": self.session_id,
                                    "admission_id": "synthetic-admission",
                                    "payload": {
                                        "text": self.completion,
                                        "status": "complete",
                                        **self.completion_payload_extra,
                                    },
                                },
                            }
                        ),
                    ]
                )
            self._reply(
                request, {"admission_id": "synthetic-admission", "status": "started"}
            )
        elif method == "prompt.cancel":
            self._reply(
                request,
                {
                    "admission_id": request["params"]["admission_id"],
                    **self.cancel_result,
                },
            )
        elif method == "prompt.receipt":
            result = (
                self.receipt_results.popleft()
                if self.receipt_results
                else {"status": "unknown", "outcome": None}
            )
            self._reply(
                request,
                {
                    "admission_id": request["params"]["admission_id"],
                    **result,
                },
            )
        else:
            raise AssertionError(f"unexpected RPC method: {method}")

    async def recv(self) -> str:
        if not self.incoming:
            await asyncio.sleep(10)
        return self.incoming.popleft()


def attach_info(url: str = "ws://127.0.0.1:8765/api/ws") -> chat.AttachInfo:
    ticket = "synthetic-secret-ticket"
    return chat.AttachInfo(
        url=url,
        ticket=ticket,
        protocols=(chat.GATEWAY_PROTOCOL, chat.TICKET_PROTOCOL_PREFIX + ticket),
    )


class AttachValidationTests(unittest.TestCase):
    def test_accepts_exact_loopback_ticketed_attach_shape(self) -> None:
        info = chat._safe_attach(
            json.dumps(
                {
                    "url": "ws://127.0.0.1:8765/api/ws",
                    "protocol": chat.GATEWAY_PROTOCOL,
                    "protocols": [
                        chat.GATEWAY_PROTOCOL,
                        chat.TICKET_PROTOCOL_PREFIX + "tkt",
                    ],
                    "ticket": "tkt",
                }
            ),
            0,
        )
        self.assertEqual(info.url, "ws://127.0.0.1:8765/api/ws")
        self.assertNotIn("tkt", repr(info))

    def test_rejects_non_loopback_and_malformed_ticket_shapes_without_echoing_ticket(
        self,
    ) -> None:
        for url in (
            "ws://localhost:8765/api/ws",
            "ws://[::1]:8765/api/ws",
            "ws://192.168.1.5:8765/api/ws",
            "wss://127.0.0.1:8765/api/ws",
            "ws://user:pass@127.0.0.1:8765/api/ws",
            "ws://127.0.0.1:8765/other",
            "ws://127.0.0.1:8765/api/ws?ticket=leak",
        ):
            payload = {
                "url": url,
                "ticket": "secret-ticket",
                "protocol": chat.GATEWAY_PROTOCOL,
                "protocols": [
                    chat.GATEWAY_PROTOCOL,
                    chat.TICKET_PROTOCOL_PREFIX + "secret-ticket",
                ],
            }
            with self.subTest(url=url), self.assertRaises(chat.ZaurChatError) as raised:
                chat._safe_attach(json.dumps(payload), 0)
            self.assertNotIn("secret-ticket", str(raised.exception))

        bad_ticket = {
            "url": "ws://127.0.0.1:8765/api/ws",
            "ticket": "secret-ticket",
            "protocol": chat.GATEWAY_PROTOCOL,
            "protocols": [chat.GATEWAY_PROTOCOL, "hermes-gateway-ticket.other"],
        }
        with self.assertRaises(chat.ZaurChatError) as raised:
            chat._safe_attach(json.dumps(bad_ticket), 0)
        self.assertNotIn("secret-ticket", str(raised.exception))

    def test_attach_refusal_does_not_relay_raw_stderr_or_json(self) -> None:
        with self.assertRaises(chat.ZaurChatError) as raised:
            chat._safe_attach('{"ticket":"hidden-ticket"}', 7)
        self.assertNotIn("hidden-ticket", str(raised.exception))

    def test_attach_process_failure_reports_only_sanitized_verdict_fields(self) -> None:
        result = SimpleNamespace(
            stdout='{"state":"inaccessible","reason_code":"runtime_exited",'
            '"detail":"hidden-ticket /Users/private"}',
            stderr="Traceback with hidden-ticket\nRuntimeError: private profile failure\n",
            returncode=7,
        )
        with (
            mock.patch.dict("os.environ", {"ZAUR_HERMES_BIN": "/tmp/pinned-hermes"}),
            mock.patch.object(Path, "is_file", return_value=True),
            mock.patch("os.access", return_value=True),
            mock.patch.object(chat.subprocess, "run", return_value=result),
        ):
            with self.assertRaises(chat.ZaurChatError) as raised:
                chat._run_attach(50)
        self.assertIn("inaccessible; runtime_exited", str(raised.exception))
        self.assertNotIn("hidden-ticket", str(raised.exception))
        self.assertNotIn("private", str(raised.exception))

    def test_attach_uses_pinned_launcher_and_argv_without_a_shell(self) -> None:
        payload = json.dumps(
            {
                "url": "ws://127.0.0.1:8765/api/ws",
                "ticket": "test-ticket",
                "protocol": chat.GATEWAY_PROTOCOL,
                "protocols": [
                    chat.GATEWAY_PROTOCOL,
                    chat.TICKET_PROTOCOL_PREFIX + "test-ticket",
                ],
            }
        )
        result = SimpleNamespace(stdout=payload, returncode=0)
        with (
            mock.patch.dict("os.environ", {"ZAUR_HERMES_BIN": "/tmp/pinned-hermes"}),
            mock.patch.object(Path, "is_file", return_value=True),
            mock.patch("os.access", return_value=True),
            mock.patch.object(chat.subprocess, "run", return_value=result) as run,
        ):
            chat._run_attach(50)
        argv = run.call_args.args[0]
        self.assertEqual(
            argv,
            ["/tmp/pinned-hermes", "gateway", "attach", "--json", "--timeout", "50"],
        )
        self.assertIs(run.call_args.kwargs["shell"], False)


class LiveChatTests(unittest.IsolatedAsyncioTestCase):
    async def test_opt_in_gate_refuses_before_attach(self) -> None:
        calls = 0

        def attach(_timeout: float) -> chat.AttachInfo:
            nonlocal calls
            calls += 1
            return attach_info()

        with self.assertRaisesRegex(chat.ZaurChatError, "ZAUR_LIVE_OLLAMA=1"):
            async with chat.open_live_session(env={}, attach_fn=attach):
                self.fail("opt-in gate must stop before yielding")
        self.assertEqual(calls, 0)

    async def test_missing_central_model_config_refuses_before_attach(self) -> None:
        calls = 0

        def attach(_timeout: float) -> chat.AttachInfo:
            nonlocal calls
            calls += 1
            return attach_info()

        with self.assertRaisesRegex(chat.ZaurChatError, "ZAUR_MODEL_NAME"):
            async with chat.open_live_session(
                env={"ZAUR_LIVE_OLLAMA": "1"}, attach_fn=attach
            ):
                self.fail("missing configured model must stop before attach")
        self.assertEqual(calls, 0)

    async def test_non_loopback_endpoint_refuses_before_attach(self) -> None:
        calls = 0

        def attach(_timeout: float) -> chat.AttachInfo:
            nonlocal calls
            calls += 1
            return attach_info()

        env = {
            **LOCAL_ENV,
            "ZAUR_LIVE_OLLAMA": "1",
            "ZAUR_LLM_BASE_URL": "https://example.invalid/v1",
        }
        with self.assertRaisesRegex(chat.ZaurChatError, "loopback endpoint"):
            async with chat.open_live_session(env=env, attach_fn=attach):
                self.fail("non-loopback inference endpoint must stop before attach")
        self.assertEqual(calls, 0)

    def test_isolated_profile_allows_only_fixed_loopback_relay(self) -> None:
        env = {
            **LOCAL_ENV,
            "ZAUR_INFERENCE_PROFILE": "macos-isolated-docker",
            "ZAUR_LLM_BASE_URL": "http://127.0.0.1:11435/v1",
        }
        self.assertEqual(chat._validate_local_inference_config(env), "qwen3.5:4b")

    def test_isolated_profile_rejects_other_ports_and_profiles(self) -> None:
        base = {
            **LOCAL_ENV,
            "ZAUR_INFERENCE_PROFILE": "macos-isolated-docker",
        }
        with self.assertRaisesRegex(chat.ZaurChatError, "loopback endpoint"):
            chat._validate_local_inference_config(base)
        with self.assertRaisesRegex(chat.ZaurChatError, "not an authorized"):
            chat._validate_local_inference_config(
                {
                    **base,
                    "ZAUR_INFERENCE_PROFILE": "other-profile",
                    "ZAUR_LLM_BASE_URL": "http://127.0.0.1:11435/v1",
                }
            )

    def test_prompt_stdin_is_bounded_utf8_and_never_echoes_bad_input(self) -> None:
        self.assertEqual(
            chat.read_prompt_stdin(BytesIO("promesa sintética".encode())),
            "promesa sintética",
        )
        for payload in (
            b"",
            b"\xff",
            b"x" * (chat.MAX_PROMPT_BYTES + 1),
            b"synthetic\0prompt",
        ):
            with self.subTest(payload_size=len(payload)):
                with self.assertRaises(chat.ZaurChatError):
                    chat.read_prompt_stdin(BytesIO(payload))

    def test_prompt_stdin_mode_is_exclusive_with_interactive_mode(self) -> None:
        args = chat._parse_args(["--prompt-stdin"])
        self.assertTrue(args.prompt_stdin)
        with self.assertRaises(SystemExit):
            chat._parse_args(["--prompt-stdin", "--interactive"])

    def test_cli_timeout_matches_fixed_relay_deadline(self) -> None:
        self.assertEqual(chat.MAX_TURN_TIMEOUT_SECONDS, bridge.HTTP_TIMEOUT_SECONDS)
        for value in ("1", "180"):
            with self.subTest(value=value):
                args = chat._parse_args(["--prompt", "synthetic", "--timeout", value])
                self.assertEqual(args.timeout, float(value))

        for value in ("0", "181", "1800", "nan", "inf", "invalid"):
            with (
                self.subTest(value=value),
                mock.patch.object(sys, "stderr", StringIO()),
                self.assertRaises(SystemExit) as raised,
            ):
                chat._parse_args(["--prompt", "synthetic", "--timeout", value])
            self.assertEqual(raised.exception.code, 2)

    async def test_programmatic_timeout_cannot_exceed_relay_deadline(self) -> None:
        args = chat._parse_args(["--prompt", "synthetic"])
        args.timeout = chat.MAX_TURN_TIMEOUT_SECONDS + 1

        with self.assertRaisesRegex(chat.ZaurChatError, "between 1 and 180 seconds"):
            await chat._main_async(args)

    async def test_canonical_flow_uses_custom_qwen_session_then_streams_reply(
        self,
    ) -> None:
        websocket = FakeWebSocket()

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        deltas: list[str] = []
        delivery_order: list[str] = []

        def record_delta(text: str) -> None:
            deltas.append(text)
            delivery_order.append("delta")

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            answer = await session.submit(
                "¿Cuánto es 2 + 2?",
                record_delta,
                on_complete=lambda: delivery_order.append("complete"),
                turn_timeout=2,
            )

        self.assertEqual(answer, "respuesta sintética")
        self.assertEqual(deltas, ["respuesta ", "sintética"])
        self.assertEqual(delivery_order, ["delta", "delta", "complete"])
        self.assertEqual(
            [frame["method"] for frame in websocket.sent],
            [
                "runtime.describe",
                "ping",
                "session.create",
                "session.stats",
                "tools.show",
                "prompt.submit",
                "session.stats",
            ],
        )
        create = websocket.sent[2]
        self.assertEqual(set(create["params"]), {"request_id", "source"})
        self.assertEqual(create["params"]["source"], "cli")
        submit = websocket.sent[5]
        self.assertEqual(set(submit["params"]), {"session_id", "input_id", "text"})
        self.assertEqual(submit["params"]["session_id"], websocket.session_id)
        self.assertEqual(submit["params"]["text"], "¿Cuánto es 2 + 2?")
        self.assertEqual(session.runtime_session_id, "runtime-session-id")
        self.assertEqual(session.session_key, "persistent-session-key")

    def test_persistent_session_key_is_hidden_unless_explicitly_requested(self) -> None:
        session = SimpleNamespace(session_key="synthetic-persistent-key")
        output = StringIO()
        chat._announce_session_key(session, False, stream=output)
        self.assertEqual(output.getvalue(), "")
        chat._announce_session_key(session, True, stream=output)
        self.assertEqual(
            output.getvalue(), "zaur-session-key synthetic-persistent-key\n"
        )
        self.assertTrue(
            chat._parse_args(["--interactive", "--show-session-key"]).show_session_key
        )

    async def test_post_turn_stats_reject_fallback_after_completion(self) -> None:
        websocket = FakeWebSocket()
        websocket.post_turn_fallback_model = "remote/model"

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            with self.assertRaisesRegex(chat.ZaurChatError, "without fallback"):
                await session.submit("prueba", turn_timeout=2)

    async def test_wrong_model_or_provider_refuses_before_prompt_submission(
        self,
    ) -> None:
        for model, provider in (
            ("qwen3.5:4b-cloud", "custom"),
            ("qwen3.5:4b", "openai"),
        ):
            websocket = FakeWebSocket(model=model, provider=provider)

            @asynccontextmanager
            async def connect(_attach: chat.AttachInfo):
                yield websocket

            with (
                self.subTest(model=model, provider=provider),
                self.assertRaises(chat.ZaurChatError),
            ):
                async with chat.open_live_session(
                    env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                    attach_fn=lambda _timeout: attach_info(),
                    connect_fn=connect,
                ):
                    self.fail("invalid route must not reach a prompt")
            self.assertNotIn(
                "prompt.submit", [frame["method"] for frame in websocket.sent]
            )

    async def test_unexpected_subprotocol_refuses_before_rpc(self) -> None:
        websocket = FakeWebSocket(subprotocol="another-protocol")

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        with self.assertRaisesRegex(
            chat.ZaurChatError, "unexpected WebSocket protocol"
        ):
            async with chat.open_live_session(
                env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                attach_fn=lambda _timeout: attach_info(),
                connect_fn=connect,
            ):
                self.fail("wrong protocol must be refused")
        self.assertEqual(websocket.sent, [])

    async def test_structured_json_completion_is_preserved(self) -> None:
        value = {"ok": True, "count": 3}
        websocket = FakeWebSocket(completion=value)

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            answer = await session.submit(
                "Devuelve un objeto JSON sintético", turn_timeout=2
            )
        self.assertEqual(answer, value)
        self.assertEqual(chat._format_answer(answer), '{"ok":true,"count":3}')

    async def test_timeout_cancels_the_canonical_admission(self) -> None:
        websocket = FakeWebSocket(complete_on_submit=False)

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            with self.assertRaisesRegex(
                chat.ZaurChatError, "turn timed out; cancellation acknowledged"
            ):
                await session.submit("synthetic timeout", turn_timeout=0.02)
        cancel = next(
            frame for frame in websocket.sent if frame["method"] == "prompt.cancel"
        )
        self.assertEqual(cancel["params"]["admission_id"], "synthetic-admission")

    async def test_started_turn_interrupt_is_confirmed_as_cancellation(self) -> None:
        websocket = FakeWebSocket(
            complete_on_submit=False,
            cancel_result={"status": "terminal", "outcome": "interrupted"},
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            with self.assertRaisesRegex(
                chat.ZaurChatError, "turn timed out; cancellation acknowledged"
            ):
                await session.submit("synthetic interrupted turn", turn_timeout=0.02)
        self.assertIn("prompt.cancel", [frame["method"] for frame in websocket.sent])

    async def test_started_turn_waits_for_terminal_interrupted_receipt(self) -> None:
        websocket = FakeWebSocket(
            complete_on_submit=False,
            cancel_result={"status": "started", "outcome": None},
            receipt_results=[
                {"status": "started", "outcome": None},
                {"status": "terminal", "outcome": "interrupted"},
            ],
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            with self.assertRaisesRegex(
                chat.ZaurChatError, "turn timed out; cancellation acknowledged"
            ):
                await session.submit("synthetic pending interrupt", turn_timeout=0.02)
        self.assertIn("prompt.receipt", [frame["method"] for frame in websocket.sent])

    async def test_timeout_reports_unconfirmed_cancellation(self) -> None:
        websocket = FakeWebSocket(
            complete_on_submit=False, cancel_result={"status": "started"}
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            with self.assertRaisesRegex(
                chat.ZaurChatError, "cancellation not confirmed"
            ):
                await session.submit(
                    "synthetic timeout with unresolved stop", turn_timeout=0.02
                )

    async def test_failed_turn_reports_only_sanitized_error_surface(self) -> None:
        websocket = FakeWebSocket(
            completion_payload_extra={
                "status": "error",
                "error": "synthetic private traceback",
                "error_surface": {"layer": "provider", "code": "context_overflow"},
                "failure_reason": "context_overflow",
            }
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            with self.assertRaisesRegex(
                chat.ZaurChatError,
                "status=error, layer=provider, code=context_overflow, "
                "failure_reason=context_overflow",
            ) as raised:
                await session.submit("synthetic failed turn")
        self.assertNotIn("synthetic private traceback", str(raised.exception))

    async def test_oversized_prompt_refuses_before_gateway_submission(self) -> None:
        websocket = FakeWebSocket()

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            with self.assertRaisesRegex(chat.ZaurChatError, "1 to 20000 characters"):
                await session.submit("x" * (chat.MAX_PROMPT_CHARS + 1), turn_timeout=2)
        self.assertNotIn("prompt.submit", [frame["method"] for frame in websocket.sent])

    async def test_response_limit_cancels_the_canonical_admission(self) -> None:
        websocket = FakeWebSocket(completion="x" * 32)

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        with mock.patch.object(chat, "MAX_RESPONSE_CHARS", 16):
            async with chat.open_live_session(
                env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                attach_fn=lambda _timeout: attach_info(),
                connect_fn=connect,
            ) as session:
                with self.assertRaisesRegex(chat.ZaurChatError, "output limit"):
                    await session.submit("synthetic response cap", turn_timeout=2)
        self.assertIn("prompt.cancel", [frame["method"] for frame in websocket.sent])

    async def test_previous_admission_events_are_discarded(self) -> None:
        websocket = FakeWebSocket(stale_event_on_submit=True)

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        deltas: list[str] = []
        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            answer = await session.submit(
                "nuevo turno sintético", deltas.append, turn_timeout=2
            )
        self.assertEqual(answer, "respuesta sintética")
        self.assertEqual(deltas, ["respuesta ", "sintética"])

    async def test_nonempty_effective_tool_schemas_refuse_session(self) -> None:
        websocket = FakeWebSocket(
            schema_total=1,
            schema_sections=[
                {
                    "name": "terminal",
                    "tools": [
                        {"name": "run", "description": "synthetic private detail"}
                    ],
                }
            ],
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        with self.assertRaisesRegex(
            chat.ZaurChatError, "effective tool schemas"
        ) as raised:
            async with chat.open_live_session(
                env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                attach_fn=lambda _timeout: attach_info(),
                connect_fn=connect,
            ):
                self.fail("effective tool schemas must block the client")
        self.assertIn('"name":"terminal"', str(raised.exception))
        self.assertIn('"name":"run"', str(raised.exception))
        self.assertNotIn("synthetic private detail", str(raised.exception))
        self.assertIn("tools.show", [frame["method"] for frame in websocket.sent])
        self.assertNotIn("prompt.submit", [frame["method"] for frame in websocket.sent])

    async def test_boolean_tool_schema_count_is_not_accepted_as_zero(self) -> None:
        websocket = FakeWebSocket(schema_total=False, schema_sections=[])

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        with self.assertRaisesRegex(chat.ZaurChatError, "effective tool schemas"):
            async with chat.open_live_session(
                env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                attach_fn=lambda _timeout: attach_info(),
                connect_fn=connect,
            ):
                self.fail("boolean count must not compare equal to integer zero")
        self.assertNotIn("prompt.submit", [frame["method"] for frame in websocket.sent])

    async def test_operator_calculator_profile_requires_exact_session_and_schema(
        self,
    ) -> None:
        websocket = FakeWebSocket(
            schema_total=1,
            schema_sections=[
                {
                    "name": "zaur-test-calculator",
                    "tools": [
                        {
                            "name": "zaur_test_add",
                            "description": "Add two bounded integers (ZAUR test profile only).",
                        }
                    ],
                }
            ],
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={
                **LOCAL_ENV,
                "ZAUR_LIVE_OLLAMA": "1",
                "ZAUR_TEST_TOOL_PROFILE": "calculator",
            },
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            self.assertEqual(session.runtime_session_id, websocket.session_id)
        self.assertIn("tools.show", [frame["method"] for frame in websocket.sent])

    async def test_resumed_calculator_profile_accepts_exact_live_tool_inventory(
        self,
    ) -> None:
        websocket = FakeWebSocket(
            tools={"zaur-test-calculator": ["zaur_test_add"]},
            schema_total=1,
            schema_sections=[
                {
                    "name": "zaur-test-calculator",
                    "tools": [
                        {
                            "name": "zaur_test_add",
                            "description": "Add two bounded integers (ZAUR test profile only).",
                        }
                    ],
                }
            ],
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={
                **LOCAL_ENV,
                "ZAUR_LIVE_OLLAMA": "1",
                "ZAUR_TEST_TOOL_PROFILE": "calculator",
            },
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
            resume_session_key="persistent-session-key",
        ) as session:
            self.assertEqual(session.runtime_session_id, websocket.session_id)
        self.assertIn("session.resume", [frame["method"] for frame in websocket.sent])

    async def test_sqlite_approved_profile_accepts_only_memory_schema(self) -> None:
        websocket = FakeWebSocket(
            schema_total=1,
            schema_sections=[
                {
                    "name": "memory",
                    "tools": [
                        {
                            "name": "memory",
                            "description": chat.TEST_MEMORY_TOOL_DESCRIPTION,
                        }
                    ],
                }
            ],
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={
                **LOCAL_ENV,
                "ZAUR_LIVE_OLLAMA": "1",
                "ZAUR_TEST_MEMORY_PROFILE": "sqlite-approved",
            },
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            self.assertEqual(session.runtime_session_id, websocket.session_id)
        self.assertIn("tools.show", [frame["method"] for frame in websocket.sent])

    def test_memory_tool_inventory_is_empty_without_approved_profile(self) -> None:
        self.assertEqual(
            chat._expected_test_tool_policy(
                {"ZAUR_TEST_MEMORY_PROFILE": "sqlite-readonly"}
            ),
            {"total": 0, "sections": []},
        )
        with self.assertRaisesRegex(chat.ZaurChatError, "not an authorized"):
            chat._expected_test_tool_policy(
                {"ZAUR_TEST_MEMORY_PROFILE": "sqlite-admin"}
            )
        with self.assertRaisesRegex(chat.ZaurChatError, "cannot be combined"):
            chat._expected_test_tool_policy(
                {
                    "ZAUR_TEST_TOOL_PROFILE": "calculator",
                    "ZAUR_TEST_MEMORY_PROFILE": "sqlite-approved",
                }
            )

    async def test_calculator_profile_rejects_mismatched_or_extra_tools(self) -> None:
        valid = {
            "total": 1,
            "sections": [
                {
                    "name": "zaur-test-calculator",
                    "tools": [
                        {
                            "name": "zaur_test_add",
                            "description": "Add two bounded integers (ZAUR test profile only).",
                        }
                    ],
                }
            ],
        }
        invalid_schemas = [
            {**valid, "total": 2},
            {**valid, "total": True},
            {
                "total": 1,
                "sections": [{"name": "other", "tools": valid["sections"][0]["tools"]}],
            },
            {
                "total": 1,
                "sections": [
                    {
                        "name": "zaur-test-calculator",
                        "tools": [
                            {
                                "name": "zaur_test_add",
                                "description": "Altered description.",
                            }
                        ],
                    }
                ],
            },
            {
                "total": 2,
                "sections": [
                    *valid["sections"],
                    {"name": "terminal", "tools": [{"name": "run", "description": ""}]},
                ],
            },
            {**valid, "unexpected": True},
        ]
        for schema in invalid_schemas:
            websocket = FakeWebSocket(
                schema_total=schema["total"],
                schema_sections=schema["sections"],
            )
            if "unexpected" in schema:
                # The fake server cannot currently add top-level fields; exercise the
                # same strict equality through its response mutation below.
                original_send = websocket.send

                async def send_with_extra(data: str, *, _send=original_send) -> None:
                    request = json.loads(data)
                    await _send(data)
                    if request["method"] == "tools.show":
                        reply = json.loads(websocket.incoming.pop())
                        reply["result"]["unexpected"] = True
                        websocket.incoming.appendleft(json.dumps(reply))

                websocket.send = send_with_extra  # type: ignore[method-assign]

            @asynccontextmanager
            async def connect(_attach: chat.AttachInfo):
                yield websocket

            with (
                self.subTest(schema=schema),
                self.assertRaisesRegex(chat.ZaurChatError, "effective tool schemas"),
            ):
                async with chat.open_live_session(
                    env={
                        **LOCAL_ENV,
                        "ZAUR_LIVE_OLLAMA": "1",
                        "ZAUR_TEST_TOOL_PROFILE": "calculator",
                    },
                    attach_fn=lambda _timeout: attach_info(),
                    connect_fn=connect,
                ):
                    self.fail("non-exact calculator schemas must be refused")
            self.assertNotIn(
                "prompt.submit", [frame["method"] for frame in websocket.sent]
            )

    async def test_calculator_profile_uses_tool_schemas_not_session_metadata(
        self,
    ) -> None:
        for inventory in (
            {"zaur-test-calculator": ["zaur_test_add", "zaur_test_other"]},
            {
                "zaur-test-calculator": ["zaur_test_add"],
                "terminal": ["run"],
            },
        ):
            websocket = FakeWebSocket(
                tools=inventory,
                schema_total=0,
                schema_sections=[],
            )

            @asynccontextmanager
            async def connect(_attach: chat.AttachInfo):
                yield websocket

            with (
                self.subTest(inventory=inventory),
                self.assertRaisesRegex(chat.ZaurChatError, "effective tool schemas"),
            ):
                async with chat.open_live_session(
                    env={
                        **LOCAL_ENV,
                        "ZAUR_LIVE_OLLAMA": "1",
                        "ZAUR_TEST_TOOL_PROFILE": "calculator",
                    },
                    attach_fn=lambda _timeout: attach_info(),
                    connect_fn=connect,
                ):
                    self.fail("the effective server schemas must be refused")
            self.assertNotIn(
                "prompt.submit", [frame["method"] for frame in websocket.sent]
            )

    async def test_unknown_operator_tool_profile_is_rejected_before_attach(
        self,
    ) -> None:
        attach_calls = 0

        def attach(_timeout: float) -> chat.AttachInfo:
            nonlocal attach_calls
            attach_calls += 1
            return attach_info()

        with self.assertRaisesRegex(chat.ZaurChatError, "not an authorized"):
            async with chat.open_live_session(
                env={
                    **LOCAL_ENV,
                    "ZAUR_LIVE_OLLAMA": "1",
                    "ZAUR_TEST_TOOL_PROFILE": "calculator-extra",
                },
                attach_fn=attach,
            ):
                self.fail("unknown operator profile must be refused before attach")
        self.assertEqual(attach_calls, 0)

    async def test_default_profile_rejects_calculator_inventory(self) -> None:
        websocket = FakeWebSocket(
            tools={"zaur-test-calculator": ["zaur_test_add"]},
            schema_total=1,
            schema_sections=[
                {
                    "name": "zaur-test-calculator",
                    "tools": [
                        {
                            "name": "zaur_test_add",
                            "description": "Add two bounded integers (ZAUR test profile only).",
                        }
                    ],
                }
            ],
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        with self.assertRaisesRegex(chat.ZaurChatError, "effective tool schemas"):
            async with chat.open_live_session(
                env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                attach_fn=lambda _timeout: attach_info(),
                connect_fn=connect,
            ):
                self.fail("ordinary profile must reject test tool inventory")
        self.assertNotIn("prompt.submit", [frame["method"] for frame in websocket.sent])

    async def test_resume_and_read_use_only_session_authority_methods(self) -> None:
        websocket = FakeWebSocket()

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
            resume_session_key="persistent-session-key",
        ) as session:
            history = await session.history()
            stats = await session.stats()
        self.assertEqual(history, {"count": 0, "messages": []})
        self.assertEqual(stats["model"], LOCAL_ENV["ZAUR_MODEL_NAME"])
        self.assertEqual(session.runtime_session_id, "runtime-session-id")
        self.assertEqual(session.session_key, "persistent-session-key")
        resume = next(
            frame for frame in websocket.sent if frame["method"] == "session.resume"
        )
        self.assertEqual(resume["params"], {"session_id": "persistent-session-key"})
        self.assertEqual(
            next(
                frame
                for frame in websocket.sent
                if frame["method"] == "session.history"
            )["params"]["session_id"],
            websocket.session_id,
        )
        self.assertEqual(
            next(
                frame for frame in websocket.sent if frame["method"] == "session.stats"
            )["params"]["session_id"],
            websocket.session_id,
        )
        self.assertEqual(
            next(frame for frame in websocket.sent if frame["method"] == "tools.show")[
                "params"
            ]["session_id"],
            websocket.session_id,
        )
        self.assertEqual(
            [frame["method"] for frame in websocket.sent].count("session.history"), 1
        )
        self.assertEqual(
            [frame["method"] for frame in websocket.sent].count("session.stats"), 2
        )

    async def test_resume_buffers_pre_reply_events_and_adopts_only_matching_runtime_session(
        self,
    ) -> None:
        websocket = FakeWebSocket(
            pre_resume_events=[
                {
                    "type": "message.delta",
                    "session_id": "runtime-session-id",
                    "admission_id": "older-admission",
                    "payload": {"text": "retained only for matching session"},
                },
                {
                    "type": "session.replay_gap",
                    "session_id": "foreign-runtime-session",
                    "payload": {},
                },
            ]
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
            resume_session_key="persistent-session-key",
        ) as session:
            buffered = list(session._rpc._events)
            self.assertEqual(
                [frame["params"]["session_id"] for frame in buffered],
                ["runtime-session-id"],
            )
            self.assertEqual(buffered[0]["params"]["type"], "message.delta")
        self.assertNotIn("foreign-runtime-session", repr(buffered))

    async def test_resume_replay_gap_fails_with_history_guidance(self) -> None:
        websocket = FakeWebSocket(
            pre_resume_events=[
                {
                    "type": "session.replay_gap",
                    "session_id": "runtime-session-id",
                    "payload": {},
                }
            ]
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        with self.assertRaisesRegex(
            chat.ReplayGapError, "review session history before retrying"
        ):
            async with chat.open_live_session(
                env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                attach_fn=lambda _timeout: attach_info(),
                connect_fn=connect,
                resume_session_key="persistent-session-key",
            ):
                self.fail("a relevant replay gap must block the resumed session")
        self.assertNotIn("tools.show", [frame["method"] for frame in websocket.sent])

    async def test_resume_refuses_running_and_unresolved_snapshot_work(self) -> None:
        for field, value in (
            ("running", True),
            ("pending", [{"admission_id": "pending-admission"}]),
            ("prompts", [{"type": "approval"}]),
            ("inflight", {"streaming": True}),
            ("pending_approval", {"id": "synthetic-approval"}),
            ("open_requests", [{"method": "approval"}]),
        ):
            websocket = FakeWebSocket(resume_snapshot_overrides={field: value})

            @asynccontextmanager
            async def connect(_attach: chat.AttachInfo):
                yield websocket

            with (
                self.subTest(field=field),
                self.assertRaisesRegex(
                    chat.ZaurChatError, "unresolved work or approval"
                ),
            ):
                async with chat.open_live_session(
                    env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                    attach_fn=lambda _timeout: attach_info(),
                    connect_fn=connect,
                    resume_session_key="persistent-session-key",
                ):
                    self.fail("a resumed session with unresolved work must be refused")
            self.assertNotIn(
                "tools.show", [frame["method"] for frame in websocket.sent]
            )

    async def test_resume_accepts_idle_snapshot_with_nonempty_transcript(self) -> None:
        transcript = [
            {"role": "user", "content": "sintético: recuerda el código"},
            {"role": "assistant", "content": "código de prueba 47"},
        ]
        websocket = FakeWebSocket(
            resume_snapshot_overrides={
                "messages": transcript,
                "message_count": len(transcript),
            }
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
            resume_session_key="persistent-session-key",
        ) as session:
            self.assertEqual(session.runtime_session_id, "runtime-session-id")
            self.assertEqual(session.session_key, "persistent-session-key")
        self.assertIn("tools.show", [frame["method"] for frame in websocket.sent])

    async def test_task_cancellation_requests_canonical_admission_cancel(self) -> None:
        websocket = FakeWebSocket(complete_on_submit=False)

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            task = asyncio.create_task(
                session.submit("synthetic cancellation", turn_timeout=10)
            )
            for _ in range(20):
                if any(frame["method"] == "prompt.submit" for frame in websocket.sent):
                    break
                await asyncio.sleep(0.005)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertIn("prompt.cancel", [frame["method"] for frame in websocket.sent])

    async def test_cancellation_during_submit_recovers_and_cancels_same_admission(
        self,
    ) -> None:
        websocket = FakeWebSocket(complete_on_submit=False)
        first_submit_sent = asyncio.Event()
        release_first_submit = asyncio.Event()
        original_send = websocket.send
        submit_count = 0

        async def hold_first_submit(data: str) -> None:
            nonlocal submit_count
            request = json.loads(data)
            if request["method"] == "prompt.submit":
                submit_count += 1
                if submit_count == 1:
                    # The gateway has accepted the request and queued its receipt,
                    # but the client's send await remains pending until cancellation.
                    await original_send(data)
                    first_submit_sent.set()
                    await release_first_submit.wait()
                    return
            await original_send(data)

        websocket.send = hold_first_submit  # type: ignore[method-assign]

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            task = asyncio.create_task(session.submit("synthetic submit race"))
            await asyncio.wait_for(first_submit_sent.wait(), timeout=1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        submits = [
            frame for frame in websocket.sent if frame["method"] == "prompt.submit"
        ]
        self.assertEqual(len(submits), 2)
        self.assertEqual(
            submits[0]["params"]["input_id"], submits[1]["params"]["input_id"]
        )
        self.assertEqual(submits[0]["params"]["text"], submits[1]["params"]["text"])
        cancel = next(
            frame for frame in websocket.sent if frame["method"] == "prompt.cancel"
        )
        self.assertEqual(cancel["params"]["admission_id"], "synthetic-admission")

    async def test_cancel_cleanup_timeout_cancels_child_and_leaves_no_task(
        self,
    ) -> None:
        websocket = FakeWebSocket(complete_on_submit=False)
        cleanup_started = asyncio.Event()
        cleanup_finished = asyncio.Event()

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        with mock.patch.object(chat, "CANCEL_CLEANUP_TIMEOUT_SECONDS", 0.01):
            async with chat.open_live_session(
                env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                attach_fn=lambda _timeout: attach_info(),
                connect_fn=connect,
            ) as session:

                async def blocked_cancel(_admission_id: str) -> bool:
                    cleanup_started.set()
                    try:
                        await asyncio.Event().wait()
                    finally:
                        cleanup_finished.set()

                session._cancel_admission = blocked_cancel  # type: ignore[method-assign]
                task = asyncio.create_task(session.submit("synthetic bounded cleanup"))
                for _ in range(100):
                    if any(
                        frame["method"] == "prompt.submit" for frame in websocket.sent
                    ):
                        break
                    await asyncio.sleep(0.005)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                self.assertTrue(cleanup_started.is_set())
                self.assertTrue(cleanup_finished.is_set())
                await asyncio.sleep(0)
                current = asyncio.current_task()
                self.assertFalse(
                    [
                        pending
                        for pending in asyncio.all_tasks()
                        if pending is not current and not pending.done()
                    ]
                )

    async def test_turn_failure_is_sanitized_and_prompt_is_not_in_error(self) -> None:
        websocket = FakeWebSocket()

        async def failing_send(data: str) -> None:
            request = json.loads(data)
            websocket.sent.append(request)
            if request["method"] == "runtime.describe":
                websocket._reply(
                    request,
                    {"session_create": {"parameters": ["request_id", "source"]}},
                )
            elif request["method"] == "ping":
                websocket._reply(request, {"pong": True})
            elif request["method"] == "session.create":
                websocket._reply(
                    request,
                    {
                        "session_id": websocket.session_id,
                        "stored_session_id": websocket.stored_session_id,
                        "info": {
                            "model": "qwen3.5:4b",
                            "provider": "custom",
                            "yolo": False,
                            "approval_mode": "manual",
                            "tools": {},
                            "mcp_servers": [],
                        },
                    },
                )
            elif request["method"] == "tools.show":
                websocket._reply(request, {"total": 0, "sections": []})
            elif request["method"] == "session.stats":
                websocket._reply(
                    request,
                    {
                        "model": "qwen3.5:4b",
                        "provider": "custom",
                        "fallback_model": None,
                    },
                )
            elif request["method"] == "prompt.submit":
                websocket.incoming.append(
                    websocket._frame(
                        {
                            "jsonrpc": "2.0",
                            "method": "event",
                            "params": {
                                "type": "message.complete",
                                "session_id": websocket.session_id,
                                "admission_id": "synthetic-admission",
                                "payload": {
                                    "status": "error",
                                    "error": "private detail",
                                },
                            },
                        }
                    )
                )
                websocket._reply(request, {"admission_id": "synthetic-admission"})

        websocket.send = failing_send  # type: ignore[method-assign]
        private_prompt_fixture = "synthetic-private-prompt"

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        async with chat.open_live_session(
            env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
            attach_fn=lambda _timeout: attach_info(),
            connect_fn=connect,
        ) as session:
            with self.assertRaises(chat.ZaurChatError) as raised:
                await session.submit(private_prompt_fixture, turn_timeout=2)
        self.assertNotIn(private_prompt_fixture, str(raised.exception))
        self.assertNotIn("private detail", str(raised.exception))

    async def test_runtime_session_rejects_enabled_tools_before_prompt(self) -> None:
        websocket = FakeWebSocket(
            tools={"terminal": ["run"]},
            schema_total=1,
            schema_sections=[
                {"name": "terminal", "tools": [{"name": "run", "description": ""}]}
            ],
        )

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        with self.assertRaisesRegex(chat.ZaurChatError, "effective tool schemas"):
            async with chat.open_live_session(
                env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                attach_fn=lambda _timeout: attach_info(),
                connect_fn=connect,
            ):
                self.fail("effective tool exposure must be refused")
        self.assertNotIn("prompt.submit", [frame["method"] for frame in websocket.sent])

    async def test_runtime_session_rejects_yolo_or_mcp_before_prompt(self) -> None:
        for kwargs in ({"yolo": True}, {"mcp_servers": ["unexpected"]}):
            websocket = FakeWebSocket(**kwargs)

            @asynccontextmanager
            async def connect(_attach: chat.AttachInfo):
                yield websocket

            with (
                self.subTest(kwargs=kwargs),
                self.assertRaisesRegex(chat.ZaurChatError, "locked-v1 policy"),
            ):
                async with chat.open_live_session(
                    env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                    attach_fn=lambda _timeout: attach_info(),
                    connect_fn=connect,
                ):
                    self.fail("unsafe yolo or MCP state must be refused")
            self.assertNotIn(
                "prompt.submit", [frame["method"] for frame in websocket.sent]
            )

    async def test_runtime_session_rejects_nonempty_fallback_before_prompt(
        self,
    ) -> None:
        websocket = FakeWebSocket(fallback_model="remote/model")

        @asynccontextmanager
        async def connect(_attach: chat.AttachInfo):
            yield websocket

        with self.assertRaisesRegex(
            chat.ZaurChatError, "fallback model before inference"
        ):
            async with chat.open_live_session(
                env={**LOCAL_ENV, "ZAUR_LIVE_OLLAMA": "1"},
                attach_fn=lambda _timeout: attach_info(),
                connect_fn=connect,
            ):
                self.fail("nonempty fallback must be refused")
        self.assertNotIn("prompt.submit", [frame["method"] for frame in websocket.sent])


if __name__ == "__main__":
    unittest.main()

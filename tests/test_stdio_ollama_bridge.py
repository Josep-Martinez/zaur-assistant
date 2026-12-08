"""Synthetic contract tests for the Docker stdio Ollama transport prototype."""

from __future__ import annotations

import base64
from io import BytesIO
import json
import os
from pathlib import Path
import signal
import tempfile
import threading
import unittest
from unittest.mock import patch

from scripts.macos import stdio_ollama_bridge as bridge

TEST_MODEL = "synthetic-model:1"


def _chat_body(**overrides: object) -> bytes:
    payload: dict[str, object] = {
        "model": TEST_MODEL,
        "messages": [{"role": "user", "content": "sintético"}],
        "stream": True,
    }
    payload.update(overrides)
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


class _FakeResponse:
    def __init__(self, status: int, content_type: str, chunks: list[bytes]) -> None:
        self.status = status
        self.headers = {"Content-Type": content_type}
        self._chunks = iter(chunks)

    def getheader(self, name: str, default: str = "") -> str:
        return self.headers.get(name, default)

    def read1(self, _size: int) -> bytes:
        return next(self._chunks, b"")

    def read(self, size: int = -1) -> bytes:
        value = next(self._chunks, b"")
        return value[:size] if size >= 0 else value


class _FakeConnection:
    def __init__(self, response: _FakeResponse) -> None:
        self.response = response
        self.request_call: tuple[object, ...] | None = None
        self.closed = False

    def request(self, *args: object, **kwargs: object) -> None:
        self.request_call = (*args, kwargs)

    def getresponse(self) -> _FakeResponse:
        return self.response

    def close(self) -> None:
        self.closed = True


class _CancellationRaceResponse(_FakeResponse):
    def __init__(self, closed: threading.Event) -> None:
        super().__init__(200, "text/event-stream", [])
        self.closed_event = closed

    def read1(self, _size: int) -> bytes:
        if not self.closed_event.wait(1):
            raise AssertionError("cancel did not close the upstream connection")
        # Reproduces Python 3.15 http.client's close/read1 teardown race.
        raise AttributeError("'NoneType' object has no attribute 'close'")


class _CancellationRaceConnection(_FakeConnection):
    def __init__(self) -> None:
        self.closed_event = threading.Event()
        super().__init__(_CancellationRaceResponse(self.closed_event))

    def close(self) -> None:
        self.closed = True
        self.closed_event.set()


class _FakeProcess:
    def __init__(self) -> None:
        self.stdin = BytesIO()
        self.stdout = BytesIO()
        self.stderr = BytesIO()
        self.returncode: int | None = None
        self.terminate_calls = 0
        self.kill_calls = 0
        self.wait_calls: list[float] = []
        self.timeouts = 0

    def poll(self) -> int | None:
        return self.returncode

    def wait(self, timeout: float) -> int:
        self.wait_calls.append(timeout)
        if self.timeouts:
            self.timeouts -= 1
            raise bridge.subprocess.TimeoutExpired("docker exec", timeout)
        self.returncode = 0
        return 0

    def terminate(self) -> None:
        self.terminate_calls += 1

    def kill(self) -> None:
        self.kill_calls += 1


class _ChunkedReader(BytesIO):
    def read(self, size: int = -1) -> bytes:
        return super().read(min(size, 2) if size >= 0 else size)


class StdioOllamaBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.model_env = patch.dict(
            "os.environ",
            {"ZAUR_MODEL_NAME": TEST_MODEL, "ZAUR_MODEL_CONTEXT": "65536"},
        )
        cls.model_env.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.model_env.stop()

    def _broker(self) -> bridge.HostBroker:
        broker = bridge.HostBroker.__new__(bridge.HostBroker)
        broker.stdin = BytesIO()
        broker.write_lock = threading.Lock()
        broker.inflight_lock = threading.Lock()
        broker.inflight = {}
        broker.model_name = TEST_MODEL
        return broker

    def test_frame_round_trip_with_partial_pipe_reads(self) -> None:
        source = BytesIO()
        frame = {"type": "request", "id": "a" * 32, "body": "á"}
        bridge.write_frame(source, frame)
        source.seek(0)
        self.assertEqual(bridge.read_frame(_ChunkedReader(source.getvalue())), frame)

    def test_frame_clean_eof_and_invalid_inputs(self) -> None:
        self.assertIsNone(bridge.read_frame(BytesIO(b"")))
        with self.assertRaises(bridge.ProtocolError):
            bridge.read_frame(BytesIO((bridge.MAX_FRAME_BYTES + 1).to_bytes(4, "big")))
        with self.assertRaises(bridge.ProtocolError):
            bridge.read_frame(BytesIO(b"\x00\x00\x00\x0f{" + b'"type":"x"'))
        duplicate = b'{"model":"synthetic-model:1","model":"other"}'
        framed = len(duplicate).to_bytes(4, "big") + duplicate
        with self.assertRaises(bridge.ProtocolError):
            bridge.read_frame(BytesIO(framed))

    def test_policy_rejection_log_uses_safe_field_names_not_values(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            body = json.dumps(
                {"model": TEST_MODEL, "messages": [], "unapproved": "synthetic-secret"}
            ).encode()
            with patch.dict(os.environ, {"HERMES_HOME": temporary}):
                bridge._record_container_rejection(
                    bridge.ProtocolError("unsupported chat field"), body
                )
            log = Path(temporary) / "logs" / "zaur-inference-policy.log"
            content = log.read_text(encoding="ascii")
            self.assertIn("reason=unsupported_field", content)
            self.assertIn("fields=messages,model,unapproved", content)
            self.assertNotIn("synthetic-secret", content)

    def test_partial_frame_header_and_payload_have_deadlines(self) -> None:
        partial_frames = (
            b"\x00",  # only the first byte of a length header
            (12).to_bytes(4, "big") + b"{",  # header followed by partial JSON
        )
        for partial in partial_frames:
            read_fd, write_fd = os.pipe()
            reader = os.fdopen(read_fd, "rb", buffering=0)
            try:
                os.write(write_fd, partial)
                with self.assertRaisesRegex(
                    bridge.ProtocolError, "frame read deadline exceeded"
                ):
                    bridge.read_frame(reader, partial_timeout=0.02)
            finally:
                reader.close()
                os.close(write_fd)

        with self.assertRaisesRegex(bridge.ProtocolError, "selectable pipe"):
            bridge.read_frame(BytesIO(b"\x00\x00\x00\x02{}"), partial_timeout=1)

    def test_tool_call_fields_and_completion_are_rejected_in_json(self) -> None:
        with self.assertRaises(bridge.ProtocolError):
            bridge.validate_chat_body(_chat_body(tools=[]))
        base_choice = {
            "index": 0,
            "message": {"role": "assistant", "content": "synthetic"},
            "finish_reason": "stop",
        }
        invalid_choices = (
            {
                **base_choice,
                "message": {**base_choice["message"], "tool_calls": []},
            },
            {
                **base_choice,
                "message": {**base_choice["message"], "function_call": {}},
            },
            {**base_choice, "finish_reason": "tool_calls"},
        )
        for choice in invalid_choices:
            with self.subTest(choice=choice):
                payload = {"model": TEST_MODEL, "choices": [choice]}
                with self.assertRaises(bridge.ProtocolError):
                    bridge.validate_nonstream_response(
                        json.dumps(payload).encode(), model_name=TEST_MODEL
                    )

    def test_tool_call_fields_and_completion_are_rejected_in_sse(self) -> None:
        invalid_events = (
            {
                "model": TEST_MODEL,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": "synthetic", "tool_calls": []},
                    }
                ],
            },
            {
                "model": TEST_MODEL,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"function_call": {}},
                    }
                ],
            },
            {
                "model": TEST_MODEL,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": "synthetic"},
                        "finish_reason": "tool_calls",
                    }
                ],
            },
        )
        for payload in invalid_events:
            with self.subTest(payload=payload):
                validator = bridge.SSEValidator(model_name=TEST_MODEL)
                event = f"data: {json.dumps(payload)}\n\n".encode()
                with self.assertRaises(bridge.ProtocolError):
                    validator.feed(event)

    def test_model_must_come_from_central_runtime_environment(self) -> None:
        self.assertEqual(
            bridge.configured_model({"ZAUR_MODEL_NAME": TEST_MODEL}), TEST_MODEL
        )
        for env in ({}, {"ZAUR_MODEL_NAME": ""}, {"ZAUR_MODEL_NAME": "qwen-cloud"}):
            with self.subTest(env=env):
                with self.assertRaises(bridge.ProtocolError):
                    bridge.configured_model(env)
        with patch.dict("os.environ", {}, clear=True):
            with patch.object(bridge.subprocess, "Popen") as launch:
                self.assertEqual(bridge.run_broker("a" * 64), 64)
                launch.assert_not_called()

    def test_broker_signal_closes_stdio_then_waits_before_terminating_exec(
        self,
    ) -> None:
        real_popen = bridge.subprocess.Popen
        children = []
        handlers: dict[int, object] = {}

        def fake_docker_exec(_argv: list[str], **_kwargs: object) -> object:
            child = real_popen(
                [
                    bridge.sys.executable,
                    "-c",
                    "import sys; sys.stdin.buffer.read()",
                ],
                stdin=bridge.subprocess.PIPE,
                stdout=bridge.subprocess.PIPE,
                stderr=bridge.subprocess.PIPE,
                close_fds=True,
            )
            children.append(child)
            return child

        def install_handler(signum: int, handler: object) -> object:
            previous = handlers.get(signum)
            handlers[signum] = handler
            return previous

        def cancel_broker(_self: bridge.HostBroker) -> int:
            handler = handlers[signal.SIGTERM]
            handler(signal.SIGTERM, None)  # type: ignore[operator]
            self.fail("SIGTERM handler should exit the run loop")

        with patch.object(bridge.subprocess, "Popen", side_effect=fake_docker_exec):
            with patch.object(bridge.signal, "signal", side_effect=install_handler):
                with patch.object(bridge.HostBroker, "run", cancel_broker):
                    result = bridge.run_broker("a" * 64)
        self.assertEqual(result, 0)
        self.assertEqual(len(children), 1)
        process = children[0]
        self.assertEqual(process.returncode, 0)
        self.assertTrue(process.stdin.closed)
        self.assertTrue(process.stdout.closed)
        self.assertTrue(process.stderr.closed)

    def test_broker_signal_uses_bounded_terminate_then_kill_fallback(self) -> None:
        process = _FakeProcess()
        process.timeouts = 2
        handlers: dict[int, object] = {}

        def install_handler(signum: int, handler: object) -> object:
            previous = handlers.get(signum)
            handlers[signum] = handler
            return previous

        def cancel_broker(_self: bridge.HostBroker) -> int:
            handlers[signal.SIGTERM](signal.SIGTERM, None)  # type: ignore[operator]
            self.fail("SIGTERM handler should exit the run loop")

        with patch.object(bridge.subprocess, "Popen", return_value=process):
            with patch.object(bridge.signal, "signal", side_effect=install_handler):
                with patch.object(bridge.HostBroker, "run", cancel_broker):
                    result = bridge.run_broker("b" * 64)
        self.assertEqual(result, 0)
        self.assertTrue(process.stdin.closed)
        self.assertEqual(process.wait_calls, [5, 2, 2])
        self.assertEqual(process.terminate_calls, 1)
        self.assertEqual(process.kill_calls, 1)

    def test_signal_between_spawn_and_handshake_still_reaps_fake_exec(self) -> None:
        real_popen = bridge.subprocess.Popen
        children = []
        handlers: dict[int, object] = {}

        def install_handler(signum: int, handler: object) -> object:
            previous = handlers.get(signum)
            handlers[signum] = handler
            return previous

        def fake_docker_exec(_argv: list[str], **_kwargs: object) -> object:
            child = real_popen(
                [bridge.sys.executable, "-c", "import sys; sys.stdin.buffer.read()"],
                stdin=bridge.subprocess.PIPE,
                stdout=bridge.subprocess.PIPE,
                stderr=bridge.subprocess.PIPE,
                close_fds=True,
            )
            children.append(child)
            handlers[signal.SIGTERM](signal.SIGTERM, None)  # type: ignore[operator]
            return child

        with patch.object(bridge.subprocess, "Popen", side_effect=fake_docker_exec):
            with patch.object(bridge.signal, "signal", side_effect=install_handler):
                result = bridge.run_broker("c" * 64)
        self.assertEqual(result, 0)
        self.assertEqual(len(children), 1)
        self.assertEqual(children[0].returncode, 0)
        self.assertTrue(children[0].stdin.closed)
        self.assertTrue(children[0].stdout.closed)
        self.assertTrue(children[0].stderr.closed)

    def test_valid_local_streaming_chat_is_accepted(self) -> None:
        parsed = bridge.validate_chat_body(_chat_body(temperature=0.2, max_tokens=50))
        self.assertEqual(parsed["model"], "synthetic-model:1")
        self.assertIs(parsed["stream"], True)
        self.assertEqual(
            bridge.validate_chat_body(
                _chat_body(stream_options={"include_usage": True})
            )["stream_options"],
            {"include_usage": True},
        )
        self.assertEqual(
            bridge.validate_chat_body(_chat_body(options={"num_ctx": 65536}))[
                "options"
            ],
            {"num_ctx": 65536},
        )

    def test_only_reasoning_effort_none_is_accepted(self) -> None:
        self.assertEqual(
            bridge.validate_chat_body(_chat_body(reasoning_effort="none"))[
                "reasoning_effort"
            ],
            "none",
        )
        with self.assertRaises(bridge.ProtocolError):
            bridge.validate_chat_body(_chat_body(reasoning_effort="high"))

    def test_cloud_model_url_and_admin_fields_are_rejected(self) -> None:
        for body in (
            _chat_body(model="qwen3.5:4b-cloud"),
            _chat_body(base_url="https://example.invalid/v1"),
            _chat_body(api_key="synthetic-not-a-secret"),
            _chat_body(model_url="http://127.0.0.1:11434/api/pull"),
        ):
            with self.subTest(body=body):
                with self.assertRaises(bridge.ProtocolError):
                    bridge.validate_chat_body(body)

    def test_invalid_messages_and_parameters_are_rejected(self) -> None:
        invalid = (
            _chat_body(messages=[]),
            _chat_body(messages=[{"role": "tool", "content": "x"}]),
            _chat_body(messages=[{"role": "user", "content": ["image"]}]),
            _chat_body(stream=1),
            _chat_body(temperature=True),
            _chat_body(top_p=2.0),
            _chat_body(max_tokens=0),
            _chat_body(response_format={"type": "json_schema"}),
            _chat_body(stream_options={"include_usage": 1}),
            _chat_body(stream_options={"include_usage": True}, stream=False),
            _chat_body(stream_options={"include_usage": True, "unknown": False}),
            _chat_body(options={"num_ctx": 8192}),
            _chat_body(options={"num_ctx": 65536, "temperature": 0.1}),
            _chat_body(options={"num_ctx": True}),
        )
        for body in invalid:
            with self.subTest(body=body):
                with self.assertRaises(bridge.ProtocolError):
                    bridge.validate_chat_body(body)

    def test_size_and_json_limits_are_enforced(self) -> None:
        with self.assertRaises(bridge.ProtocolError):
            bridge.validate_chat_body(b" " * (bridge.MAX_BODY_BYTES + 1))
        with self.assertRaises(bridge.ProtocolError):
            bridge.validate_chat_body(b'{"model":NaN}')

    def test_upstream_json_response_is_validated(self) -> None:
        valid = {
            "model": TEST_MODEL,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": "sintético"},
                }
            ],
        }
        bridge.validate_nonstream_response(
            json.dumps(valid).encode(), model_name=TEST_MODEL
        )
        for invalid in (
            {**valid, "model": "other"},
            {key: value for key, value in valid.items() if key != "model"},
            {"model": TEST_MODEL, "choices": []},
            {
                "model": TEST_MODEL,
                "choices": [
                    {"index": 0, "message": {"role": "assistant", "content": 7}}
                ],
            },
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(bridge.ProtocolError):
                    bridge.validate_nonstream_response(
                        json.dumps(invalid).encode(), model_name=TEST_MODEL
                    )

    def test_sse_stream_validation_rejects_bad_or_incomplete_events(self) -> None:
        valid_event = b'data: {"model":"synthetic-model:1","choices":[{"index":0,"delta":{"content":"ok"}}]}\n\n'
        validator = bridge.SSEValidator(model_name=TEST_MODEL)
        accepted = []
        for chunk in (valid_event[:17], valid_event[17:], b"data: [DONE]\n\n"):
            accepted.extend(validator.feed(chunk))
        validator.finish()
        self.assertEqual(len(accepted), 2)

        invalid = bridge.SSEValidator(model_name=TEST_MODEL)
        with self.assertRaises(bridge.ProtocolError):
            invalid.feed(b'data: {"model":"other","choices":[]}\n\n')
        incomplete = bridge.SSEValidator(model_name=TEST_MODEL)
        incomplete.feed(valid_event)
        with self.assertRaises(bridge.ProtocolError):
            incomplete.finish()
        after_done = bridge.SSEValidator(model_name=TEST_MODEL)
        after_done.feed(b"data: [DONE]\n\n")
        with self.assertRaises(bridge.ProtocolError):
            after_done.feed(valid_event)

        usage_event = (
            b'data: {"model":"synthetic-model:1","choices":[],"usage":'
            b'{"prompt_tokens":3,"completion_tokens":2,"total_tokens":5}}\n\n'
        )
        usage = bridge.SSEValidator(model_name=TEST_MODEL)
        self.assertEqual(usage.feed(usage_event), [usage_event])
        usage.feed(b"data: [DONE]\n\n")
        usage.finish()

        for invalid_usage in (
            {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 6},
            {"prompt_tokens": 3, "completion_tokens": 2},
            {
                "prompt_tokens": 3,
                "completion_tokens": True,
                "total_tokens": 4,
            },
        ):
            bad_usage = bridge.SSEValidator(model_name=TEST_MODEL)
            event = json.dumps(
                {
                    "model": TEST_MODEL,
                    "choices": [],
                    "usage": invalid_usage,
                }
            ).encode()
            with self.subTest(invalid_usage=invalid_usage):
                with self.assertRaises(bridge.ProtocolError):
                    bad_usage.feed(b"data: " + event + b"\n\n")

    def test_request_deadline_is_applied_to_http_connection(self) -> None:
        connection = bridge.http.client.HTTPConnection("127.0.0.1", 11434)
        bridge._apply_request_deadline(connection, bridge.time.monotonic() + 2.0)
        self.assertGreater(connection.timeout, 0)
        with self.assertRaisesRegex(TimeoutError, "deadline exceeded"):
            bridge._apply_request_deadline(connection, bridge.time.monotonic() - 1.0)

    def test_request_frame_allows_only_fixed_inference_route(self) -> None:
        request = {
            "type": "request",
            "id": "b" * 32,
            "method": "POST",
            "path": bridge.UPSTREAM_PATH,
            "body": _chat_body().decode(),
        }
        self.assertEqual(
            bridge.validate_request_frame(request, model_name=TEST_MODEL)[0], "b" * 32
        )
        for changed in (
            {**request, "method": "GET"},
            {**request, "path": "http://127.0.0.1:11434/api/pull"},
            {**request, "path": "/api/delete"},
            {**request, "id": "not-a-uuid"},
            {**request, "url": "http://127.0.0.1:11434/api/pull"},
        ):
            with self.subTest(changed=changed):
                with self.assertRaises(bridge.ProtocolError):
                    bridge.validate_request_frame(changed, model_name=TEST_MODEL)

    def test_response_frame_rejects_unexpected_fields(self) -> None:
        bridge.validate_response_frame(
            {
                "type": "response_start",
                "id": "9" * 32,
                "status": 200,
                "content_type": "application/json",
            }
        )
        with self.assertRaises(bridge.ProtocolError):
            bridge.validate_response_frame(
                {
                    "type": "response_start",
                    "id": "9" * 32,
                    "status": 200,
                    "content_type": "application/json",
                    "url": "https://example.invalid",
                }
            )

    def test_docker_exec_argv_has_fixed_command_and_unprivileged_user(self) -> None:
        container_id = "a" * 64
        argv = bridge._fixed_docker_argv(container_id)
        self.assertEqual(
            argv,
            [
                "docker",
                "exec",
                "--interactive",
                "--user",
                "10001:10001",
                container_id,
                "python3",
                bridge.CONTAINER_BRIDGE_PATH,
                "bridge",
            ],
        )
        with self.assertRaises(bridge.ProtocolError):
            bridge._fixed_docker_argv("--privileged")

    def test_upstream_is_fixed_and_not_taken_from_request(self) -> None:
        frame = {
            "type": "request",
            "id": "c" * 32,
            "method": "POST",
            "path": bridge.UPSTREAM_PATH,
            "body": _chat_body().decode(),
        }
        bridge.validate_request_frame(frame, model_name=TEST_MODEL)
        self.assertEqual(bridge.UPSTREAM_HOST, "127.0.0.1")
        self.assertEqual(bridge.UPSTREAM_PORT, 11434)
        self.assertEqual(bridge.UPSTREAM_PATH, "/v1/chat/completions")
        self.assertNotIn("url", frame)

    def test_broker_forwards_non_streaming_json_to_fixed_route(self) -> None:
        response_body = b'{"model":"synthetic-model:1","choices":[{"index":0,"message":{"role":"assistant","content":"synthetic"}}]}'
        connection = _FakeConnection(
            _FakeResponse(200, "application/json", [response_body])
        )
        broker = self._broker()
        request = _chat_body(stream=False)
        job = bridge._Inflight(connection)  # type: ignore[arg-type]
        broker._proxy_request("d" * 32, request, job)

        broker.stdin.seek(0)
        frames = []
        while frame := bridge.read_frame(broker.stdin):
            frames.append(frame)
        self.assertEqual(
            [frame["type"] for frame in frames],
            ["response_start", "response_chunk", "response_end"],
        )
        self.assertEqual(frames[0]["content_type"], "application/json")
        self.assertEqual(base64.b64decode(frames[1]["data"]), response_body)
        self.assertEqual(connection.request_call[0:2], ("POST", bridge.UPSTREAM_PATH))
        self.assertTrue(connection.closed)

    def test_broker_forwards_streaming_sse_chunks(self) -> None:
        chunks = [
            b'data: {"model":"synthetic-model:1","choices":[{"index":0,"delta":{"content":"token-1"}}]}\n\n',
            b"data: [DONE]\n\n",
        ]
        connection = _FakeConnection(
            _FakeResponse(200, "text/event-stream; charset=utf-8", chunks)
        )
        broker = self._broker()
        job = bridge._Inflight(connection)  # type: ignore[arg-type]
        broker._proxy_request("e" * 32, _chat_body(stream=True), job)
        broker.stdin.seek(0)
        frames = []
        while frame := bridge.read_frame(broker.stdin):
            frames.append(frame)
        self.assertEqual(frames[0]["content_type"], "text/event-stream")
        returned = b"".join(
            base64.b64decode(frame["data"])
            for frame in frames
            if frame["type"] == "response_chunk"
        )
        self.assertEqual(returned, b"".join(chunks))

    def test_cancel_suppresses_only_httpclient_close_read_race(self) -> None:
        connection = _CancellationRaceConnection()
        broker = self._broker()
        request_id = "7" * 32
        job = bridge._Inflight(connection)  # type: ignore[arg-type]
        broker.inflight[request_id] = job
        failures: list[BaseException] = []

        def run_proxy() -> None:
            try:
                broker._proxy_request(request_id, _chat_body(stream=True), job)
            except BaseException as error:  # capture worker-thread failures explicitly
                failures.append(error)

        worker = threading.Thread(target=run_proxy, daemon=True)
        worker.start()
        deadline = bridge.time.monotonic() + 1
        while not connection.request_call and bridge.time.monotonic() < deadline:
            bridge.time.sleep(0.005)
        self.assertIsNotNone(connection.request_call)
        bridge.HostBroker._cancel(broker, {"type": "cancel", "id": request_id})
        worker.join(timeout=1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(failures, [])
        self.assertTrue(connection.closed)

    def test_cancel_handling_does_not_mask_upstream_protocol_errors(self) -> None:
        malformed = b'data: {"model":"other","choices":[]}\n\n'
        connection = _FakeConnection(
            _FakeResponse(200, "text/event-stream", [malformed])
        )
        broker = self._broker()
        job = bridge._Inflight(connection)  # type: ignore[arg-type]
        broker._proxy_request("8" * 32, _chat_body(stream=True), job)
        broker.stdin.seek(0)
        frames = []
        while frame := bridge.read_frame(broker.stdin):
            frames.append(frame)
        self.assertEqual(
            [frame["type"] for frame in frames], ["response_start", "response_abort"]
        )

    def test_broker_rejects_redirect_without_following_it(self) -> None:
        connection = _FakeConnection(
            _FakeResponse(302, "text/plain", [b"must-not-be-forwarded"])
        )
        broker = self._broker()
        job = bridge._Inflight(connection)  # type: ignore[arg-type]
        broker._proxy_request("f" * 32, _chat_body(stream=False), job)
        broker.stdin.seek(0)
        frames = []
        while frame := bridge.read_frame(broker.stdin):
            frames.append(frame)
        returned = b"".join(
            base64.b64decode(frame["data"])
            for frame in frames
            if frame["type"] == "response_chunk"
        )
        self.assertEqual(frames[0]["status"], 502)
        self.assertNotIn(b"must-not-be-forwarded", returned)
        self.assertEqual(connection.request_call[0:2], ("POST", bridge.UPSTREAM_PATH))

    def test_broker_maps_missing_model_to_controlled_unavailable(self) -> None:
        connection = _FakeConnection(
            _FakeResponse(404, "application/json", [b"private details"])
        )
        broker = self._broker()
        job = bridge._Inflight(connection)  # type: ignore[arg-type]
        broker._proxy_request("1" * 32, _chat_body(stream=False), job)
        broker.stdin.seek(0)
        frame = bridge.read_frame(broker.stdin)
        self.assertEqual(frame["status"], 503)
        error = bridge.read_frame(broker.stdin)
        self.assertNotIn(b"private details", base64.b64decode(error["data"]))

    def test_health_checks_fixed_loopback_and_required_model(self) -> None:
        tags = json.dumps({"models": [{"name": TEST_MODEL}]}).encode()
        fake = _FakeConnection(_FakeResponse(200, "application/json", [tags]))
        with patch.object(
            bridge.http.client, "HTTPConnection", return_value=fake
        ) as connect:
            broker = self._broker()
            broker._health({"type": "health", "id": "2" * 32})
        connect.assert_called_once_with("127.0.0.1", 11434, timeout=4.0)
        self.assertEqual(fake.request_call[0], "GET")
        self.assertEqual(fake.request_call[1], "/api/tags")
        broker.stdin.seek(0)
        self.assertEqual(
            bridge.read_frame(broker.stdin),
            {"type": "health_result", "id": "2" * 32, "healthy": True},
        )

    def test_response_chunk_uses_strict_bounded_base64(self) -> None:
        source = b"data: synthetic-token\n\n"
        frame = {"data": base64.b64encode(source).decode("ascii")}
        self.assertEqual(bridge._decode_response_chunk(frame), source)
        with self.assertRaises(bridge.ProtocolError):
            bridge._decode_response_chunk({"data": "!!!!"})
        with self.assertRaises(bridge.ProtocolError):
            bridge._decode_response_chunk(
                {"data": "x" * (4 * bridge.FRAME_CHUNK_BYTES + 1)}
            )


if __name__ == "__main__":
    unittest.main()

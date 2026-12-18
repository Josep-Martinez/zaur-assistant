from __future__ import annotations

import contextlib
import http.client
import io
import json
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import llm_gateway as gateway


class FakeOllamaHandler(BaseHTTPRequestHandler):
    paths: list[str] = []
    request_body: bytes = b""
    request_headers: dict[str, str] = {}
    body_received = threading.Event()

    def log_message(self, _format: str, *_args: object) -> None:
        return

    def do_GET(self) -> None:
        self.paths.append(self.path)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"models":[]}')

    def do_POST(self) -> None:
        self.paths.append(self.path)
        length = self.headers.get("Content-Length")
        transfer_encoding = self.headers.get("Transfer-Encoding", "").lower()
        cls = type(self)
        cls.request_headers = {
            "content-length": length or "",
            "transfer-encoding": transfer_encoding,
        }
        if transfer_encoding == "chunked":
            chunks: list[bytes] = []
            while True:
                size_line = self.rfile.readline().split(b";", 1)[0].strip()
                size = int(size_line, 16)
                if size == 0:
                    while self.rfile.readline().strip():
                        pass
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)  # CRLF after the chunk data.
            cls.request_body = b"".join(chunks)
        elif length:
            cls.request_body = self.rfile.read(int(length))
        else:
            cls.request_body = b""
        cls.body_received.set()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"choices":[{"message":{"content":"local fake"}}]}')


class GatewayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.old_mode = gateway.MODE
        self.old_root = gateway.UPSTREAM_ROOT
        self.old_opener = gateway.OPENER
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), gateway.GatewayHandler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        gateway.MODE = self.old_mode
        gateway.UPSTREAM_ROOT = self.old_root
        gateway.OPENER = self.old_opener

    def request(self, method: str, path: str, payload: dict[str, object] | None = None):
        data = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            return urllib.request.urlopen(request, timeout=3)
        except urllib.error.HTTPError as error:
            return error

    def test_mock_health_models_and_fixed_routes(self) -> None:
        gateway.MODE = "mock"
        with self.request("GET", "/health") as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.load(response)["mode"], "mock")
        with self.request("GET", "/v1/models") as response:
            self.assertEqual(json.load(response)["data"][0]["id"], "zaur-infra-test")
        with self.request("GET", "/api/tags") as response:
            self.assertEqual(response.status, 404)
        with self.request("GET", "/v1/models?url=http://169.254.169.254") as response:
            self.assertEqual(response.status, 404)

    def test_mock_completion_and_stream(self) -> None:
        gateway.MODE = "mock"
        with self.request(
            "POST", "/v1/chat/completions", {"model": "zaur-test", "messages": []}
        ) as response:
            payload = json.load(response)
            self.assertEqual(
                payload["choices"][0]["message"]["content"], "ZAUR_INFRA_MOCK_OK"
            )
        with self.request(
            "POST",
            "/v1/chat/completions",
            {"model": "zaur-test", "messages": [], "stream": True},
        ) as response:
            body = response.read().decode()
            self.assertIn("data: [DONE]", body)
            self.assertIn("ZAUR_INFRA_MOCK_OK", body)

    def test_logs_do_not_include_prompt_contents(self) -> None:
        gateway.MODE = "mock"
        sentinel = "SYNTHETIC_PRIVATE_SENTINEL"
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            with self.request(
                "POST", "/v1/chat/completions", {"messages": [{"content": sentinel}]}
            ) as response:
                self.assertEqual(response.status, 200)
            time.sleep(0.05)
        self.assertNotIn(sentinel, captured.getvalue())
        self.assertIn("route=chat-completions", captured.getvalue())

    def test_invalid_json_and_oversized_body_are_rejected(self) -> None:
        gateway.MODE = "mock"
        request = urllib.request.Request(
            self.base + "/v1/chat/completions",
            data=b"not-json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(error.exception.code, 400)
        error.exception.close()

        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=3
        )
        connection.putrequest("POST", "/v1/chat/completions")
        connection.putheader("Content-Length", str(gateway.MAX_BODY_BYTES + 1))
        connection.endheaders()
        response = connection.getresponse()
        self.assertEqual(response.status, 413)
        connection.close()

    def test_ollama_proxy_uses_only_fixed_local_paths(self) -> None:
        FakeOllamaHandler.paths = []
        FakeOllamaHandler.request_body = b""
        FakeOllamaHandler.request_headers = {}
        FakeOllamaHandler.body_received.clear()
        upstream = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllamaHandler)
        upstream_thread = threading.Thread(target=upstream.serve_forever, daemon=True)
        upstream_thread.start()
        try:
            gateway.MODE = "ollama"
            gateway.UPSTREAM_ROOT = f"http://127.0.0.1:{upstream.server_port}"
            gateway.OPENER = urllib.request.build_opener(
                urllib.request.ProxyHandler({})
            )
            with self.request("GET", "/health") as response:
                self.assertEqual(response.status, 200)
            with self.request("GET", "/v1/models") as response:
                self.assertEqual(response.status, 200)
            payload = {"model": "fixture", "messages": [{"content": "synthetic"}]}
            with self.request("POST", "/v1/chat/completions", payload) as response:
                self.assertEqual(response.status, 200)
            with self.request("GET", "/admin") as response:
                self.assertEqual(response.status, 404)
            self.assertEqual(
                FakeOllamaHandler.paths,
                ["/api/tags", "/v1/models", "/v1/chat/completions"],
            )
            self.assertTrue(
                FakeOllamaHandler.body_received.wait(timeout=1),
                "upstream fake did not capture the POST body",
            )
            self.assertTrue(
                FakeOllamaHandler.request_body,
                "upstream fake received an empty POST body; headers="
                f"{FakeOllamaHandler.request_headers!r}",
            )
            self.assertEqual(json.loads(FakeOllamaHandler.request_body), payload)
        finally:
            upstream.shutdown()
            upstream.server_close()
            upstream_thread.join(timeout=3)


class GatewayForwardUnitTests(unittest.TestCase):
    """Exercise the forwarding contract without opening a listening socket."""

    def test_forward_uses_fixed_url_and_forwards_exact_body_bytes(self) -> None:
        from unittest.mock import patch

        class FakeUpstreamResponse:
            status = 200
            headers = {"Content-Type": "application/json"}

            def __init__(self) -> None:
                self.remaining = b'{"choices":[]}'

            def __enter__(self):
                return self

            def __exit__(self, *_args: object) -> None:
                return None

            def read(self, size: int = -1) -> bytes:
                if size < 0:
                    size = len(self.remaining)
                chunk, self.remaining = self.remaining[:size], self.remaining[size:]
                return chunk

        class FakeOpener:
            def __init__(self) -> None:
                self.request = None
                self.timeout = None

            def open(self, request, timeout: float):
                self.request = request
                self.timeout = timeout
                return FakeUpstreamResponse()

        class FakeClientHandler:
            def __init__(self) -> None:
                self.status = None
                self.headers: dict[str, str] = {}
                self.response_body = io.BytesIO()
                self.close_connection = False
                self.wfile = self.response_body

            def send_response(self, status: int) -> None:
                self.status = status

            def send_header(self, name: str, value: str) -> None:
                self.headers[name] = value

            def end_headers(self) -> None:
                return None

        opener = FakeOpener()
        client = FakeClientHandler()
        body = b'{"model":"fixture","messages":[{"content":"synthetic"}]}'
        with (
            patch.object(gateway, "UPSTREAM_ROOT", "http://127.0.0.1:11434"),
            patch.object(gateway, "OPENER", opener),
        ):
            status = gateway.GatewayHandler._forward(
                client, "POST", "/v1/chat/completions", body
            )

        self.assertEqual(status, 200)
        self.assertEqual(
            opener.request.full_url, "http://127.0.0.1:11434/v1/chat/completions"
        )
        self.assertEqual(opener.request.data, body)
        self.assertEqual(opener.request.get_method(), "POST")
        self.assertEqual(opener.timeout, gateway.UPSTREAM_TIMEOUT_SECONDS)
        self.assertEqual(client.status, 200)
        self.assertEqual(client.response_body.getvalue(), b'{"choices":[]}')
        self.assertTrue(client.close_connection)


if __name__ == "__main__":
    unittest.main()

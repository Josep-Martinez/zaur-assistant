#!/usr/bin/env python3
"""Fixed-route OpenAI-compatible mock or private Ollama relay."""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


LISTEN_HOST = "127.0.0.1"
LISTEN_PORT = 11434
UPSTREAM_ROOT = "http://host.docker.internal:11434"
MAX_BODY_BYTES = 8 * 1024 * 1024
UPSTREAM_TIMEOUT_SECONDS = 600
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
MODE = os.environ.get("ZAUR_LLM_MODE", "mock").lower()


class GatewayHandler(BaseHTTPRequestHandler):
    server_version = "zaur-llm-gateway"
    sys_version = ""

    def log_message(self, format: str, *args: object) -> None:
        return

    def _log(self, status: int, elapsed: float, route: str) -> None:
        print(
            f"mode={MODE} method={self.command} route={route} "
            f"status={status} duration_ms={int(elapsed * 1000)}",
            flush=True,
        )

    def _json(self, status: int, payload: dict[str, object]) -> None:
        encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(encoded)
        self.close_connection = True

    def _read_json(self) -> dict[str, object] | None:
        if self.headers.get("Transfer-Encoding"):
            self._json(400, {"error": "transfer encoding is not accepted"})
            return None
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"error": "invalid content length"})
            return None
        if size < 1:
            self._json(400, {"error": "request body required"})
            return None
        if size > MAX_BODY_BYTES:
            self._json(413, {"error": "request body too large"})
            return None
        try:
            payload = json.loads(self.rfile.read(size))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json(400, {"error": "invalid JSON"})
            return None
        if not isinstance(payload, dict):
            self._json(400, {"error": "JSON object required"})
            return None
        return payload

    def do_GET(self) -> None:
        started = time.monotonic()
        if self.path == "/health":
            healthy = MODE == "mock" or self._ollama_health()
            status = 200 if healthy else 503
            self._json(
                status, {"status": "ok" if healthy else "unavailable", "mode": MODE}
            )
            self._log(status, time.monotonic() - started, "health")
            return
        if self.path == "/v1/models":
            if MODE == "mock":
                self._json(
                    200,
                    {
                        "object": "list",
                        "data": [
                            {
                                "id": "zaur-infra-test",
                                "object": "model",
                                "owned_by": "zaur-test-double",
                            }
                        ],
                    },
                )
                self._log(200, time.monotonic() - started, "models")
                return
            status = self._forward("GET", "/v1/models", None)
            self._log(status, time.monotonic() - started, "models")
            return
        self._json(404, {"error": "route not allowed"})
        self._log(404, time.monotonic() - started, "blocked")

    def do_POST(self) -> None:
        started = time.monotonic()
        if self.path != "/v1/chat/completions":
            self._json(404, {"error": "route not allowed"})
            self._log(404, time.monotonic() - started, "blocked")
            return
        payload = self._read_json()
        if payload is None:
            self._log(400, time.monotonic() - started, "invalid-request")
            return
        if MODE == "mock":
            self._mock_completion(payload)
            self._log(200, time.monotonic() - started, "chat-completions")
            return
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        status = self._forward("POST", "/v1/chat/completions", body)
        self._log(status, time.monotonic() - started, "chat-completions")

    def _mock_completion(self, payload: dict[str, object]) -> None:
        model = payload.get("model")
        if not isinstance(model, str) or not model:
            model = "zaur-infra-test"
        message = "ZAUR_INFRA_MOCK_OK"
        if payload.get("stream") is True:
            events = [
                {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
                {"choices": [{"index": 0, "delta": {"content": message}}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ]
            encoded = (
                b"".join(
                    b"data: "
                    + json.dumps(event, separators=(",", ":")).encode()
                    + b"\n\n"
                    for event in events
                )
                + b"data: [DONE]\n\n"
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(encoded)
            self.close_connection = True
            return
        self._json(
            200,
            {
                "id": "zaur-mock-completion",
                "object": "chat.completion",
                "created": 0,
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": message},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 1,
                    "completion_tokens": 1,
                    "total_tokens": 2,
                },
            },
        )

    def _ollama_health(self) -> bool:
        try:
            request = urllib.request.Request(
                f"{UPSTREAM_ROOT}/api/tags",
                headers={
                    "Accept": "application/json",
                    "User-Agent": "zaur-local-relay",
                },
            )
            with OPENER.open(request, timeout=3) as response:
                return response.status == 200
        except (OSError, urllib.error.URLError, TimeoutError):
            return False

    def _forward(self, method: str, path: str, body: bytes | None) -> int:
        request = urllib.request.Request(
            f"{UPSTREAM_ROOT}{path}",
            data=body,
            method=method,
            headers={
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "User-Agent": "zaur-local-relay",
            },
        )
        try:
            upstream = OPENER.open(request, timeout=UPSTREAM_TIMEOUT_SECONDS)
        except urllib.error.HTTPError as error:
            self._json(502, {"error": f"local inference returned HTTP {error.code}"})
            return 502
        except (OSError, urllib.error.URLError, TimeoutError) as error:
            print(
                f"local inference unavailable: {type(error).__name__}",
                file=sys.stderr,
                flush=True,
            )
            self._json(
                502, {"error": "local inference unavailable; check the Ollama service"}
            )
            return 502

        with upstream:
            self.send_response(upstream.status)
            self.send_header(
                "Content-Type", upstream.headers.get("Content-Type", "application/json")
            )
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            try:
                while True:
                    chunk = upstream.read(64 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except OSError:
                # The client disconnected; do not write another response or log request content.
                return upstream.status
            return upstream.status


def main() -> int:
    if MODE not in {"mock", "ollama"}:
        print("ZAUR_LLM_MODE must be mock or ollama", file=sys.stderr)
        return 2
    server = ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), GatewayHandler)
    server.daemon_threads = True
    print(f"ZAUR inference gateway mode={MODE} listening on {LISTEN_PORT}", flush=True)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

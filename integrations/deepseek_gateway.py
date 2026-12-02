"""Loopback-only OpenAI-compatible gateway backed exclusively by DeepSeek API.

OpenAI Sign in with ChatGPT credentials are intentionally never accepted here.
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from typing import Any
from urllib.parse import urlsplit

from .credential_store import CredentialStore
from core.token_usage import TokenUsageRecorder
from config.loader import load_observability_settings


UPSTREAM_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODELS = ("deepseek-flash", "deepseek-v4-pro")
MAX_REQUEST_BYTES = 4 * 1024 * 1024
MAX_RESPONSE_BYTES = 16 * 1024 * 1024
DEEPSEEK_KEY_NAME = "deepseek_api_key"
GATEWAY_KEY_NAME = "deepseek_gateway_api_key"


def is_loopback_host(host: str) -> bool:
    """Return true only for localhost or an IP address assigned to loopback."""
    candidate = str(host or "").strip().strip("[]").lower()
    if candidate == "localhost":
        return True
    try:
        return ip_address(candidate).is_loopback
    except ValueError:
        return False


def validate_gateway_payload(raw: bytes, allowed_models: tuple[str, ...] = DEFAULT_MODELS) -> tuple[dict[str, Any], bool]:
    if len(raw) > MAX_REQUEST_BYTES:
        raise ValueError("Request body exceeds the 4 MiB gateway limit.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Request body must be valid UTF-8 JSON.") from exc
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")
    model = payload.get("model")
    if not isinstance(model, str) or model not in allowed_models:
        raise ValueError("Requested model is not enabled by this DeepSeek gateway.")
    messages = payload.get("messages")
    if not isinstance(messages, list) or not messages:
        raise ValueError("messages must be a non-empty array.")
    streaming = payload.get("stream", False)
    if not isinstance(streaming, bool):
        raise ValueError("stream must be a boolean.")
    if streaming:
        options = payload.get("stream_options")
        if options is None:
            options = {}
        if not isinstance(options, dict):
            raise ValueError("stream_options must be an object.")
        options = dict(options)
        options["include_usage"] = True
        payload["stream_options"] = options
    return payload, streaming


def _authorization_matches(header: str, expected_key: str) -> bool:
    parts = str(header or "").split(None, 1)
    return (
        len(parts) == 2
        and parts[0].casefold() == "bearer"
        and hmac.compare_digest(parts[1], expected_key)
    )


def _extract_stream_usage(line: bytes) -> dict[str, Any] | None:
    try:
        decoded = line.decode("utf-8").strip()
        if not decoded.startswith("data:"):
            return None
        data = decoded[5:].strip()
        if not data or data == "[DONE]":
            return None
        payload = json.loads(data)
        usage = payload.get("usage") if isinstance(payload, dict) else None
        return usage if isinstance(usage, dict) else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


class DeepSeekGateway:
    """A single-user local proxy. It does not pool accounts or issue customer balances."""

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 8003,
        upstream_api_key: str | None = None,
        gateway_api_key: str | None = None,
        models: tuple[str, ...] = DEFAULT_MODELS,
        timeout: int = 180,
        usage_recorder: TokenUsageRecorder | None = None,
    ) -> None:
        if not is_loopback_host(host):
            raise ValueError("The gateway can bind only to a loopback address.")
        if not upstream_api_key or not gateway_api_key:
            raise ValueError(
                "Both DeepSeek API and local gateway keys are required. "
                "Run: python -m integrations.deepseek_gateway configure"
            )
        if not models or any(model not in DEFAULT_MODELS for model in models):
            raise ValueError("Gateway models must be selected from the supported DeepSeek model allowlist.")
        self.host = host
        self.port = int(port)
        self.upstream_api_key = upstream_api_key
        self.gateway_api_key = gateway_api_key
        self.models = tuple(models)
        self.timeout = max(10, int(timeout))
        self.usage_recorder = usage_recorder or TokenUsageRecorder(
            load_observability_settings()
        )

    def _record_usage(
        self,
        *,
        status: str,
        usage: dict[str, Any] | None,
        started: float,
        error_type: str | None = None,
        model: str = "unknown",
    ) -> None:
        try:
            self.usage_recorder.record(
                provider="deepseek_gateway",
                model=model,
                status=status,
                usage=usage,
                elapsed_seconds=max(0.0, time.perf_counter() - started),
                error_type=error_type,
                role_id="localhost_gateway",
            )
        except Exception:
            return

    def make_server(self) -> ThreadingHTTPServer:
        gateway = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"
            server_version = "StudyAgentGateway/1.0"

            def log_message(self, _format, *_args):
                return

            def _send_json(self, status: int, payload: dict[str, Any]) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _local_request_ok(self) -> bool:
                host_header = self.headers.get("Host", "")
                try:
                    parsed_host = urlsplit("//" + host_header)
                    host_port = parsed_host.port
                except ValueError:
                    self._send_json(400, {"error": {"message": "Invalid Host header."}})
                    return False
                if not is_loopback_host(parsed_host.hostname or ""):
                    self._send_json(403, {"error": {"message": "Loopback requests only."}})
                    return False
                expected_port = getattr(gateway, "bound_port", gateway.port)
                if host_port not in (None, expected_port):
                    self._send_json(403, {"error": {"message": "Invalid local Host header."}})
                    return False
                origin = self.headers.get("Origin")
                if origin:
                    parsed_origin = urlsplit(origin)
                    if (
                        parsed_origin.scheme != "http"
                        or not is_loopback_host(parsed_origin.hostname or "")
                    ):
                        self._send_json(403, {"error": {"message": "Cross-origin requests are not allowed."}})
                        return False
                return True

            def _authorized(self) -> bool:
                if not _authorization_matches(
                    self.headers.get("Authorization", ""),
                    gateway.gateway_api_key,
                ):
                    self._send_json(401, {"error": {"message": "Invalid gateway API key."}})
                    return False
                return True

            def do_GET(self):  # noqa: N802
                if not self._local_request_ok():
                    return
                if self.path == "/health":
                    self._send_json(200, {"status": "ok", "provider": "deepseek"})
                    return
                if self.path != "/v1/models":
                    self._send_json(404, {"error": {"message": "Not found."}})
                    return
                if not self._authorized():
                    return
                self._send_json(200, {
                    "object": "list",
                    "data": [
                        {"id": model, "object": "model", "owned_by": "deepseek"}
                        for model in gateway.models
                    ],
                })

            def do_POST(self):  # noqa: N802
                if not self._local_request_ok():
                    return
                if self.path != "/v1/chat/completions":
                    self._send_json(404, {"error": {"message": "Not found."}})
                    return
                if not self._authorized():
                    return
                content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().casefold()
                if content_type != "application/json":
                    self._send_json(415, {"error": {"message": "Content-Type must be application/json."}})
                    return
                raw_length = self.headers.get("Content-Length")
                try:
                    length = int(raw_length or "")
                except ValueError:
                    self._send_json(411, {"error": {"message": "A valid Content-Length is required."}})
                    return
                if length < 0 or length > MAX_REQUEST_BYTES:
                    self._send_json(413, {"error": {"message": "Request body exceeds the 4 MiB gateway limit."}})
                    return
                try:
                    raw = self.rfile.read(length)
                    payload, streaming = validate_gateway_payload(raw, gateway.models)
                except ValueError as exc:
                    self._send_json(400, {"error": {"message": str(exc)}})
                    return

                model = str(payload["model"])
                request = urllib.request.Request(
                    UPSTREAM_BASE_URL + "/chat/completions",
                    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    headers={
                        "Authorization": f"Bearer {gateway.upstream_api_key}",
                        "Content-Type": "application/json",
                        "Accept": "text/event-stream" if streaming else "application/json",
                    },
                    method="POST",
                )
                started = time.perf_counter()
                try:
                    with urllib.request.urlopen(request, timeout=gateway.timeout) as upstream:
                        if streaming:
                            self.close_connection = True
                            self.send_response(upstream.status)
                            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                            self.send_header("Cache-Control", "no-cache, no-transform")
                            self.send_header("Connection", "close")
                            self.send_header("X-Accel-Buffering", "no")
                            self.end_headers()
                            usage = None
                            try:
                                for line in upstream:
                                    usage = _extract_stream_usage(line) or usage
                                    self.wfile.write(line)
                                    self.wfile.flush()
                                gateway._record_usage(status="success", usage=usage, started=started, model=model)
                            except (BrokenPipeError, ConnectionResetError):
                                gateway._record_usage(status="client_disconnected", usage=usage, started=started, model=model)
                            return

                        response_body = upstream.read(MAX_RESPONSE_BYTES + 1)
                        if len(response_body) > MAX_RESPONSE_BYTES:
                            gateway._record_usage(status="invalid_response", usage=None, started=started, error_type="ResponseTooLarge", model=model)
                            self._send_json(502, {"error": {"message": "DeepSeek response exceeded the gateway limit."}})
                            return
                        try:
                            response_payload = json.loads(response_body.decode("utf-8"))
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            gateway._record_usage(status="invalid_response", usage=None, started=started, error_type="InvalidJSON", model=model)
                            self._send_json(502, {"error": {"message": "DeepSeek returned an invalid JSON response."}})
                            return
                        usage = response_payload.get("usage") if isinstance(response_payload, dict) else None
                        gateway._record_usage(
                            status="success",
                            usage=usage if isinstance(usage, dict) else None,
                            started=started,
                            model=model,
                        )
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.send_header("Content-Length", str(len(response_body)))
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        self.wfile.write(response_body)
                except urllib.error.HTTPError as exc:
                    gateway._record_usage(status="error", usage=None, started=started, error_type=f"HTTP{exc.code}", model=model)
                    self._send_json(exc.code if 400 <= exc.code < 500 else 502, {
                        "error": {
                            "message": "The DeepSeek upstream rejected the request.",
                            "upstream_status": exc.code,
                        }
                    })
                except (urllib.error.URLError, TimeoutError) as exc:
                    gateway._record_usage(status="error", usage=None, started=started, error_type=type(exc).__name__, model=model)
                    self._send_json(502, {"error": {"message": "DeepSeek upstream is unavailable."}})
                except Exception as exc:
                    gateway._record_usage(status="error", usage=None, started=started, error_type=type(exc).__name__, model=model)
                    if not self.close_connection:
                        self._send_json(502, {"error": {"message": "Gateway request failed."}})

            def do_OPTIONS(self):  # noqa: N802
                self._send_json(405, {"error": {"message": "CORS is not enabled on this local gateway."}})

        server = ThreadingHTTPServer((self.host, self.port), Handler)
        gateway.bound_port = server.server_port
        server.daemon_threads = True
        return server


def _credentials() -> tuple[str | None, str | None]:
    upstream = os.getenv("DEEPSEEK_API_KEY", "").strip() or None
    gateway = os.getenv("STUDY_AGENT_GATEWAY_API_KEY", "").strip() or None
    if not upstream or not gateway:
        store = CredentialStore()
        upstream = upstream or store.get_secret(DEEPSEEK_KEY_NAME)
        gateway = gateway or store.get_secret(GATEWAY_KEY_NAME)
    return upstream, gateway


def _configure() -> None:
    import getpass
    store = CredentialStore()
    upstream = getpass.getpass("DeepSeek API Key: ").strip()
    if not upstream:
        raise ValueError("DeepSeek API Key cannot be empty.")
    gateway = secrets.token_urlsafe(36)
    store.set_secret(DEEPSEEK_KEY_NAME, upstream)
    store.set_secret(GATEWAY_KEY_NAME, gateway)
    print("DeepSeek API Key saved to the OS credential store.")
    print("Generated localhost Gateway key (copy it now; use show-key to view it later):")
    print(gateway)
    print("The Gateway will bind to 127.0.0.1 only.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the local DeepSeek-only OpenAI-compatible gateway.")
    parser.add_argument("command", choices=("configure", "show-key", "run"), nargs="?", default="run")
    args = parser.parse_args()
    if args.command == "configure":
        _configure()
        return 0
    upstream, gateway_key = _credentials()
    if args.command == "show-key":
        if not gateway_key:
            raise RuntimeError("Gateway key is not configured.")
        print(gateway_key)
        return 0
    if not upstream or not gateway_key:
        raise RuntimeError("Gateway credentials are missing. Run: python -m integrations.deepseek_gateway configure")
    host = os.getenv("STUDY_AGENT_GATEWAY_HOST", "127.0.0.1")
    port = int(os.getenv("STUDY_AGENT_GATEWAY_PORT", "8003"))
    timeout = int(os.getenv("STUDY_AGENT_GATEWAY_TIMEOUT", "180"))
    gateway = DeepSeekGateway(
        host=host,
        port=port,
        upstream_api_key=upstream,
        gateway_api_key=gateway_key,
        timeout=timeout,
    )
    server = gateway.make_server()
    print(f"DeepSeek Gateway listening at http://{host}:{server.server_port}/v1")
    print("Enabled models: " + ", ".join(gateway.models))
    print("Only loopback clients can connect. OpenAI SIWC is not exposed by this gateway.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping DeepSeek Gateway.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from integrations.credential_store import CredentialStore
from integrations.deepseek_gateway import (
    DEFAULT_MODELS,
    DeepSeekGateway,
    _authorization_matches,
    is_loopback_host,
    validate_gateway_payload,
)
from integrations.openai_siwc import OpenAISiwcClient


class MemoryKeyring:
    def __init__(self):
        self.values = {}

    def get_password(self, service, username):
        return self.values.get((service, username))

    def set_password(self, service, username, password):
        self.values[(service, username)] = password

    def delete_password(self, service, username):
        self.values.pop((service, username), None)


def test_credential_store_uses_injected_backend():
    backend = MemoryKeyring()
    store = CredentialStore(backend=backend)
    store.set_json("session", {"access_token": "secret"})
    assert store.get_json("session") == {"access_token": "secret"}
    store.delete_secret("session")
    assert store.get_secret("session") is None


def test_gateway_is_loopback_only_and_rejects_unknown_models():
    assert is_loopback_host("127.0.0.1")
    assert is_loopback_host("::1")
    assert is_loopback_host("localhost")
    assert not is_loopback_host("0.0.0.0")
    assert not is_loopback_host("192.0.2.1")

    with pytest.raises(ValueError, match="loopback"):
        DeepSeekGateway(
            host="0.0.0.0",
            upstream_api_key="upstream",
            gateway_api_key="local",
        )
    with pytest.raises(ValueError, match="not enabled"):
        validate_gateway_payload(
            json.dumps({
                "model": "gpt-6.2-sol",
                "messages": [{"role": "user", "content": "hi"}],
            }).encode()
        )


def test_gateway_enables_final_chunk_usage_for_streaming():
    payload, streaming = validate_gateway_payload(json.dumps({
        "model": DEFAULT_MODELS[0],
        "messages": [{"role": "user", "content": "hello"}],
        "stream": True,
    }).encode("utf-8"))
    assert streaming is True
    assert payload["stream_options"]["include_usage"] is True


def test_gateway_auth_uses_exact_bearer_match():
    assert _authorization_matches("Bearer local-secret", "local-secret")
    assert not _authorization_matches("Bearer wrong", "local-secret")
    assert not _authorization_matches("local-secret", "local-secret")


def test_siwc_client_uses_responses_stream_and_records_completed_usage(monkeypatch):
    captured = {}
    lines = [
        b'event: response.output_text.delta\n',
        b'data: {"type":"response.output_text.delta","delta":"Study Agent "}\n',
        b'\n',
        b'data: {"type":"response.output_text.delta","delta":"connected"}\n',
        b'\n',
        b'data: {"type":"response.completed","response":{"usage":{"input_tokens":12,"output_tokens":4,"total_tokens":16}}}\n',
        b'\n',
    ]

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def __iter__(self):
            return iter(lines)

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse()

    from integrations import openai_siwc
    monkeypatch.setattr(
        openai_siwc,
        "ChatGPTCredentialManager",
        lambda: SimpleNamespace(access_token=lambda: "oauth-access-token"),
    )
    monkeypatch.setattr("integrations.openai_siwc.urllib.request.urlopen", fake_urlopen)
    usage_events = []
    recorder = SimpleNamespace(record=lambda **kwargs: usage_events.append(kwargs))
    client = OpenAISiwcClient(model="account-model", usage_recorder=recorder)

    answer = client.generate(
        "system instructions",
        "user question",
        json_mode=True,
        reasoning_effort="high",
    )

    assert answer == "Study Agent connected"
    assert captured["url"] == "https://api.openai.com/v1/responses"
    assert captured["payload"]["store"] is False
    assert captured["payload"]["stream"] is True
    assert captured["payload"]["instructions"] == "system instructions"
    assert captured["payload"]["text"]["format"]["type"] == "json_object"
    assert captured["payload"]["reasoning"]["effort"] == "high"
    assert captured["headers"]["Authorization"] == "Bearer oauth-access-token"
    assert usage_events[0]["status"] == "success"
    assert usage_events[0]["usage"]["total_tokens"] == 16


def test_siwc_rejects_streams_that_never_complete(monkeypatch):
    from integrations import openai_siwc
    monkeypatch.setattr(
        openai_siwc,
        "ChatGPTCredentialManager",
        lambda: SimpleNamespace(access_token=lambda: "oauth-access-token"),
    )

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def __iter__(self):
            return iter([b'data: {"type":"response.output_text.delta","delta":"partial"}\n'])

    monkeypatch.setattr(
        openai_siwc.urllib.request,
        "urlopen",
        lambda *_args, **_kwargs: FakeResponse(),
    )
    client = OpenAISiwcClient(model="account-model")
    with pytest.raises(RuntimeError, match="response.completed"):
        client.generate("system", "user")


def test_gateway_http_authenticates_and_proxies_deepseek_non_stream(monkeypatch):
    import http.client
    import threading

    from integrations import deepseek_gateway

    upstream_payload = {
        "id": "chatcmpl-test",
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": "gateway works"},
            "finish_reason": "stop",
        }],
        "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
    }
    upstream_body = json.dumps(upstream_payload).encode("utf-8")
    captured = {}
    usage_events = []

    class FakeUpstream:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit=-1):
            return upstream_body

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeUpstream()

    monkeypatch.setattr(deepseek_gateway.urllib.request, "urlopen", fake_urlopen)
    recorder = SimpleNamespace(record=lambda **kwargs: usage_events.append(kwargs))
    gateway = DeepSeekGateway(
        port=0,
        upstream_api_key="upstream-secret",
        gateway_api_key="local-secret",
        usage_recorder=recorder,
    )
    server = gateway.make_server()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        client.request("GET", "/v1/models")
        response = client.getresponse()
        assert response.status == 401
        response.read()

        client.request(
            "GET",
            "/v1/models",
            headers={"Authorization": "Bearer local-secret"},
        )
        response = client.getresponse()
        assert response.status == 200
        model_catalog = json.loads(response.read().decode("utf-8"))
        assert [item["id"] for item in model_catalog["data"]] == list(DEFAULT_MODELS)

        request_payload = {
            "model": DEFAULT_MODELS[0],
            "messages": [{"role": "user", "content": "hello"}],
            "stream": False,
        }
        client.request(
            "POST",
            "/v1/chat/completions",
            body=json.dumps(request_payload).encode("utf-8"),
            headers={
                "Authorization": "Bearer local-secret",
                "Content-Type": "application/json",
            },
        )
        response = client.getresponse()
        assert response.status == 200
        assert json.loads(response.read().decode("utf-8")) == upstream_payload
        assert captured["url"] == "https://api.deepseek.com/chat/completions"
        assert captured["headers"]["Authorization"] == "Bearer upstream-secret"
        assert captured["payload"]["model"] == DEFAULT_MODELS[0]
        assert usage_events[0]["status"] == "success"
        assert usage_events[0]["usage"]["total_tokens"] == 10
        client.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_siwc_refresh_rotates_credentials_and_preserves_registration(monkeypatch):
    from integrations import openai_siwc

    backend = MemoryKeyring()
    store = CredentialStore(backend=backend)
    store.set_json(openai_siwc.CREDENTIAL_NAME, {
        "client_id": "oaiapp_registered",
        "subject": "account-subject",
        "access_token": "expired-access",
        "refresh_token": "old-refresh",
        "id_token": "old-id-token",
        "expires_at": 1,
        "earliest_refresh_at": 0,
        "scopes": sorted(openai_siwc.REQUIRED_SCOPES),
    })
    registration = {
        "client_id": "oaiapp_registered",
        "subject": "account-subject",
        "email": "student@example.com",
    }
    store.set_json(openai_siwc.REGISTRATION_NAME, registration)
    manager = openai_siwc.ChatGPTCredentialManager(store)

    captured = {}

    def fake_post_form(url, values):
        captured["url"] = url
        captured["values"] = values
        return {
            "access_token": "new-access",
            "refresh_token": "rotated-refresh",
            "id_token": "new-id-token",
            "expires_in": 3600,
            "earliest_refresh_at": 0,
            "scope": " ".join(openai_siwc.REQUIRED_SCOPES),
        }

    monkeypatch.setattr(openai_siwc, "_post_form", fake_post_form)
    assert manager.access_token() == "new-access"
    assert captured["url"] == openai_siwc.TOKEN_ENDPOINT
    assert captured["values"]["refresh_token"] == "old-refresh"
    assert captured["values"]["client_id"] == "oaiapp_registered"
    refreshed = store.get_json(openai_siwc.CREDENTIAL_NAME)
    assert refreshed["refresh_token"] == "rotated-refresh"
    assert refreshed["id_token"] == "new-id-token"
    assert store.get_json(openai_siwc.REGISTRATION_NAME) == registration


def test_siwc_disconnect_clears_tokens_but_retains_client_registration(monkeypatch):
    from integrations import openai_siwc

    backend = MemoryKeyring()
    store = CredentialStore(backend=backend)
    store.set_json(openai_siwc.CREDENTIAL_NAME, {
        "client_id": "oaiapp_registered",
        "refresh_token": "renewable-token",
        "access_token": "access-token",
    })
    registration = {
        "client_id": "oaiapp_registered",
        "subject": "account-subject",
        "email": "student@example.com",
    }
    store.set_json(openai_siwc.REGISTRATION_NAME, registration)
    manager = openai_siwc.ChatGPTCredentialManager(store)
    monkeypatch.setattr(manager, "_openid_configuration", lambda: {
        "revocation_endpoint": "https://auth.openai.com/revoke",
    })

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["body"] = request.data.decode("ascii")
        return FakeResponse()

    monkeypatch.setattr(openai_siwc.urllib.request, "urlopen", fake_urlopen)
    manager.disconnect()

    assert captured["url"] == "https://auth.openai.com/revoke"
    assert "token=renewable-token" in captured["body"]
    assert store.get_json(openai_siwc.CREDENTIAL_NAME) is None
    assert store.get_json(openai_siwc.REGISTRATION_NAME) == registration


def test_gateway_http_preserves_deepseek_sse_and_usage_chunk(monkeypatch):
    import http.client
    import threading

    from integrations import deepseek_gateway

    stream_lines = [
        b'data: {"id":"chatcmpl-test","choices":[{"index":0,"delta":{"content":"hello"},"finish_reason":null}]}\n\n',
        b'data: {"id":"chatcmpl-test","choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":4,"completion_tokens":1,"total_tokens":5}}\n\n',
        b'data: [DONE]\n\n',
    ]
    captured = {}
    usage_events = []

    class FakeUpstream:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def __iter__(self):
            return iter(stream_lines)

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["headers"] = dict(request.header_items())
        return FakeUpstream()

    monkeypatch.setattr(deepseek_gateway.urllib.request, "urlopen", fake_urlopen)
    recorder = SimpleNamespace(record=lambda **kwargs: usage_events.append(kwargs))
    gateway = DeepSeekGateway(
        port=0,
        upstream_api_key="upstream-secret",
        gateway_api_key="local-secret",
        usage_recorder=recorder,
    )
    server = gateway.make_server()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        request_payload = {
            "model": DEFAULT_MODELS[0],
            "messages": [{"role": "user", "content": "hello"}],
            "stream": True,
        }
        client.request(
            "POST",
            "/v1/chat/completions",
            body=json.dumps(request_payload).encode("utf-8"),
            headers={
                "Authorization": "Bearer local-secret",
                "Content-Type": "application/json",
            },
        )
        response = client.getresponse()
        body = response.read()
        assert response.status == 200
        assert response.getheader("Content-Type").startswith("text/event-stream")
        assert b'"content":"hello"' in body
        assert b'"total_tokens":5' in body
        assert body.endswith(b'data: [DONE]\n\n')
        assert captured["payload"]["stream_options"]["include_usage"] is True
        assert usage_events[0]["status"] == "success"
        assert usage_events[0]["usage"]["total_tokens"] == 5
        client.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_observability_settings_loader_returns_gateway_usage_defaults():
    from config.loader import load_observability_settings

    settings = load_observability_settings()
    assert settings["enabled"] is True
    assert settings["path"] == "data/token_usage.jsonl"



def test_siwc_oauth_error_exposes_safe_error_code_and_redacts_secrets(monkeypatch):
    import io
    import urllib.error

    from integrations.openai_siwc import _post_form

    response_body = json.dumps({
        "error": "invalid_grant",
        "error_description": "Code authorization_code=one-time-secret is expired",
        "access_token": "must-not-appear",
    }).encode("utf-8")
    error = urllib.error.HTTPError(
        "https://auth.openai.com/api/accounts/oauth/token",
        400,
        "Bad Request",
        {},
        io.BytesIO(response_body),
    )
    monkeypatch.setattr(
        "integrations.openai_siwc.urllib.request.urlopen",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(error),
    )

    with pytest.raises(RuntimeError) as raised:
        _post_form("https://auth.openai.com/api/accounts/oauth/token", {"grant_type": "authorization_code"})

    message = str(raised.value)
    assert "HTTP 400" in message
    assert "invalid_grant" in message
    assert "[redacted]" in message
    assert "one-time-secret" not in message
    assert "must-not-appear" not in message

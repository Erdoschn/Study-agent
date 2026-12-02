from __future__ import annotations

import json

from examples import study_agent_unified_api as unified
from core.reasoner import OpenAICompatibleClient
from config.loader import get_model_config


class _Response:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, size=-1):
        return self.payload[:size]


def test_provider_model_discovery_adds_namespaced_models_and_keeps_configured_ones(monkeypatch):
    seen = []

    def fake_urlopen(request, timeout):
        seen.append((request.full_url, request.headers, timeout))
        return _Response({"data": [{"id": "qwen3-32b"}, {"id": "deepseek-r1"}, {"id": "qwen3-32b"}]})

    monkeypatch.setattr(unified.urllib.request, "urlopen", fake_urlopen)
    config = {
        "providers": {
            "HKUST_GEN_AI": {
                "type": "openai_compatible",
                "enabled": True,
                "base_url": "https://hkust.example/v1",
                "headers": {"api-key": "secret-value"},
            }
        },
        "models": {
            "known-qwen": {"provider": "HKUST_GEN_AI", "model": "qwen3-32b", "enabled": True}
        },
    }
    discovered, status = unified.discover_provider_models(config)

    assert "known-qwen" in discovered["models"]
    assert "auto:HKUST_GEN_AI:deepseek-r1" in discovered["models"]
    assert "auto:HKUST_GEN_AI:qwen3-32b" not in discovered["models"]
    assert discovered["models"]["auto:HKUST_GEN_AI:deepseek-r1"]["pricing_unknown"] is True
    assert status["HKUST_GEN_AI"]["ok"] is True
    assert status["HKUST_GEN_AI"]["count"] == 2
    assert seen[0][0] == "https://hkust.example/v1/models"
    assert seen[0][1].get("Api-key") == "secret-value"


def test_provider_discovery_failure_does_not_drop_existing_models(monkeypatch):
    def fail_urlopen(request, timeout):
        raise TimeoutError("provider timeout")

    monkeypatch.setattr(unified.urllib.request, "urlopen", fail_urlopen)
    config = {
        "providers": {
            "provider-a": {"type": "openai_compatible", "enabled": True, "base_url": "https://a.example/v1"}
        },
        "models": {
            "configured": {"provider": "provider-a", "model": "configured-model", "enabled": True}
        },
    }
    discovered, status = unified.discover_provider_models(config)
    assert "configured" in discovered["models"]
    assert status["provider-a"]["ok"] is False
    assert "Timeout" in status["provider-a"]["error"]


def test_provider_discovery_does_not_require_model_entries_and_uses_custom_api_key_header(monkeypatch):
    seen = []

    def fake_urlopen(request, timeout):
        seen.append(dict(request.headers))
        return _Response({"data": [{"id": "model-a"}, {"id": "model-b"}]})

    monkeypatch.setattr(unified.urllib.request, "urlopen", fake_urlopen)
    config = {
        "providers": {
            "gateway": {
                "type": "openai_compatible",
                "enabled": True,
                "base_url": "https://gateway.example/v1",
                "api_key": "secret-value",
                "api_key_header": "api-key",
            }
        }
    }

    discovered, status = unified.discover_provider_models(config)

    assert status["gateway"]["ok"] is True
    assert status["gateway"]["count"] == 2
    assert set(discovered["models"]) == {
        "auto:gateway:model-a",
        "auto:gateway:model-b",
    }
    assert seen[0].get("Api-key") == "secret-value"
    assert "Authorization" not in seen[0]


def test_provider_discovery_allows_openai_compatible_endpoint_without_api_key(monkeypatch):
    seen = []

    def fake_urlopen(request, timeout):
        seen.append(dict(request.headers))
        return _Response({"data": [{"id": "local-model"}]})

    monkeypatch.setattr(unified.urllib.request, "urlopen", fake_urlopen)
    config = {
        "providers": {
            "local": {
                "type": "openai_compatible",
                "enabled": True,
                "base_url": "http://127.0.0.1:1234/v1",
            }
        }
    }

    discovered, status = unified.discover_provider_models(config)

    assert status["local"]["ok"] is True
    assert "auto:local:local-model" in discovered["models"]
    assert "Authorization" not in seen[0]


class _ChatResponse:
    def __init__(self):
        self.payload = json.dumps({
            "choices": [{"message": {"content": "connected"}}]
        }).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, size=-1):
        return self.payload if size is None or size < 0 else self.payload[:size]


def test_chat_client_uses_configured_api_key_header(monkeypatch):
    seen = []

    def fake_urlopen(request, timeout):
        seen.append(request.headers)
        return _ChatResponse()

    monkeypatch.setattr("core.reasoner.urllib.request.urlopen", fake_urlopen)
    client = OpenAICompatibleClient(
        base_url="https://gateway.example/v1",
        api_key="secret-value",
        model="model-a",
        api_key_header="api-key",
    )

    assert client.generate("system", "question") == "connected"
    assert seen[0].get("Api-key") == "secret-value"
    assert "Authorization" not in seen[0]


def test_chat_client_does_not_send_empty_bearer_header(monkeypatch):
    seen = []

    def fake_urlopen(request, timeout):
        seen.append(request.headers)
        return _ChatResponse()

    monkeypatch.setattr("core.reasoner.urllib.request.urlopen", fake_urlopen)
    client = OpenAICompatibleClient(
        base_url="http://127.0.0.1:1234/v1",
        api_key="",
        model="local-model",
    )

    assert client.generate("system", "question") == "connected"
    assert "Authorization" not in seen[0]


def test_get_model_config_supports_provider_without_api_key():
    config = {
        "providers": {
            "local": {
                "type": "openai_compatible",
                "enabled": True,
                "base_url": "http://127.0.0.1:1234/v1",
                "api_key_header": "api-key",
            }
        },
        "models": {
            "local-model": {
                "enabled": True,
                "provider": "local",
                "model": "local-model",
            }
        },
    }

    result = get_model_config(config, "local-model")

    assert result["api_key"] == ""
    assert result["api_key_header"] == "api-key"

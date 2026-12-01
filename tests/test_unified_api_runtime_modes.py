from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

import examples.study_agent_unified_api as unified_api


def test_web_model_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("STUDY_AGENT_WEB_MODEL_ENABLED", raising=False)

    assert unified_api.is_web_model_enabled({}) is False
    assert unified_api.is_web_model_enabled({"web_model_enabled": False}) is False


def test_web_model_can_be_enabled_by_config_or_environment(monkeypatch):
    monkeypatch.delenv("STUDY_AGENT_WEB_MODEL_ENABLED", raising=False)
    assert unified_api.is_web_model_enabled({"web_model_enabled": True}) is True

    monkeypatch.setenv("STUDY_AGENT_WEB_MODEL_ENABLED", "1")
    assert unified_api.is_web_model_enabled({"web_model_enabled": False}) is True

    monkeypatch.setenv("STUDY_AGENT_WEB_MODEL_ENABLED", "0")
    assert unified_api.is_web_model_enabled({"web_model_enabled": True}) is False


def test_optional_web_agent_is_not_constructed_in_api_only_mode(monkeypatch):
    def unexpected_browser_start(_config):
        pytest.fail("browser-backed Agent must not be constructed in API-only mode")

    monkeypatch.setattr(unified_api, "build_web_agent", unexpected_browser_start)

    assert unified_api.build_optional_web_agent({}, enabled=False) is None


def test_api_backend_accepts_empty_models_and_excludes_browser_provider():
    config = {
        "providers": {
            "sail": {
                "type": "openai_compatible",
                "base_url": "https://api.sailresearch.com/v1",
                "api_key": "not-a-real-key",
                "enabled": True,
            },
            "deepseek_web": {
                "type": "browser",
                "url": "https://chat.deepseek.com/",
                "enabled": True,
            },
        },
    }

    api_config = unified_api.build_api_backend_config(config)

    assert list(api_config["providers"]) == ["sail"]
    assert api_config["models"] == {}


def test_dynamic_model_discovery_omits_web_model_in_api_only_mode(monkeypatch):
    upstream_model = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
    discovered_id = f"auto:sail:{upstream_model}"
    provider = {
        "type": "openai_compatible",
        "base_url": "https://api.sailresearch.com/v1",
        "api_key": "not-a-real-key",
        "enabled": True,
    }
    discovered_config = {
        "providers": {"sail": provider},
        "models": {
            discovered_id: {
                "provider": "sail",
                "model": upstream_model,
                "enabled": True,
                "paid": True,
                "discovered": True,
                "pricing_unknown": True,
            }
        },
    }
    monkeypatch.setattr(
        unified_api,
        "discover_provider_models",
        lambda *_args, **_kwargs: (discovered_config, {"sail": {"ok": True}}),
    )

    server = SimpleNamespace(
        web_model_enabled=False,
        api_model_available=False,
        base_api_backend_config={"providers": {"sail": provider}, "models": {}},
        model_catalog_refresh_lock=threading.Lock(),
        model_catalog_lock=threading.RLock(),
        model_catalog_status={},
        available_model_ids=[],
        single_model_configs={},
        api_backend_config={},
        hkust_model_ids=[],
    )

    result = unified_api.refresh_server_model_catalog(server)

    assert result["status"] == "ok"
    assert unified_api.MODEL_ID not in server.available_model_ids
    assert discovered_id in server.available_model_ids
    assert server.available_model_ids == [discovered_id]
    assert discovered_id in server.single_model_configs


def test_dynamic_model_discovery_keeps_web_model_when_explicitly_enabled(monkeypatch):
    provider = {
        "type": "openai_compatible",
        "base_url": "https://api.sailresearch.com/v1",
        "api_key": "not-a-real-key",
        "enabled": True,
    }
    discovered_config = {
        "providers": {"sail": provider},
        "models": {},
    }
    monkeypatch.setattr(
        unified_api,
        "discover_provider_models",
        lambda *_args, **_kwargs: (discovered_config, {"sail": {"ok": True}}),
    )

    server = SimpleNamespace(
        web_model_enabled=True,
        api_model_available=False,
        base_api_backend_config={"providers": {"sail": provider}, "models": {}},
        model_catalog_refresh_lock=threading.Lock(),
        model_catalog_lock=threading.RLock(),
        model_catalog_status={},
        available_model_ids=[],
        single_model_configs={},
        api_backend_config={},
        hkust_model_ids=[],
    )

    unified_api.refresh_server_model_catalog(server)

    assert unified_api.MODEL_ID in server.available_model_ids


def test_web_frontend_defaults_to_api_model_and_hides_disabled_web_toggle():
    source = (Path(__file__).resolve().parents[1] / "web" / "index.html").read_text(
        encoding="utf-8"
    )

    assert 'id="webModelToggle"' in source
    assert 'id="webModelToggle" class="web-toggle"' in source
    assert 'id="useWebModel" type="checkbox" checked' not in source
    assert "webModelEnabled:false,useWebModel:false" in source
    assert 'state.webModelEnabled=data.web_model_enabled===true' in source
    assert 'if(!state.webModelEnabled){state.useWebModel=false' in source

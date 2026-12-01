from __future__ import annotations

from pathlib import Path

from config.loader import configured_config_path
from core.model_capabilities import ModelCapabilityCache
from examples.study_agent_unified_api import configured_data_root


def test_provider_config_path_uses_desktop_user_config_directory(monkeypatch, tmp_path):
    config_dir = tmp_path / "profile" / "config"
    monkeypatch.setenv("STUDY_AGENT_CONFIG_DIR", str(config_dir))

    assert configured_config_path() == config_dir / "providers.json"


def test_model_capability_cache_uses_desktop_user_data_directory(monkeypatch, tmp_path):
    data_dir = tmp_path / "profile" / "data"
    monkeypatch.setenv("STUDY_AGENT_DATA_DIR", str(data_dir))

    cache = ModelCapabilityCache(tmp_path / "application")

    assert cache.path == data_dir / "model_capabilities.json"
    assert cache.snapshot()["count"] == 0


def test_unified_api_profile_data_root_uses_desktop_user_data_directory(monkeypatch, tmp_path):
    data_dir = tmp_path / "study-agent-user-data"
    monkeypatch.setenv("STUDY_AGENT_DATA_DIR", str(data_dir))

    assert configured_data_root() == data_dir

#!/usr/bin/env python3
"""Check a configured Sail OpenAI-compatible model.

Usage:
    python scripts/check_sail_model.py
    python scripts/check_sail_model.py --smoke-test
    python scripts/check_sail_model.py --model <local-model-name> --smoke-test

The default mode only checks authentication and the provider model catalogue.
Pass --smoke-test to make one real, billable Chat Completions request.
API keys and configured secret headers are never printed.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = ROOT / "src"
# Mirror main.py: the application package lives under src/, while config/core
# are rooted at the repository top level. Both paths must be importable when
# this script is launched directly as "python scripts/check_sail_model.py".
for import_root in (ROOT, SRC_ROOT):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from config.loader import load_config  # noqa: E402
from core.model_factory import ModelClientFactory  # noqa: E402
from core.model_registry import ModelRegistry  # noqa: E402


DEFAULT_MODEL_NAME = "sail-deepseek-v4.1-flash-1017"
MAX_CATALOG_BYTES = 2 * 1024 * 1024


def _redact(value: Any, secrets: list[str]) -> str:
    """Remove configured credentials from any diagnostic text."""
    message = str(value)
    for secret in secrets:
        if secret and len(secret) >= 4:
            message = message.replace(secret, "[REDACTED]")
    return message


def _load_target(model_name: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    config = load_config(refresh_remote_models=False)

    models = config.get("models", {})
    providers = config.get("providers", {})
    if not isinstance(models, dict) or not isinstance(providers, dict):
        raise ValueError("providers.json 中的 providers 和 models 必须是 JSON 对象。")

    model_config = models.get(model_name)
    if not isinstance(model_config, dict):
        choices = [
            name for name, item in models.items()
            if isinstance(item, dict)
            and (
                "sail" in str(item.get("provider", "")).casefold()
                or "sail" in str(item.get("model", "")).casefold()
            )
        ]
        hint = ", ".join(choices) if choices else "未找到 Sail 模型配置"
        raise KeyError(f"找不到本地模型配置 {model_name!r}；{hint}")

    provider_name = str(model_config.get("provider", "")).strip()
    provider = providers.get(provider_name)
    if not isinstance(provider, dict):
        raise KeyError(f"模型 {model_name!r} 指向不存在的 Provider：{provider_name!r}")
    if str(provider.get("type", "openai_compatible")).casefold() != "openai_compatible":
        raise ValueError(f"Provider {provider_name!r} 不是 OpenAI-compatible 类型。")
    if not provider.get("enabled", False):
        raise ValueError(f"Provider {provider_name!r} 未启用。")
    if not model_config.get("enabled", False):
        raise ValueError(f"模型 {model_name!r} 未启用。")

    raw_headers = provider.get("headers", {})
    if raw_headers is not None and not isinstance(raw_headers, dict):
        raise ValueError("Provider headers 必须是 JSON 对象。")

    api_key = provider.get("api_key")
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError(f"Provider {provider_name!r} 缺少有效的 api_key。")
    base_url = str(provider.get("base_url", "")).strip().rstrip("/")
    if not base_url.startswith(("https://", "http://")):
        raise ValueError(f"Provider {provider_name!r} 的 base_url 无效。")
    model_id = str(model_config.get("model", "")).strip()
    if not model_id:
        raise ValueError(f"模型 {model_name!r} 缺少上游 model ID。")

    return config, model_config, provider


def _request_headers(provider: dict[str, Any]) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    custom = provider.get("headers", {})
    if custom is not None and not isinstance(custom, dict):
        raise ValueError("Provider headers 必须是 JSON 对象。")
    if isinstance(custom, dict):
        headers.update({str(key): str(value) for key, value in custom.items()})
    if "Authorization" not in headers:
        headers["Authorization"] = "Bearer " + str(provider["api_key"])
    return headers


def _check_catalog(
    provider: dict[str, Any],
    model_config: dict[str, Any],
) -> tuple[list[str], int]:
    base_url = str(provider["base_url"]).rstrip("/")
    headers = _request_headers(provider)
    request = urllib.request.Request(
        base_url + "/models",
        headers=headers,
        method="GET",
    )
    configured_timeout = int(provider.get("timeout", 30))
    timeout = min(max(configured_timeout, 5), 30)

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            raw = response.read(MAX_CATALOG_BYTES + 1)
    except urllib.error.HTTPError as exc:
        detail = exc.read(2048).decode("utf-8", errors="replace")
        raise RuntimeError(f"模型目录请求失败：HTTP {exc.code}: {detail[:500]}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(
            f"模型目录连接失败：{type(exc).__name__}: {exc}"
        ) from None

    if len(raw) > MAX_CATALOG_BYTES:
        raise RuntimeError("模型目录响应超过 2 MiB，已停止读取。")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"模型目录返回的不是有效 JSON：{exc}") from None

    entries = payload.get("data", []) if isinstance(payload, dict) else []
    if not isinstance(entries, list):
        raise RuntimeError("模型目录格式异常：data 字段必须是数组。")
    model_ids = sorted({
        str(item.get("id", "")).strip()
        for item in entries
        if isinstance(item, dict) and str(item.get("id", "")).strip()
    })
    expected = str(model_config.get("model", "")).strip()
    if expected not in model_ids:
        sample = ", ".join(model_ids[:20]) if model_ids else "(目录为空)"
        raise RuntimeError(
            f"模型 {expected!r} 未出现在 Provider 的 /models 目录中。"
            f"目录返回的模型（最多显示 20 个）：{sample}"
        )
    return model_ids, status


def run_smoke_test(config: dict[str, Any], model_name: str) -> str:
    registry = ModelRegistry(config)
    model = registry.get(model_name)
    factory = ModelClientFactory(config)
    try:
        client = factory.create(model)
        # Keep the prompt tiny. The existing client does not expose max_tokens.
        response = client.generate(
            system_prompt="You are a connectivity test. Follow the user's instruction exactly.",
            user_prompt="Reply with exactly: SAIL_OK",
        )
        response = response.strip()
        if not response:
            raise RuntimeError("API 请求成功，但模型返回了空内容。")
        if "SAIL_OK" not in response:
            raise RuntimeError(
                "API 请求成功，但模型没有返回预期标记 SAIL_OK；"
                f"实际响应：{response[:200]}"
            )
        return response
    finally:
        factory.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="检查 config/providers.json 中配置的 Sail 模型。"
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL_NAME,
        help=f"本地 models 配置名（默认：{DEFAULT_MODEL_NAME}）",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="额外发起一次真实推理请求；会消耗少量 API 用量。",
    )
    args = parser.parse_args()

    secrets: list[str] = []
    try:
        config, model_config, provider = _load_target(args.model)
        api_key = provider.get("api_key")
        if isinstance(api_key, str):
            secrets.append(api_key)
        custom_headers = provider.get("headers", {})
        if isinstance(custom_headers, dict):
            secrets.extend(
                str(value) for key, value in custom_headers.items()
                if str(key).casefold() not in {"x-sail-service-tier", "content-type", "accept"}
            )

        provider_name = str(model_config.get("provider", "unknown"))
        model_id = str(model_config.get("model", ""))
        configured_headers = provider.get("headers") or {}
        tier = next(
            (
                str(value)
                for key, value in configured_headers.items()
                if str(key).casefold() == "x-sail-service-tier"
            ),
            "provider default",
        )

        print(f"Provider: {provider_name}")
        print(f"Model: {model_id}")
        print(f"Service tier: {tier}")
        print("Checking API authentication and /models catalogue ...")

        model_ids, status = _check_catalog(provider, model_config)
        print(f"Connection and model catalogue: OK (HTTP {status})")
        print(f"Models returned by provider: {len(model_ids)}")

        if not args.smoke_test:
            print("No inference request was sent; no model-generation usage was incurred.")
            print("To test real inference, run again with --smoke-test.")
            return 0

        print("Sending one small Chat Completions smoke-test request ...")
        response = run_smoke_test(config, args.model)
        print("Chat Completions: OK")
        print("Model response:", response[:300])
        print("SAIL SMOKE TEST PASSED")
        return 0

    except Exception as exc:
        message = _redact(f"{type(exc).__name__}: {exc}", secrets)
        print("SAIL CHECK FAILED:", message, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

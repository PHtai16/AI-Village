"""Unit tests for the 10-provider catalog, durable .env helper, HTTP adapters, and live model discovery."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import requests

from api.launcher import load_dotenv_safe, upsert_dotenv_secret
from engines.antigravity.diagnostics import redact_secrets
from engines.catalog import (
    get_provider_catalog_entry,
    list_provider_catalog,
    suggest_env_var_name,
)
from engines.connections import EngineConnectionRef, EnvCredentialResolver
from engines.contract import EngineRequest
from engines.providers.http_adapters import (
    AnthropicMessagesAdapter,
    OpenAICompatibleAdapter,
    discover_provider_models,
)


class _DummyResponse:
    def __init__(self, status_code: int, payload: Any = None, text: str = "", headers: dict[str, str] | None = None):
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self.headers = headers or {}

    def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def test_catalog_contains_ten_providers_with_clean_models() -> None:
    catalog = list_provider_catalog()
    provider_ids = [entry.provider_id for entry in catalog]
    assert provider_ids == [
        "google_gemini",
        "anthropic",
        "deepseek",
        "openai",
        "xai",
        "mistral",
        "groq",
        "openrouter",
        "ollama",
        "antigravity",
    ]
    for entry in catalog:
        assert redact_secrets(entry.display_name) == entry.display_name
        assert get_provider_catalog_entry(entry.provider_id) is not None
        if entry.provider_id != "antigravity":
            assert any(m.recommended and not m.deprecated for m in entry.models)
        seen_ids: set[str] = set()
        for model in entry.models:
            assert model.model_id not in seen_ids
            seen_ids.add(model.model_id)
            assert redact_secrets(model.model_id) == model.model_id


def test_suggest_env_var_name_deterministic() -> None:
    assert suggest_env_var_name("anthropic", "anthropic_main") == "ANTHROPIC_API_KEY"
    assert suggest_env_var_name("deepseek", "deepseek_primary") == "DEEPSEEK_API_KEY"
    custom = suggest_env_var_name("google_gemini", "gemini_backup_2")
    assert custom == "AIV_GOOGLE_GEMINI_GEMINI_BACKUP_2_KEY"


def test_upsert_dotenv_secret_round_trip_and_injection_guard(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("# Header comment\nEXISTING_VAR=keep_me\nGEMINI_API_KEY=old\n", encoding="utf-8")

    upsert_dotenv_secret(env_file, "GEMINI_API_KEY", "sk-test-new-value-12345")
    upsert_dotenv_secret(env_file, "DEEPSEEK_API_KEY", "ds key with #hash")

    text = env_file.read_text(encoding="utf-8")
    assert "# Header comment" in text
    assert "EXISTING_VAR=keep_me" in text
    assert "GEMINI_API_KEY=sk-test-new-value-12345" in text

    loaded: dict[str, str] = {}
    keys = load_dotenv_safe(env_file, environ=loaded)
    assert set(keys) == {"EXISTING_VAR", "GEMINI_API_KEY", "DEEPSEEK_API_KEY"}
    assert loaded["GEMINI_API_KEY"] == "sk-test-new-value-12345"
    assert loaded["DEEPSEEK_API_KEY"] == "ds key with #hash"

    resolver = EnvCredentialResolver(environ={}, dotenv_path=env_file)
    assert resolver.is_configured("env:DEEPSEEK_API_KEY") is True
    assert resolver.resolve_secret("env:DEEPSEEK_API_KEY") == "ds key with #hash"

    with pytest.raises(ValueError, match="single-line"):
        upsert_dotenv_secret(env_file, "OPENAI_API_KEY", "sk-123\nINJECTED=evil")
    with pytest.raises(ValueError, match="env_var_name"):
        upsert_dotenv_secret(env_file, "invalid-name", "sk-123")


def test_openai_compatible_adapter_happy_and_error_paths() -> None:
    fake_secret = "sk-deepseek-secret-unit-test-999"
    captured_calls: list[dict[str, Any]] = []

    def fake_post(url: str, *, headers: dict[str, str], json: dict[str, Any], timeout: float) -> _DummyResponse:
        captured_calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        return _DummyResponse(
            200,
            payload={
                "choices": [
                    {
                        "message": {
                            "content": "DeepSeek answer",
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {"name": "search_docs", "arguments": '{"q": "v4"}'},
                                }
                            ],
                        }
                    }
                ],
                "usage": {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20},
            },
        )

    adapter = OpenAICompatibleAdapter(
        provider_id="deepseek",
        adapter_id="deepseek_api",
        default_base_url="https://api.deepseek.com/v1",
        credential_resolver=EnvCredentialResolver(environ={"DEEPSEEK_API_KEY": fake_secret}),
        http_post=fake_post,
    )
    conn = EngineConnectionRef(
        connection_id="deepseek_main",
        provider_id="deepseek",
        adapter_id="deepseek_api",
        default_model_id="deepseek-flash",
        enabled_models=["deepseek-flash", "deepseek-v4-pro"],
        credential_ref="env:DEEPSEEK_API_KEY",
    )
    res = adapter.execute(EngineRequest(prompt="Explain DeepSeek V4"), connection=conn)
    assert res.status == "SUCCEEDED"
    assert res.response_text == "DeepSeek answer"
    assert len(res.tool_call_proposals) == 1
    assert res.tool_call_proposals[0].executed is False
    assert res.telemetry.total_tokens == 20
    assert res.telemetry.actual_cost_usd is None
    assert captured_calls[0]["url"] == "https://api.deepseek.com/v1/chat/completions"

    # Error path must scrub secrets and classify 401 -> AUTH_ERROR
    def fake_err_post(*args: Any, **kwargs: Any) -> _DummyResponse:
        return _DummyResponse(401, text=f"Invalid token {fake_secret}")

    err_adapter = OpenAICompatibleAdapter(
        provider_id="deepseek",
        adapter_id="deepseek_api",
        default_base_url="https://api.deepseek.com/v1",
        credential_resolver=EnvCredentialResolver(environ={"DEEPSEEK_API_KEY": fake_secret}),
        http_post=fake_err_post,
    )
    err_res = err_adapter.execute(EngineRequest(prompt="test"), connection=conn)
    assert err_res.status == "FAILED"
    assert err_res.error is not None
    assert err_res.error.error_code == "AUTH_ERROR"
    assert fake_secret not in err_res.error.message
    assert fake_secret not in err_res.error.redacted_details

    # Data locality enforcement: cloud adapter blocks local_only, Ollama allows local_only
    blocked_local = adapter.execute(EngineRequest(prompt="hi", data_locality="local_only"), connection=conn)
    assert blocked_local.status == "BLOCKED"
    assert blocked_local.error is not None
    assert blocked_local.error.error_code == "DATA_BOUNDARY_VIOLATION"

    ollama = OpenAICompatibleAdapter(
        provider_id="ollama",
        adapter_id="ollama_api",
        default_base_url="http://127.0.0.1:11434",
        requires_api_key=False,
        data_residency="local",
        http_post=fake_post,
    )
    ollama_conn = EngineConnectionRef(
        connection_id="ollama_local",
        provider_id="ollama",
        default_model_id="qwen3-coder:30b",
    )
    ollama_ok = ollama.execute(EngineRequest(prompt="local ok", data_locality="local_only"), connection=ollama_conn)
    assert ollama_ok.status == "SUCCEEDED"


def test_anthropic_adapter_contract_and_secret_scrubbing() -> None:
    fake_secret = "sk-ant-api03-secret-test-value"
    captured: dict[str, Any] = {}

    def fake_post(url: str, *, headers: dict[str, str], json: dict[str, Any], timeout: float) -> _DummyResponse:
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return _DummyResponse(
            200,
            payload={
                "content": [
                    {"type": "text", "text": "Claude Opus 5.5 ok"},
                    {"type": "tool_use", "id": "tu_1", "name": "read_file", "input": {"path": "README.md"}},
                ],
                "usage": {"input_tokens": 15, "output_tokens": 10},
            },
        )

    adapter = AnthropicMessagesAdapter(
        credential_resolver=EnvCredentialResolver(environ={"ANTHROPIC_API_KEY": fake_secret}),
        http_post=fake_post,
    )
    conn = EngineConnectionRef(
        connection_id="anthropic_main",
        provider_id="anthropic",
        default_model_id="claude-opus-5-5",
        credential_ref="env:ANTHROPIC_API_KEY",
    )
    res = adapter.execute(EngineRequest(prompt="Hello Claude"), connection=conn)
    assert res.status == "SUCCEEDED"
    assert res.response_text == "Claude Opus 5.5 ok"
    assert res.tool_call_proposals[0].tool_name == "read_file"
    assert res.telemetry.total_tokens == 25
    assert res.telemetry.actual_cost_usd is None
    assert captured["headers"]["x-api-key"] == fake_secret
    assert captured["headers"]["anthropic-version"] == "2023-06-01"


def test_discover_provider_models_variants_and_ssrf_guard() -> None:
    gemini_secret = "AIzaSyMockDiscoverySecretKey1234567890"
    seen_urls: list[str] = []
    seen_headers: list[dict[str, str]] = []

    def fake_get(url: str, *, headers: dict[str, str], timeout: float) -> _DummyResponse:
        seen_urls.append(url)
        seen_headers.append(headers)
        if "generativelanguage" in url:
            return _DummyResponse(
                200,
                payload={
                    "models": [
                        {
                            "name": "models/gemini-4-carbon",
                            "displayName": "Gemini 4 Carbon",
                            "supportedGenerationMethods": ["generateContent"],
                        },
                        {
                            "name": "models/ignored-aqa",
                            "displayName": "AQA",
                            "supportedGenerationMethods": ["generateAnswer"],
                        },
                    ]
                },
            )
        if "11434/api/tags" in url:
            return _DummyResponse(200, payload={"models": [{"name": "qwen3-coder:30b"}]})
        return _DummyResponse(200, payload={"data": [{"id": "deepseek-flash", "owned_by": "deepseek"}]})

    gem = discover_provider_models("google_gemini", api_key=gemini_secret, http_get=fake_get)
    assert gem.source == "live_api"
    assert [m.model_id for m in gem.models] == ["gemini-4-carbon"]
    assert gemini_secret not in seen_urls[0]
    assert seen_headers[0]["x-goog-api-key"] == gemini_secret

    ol = discover_provider_models("ollama", http_get=fake_get)
    assert ol.source == "live_api"
    assert [m.model_id for m in ol.models] == ["qwen3-coder:30b"]

    ds = discover_provider_models("deepseek", api_key="sk-ds-123", http_get=fake_get)
    assert ds.source == "live_api"
    assert [m.model_id for m in ds.models] == ["deepseek-flash"]

    ag = discover_provider_models("antigravity")
    assert ag.source == "unavailable"

    no_key = discover_provider_models("anthropic", api_key=None)
    assert no_key.source == "unavailable"

    # SSRF block for plain http non-loopback endpoint
    with pytest.raises(ValueError, match="loopback"):
        discover_provider_models("openai", endpoint_url="http://example.com/v1", api_key="sk-123", http_get=fake_get)

    def raise_timeout(*args: Any, **kwargs: Any) -> _DummyResponse:
        raise requests.Timeout("timed out with sk-secret-abc")

    timeout_res = discover_provider_models("openai", api_key="sk-secret-abc", http_get=raise_timeout)
    assert timeout_res.source == "unavailable"
    assert "sk-secret-abc" not in timeout_res.detail

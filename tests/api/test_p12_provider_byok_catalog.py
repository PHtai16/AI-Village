"""Phase 12 API integration tests for 10-provider catalog, model selection, discovery, and durable .env BYOK."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver, assert_no_leaked_secrets_in_payload
from api.bootstrap import build_application_container, shutdown_application
from engines.providers.http_adapters import DiscoveredModel, ModelDiscoveryResult
from tests.api.conftest import REPO_ROOT, build_test_config


def _build_real_client_bundle(cfg: Any) -> tuple[Any, TestClient]:
    container = build_application_container(cfg)
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    return container, app


def _approve_and_retry(client: TestClient, method: str, url: str, payload: dict[str, Any], reason: str) -> Any:
    first = getattr(client, method)(url, json=payload)
    assert first.status_code == 409, first.text
    approval_id = first.json()["detail"]["approval_id"]
    dec = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        json={"decision": "APPROVED", "reason": reason},
    )
    assert dec.status_code == 200, dec.text
    retry_payload = {**payload, "approval_id": approval_id}
    return getattr(client, method)(url, json=retry_payload)


def test_p12_catalog_endpoint_lists_ten_safe_providers(tmp_path: Path) -> None:
    cfg = build_test_config(tmp_path, "catalog_read")
    container, app = _build_real_client_bundle(cfg)
    try:
        with TestClient(app) as client:
            res = client.get("/api/v1/providers/catalog")
            assert res.status_code == 200
            data = res.json()
            assert_no_leaked_secrets_in_payload(data)
            assert [entry["provider_id"] for entry in data] == [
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
            assert any(m["model_id"] == "gemini-4-carbon" for m in data[0]["models"])
            assert any(m["model_id"] == "claude-opus-5-5" for m in data[1]["models"])
            assert any(m["model_id"] == "deepseek-flash" for m in data[2]["models"])
    finally:
        shutdown_application(container)


def test_p12_durable_env_persistence_and_simulated_restart(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("CUSTOM_DS_KEY", raising=False)
    fake_deepseek_key = "sk-deepseek-durable-secret-test-987654"
    repo_env_before = (REPO_ROOT / ".env").read_text(encoding="utf-8") if (REPO_ROOT / ".env").is_file() else None

    cfg = build_test_config(tmp_path, "durable_byok")
    container1, app1 = _build_real_client_bundle(cfg)
    try:
        with TestClient(app1) as client:
            payload = {
                "provider_id": "deepseek",
                "connection_id": "deepseek_main",
                "display_name": "DeepSeek Primary",
                "enabled_models": ["deepseek-flash", "deepseek-v4-pro"],
                "quota_scope_note": "account_shared",
                "api_key": fake_deepseek_key,
            }
            # 1. Approval gate blocks before writing .env
            first = client.post("/api/v1/providers/connections", json=payload)
            assert first.status_code == 409
            isolated_env = cfg.runtime_dir / ".env"
            assert not isolated_env.exists()

            apr_id = first.json()["detail"]["approval_id"]
            assert (
                client.post(
                    f"/api/v1/approvals/{apr_id}/decide",
                    json={"decision": "APPROVED", "reason": "Approve durable DeepSeek BYOK"},
                ).status_code
                == 200
            )
            created_res = client.post("/api/v1/providers/connections", json={**payload, "approval_id": apr_id})
            assert created_res.status_code == 201, created_res.text
            created = created_res.json()
            assert created["credential_status"] == "CONFIGURED"
            assert created["masked_identifier"] == "configured (masked)"
            assert created["storage_kind"] == "env_var"
            assert created["default_model_id"] == "deepseek-flash"
            assert created["enabled_models"] == ["deepseek-flash", "deepseek-v4-pro"]
            assert "credential_ref" not in created
            assert_no_leaked_secrets_in_payload(created)
            assert fake_deepseek_key not in created_res.text

            # 2. Verify key written only to isolated runtime_dir/.env, zero raw key in SQLite or os.environ
            assert isolated_env.is_file()
            assert f"DEEPSEEK_API_KEY={fake_deepseek_key}" in isolated_env.read_text(encoding="utf-8")
            assert fake_deepseek_key.encode("utf-8") not in cfg.db_path.read_bytes()
            assert "DEEPSEEK_API_KEY" not in os.environ

            # 3. Verify PATCH updates enabled_models, default_model_id, and rotates key cleanly
            updated_res = _approve_and_retry(
                client,
                "patch",
                "/api/v1/providers/connections/deepseek/deepseek_main",
                {
                    "enabled_models": ["deepseek-v4-pro", "deepseek-flash"],
                    "default_model_id": "deepseek-v4-pro",
                    "api_key": "sk-deepseek-rotated-secret-555",
                },
                "Update ticked DeepSeek models and rotate key",
            )
            assert updated_res.status_code == 200, updated_res.text
            updated = updated_res.json()
            assert updated["default_model_id"] == "deepseek-v4-pro"
            assert updated["enabled_models"] == ["deepseek-v4-pro", "deepseek-flash"]
            assert updated["storage_kind"] == "env_var"
            assert "sk-deepseek-rotated-secret-555" in isolated_env.read_text(encoding="utf-8")
    finally:
        shutdown_application(container1)

    # 4. Simulate full server restart from disk with a brand-new ApplicationContainer
    container2, app2 = _build_real_client_bundle(cfg)
    try:
        with TestClient(app2) as client2:
            conns = client2.get("/api/v1/providers/connections").json()
            ds = next(item for item in conns if item["connection_id"] == "deepseek_main")
            assert ds["credential_status"] == "CONFIGURED"
            assert ds["storage_kind"] == "env_var"
            assert ds["default_model_id"] == "deepseek-v4-pro"
            assert ds["enabled_models"] == ["deepseek-v4-pro", "deepseek-flash"]

            # Also verify simultaneous env_var_name + api_key writes to the named var
            custom_res = _approve_and_retry(
                client2,
                "post",
                "/api/v1/providers/connections",
                {
                    "provider_id": "deepseek",
                    "connection_id": "deepseek_alt",
                    "env_var_name": "CUSTOM_DS_KEY",
                    "api_key": "sk-custom-var-secret-777",
                    "enabled_models": ["deepseek-flash"],
                },
                "Add named env var connection with api_key",
            )
            assert custom_res.status_code == 201, custom_res.text
            assert "CUSTOM_DS_KEY=sk-custom-var-secret-777" in (cfg.runtime_dir / ".env").read_text(encoding="utf-8")

            # Verify memory_only mode never writes to .env
            mem_res = _approve_and_retry(
                client2,
                "post",
                "/api/v1/providers/connections",
                {
                    "provider_id": "openai",
                    "connection_id": "openai_ephemeral",
                    "storage_mode": "memory_only",
                    "api_key": "sk-mem-only-ephemeral-888",
                    "enabled_models": ["gpt-6.2-astra"],
                },
                "Add ephemeral RAM connection",
            )
            assert mem_res.status_code == 201, mem_res.text
            mem_json = mem_res.json()
            assert mem_json["storage_kind"] == "memory_only"
            assert mem_json["credential_status"] == "CONFIGURED"
            assert "sk-mem-only-ephemeral-888" not in (cfg.runtime_dir / ".env").read_text(encoding="utf-8")
    finally:
        shutdown_application(container2)

    repo_env_after = (REPO_ROOT / ".env").read_text(encoding="utf-8") if (REPO_ROOT / ".env").is_file() else None
    assert repo_env_after == repo_env_before


def test_p12_discover_models_endpoint_uses_saved_key_and_redacts(tmp_path: Path, monkeypatch: Any) -> None:
    cfg = build_test_config(tmp_path, "discover_models")
    container, app = _build_real_client_bundle(cfg)
    captured: dict[str, Any] = {}

    def fake_discover(
        provider_id: str,
        *,
        endpoint_url: str | None = None,
        api_key: str | None = None,
        timeout_seconds: float = 10.0,
    ) -> ModelDiscoveryResult:
        captured["provider_id"] = provider_id
        captured["endpoint_url"] = endpoint_url
        captured["api_key"] = api_key
        return ModelDiscoveryResult(
            provider_id=provider_id,
            source="live_api",
            models=[DiscoveredModel(model_id="claude-opus-5-5", display_name="Claude Opus 5.5", owned_by="anthropic")],
            detail="Loaded 1 model.",
            endpoint_checked=endpoint_url or "https://api.anthropic.com/v1/models",
        )

    monkeypatch.setattr("api.routes_resources.discover_provider_models", fake_discover)
    secret_val = "sk-ant-saved-secret-discover-999"
    try:
        with TestClient(app) as client:
            created = _approve_and_retry(
                client,
                "post",
                "/api/v1/providers/connections",
                {
                    "provider_id": "anthropic",
                    "connection_id": "anthropic_main",
                    "enabled_models": ["claude-sonnet-5-5"],
                    "api_key": secret_val,
                },
                "Approve Anthropic connection for discovery",
            )
            assert created.status_code == 201

            disc_res = client.post(
                "/api/v1/providers/models/discover",
                json={"provider_id": "anthropic", "connection_id": "anthropic_main"},
            )
            assert disc_res.status_code == 200, disc_res.text
            payload = disc_res.json()
            assert payload["source"] == "live_api"
            assert payload["models"][0]["model_id"] == "claude-opus-5-5"
            assert captured["api_key"] == secret_val
            assert secret_val not in disc_res.text
            assert_no_leaked_secrets_in_payload(payload)
    finally:
        shutdown_application(container)

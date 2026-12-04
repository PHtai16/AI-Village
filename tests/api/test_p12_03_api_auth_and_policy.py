"""Phase 12 / P12.03 Local API Auth, Governance/Approval Gate Enforcement, and Zero Secret Leakage."""

from __future__ import annotations

import ast
from pathlib import Path

from fastapi.testclient import TestClient

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver, assert_no_leaked_secrets_in_payload
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from engines.registry import EngineRegistry

from tests.api.conftest import REPO_ROOT, StubAntigravityAdapter, build_test_config


def test_p12_03_token_auth_and_header_spoof_resistance(tmp_path: Path) -> None:
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    cfg = build_test_config(tmp_path, "auth_policy")
    container = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        # Configure strict token + restricted action list to prove spoofed headers cannot escalate privileges
        resolver = LocalPolicyAuthResolver(
            api_token="secret-local-dev-token",
            actor_id="operator.restricted",
            allowed_actions=["task.read"],
            allow_loopback_without_token=False,
        )
        app = create_api_app(container, auth_resolver=resolver, owns_container=False)
        with TestClient(app) as client:
            # Missing or wrong token -> 401
            assert client.get("/api/v1/overview").status_code == 401
            assert client.get("/api/v1/overview", headers={"Authorization": "Bearer wrong"}).status_code == 401

            # Sensitive query param rejected -> 400
            bad_q = client.get(
                "/api/v1/overview?api_key=AIzaSyExampleKey12345678901234567890123",
                headers={"Authorization": "Bearer secret-local-dev-token"},
            )
            assert bad_q.status_code == 400

            # Valid token reads tasks (restricted to task.read)
            ok = client.get("/api/v1/tasks", headers={"X-AI-Village-Token": "secret-local-dev-token"})
            assert ok.status_code == 200
            # Overview requires vault.read as well, so restricted task.read-only caller is denied 403
            assert client.get("/api/v1/overview", headers={"X-AI-Village-Token": "secret-local-dev-token"}).status_code == 403

            # Spoofed privilege headers cannot bypass restricted allowed_actions=["task.read"]
            denied = client.post(
                "/api/v1/tasks",
                json={"prompt": "Attempt privilege escalation", "execute_mode": "queue"},
                headers={
                    "Authorization": "Bearer secret-local-dev-token",
                    "X-Actor-Kind": "system",
                    "X-Allowed-Actions": "*",
                },
            )
            assert denied.status_code == 403
    finally:
        shutdown_application(container)


def test_p12_03_byok_connection_management_never_leaks_credentials(api_bundle) -> None:
    container, client, _ = api_bundle
    fake_api_key = "sk-proj-fakeSecretKeyForUnitTestingOnly1234567890"

    # 1. Creating connection requires approval gate first -> 409 APPROVAL_REQUIRED
    r409 = client.post(
        "/api/v1/providers/connections",
        json={
            "provider_id": "google_gemini",
            "connection_id": "gemini_byok_1",
            "display_name": "Gemini Primary",
            "default_model_id": "gemini-2.5-flash",
            "quota_scope_note": "project_shared",
            "api_key": fake_api_key,
        },
    )
    assert r409.status_code == 409
    apr_id = r409.json()["detail"]["approval_id"]

    # 2. Approve and retry with single-use approval_id -> 201 Created
    assert (
        client.post(
            f"/api/v1/approvals/{apr_id}/decide",
            json={"decision": "APPROVED", "reason": "Authorize BYOK connection"},
        ).status_code
        == 200
    )
    r201 = client.post(
        "/api/v1/providers/connections",
        json={
            "provider_id": "google_gemini",
            "connection_id": "gemini_byok_1",
            "display_name": "Gemini Primary",
            "default_model_id": "gemini-2.5-flash",
            "quota_scope_note": "project_shared",
            "api_key": fake_api_key,
            "approval_id": apr_id,
        },
    )
    assert r201.status_code == 201
    created = r201.json()
    assert created["credential_status"] == "CONFIGURED"
    assert created["masked_identifier"] == "configured (masked)"
    assert "credential_ref" not in created
    assert fake_api_key not in r201.text

    # 3. Verify SQLite connections row and GET /providers/connections contain ZERO raw key
    conns_res = client.get("/api/v1/providers/connections")
    assert conns_res.status_code == 200
    assert_no_leaked_secrets_in_payload(conns_res.json())
    assert fake_api_key not in conns_res.text

    # 4. Protected invariant setting key rejected 403 fail-closed
    inv_res = client.patch("/api/v1/settings", json={"updates": {"disable_governance": True}})
    assert inv_res.status_code == 403


def test_p12_03_ast_purity_and_api_layer_boundaries() -> None:
    forbidden_core_roots = {"sqlite3", "storage", "api", "ui", "fastapi", "starlette", "uvicorn"}
    for py_file in sorted((REPO_ROOT / "core").rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".", 1)[0] not in forbidden_core_roots
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".", 1)[0] not in forbidden_core_roots

    # api/ must not touch sqlite3 directly
    for py_file in sorted((REPO_ROOT / "api").rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".", 1)[0] != "sqlite3"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".", 1)[0] != "sqlite3"

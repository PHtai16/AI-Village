"""Tests for Phase 18 Batch B (P18.06 streaming/cancel, P18.07 failover/tier routing, P18.08 pricing)."""

from __future__ import annotations

import threading
from typing import Any

from engines.connections import EngineConnectionRef, EnvCredentialResolver
from engines.contract import EngineErrorCode, EngineEvent, EngineRequest
from engines.pricing import estimate_cost_usd
from engines.provider_manager import ProviderManagementService
from engines.providers.http_adapters import AnthropicMessagesAdapter, OpenAICompatibleAdapter
from engines.registry import EngineRegistry


class _StreamResponse:
    def __init__(self, status_code: int, lines: list[str]) -> None:
        self.status_code = status_code
        self._lines = lines
        self.text = ""
        self.headers: dict[str, str] = {}
        self.closed = False

    def iter_lines(self, decode_unicode: bool = True):
        _ = decode_unicode
        for line in self._lines:
            yield line

    def close(self) -> None:
        self.closed = True


class _JsonResponse:
    def __init__(self, status_code: int, payload: Any, text: str = "", headers: dict[str, str] | None = None) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self.headers = headers or {}

    def json(self) -> Any:
        return self._payload


def test_p18_06_openai_and_anthropic_sse_streaming_and_cancellation() -> None:
    events: list[EngineEvent] = []
    lines = [
        ": keep-alive",
        "",
        'data: {"choices":[{"delta":{"content":"Hello "}}]}',
        'data: {"choices":[{"delta":{"content":"world"}}],"usage":{"prompt_tokens":4,"completion_tokens":2,"total_tokens":6}}',
        "data: [DONE]",
    ]
    adapter = OpenAICompatibleAdapter(
        provider_id="deepseek",
        adapter_id="deepseek_api",
        default_base_url="https://api.deepseek.com/v1",
        credential_resolver=EnvCredentialResolver(environ={"DEEPSEEK_API_KEY": "sk-test-stream"}),
        http_post=lambda *a, **kw: _StreamResponse(200, lines),
    )
    conn = EngineConnectionRef(
        connection_id="ds_1",
        provider_id="deepseek",
        default_model_id="deepseek-flash",
        credential_ref="env:DEEPSEEK_API_KEY",
    )
    res = adapter.execute_cancellable(
        EngineRequest(prompt="stream please", metadata={"stream": True}),
        connection=conn,
        on_event=events.append,
    )
    assert res.status == "SUCCEEDED"
    assert res.response_text == "Hello world"
    assert res.telemetry.total_tokens == 6
    assert res.telemetry.actual_cost_usd is None
    assert [e.text_delta for e in events if e.event_type == "text_delta"] == ["Hello ", "world"]

    # Mid-stream cancel closes response and returns CANCELLED.
    cancel_ev = threading.Event()
    resp_holder: list[_StreamResponse] = []

    class _CancelMidStreamResponse(_StreamResponse):
        def iter_lines(self, decode_unicode: bool = True):
            _ = decode_unicode
            yield 'data: {"type":"message_start","message":{"usage":{"input_tokens":5}}}'
            cancel_ev.set()
            yield 'data: {"type":"content_block_delta","delta":{"text":"ignored"}}'

    def _anth_post(*args: Any, **kwargs: Any) -> _CancelMidStreamResponse:
        r = _CancelMidStreamResponse(200, [])
        resp_holder.append(r)
        return r

    anth = AnthropicMessagesAdapter(
        credential_resolver=EnvCredentialResolver(environ={"ANTHROPIC_API_KEY": "sk-ant-cancel"}),
        http_post=_anth_post,
    )
    anth_conn = EngineConnectionRef(
        connection_id="anth_1",
        provider_id="anthropic",
        default_model_id="claude-sonnet-5-5",
        credential_ref="env:ANTHROPIC_API_KEY",
    )
    cancelled_res = anth.execute_cancellable(
        EngineRequest(prompt="cancel mid stream", metadata={"stream": True}),
        connection=anth_conn,
        cancel_event=cancel_ev,
    )
    assert cancelled_res.status == "CANCELLED"
    assert cancelled_res.error is not None
    assert cancelled_res.error.error_code == "CANCELLED"
    assert resp_holder[0].closed is True


def test_p18_07_and_p18_05_quota_failover_and_tier_routing() -> None:
    calls: list[str] = []

    def _post(url: str, *, headers: dict[str, str], json: dict[str, Any], timeout: float) -> _JsonResponse:
        _ = timeout
        auth = headers.get("Authorization", "")
        calls.append(auth)
        if "key1" in auth:
            return _JsonResponse(429, {}, text="quota exceeded", headers={"Retry-After": "30"})
        return _JsonResponse(
            200,
            {"choices": [{"message": {"content": f"ok:{json['model']}"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}},
        )

    reg = EngineRegistry()
    resolver = EnvCredentialResolver(environ={"TEST_K1": "key1", "TEST_K2": "key2", "TEST_K3": "key3"})
    adapter = OpenAICompatibleAdapter(
        provider_id="deepseek",
        adapter_id="deepseek_api",
        default_base_url="https://api.deepseek.com/v1",
        credential_resolver=resolver,
        http_post=_post,
    )
    reg.register_adapter(adapter, set_default_for_provider=True)
    pm = ProviderManagementService(engine_registry=reg, credential_resolver=resolver)
    pm.register_and_persist_connection(
        EngineConnectionRef(
            connection_id="conn_pro_p10",
            provider_id="deepseek",
            default_model_id="deepseek-v4-pro",
            priority=10,
            credential_ref="env:TEST_K1",
        )
    )
    pm.register_and_persist_connection(
        EngineConnectionRef(
            connection_id="conn_flash_p20",
            provider_id="deepseek",
            default_model_id="deepseek-flash",
            priority=20,
            credential_ref="env:TEST_K2",
        )
    )

    # fast_cheap tier selects flash connection even though pro has lower priority integer.
    fast_pick = pm.select_connection(provider_id="deepseek", task_tier="fast_cheap")
    assert fast_pick is not None and fast_pick.connection_id == "conn_flash_p20"

    # Failover switches priority 10 (429) -> priority 20 (200) and places conn_pro_p10 on cooldown.
    res, transitions = pm.execute_with_failover(EngineRequest(prompt="test failover"))
    assert res.status == "SUCCEEDED"
    assert res.connection_id == "conn_flash_p20"
    assert len(transitions) == 1
    assert transitions[0]["from_connection_id"] == "conn_pro_p10"
    assert transitions[0]["to_connection_id"] == "conn_flash_p20"
    assert pm.is_in_cooldown("conn_pro_p10") is True

    # Reset cooldown and verify no-failover safety guard when files were already written.
    pm.clear_cooldown("conn_pro_p10")
    no_failover, no_trans = pm.execute_with_failover(EngineRequest(prompt="do not double write"), has_written_files=True)
    assert no_failover.status == "FAILED"
    assert no_trans == []

    # When every eligible connection hits quota/429, final result carries reason_code=QUOTA_EXHAUSTED.
    pm.clear_cooldown("conn_pro_p10")
    reg_all_fail = EngineRegistry()
    reg_all_fail.register_adapter(
        OpenAICompatibleAdapter(
            provider_id="openai",
            adapter_id="openai_api",
            default_base_url="https://api.openai.com/v1",
            credential_resolver=resolver,
            http_post=lambda *a, **kw: _JsonResponse(429, {}, text="insufficient_quota"),
        ),
        set_default_for_provider=True,
    )
    pm2 = ProviderManagementService(engine_registry=reg_all_fail, credential_resolver=resolver)
    pm2.register_and_persist_connection(
        EngineConnectionRef(connection_id="oa_1", provider_id="openai", default_model_id="gpt-6.2-astra", priority=10, credential_ref="env:TEST_K3")
    )
    exhausted, _ = pm2.execute_with_failover(EngineRequest(prompt="all fail", provider_id="openai"))
    assert exhausted.status == "FAILED"
    assert exhausted.metadata.get("reason_code") == "QUOTA_EXHAUSTED"
    _ = EngineErrorCode


def test_p18_08_yaml_pricing_keeps_actual_and_estimated_cost_separate() -> None:
    ds = estimate_cost_usd("deepseek", "deepseek-flash", 1_000_000, 500_000)
    assert ds.cost_source == "ESTIMATED_LOCAL_PRICING_TABLE"
    assert ds.actual_cost_usd is None
    assert ds.estimated_cost_usd == 0.9
    assert ds.is_estimated is True
    assert ds.pricing_table_ref == "pricing_yaml:2026-12"

    unknown = estimate_cost_usd("deepseek", "unlisted-model-x", 1000, 1000)
    assert unknown.cost_source == "UNAVAILABLE_FROM_PROVIDER"
    assert unknown.actual_cost_usd is None
    assert unknown.estimated_cost_usd is None

    agy = estimate_cost_usd("antigravity", None, 10_000, 5_000)
    assert agy.cost_source == "UNAVAILABLE_FROM_PROVIDER"
    assert agy.actual_cost_usd is None
    assert agy.estimated_cost_usd is None

    local = estimate_cost_usd("ollama", "qwen3-coder:30b", 10_000, 5_000)
    assert local.cost_source == "LOCAL_FREE_ZERO"
    assert local.actual_cost_usd == 0.0
    assert local.estimated_cost_usd is None

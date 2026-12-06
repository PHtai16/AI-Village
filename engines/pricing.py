"""YAML pricing loader and honest USD estimator keeping actual_cost_usd untouched."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
import yaml

DEFAULT_PRICING_YAML_PATH = Path(__file__).resolve().parents[1] / "docs" / "config" / "pricing.yaml"


class ModelPricingRate(BaseModel):
    """USD per 1M input/output token rates for a single provider model."""

    model_config = ConfigDict(extra="forbid")

    input_per_1m_usd: float = Field(ge=0.0)
    output_per_1m_usd: float = Field(ge=0.0)


class CostEstimateResult(BaseModel):
    """Structured cost estimate aligned with RecordResourceUsageRequest cost_source contracts."""

    model_config = ConfigDict(extra="forbid")

    cost_source: Literal[
        "UNAVAILABLE_FROM_PROVIDER",
        "LOCAL_FREE_ZERO",
        "ESTIMATED_LOCAL_PRICING_TABLE",
    ]
    actual_cost_usd: float | None = None
    estimated_cost_usd: float | None = None
    pricing_table_ref: str | None = None
    is_estimated: bool = False
    estimate_label: str | None = None


@lru_cache(maxsize=8)
def _load_pricing_config(resolved_path: Path) -> tuple[str, dict[str, Any]]:
    if not resolved_path.is_file():
        return "pricing_yaml:missing", {}
    raw = yaml.safe_load(resolved_path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        return "pricing_yaml:invalid", {}
    ref = str(raw.get("pricing_table_ref") or f"pricing_yaml:{raw.get('effective_date', 'unknown')}")
    providers = raw.get("providers")
    return ref, providers if isinstance(providers, dict) else {}


def estimate_cost_usd(
    provider_id: str | None,
    model_id: str | None,
    input_tokens: int | None,
    output_tokens: int | None,
    *,
    pricing_path: Path | None = None,
) -> CostEstimateResult:
    """Estimate USD cost strictly from YAML rates without ever forging billing telemetry."""
    target_path = (pricing_path or DEFAULT_PRICING_YAML_PATH).resolve()
    table_ref, providers_map = _load_pricing_config(target_path)
    prov_key = (provider_id or "").strip().lower()
    model_key = (model_id or "").strip()

    prov_cfg = providers_map.get(prov_key)
    if isinstance(prov_cfg, dict) and prov_cfg.get("local_zero_cost") is True:
        return CostEstimateResult(
            cost_source="LOCAL_FREE_ZERO",
            actual_cost_usd=0.0,
            estimated_cost_usd=None,
            pricing_table_ref="local:ollama-zero-cost",
            is_estimated=False,
            estimate_label=None,
        )

    if (
        not isinstance(prov_cfg, dict)
        or not model_key
        or input_tokens is None
        or output_tokens is None
        or input_tokens < 0
        or output_tokens < 0
    ):
        return CostEstimateResult(cost_source="UNAVAILABLE_FROM_PROVIDER")

    raw_rate = prov_cfg.get(model_key)
    if not isinstance(raw_rate, dict):
        return CostEstimateResult(cost_source="UNAVAILABLE_FROM_PROVIDER")

    rate = ModelPricingRate.model_validate(raw_rate)
    est_usd = round(
        (int(input_tokens) * rate.input_per_1m_usd + int(output_tokens) * rate.output_per_1m_usd)
        / 1_000_000.0,
        8,
    )
    return CostEstimateResult(
        cost_source="ESTIMATED_LOCAL_PRICING_TABLE",
        actual_cost_usd=None,
        estimated_cost_usd=est_usd,
        pricing_table_ref=table_ref,
        is_estimated=True,
        estimate_label=f"Estimated from {table_ref} for {prov_key}/{model_key}",
    )

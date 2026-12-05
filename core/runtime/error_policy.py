"""Phase 11.5 / 11.5-G Error Classification, Bounded Retry Backoff & Idempotency Helpers."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from engines.antigravity.diagnostics import redact_secrets

ErrorCategory = Literal[
    "TRANSIENT_PROVIDER",
    "RATE_LIMIT",
    "QUOTA_EXHAUSTED",
    "BUDGET_EXCEEDED",
    "TIMEOUT",
    "GOVERNANCE_DENIED",
    "APPROVAL_REQUIRED",
    "VALIDATION_ERROR",
    "CONFLICT_STALE",
    "CANCELLED",
    "INTERNAL_FAILURE",
]


class ErrorClassification(BaseModel):
    """Structured error triage decision controlling retry, escalation, and terminal states."""

    model_config = ConfigDict(extra="forbid")

    category: ErrorCategory
    error_code: str = Field(min_length=1, max_length=64)
    retryable: bool
    backoff_seconds: float | None = Field(default=None, ge=0.0)
    target_task_status: Literal["FAILED", "BLOCKED", "WAITING_APPROVAL", "CANCELLED"]
    target_run_status: Literal["FAILED", "TIMED_OUT", "CANCELLED"]
    requires_escalation: bool = False
    safe_message: str = Field(min_length=1, max_length=1000)


def compute_canonical_fingerprint(payload: dict[str, Any]) -> str:
    """Compute canonical SHA-256 hex digest for idempotency conflict detection."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _bounded_backoff(
    retry_count: int,
    *,
    base_backoff_seconds: float,
    max_backoff_seconds: float,
) -> float:
    raw = base_backoff_seconds * (2 ** max(0, retry_count))
    return round(min(max_backoff_seconds, max(0.0, raw)), 3)


def classify_runtime_error(
    *,
    error_code: str | None = None,
    message: str = "",
    exc: Exception | None = None,
    retry_count: int = 0,
    max_retries: int = 2,
    safe_retry: bool = True,
    base_backoff_seconds: float = 1.0,
    max_backoff_seconds: float = 30.0,
) -> ErrorClassification:
    """Classify runtime/provider errors without allowing unsafe retries or leaking secrets."""
    resolved_code = (error_code or getattr(exc, "error_code", None) or "INTERNAL_FAILURE").strip()
    raw_msg = message or (getattr(exc, "message", None) or (str(exc) if exc is not None else "Runtime error."))
    safe_msg = redact_secrets(raw_msg.strip() or resolved_code)[:1000]
    upper_code = resolved_code.upper()
    lower_msg = safe_msg.lower()

    if upper_code in {"CANCELLED", "CANCEL_CONFIRMED", "CANCEL_REQUESTED"}:
        return ErrorClassification(
            category="CANCELLED",
            error_code=resolved_code,
            retryable=False,
            backoff_seconds=None,
            target_task_status="CANCELLED",
            target_run_status="CANCELLED",
            requires_escalation=False,
            safe_message=safe_msg,
        )

    if upper_code in {"APPROVAL_REQUIRED", "RESOURCE_BUDGET_APPROVAL_REQUIRED"}:
        return ErrorClassification(
            category="APPROVAL_REQUIRED",
            error_code=resolved_code,
            retryable=False,
            backoff_seconds=None,
            target_task_status="WAITING_APPROVAL",
            target_run_status="FAILED",
            requires_escalation=True,
            safe_message=safe_msg,
        )

    if any(
        tok in upper_code
        for tok in (
            "PERMISSION",
            "UNAUTHORIZED",
            "GOVERNANCE",
            "WORKSPACE_VIOLATION",
            "SELF_VERIFICATION",
            "INDEPENDENT_VERIFIER",
            "AUTH_ERROR",
            "KEY_ROTATION_FORBIDDEN",
        )
    ):
        return ErrorClassification(
            category="GOVERNANCE_DENIED",
            error_code=resolved_code,
            retryable=False,
            backoff_seconds=None,
            target_task_status="BLOCKED",
            target_run_status="FAILED",
            requires_escalation=True,
            safe_message=safe_msg,
        )

    if any(tok in upper_code for tok in ("BUDGET_EXCEEDED", "BUDGET")):
        return ErrorClassification(
            category="BUDGET_EXCEEDED",
            error_code=resolved_code,
            retryable=False,
            backoff_seconds=None,
            target_task_status="BLOCKED",
            target_run_status="FAILED",
            requires_escalation=True,
            safe_message=safe_msg,
        )

    if "QUOTA" in upper_code:
        return ErrorClassification(
            category="QUOTA_EXHAUSTED",
            error_code=resolved_code,
            retryable=False,
            backoff_seconds=None,
            target_task_status="BLOCKED",
            target_run_status="FAILED",
            requires_escalation=True,
            safe_message=safe_msg,
        )

    if any(
        tok in upper_code
        for tok in (
            "STALE_",
            "IDEMPOTENCY",
            "FENCING",
            "HASH_DRIFT",
            "MANIFEST_HASH_DRIFT",
            "CONFLICT",
        )
    ):
        return ErrorClassification(
            category="CONFLICT_STALE",
            error_code=resolved_code,
            retryable=False,
            backoff_seconds=None,
            target_task_status="BLOCKED",
            target_run_status="FAILED",
            requires_escalation=True,
            safe_message=safe_msg,
        )

    if any(
        tok in upper_code
        for tok in ("VALIDATION", "UNSUPPORTED", "NOT_FOUND", "MISMATCH", "QA_", "VERIFIED_FAIL")
    ):
        return ErrorClassification(
            category="VALIDATION_ERROR",
            error_code=resolved_code,
            retryable=False,
            backoff_seconds=None,
            target_task_status="FAILED",
            target_run_status="FAILED",
            requires_escalation=False,
            safe_message=safe_msg,
        )

    if "RATE_LIMIT" in upper_code or "RATE_LIMITED" in upper_code or "429" in lower_msg:
        if not safe_retry:
            return ErrorClassification(
                category="RATE_LIMIT",
                error_code="UNVERIFIED_EXTERNAL_STATE",
                retryable=False,
                backoff_seconds=None,
                target_task_status="BLOCKED",
                target_run_status="FAILED",
                requires_escalation=True,
                safe_message=f"Non-idempotent operation rate-limited without ACK: {safe_msg}"[:1000],
            )
        can_retry = retry_count < max_retries
        return ErrorClassification(
            category="RATE_LIMIT",
            error_code=resolved_code,
            retryable=can_retry,
            backoff_seconds=(
                _bounded_backoff(
                    retry_count,
                    base_backoff_seconds=max(base_backoff_seconds, 2.0),
                    max_backoff_seconds=max_backoff_seconds,
                )
                if can_retry
                else None
            ),
            target_task_status="BLOCKED" if not can_retry else "FAILED",
            target_run_status="FAILED",
            requires_escalation=not can_retry,
            safe_message=safe_msg,
        )

    is_timeout = "TIMEOUT" in upper_code or "TIMED_OUT" in upper_code or isinstance(exc, TimeoutError)
    if is_timeout:
        if not safe_retry:
            return ErrorClassification(
                category="TIMEOUT",
                error_code="UNVERIFIED_EXTERNAL_STATE",
                retryable=False,
                backoff_seconds=None,
                target_task_status="BLOCKED",
                target_run_status="TIMED_OUT",
                requires_escalation=True,
                safe_message=f"Non-idempotent operation timed out without ACK: {safe_msg}"[:1000],
            )
        can_retry = retry_count < max_retries
        return ErrorClassification(
            category="TIMEOUT",
            error_code=resolved_code,
            retryable=can_retry,
            backoff_seconds=(
                _bounded_backoff(
                    retry_count,
                    base_backoff_seconds=base_backoff_seconds,
                    max_backoff_seconds=max_backoff_seconds,
                )
                if can_retry
                else None
            ),
            target_task_status="FAILED",
            target_run_status="TIMED_OUT",
            requires_escalation=not can_retry,
            safe_message=safe_msg,
        )

    is_transient = any(
        tok in upper_code or tok in lower_msg
        for tok in (
            "NETWORK",
            "TRANSIENT",
            "PROVIDER_ERROR",
            "PROVIDER_ACTION_DENIED",
            "EMPTY_STEP_DELIVERABLE",
            "PROCESS_LAUNCH",
            "503",
            "502",
            "temporar",
        )
    )
    if is_transient:
        if not safe_retry:
            return ErrorClassification(
                category="TRANSIENT_PROVIDER",
                error_code="UNVERIFIED_EXTERNAL_STATE",
                retryable=False,
                backoff_seconds=None,
                target_task_status="BLOCKED",
                target_run_status="FAILED",
                requires_escalation=True,
                safe_message=f"Non-idempotent external call failed without confirmation: {safe_msg}"[:1000],
            )
        can_retry = retry_count < max_retries
        return ErrorClassification(
            category="TRANSIENT_PROVIDER",
            error_code=resolved_code,
            retryable=can_retry,
            backoff_seconds=(
                _bounded_backoff(
                    retry_count,
                    base_backoff_seconds=base_backoff_seconds,
                    max_backoff_seconds=max_backoff_seconds,
                )
                if can_retry
                else None
            ),
            target_task_status="FAILED",
            target_run_status="FAILED",
            requires_escalation=not can_retry,
            safe_message=safe_msg,
        )

    return ErrorClassification(
        category="INTERNAL_FAILURE",
        error_code=resolved_code,
        retryable=False,
        backoff_seconds=None,
        target_task_status="FAILED",
        target_run_status="FAILED",
        requires_escalation=True,
        safe_message=safe_msg,
    )

"""Read-only Activity Timeline projections fed strictly from append-only Journal entries."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Sequence

from pydantic import BaseModel, ConfigDict, Field

from core.contracts.event import Event, EventSource, EventType
from core.contracts.identifiers import (
    AgentId,
    ArtifactId,
    EventId,
    EvidenceId,
    RunId,
    SessionId,
    TaskId,
)
from core.events.journal import EventJournal, JournalEntry
from engines.antigravity.diagnostics import redact_secrets

_ALLOWLISTED_DETAIL_KEYS: frozenset[str] = frozenset(
    {
        "reason_code",
        "reason",
        "decision",
        "action",
        "lease_id",
        "fencing_token",
        "queue_entry_id",
        "quota_bucket_key",
        "interrupt_id",
        "incident_id",
        "classification",
        "severity",
        "pause_kind",
        "resumable",
        "cleanup_id",
        "cleanup_status",
        "handoff_id",
        "handoff_status",
        "retrospective_id",
        "scope_kind",
        "scope_ref",
        "telemetry_status",
        "qa_verdict",
        "verification_status",
        "error_code",
        "trace_id",
        "step_id",
        "step",
        "retry_count",
        "reservation_ids",
        "approval_id",
        "intake_id",
        "conversation_id",
    }
)


def _scrub_allowlisted_value(val: Any) -> Any:
    """Recursively redact potential credential patterns inside allowlisted timeline values."""
    if isinstance(val, str):
        return redact_secrets(val)[:500]
    if isinstance(val, list):
        return [_scrub_allowlisted_value(item) for item in val[:32]]
    if isinstance(val, (int, float, bool)) or val is None:
        return val
    return redact_secrets(str(val))[:200]


def _extract_allowlisted_details(payload: dict[str, Any]) -> dict[str, Any]:
    """Filter event payload to strictly allowlisted, secret-scrubbed UI/API timeline metadata."""
    out: dict[str, Any] = {}
    for key in sorted(_ALLOWLISTED_DETAIL_KEYS):
        if key in payload and payload[key] is not None:
            out[key] = _scrub_allowlisted_value(payload[key])
    return out


class TimelineEntry(BaseModel):
    """Single safe, structured timeline row read directly from a ``JournalEntry``."""

    model_config = ConfigDict(extra="forbid")

    event_id: EventId
    sequence_number: int = Field(ge=1)
    timestamp: datetime
    event_type: EventType
    task_id: TaskId | None = None
    run_id: RunId | None = None
    session_id: SessionId | None = None
    actor_id: AgentId | None = None
    source: EventSource
    previous_status: str | None = None
    new_status: str | None = None
    artifact_id: ArtifactId | None = None
    evidence_id: EvidenceId | None = None
    tool_name: str | None = None
    provider_id: str | None = None
    connection_id: str | None = None
    model_id: str | None = None
    correlation_id: str | None = None
    legacy_session_ref: str | None = None
    allowlisted_details: dict[str, Any] = Field(default_factory=dict)
    summary: str = Field(min_length=1, max_length=1000)


class ActivityTimelineProjection(BaseModel):
    """Read-only Activity Timeline slice anchored by monotonic journal sequence."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId | None = None
    run_id: RunId | None = None
    correlation_id: str | None = None
    total_returned: int = Field(ge=0)
    last_sequence: int | None = None
    entries: list[TimelineEntry] = Field(default_factory=list)


def _format_summary(event: Event) -> str:
    """Build deterministic non-LLM, secret-redacted description for timeline rows."""
    p = event.redacted_payload
    prev_s = p.get("previous_status")
    new_s = p.get("new_status")
    etype = event.event_type

    if isinstance(prev_s, str) and isinstance(new_s, str):
        raw = f"{etype}: {prev_s} -> {new_s}"
    elif etype in {"tool.call_observed", "tool.call_completed", "engine.event_forwarded"}:
        tool_name = p.get("tool_name") or p.get("tool_id")
        if isinstance(tool_name, str) and tool_name.strip():
            raw = f"{etype} tool={tool_name.strip()} source={event.source}"
        else:
            raw = f"{etype} source={event.source}"
    elif etype == "qa.verification_recorded":
        ver = p.get("verification_status", "UNVERIFIED")
        raw = f"{etype} status={ver} source={event.source}"
    elif etype.startswith("scheduler."):
        lid = p.get("lease_id") or p.get("queue_entry_id") or p.get("schedule_id")
        code = p.get("reason_code") or p.get("fencing_token")
        raw = f"{etype} ref={lid or 'none'} info={code or 'ok'}"
    elif etype.startswith("resources."):
        ref = p.get("cleanup_id") or p.get("handoff_id") or p.get("ledger_entry_id") or p.get("policy_id")
        detail = p.get("reason_code") or p.get("decision") or p.get("cleanup_status") or p.get("handoff_status")
        raw = f"{etype} ref={ref or 'scope'} status={detail or 'recorded'}"
    elif etype.startswith("reception."):
        ref = p.get("incident_id") or p.get("intake_id") or p.get("conversation_id")
        detail = p.get("classification") or p.get("status") or p.get("outcome")
        raw = f"{etype} ref={ref or 'intake'} outcome={detail or 'ok'}"
    elif etype.startswith("governance.") or etype.startswith("approval."):
        dec = p.get("decision") or p.get("status") or "recorded"
        act = p.get("action") or p.get("approval_id") or "policy"
        raw = f"{etype} action={act} decision={dec}"
    elif etype.startswith("workflow."):
        raw = f"{etype} status={p.get('reconciled_status') or p.get('decision') or p.get('reason_code') or 'ok'}"
    elif etype.startswith("artifact."):
        raw = f"{etype} artifact={event.artifact_id or p.get('logical_key') or 'none'}"
    elif etype.startswith("process."):
        raw = f"{etype} retrospective={p.get('retrospective_id') or 'none'} status={p.get('execution_status') or 'ok'}"
    elif etype.startswith("master."):
        raw = f"{etype} delivery={p.get('delivery_id') or 'compiled'}"
    elif etype.startswith("runtime."):
        raw = f"{etype} step={p.get('step') or p.get('error_code') or p.get('schema_version') or 'ok'}"
    else:
        raw = f"{etype} source={event.source}"
    return redact_secrets(raw)[:1000]


def _entry_to_timeline_row(entry: JournalEntry) -> TimelineEntry:
    """Convert one ``JournalEntry`` into a read-only ``TimelineEntry``."""
    ev = entry.event
    payload = ev.redacted_payload
    prev_s = payload.get("previous_status")
    new_s = payload.get("new_status")
    legacy_sess = payload.get("legacy_session_ref")

    tool_name: str | None = None
    if ev.event_type in {"tool.call_observed", "tool.call_completed", "engine.event_forwarded"}:
        raw_tool = payload.get("tool_name") or payload.get("tool_id")
        if isinstance(raw_tool, str) and raw_tool.strip():
            tool_name = raw_tool.strip()

    return TimelineEntry(
        event_id=ev.event_id,
        sequence_number=entry.sequence_number,
        timestamp=ev.timestamp,
        event_type=ev.event_type,
        task_id=ev.task_id,
        run_id=ev.run_id,
        session_id=ev.session_id,
        actor_id=ev.actor_id,
        source=ev.source,
        previous_status=str(prev_s) if prev_s is not None else None,
        new_status=str(new_s) if new_s is not None else None,
        artifact_id=ev.artifact_id,
        evidence_id=ev.evidence_id,
        tool_name=tool_name,
        provider_id=ev.provider_id,
        connection_id=ev.connection_id,
        model_id=ev.model_id,
        correlation_id=ev.correlation_id,
        legacy_session_ref=str(legacy_sess) if isinstance(legacy_sess, str) else None,
        allowlisted_details=_extract_allowlisted_details(payload),
        summary=_format_summary(ev),
    )


def project_timeline_from_entries(
    entries: Sequence[JournalEntry],
    *,
    task_id: str | None = None,
    run_id: str | None = None,
    correlation_id: str | None = None,
) -> ActivityTimelineProjection:
    """Project an ordered sequence of ``JournalEntry`` records into an Activity Timeline."""
    rows = [_entry_to_timeline_row(entry) for entry in entries]
    return ActivityTimelineProjection(
        task_id=task_id,
        run_id=run_id,
        correlation_id=correlation_id,
        total_returned=len(rows),
        last_sequence=rows[-1].sequence_number if rows else None,
        entries=rows,
    )


def project_activity_timeline(
    journal: EventJournal | Sequence[JournalEntry],
    *,
    task_id: str | None = None,
    run_id: str | None = None,
    session_id: str | None = None,
    correlation_id: str | None = None,
    after_sequence: int | None = None,
    limit: int | None = None,
) -> ActivityTimelineProjection:
    """Query an ``EventJournal`` or sequence of ``JournalEntry`` records into a read-only Timeline."""
    if hasattr(journal, "read_entries"):
        entries = journal.read_entries(  # type: ignore[union-attr]
            task_id=task_id,
            run_id=run_id,
            session_id=session_id,
            correlation_id=correlation_id,
            after_sequence=after_sequence,
            limit=limit,
        )
    else:
        filtered: list[JournalEntry] = []
        for entry in journal:  # type: ignore[union-attr]
            ev = entry.event
            if task_id is not None and ev.task_id != task_id:
                continue
            if run_id is not None and ev.run_id != run_id:
                continue
            if session_id is not None and ev.session_id != session_id:
                continue
            if correlation_id is not None and ev.correlation_id != correlation_id:
                continue
            if after_sequence is not None and entry.sequence_number <= after_sequence:
                continue
            filtered.append(entry)
        if limit is not None and limit >= 0:
            filtered = filtered[:limit]
        entries = filtered
    return project_timeline_from_entries(
        entries,
        task_id=task_id,
        run_id=run_id,
        correlation_id=correlation_id,
    )

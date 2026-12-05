"""Regression tests for SSE start_from_latest live tailing and SQLiteEventJournal.get_max_sequence."""

from __future__ import annotations

from datetime import datetime, timezone
import json

from core.contracts.event import Event
from core.contracts.identifiers import new_event_id


def _parse_sse_frames(raw_text: str) -> list[dict[str, str]]:
    frames: list[dict[str, str]] = []
    for block in raw_text.strip().split("\n\n"):
        if not block.strip() or block.strip().startswith(":"):
            continue
        frame: dict[str, str] = {}
        for line in block.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                frame[k.strip()] = v.strip()
        if frame:
            frames.append(frame)
    return frames


def test_sse_start_from_latest_tails_without_replaying_history(api_bundle) -> None:
    """When start_from_latest=true, stream advances cursor to max sequence instead of replaying old events."""
    container, client, _ = api_bundle

    res = client.post(
        "/api/v1/tasks",
        json={"prompt": "Seed journal history before SSE connect", "execute_mode": "sync"},
    )
    assert res.status_code == 201
    task_id = res.json()["task_id"]

    max_before = container.store.events.get_max_sequence()
    assert max_before > 1

    # Connecting with start_from_latest=true and max_events=0 returns snapshot at >= max_before and zero replayed events.
    tail_res = client.get(
        "/api/v1/events/stream?after_sequence=0&include_snapshot=true&start_from_latest=true&max_events=0&poll_interval_ms=20"
    )
    assert tail_res.status_code == 200
    frames = _parse_sse_frames(tail_res.text)
    assert len(frames) == 1
    assert frames[0]["event"] == "snapshot"
    snap_data = json.loads(frames[0]["data"])
    snap_seq = int(frames[0]["id"])
    assert snap_seq >= max_before
    assert int(snap_data["last_sequence"]) == snap_seq

    # Append a new event strictly after snapshot and reconnect with Last-Event-ID = snap_seq.
    new_ev = Event(
        event_id=new_event_id(),
        timestamp=datetime.now(timezone.utc),
        event_type="workflow.reconciliation_recorded",
        source="governance",
        task_id=task_id,
        correlation_id="corr-sse-tail-check",
        redacted_payload={"kind": "live_tail_probe"},
    )
    append_res = container.store.events.append(new_ev)
    assert append_res.status == "APPENDED"

    live_res = client.get(
        f"/api/v1/events/stream?include_snapshot=false&after_sequence={snap_seq}&max_events=1&poll_interval_ms=20"
    )
    assert live_res.status_code == 200
    live_frames = [f for f in _parse_sse_frames(live_res.text) if f.get("event") == "journal_event"]
    assert len(live_frames) == 1
    assert json.loads(live_frames[0]["data"])["event_id"] == new_ev.event_id
    assert int(live_frames[0]["id"]) > snap_seq

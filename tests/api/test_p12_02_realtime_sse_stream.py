"""Phase 12 / P12.02 SSE & WebSocket Realtime Event Stream verification."""

from __future__ import annotations

from datetime import datetime, timezone
import json

from api.auth import assert_no_leaked_secrets_in_payload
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


def test_p12_02_sse_snapshot_reconnect_dedupe_and_secret_scrubbing(api_bundle) -> None:
    container, client, _ = api_bundle

    # Submit a sync task to produce real journal events
    res = client.post(
        "/api/v1/tasks",
        json={"prompt": "Stream verification task", "execute_mode": "sync"},
    )
    assert res.status_code == 201
    task_id = res.json()["task_id"]

    # Append one event using sanitize_event_payload to verify SSE streams scrubbed text cleanly
    from core.contracts.event import sanitize_event_payload

    container.store.events.append(
        Event(
            event_id=new_event_id(),
            timestamp=datetime.now(timezone.utc),
            event_type="task.status_changed",
            source="core_runtime",
            task_id=task_id,
            correlation_id="corr-sse-scrub",
            redacted_payload=sanitize_event_payload(
                {"reason": "Checked key AIzaSyD8sExampleSecretValue123456789012345"}
            ),
        )
    )

    # 1. Stream with snapshot + max_events=3
    stream_res = client.get(
        f"/api/v1/events/stream?task_id={task_id}&after_sequence=0&max_events=3&poll_interval_ms=20"
    )
    assert stream_res.status_code == 200
    frames = _parse_sse_frames(stream_res.text)
    assert frames[0]["event"] == "snapshot"
    journal_frames = [f for f in frames if f.get("event") == "journal_event"]
    assert len(journal_frames) == 3

    seen_ids = [json.loads(f["data"])["event_id"] for f in journal_frames]
    assert len(seen_ids) == len(set(seen_ids)), "SSE emitted duplicate event_ids"
    last_seq = int(journal_frames[-1]["id"])

    # 2. Reconnect using Last-Event-ID header -> receives only newer events without duplicates
    reconnect_res = client.get(
        f"/api/v1/events/stream?task_id={task_id}&include_snapshot=false&max_events=20&poll_interval_ms=20",
        headers={"Last-Event-ID": str(last_seq)},
    )
    assert reconnect_res.status_code == 200
    newer_frames = _parse_sse_frames(reconnect_res.text)
    for f in newer_frames:
        assert int(f["id"]) > last_seq
        parsed = json.loads(f["data"])
        assert parsed["event_id"] not in seen_ids
        assert_no_leaked_secrets_in_payload(parsed)
        assert "AIzaSy" not in f["data"]


def test_p12_02_websocket_snapshot_and_journal_events(api_bundle) -> None:
    _, client, _ = api_bundle
    res = client.post("/api/v1/tasks", json={"prompt": "WebSocket test task", "execute_mode": "sync"})
    assert res.status_code == 201
    task_id = res.json()["task_id"]

    with client.websocket_connect(f"/api/v1/events/ws?task_id={task_id}&after_sequence=0&poll_interval_ms=20") as ws:
        snap_msg = ws.receive_json()
        assert snap_msg["event"] == "snapshot"
        assert "overview" in snap_msg["data"]
        ev_msg = ws.receive_json()
        assert ev_msg["event"] == "journal_event"
        assert ev_msg["data"]["task_id"] == task_id
        assert_no_leaked_secrets_in_payload(ev_msg)

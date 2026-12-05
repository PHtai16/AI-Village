"""Phase 12 / P12.02 SSE and WebSocket Realtime Event Stream backed strictly by EventJournal."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import logging
from typing import Any, Callable

from fastapi import APIRouter, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from starlette.requests import HTTPConnection

from core.events.projections import project_activity_timeline
from core.governance.models import PolicyRequest, TrustedAuthContext
from core.runtime.contracts_app import GetTaskQuery

logger = logging.getLogger(__name__)


def _format_sse(event_name: str, data: dict[str, Any], *, event_id: str | None = None) -> str:
    lines: list[str] = []
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append(f"event: {event_name}")
    lines.append(f"data: {json.dumps(data, separators=(',', ':'), ensure_ascii=False)}")
    return "\n".join(lines) + "\n\n"


def _authorize_stream(container: Any, auth: TrustedAuthContext, *, task_id: str | None) -> None:
    from core.governance.manager import PermissionDeniedError

    decision = container.permission_manager.evaluate_and_audit(
        PolicyRequest(
            auth_context=auth,
            action="task.read",
            resource=f"events:stream:{task_id or 'global'}",
            task_id=task_id,
            timestamp=datetime.now(timezone.utc),
            correlation_id=f"sse-{task_id or 'global'}",
        )
    )
    if decision.decision != "ALLOW":
        raise PermissionDeniedError(decision)


def _build_snapshot_payload(container: Any, auth: TrustedAuthContext, *, task_id: str | None) -> dict[str, Any]:
    overview = container.read_service.get_mission_control_overview(auth)
    payload: dict[str, Any] = {
        "snapshot_at": datetime.now(timezone.utc).isoformat(),
        "last_sequence": overview.latest_sequence_number,
        "overview": overview.model_dump(mode="json"),
    }
    if task_id is not None:
        try:
            task = container.read_service.get_task(GetTaskQuery(task_id=task_id, auth_context=auth))
            payload["task"] = task.model_dump(mode="json")
        except Exception:
            payload["task"] = None
    return payload


def create_realtime_router(
    container_getter: Callable[[], Any],
    *,
    auth_resolver: Callable[[Request], TrustedAuthContext],
) -> APIRouter:
    """Build SSE and WebSocket router streaming EventJournal entries with snapshot + dedupe."""
    router = APIRouter(prefix="/api/v1/events", tags=["realtime"])

    @router.get("/stream")
    async def stream_events_sse(
        request: Request,
        after_sequence: int = Query(default=0, ge=0),
        task_id: str | None = Query(default=None),
        include_snapshot: bool = Query(default=True),
        start_from_latest: bool = Query(default=False),
        poll_interval_ms: int = Query(default=250, ge=20, le=5000),
        max_events: int | None = Query(default=None, ge=0, le=1000),
    ) -> StreamingResponse:
        """Stream EventJournal deltas over Server-Sent Events with Last-Event-ID resume & dedupe."""
        from api.auth import map_domain_exception

        auth = auth_resolver(request)
        container = container_getter()
        try:
            _authorize_stream(container, auth, task_id=task_id)
        except Exception as exc:
            raise map_domain_exception(exc) from exc

        last_ev_header = request.headers.get("last-event-id")
        cursor = after_sequence
        if last_ev_header and last_ev_header.strip().isdigit():
            cursor = max(cursor, int(last_ev_header.strip()))

        async def _event_generator():
            nonlocal cursor
            seen_ids: set[str] = set()
            emitted_count = 0
            if include_snapshot:
                snap = _build_snapshot_payload(container, auth, task_id=task_id)
                if start_from_latest and cursor == 0:
                    tail_seq = (
                        container.store.events.get_max_sequence()
                        if hasattr(container.store.events, "get_max_sequence")
                        else snap.get("last_sequence", 0)
                    )
                    snap["last_sequence"] = max(int(snap.get("last_sequence") or 0), int(tail_seq or 0))
                    cursor = snap["last_sequence"]
                yield _format_sse("snapshot", snap, event_id=str(snap["last_sequence"]))
                if cursor == 0 and max_events == 0:
                    return
                if max_events == 0:
                    return
            elif start_from_latest and cursor == 0 and hasattr(container.store.events, "get_max_sequence"):
                cursor = int(container.store.events.get_max_sequence() or 0)

            idle_ticks = 0
            while True:
                if await request.is_disconnected():
                    break
                entries = container.store.events.read_entries(
                    task_id=task_id,
                    after_sequence=cursor if cursor > 0 else None,
                    limit=100,
                )
                timeline = project_activity_timeline(entries)
                if timeline.entries:
                    idle_ticks = 0
                    for entry in timeline.entries:
                        cursor = max(cursor, entry.sequence_number)
                        if entry.event_id in seen_ids:
                            continue
                        seen_ids.add(entry.event_id)
                        if len(seen_ids) > 2000:
                            seen_ids.clear()
                            seen_ids.add(entry.event_id)
                        yield _format_sse(
                            "journal_event",
                            entry.model_dump(mode="json"),
                            event_id=str(entry.sequence_number),
                        )
                        emitted_count += 1
                        if max_events is not None and emitted_count >= max_events:
                            return
                else:
                    if max_events is not None and emitted_count >= max_events:
                        return
                    idle_ticks += 1
                    if idle_ticks % 20 == 0:
                        yield ": heartbeat\n\n"
                await asyncio.sleep(poll_interval_ms / 1000.0)

        return StreamingResponse(
            _event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.websocket("/ws")
    async def stream_events_ws(
        websocket: WebSocket,
        after_sequence: int = 0,
        task_id: str | None = None,
        include_snapshot: bool = True,
        poll_interval_ms: int = 250,
    ) -> None:
        """Stream EventJournal snapshot and deltas over WebSocket using identical journal semantics."""
        container = container_getter()
        # Enforce auth_resolver on WebSocket scope via HTTPConnection
        req = HTTPConnection(websocket.scope)
        try:
            auth = auth_resolver(req)
            _authorize_stream(container, auth, task_id=task_id)
        except Exception as exc:
            logger.warning("Rejected unauthorized WebSocket connection: %s", exc)
            await websocket.close(code=1008)
            return

        await websocket.accept()
        cursor = max(0, int(after_sequence))
        seen_ids: set[str] = set()
        try:
            if include_snapshot:
                snap = _build_snapshot_payload(container, auth, task_id=task_id)
                await websocket.send_json({"event": "snapshot", "id": str(snap["last_sequence"]), "data": snap})
            while True:
                entries = container.store.events.read_entries(
                    task_id=task_id,
                    after_sequence=cursor if cursor > 0 else None,
                    limit=100,
                )
                timeline = project_activity_timeline(entries)
                for entry in timeline.entries:
                    cursor = max(cursor, entry.sequence_number)
                    if entry.event_id in seen_ids:
                        continue
                    seen_ids.add(entry.event_id)
                    await websocket.send_json(
                        {
                            "event": "journal_event",
                            "id": str(entry.sequence_number),
                            "data": entry.model_dump(mode="json"),
                        }
                    )
                await asyncio.sleep(max(20, min(poll_interval_ms, 5000)) / 1000.0)
        except WebSocketDisconnect:
            return

    return router

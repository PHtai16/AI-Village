"""Persistent Learning Campaign Management Engine with checkpoint/resume and quota safety."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import logging
from typing import Any, Callable, Sequence

from core.contracts.event import Event, sanitize_event_payload
from core.contracts.identifiers import scrub_secret_text
from core.governance.models import TrustedAuthContext, actor_kind_to_event_source
from core.learning.models import (
    CampaignLimits,
    CampaignStatus,
    CampaignTaskStatus,
    LearningCampaignRecord,
    LearningCampaignTaskRecord,
    LearningRepositoryPort,
    utc_now,
)

logger = logging.getLogger(__name__)

_ALLOWED_CAMPAIGN_TRANSITIONS: dict[CampaignStatus, set[CampaignStatus]] = {
    "PROPOSED": {"APPROVED", "CANCELLED"},
    "APPROVED": {"QUEUED", "RUNNING", "PAUSED", "CANCELLED"},
    "QUEUED": {"RUNNING", "PAUSED", "WAITING_FOR_RESOURCES", "CANCELLED"},
    "RUNNING": {
        "PAUSED",
        "WAITING_FOR_RESOURCES",
        "COMPLETED",
        "FAILED",
        "CANCELLED",
        "BLOCKED",
        "NEEDS_REVIEW",
    },
    "PAUSED": {"QUEUED", "RUNNING", "CANCELLED", "COMPLETED"},
    "WAITING_FOR_RESOURCES": {"QUEUED", "RUNNING", "PAUSED", "CANCELLED"},
    "BLOCKED": {"QUEUED", "RUNNING", "PAUSED", "CANCELLED", "NEEDS_REVIEW"},
    "NEEDS_REVIEW": {"APPROVED", "QUEUED", "RUNNING", "PAUSED", "CANCELLED", "COMPLETED"},
    "FAILED": {"QUEUED", "RUNNING", "CANCELLED"},
    "COMPLETED": {"QUEUED", "RUNNING"},
    "CANCELLED": set(),
}

_RESOURCE_ERROR_MARKERS: tuple[str, ...] = (
    "RATE_LIMIT",
    "RESOURCE_EXHAUSTED",
    "QUOTA",
    "BUDGET",
    "429",
    "CAPACITY",
)


@dataclass(frozen=True)
class CampaignTaskExecutionOutcome:
    """Typed outcome returned by an injected runtime task executor for one campaign item."""

    succeeded: bool
    runtime_task_id: str | None = None
    experience_id: str | None = None
    skill_id: str | None = None
    outcome_summary: str = ""
    tokens_used: int | None = None
    error_code: str | None = None
    error_message: str | None = None
    resource_exhausted: bool = False
    extra: dict[str, Any] = field(default_factory=dict)


TaskExecutorFn = Callable[
    [LearningCampaignRecord, LearningCampaignTaskRecord, TrustedAuthContext],
    CampaignTaskExecutionOutcome,
]


class LearningCampaignService:
    """Coordinates persistent multi-task training campaigns with hard safety bounds and resume."""

    def __init__(
        self,
        *,
        repo: LearningRepositoryPort,
        journal: Any | None = None,
    ) -> None:
        """Initialize LearningCampaignService with repository and optional EventJournal."""
        self._repo = repo
        self._journal = journal

    def create_campaign(
        self,
        *,
        title: str,
        goal: str,
        auth_context: TrustedAuthContext,
        target_departments: Sequence[str] = (),
        target_capability_ids: Sequence[str] = (),
        limits: CampaignLimits | None = None,
        auto_approve: bool = True,
        timestamp: datetime | None = None,
    ) -> LearningCampaignRecord:
        """Create and persist a bounded learning campaign."""
        clean_title = scrub_secret_text(title.strip())[:180]
        clean_goal = scrub_secret_text(goal.strip())[:2000]
        if not clean_title or not clean_goal:
            raise ValueError("Campaign title and goal must not be blank.")
        now = timestamp or utc_now()
        init_status: CampaignStatus = "APPROVED" if auto_approve else "PROPOSED"
        record = LearningCampaignRecord(
            title=clean_title,
            goal=clean_goal,
            status=init_status,
            target_departments=[d.strip() for d in target_departments if d and d.strip()],
            target_capability_ids=[c.strip() for c in target_capability_ids if c and c.strip()],
            limits=limits or CampaignLimits(),
            checkpoint={"wave_number": 1, "last_completed_sequence": -1, "tokens_in_wave": 0, "consecutive_failures": 0},
            progress={"total": 0, "completed": 0, "failed": 0, "pending": 0, "skipped": 0},
            created_by=auth_context.actor_id,
            created_at=now,
            updated_at=now,
        )
        saved = self._repo.save_campaign(record)
        self._emit(
            "learning.campaign_created",
            auth_context=auth_context,
            timestamp=now,
            payload={"campaign_id": saved.campaign_id, "title": saved.title, "status": saved.status},
        )
        return saved

    def get_campaign(self, campaign_id: str) -> LearningCampaignRecord | None:
        """Fetch one campaign and reconcile its live task counts."""
        camp = self._repo.get_campaign(campaign_id)
        if camp is None:
            return None
        tasks = self._repo.list_campaign_tasks(campaign_id)
        return camp.model_copy(update={"progress": self._compute_progress(tasks)})

    def list_campaigns(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> list[LearningCampaignRecord]:
        """List campaigns with accurate task counts."""
        items = self._repo.list_campaigns(status=status, limit=limit)
        out: list[LearningCampaignRecord] = []
        for camp in items:
            tasks = self._repo.list_campaign_tasks(camp.campaign_id)
            out.append(camp.model_copy(update={"progress": self._compute_progress(tasks)}))
        return out

    def list_campaign_tasks(self, campaign_id: str) -> list[LearningCampaignTaskRecord]:
        """Return ordered tasks registered under one campaign."""
        return self._repo.list_campaign_tasks(campaign_id)

    def enqueue_tasks(
        self,
        campaign_id: str,
        tasks: Sequence[LearningCampaignTaskRecord],
        *,
        auth_context: TrustedAuthContext,
        timestamp: datetime | None = None,
    ) -> list[LearningCampaignTaskRecord]:
        """Persist generated tasks into the campaign queue with strict deduplication."""
        camp = self._require_campaign(campaign_id)
        now = timestamp or utc_now()
        inserted: list[LearningCampaignTaskRecord] = []
        for item in tasks:
            normalized = item.model_copy(
                update={
                    "campaign_id": camp.campaign_id,
                    "created_at": item.created_at or now,
                    "updated_at": now,
                }
            )
            saved_task, created = self._repo.upsert_campaign_task(normalized)
            if created:
                inserted.append(saved_task)
                self._emit(
                    "learning.campaign_task_recorded",
                    auth_context=auth_context,
                    timestamp=now,
                    payload={
                        "campaign_id": camp.campaign_id,
                        "campaign_task_id": saved_task.campaign_task_id,
                        "capability_id": saved_task.capability_id,
                        "department": saved_task.department,
                        "status": saved_task.status,
                    },
                )
        all_tasks = self._repo.list_campaign_tasks(camp.campaign_id)
        next_status: CampaignStatus = camp.status
        if camp.status in {"APPROVED", "COMPLETED"} and any(t.status == "PENDING" for t in all_tasks):
            next_status = "QUEUED"
        self._repo.save_campaign(
            camp.model_copy(
                update={
                    "status": next_status,
                    "progress": self._compute_progress(all_tasks),
                    "updated_at": now,
                }
            )
        )
        return inserted

    def transition_status(
        self,
        campaign_id: str,
        target_status: CampaignStatus,
        *,
        auth_context: TrustedAuthContext,
        reason: str | None = None,
        timestamp: datetime | None = None,
    ) -> LearningCampaignRecord:
        """Transition a campaign cleanly following valid lifecycle guards."""
        camp = self._require_campaign(campaign_id)
        if camp.status != target_status:
            allowed = _ALLOWED_CAMPAIGN_TRANSITIONS.get(camp.status, set())
            if target_status not in allowed:
                raise ValueError(
                    f"Cannot transition campaign '{campaign_id}' from '{camp.status}' to '{target_status}'."
                )
        now = timestamp or utc_now()
        tasks = self._repo.list_campaign_tasks(campaign_id)
        if target_status == "CANCELLED":
            for t in tasks:
                if t.status in {"PENDING", "WAITING_FOR_RESOURCES", "RUNNING"}:
                    self._repo.update_campaign_task(
                        t.model_copy(update={"status": "CANCELLED", "updated_at": now})
                    )
            tasks = self._repo.list_campaign_tasks(campaign_id)

        updated = camp.model_copy(
            update={
                "status": target_status,
                "pause_reason": scrub_secret_text(reason[:400]) if reason else (None if target_status == "RUNNING" else camp.pause_reason),
                "progress": self._compute_progress(tasks),
                "updated_at": now,
                "completed_at": now if target_status == "COMPLETED" else None,
            }
        )
        saved = self._repo.save_campaign(updated)
        self._emit(
            "learning.campaign_status_changed",
            auth_context=auth_context,
            timestamp=now,
            payload={"campaign_id": campaign_id, "status": target_status, "reason": saved.pause_reason},
        )
        return saved

    def pause_campaign(
        self,
        campaign_id: str,
        *,
        auth_context: TrustedAuthContext,
        reason: str = "Paused by operator.",
        timestamp: datetime | None = None,
    ) -> LearningCampaignRecord:
        """Pause a queued or running campaign preserving its exact checkpoint."""
        return self.transition_status(
            campaign_id,
            "PAUSED",
            auth_context=auth_context,
            reason=reason,
            timestamp=timestamp,
        )

    def resume_campaign(
        self,
        campaign_id: str,
        *,
        auth_context: TrustedAuthContext,
        executor: TaskExecutorFn | None = None,
        timestamp: datetime | None = None,
    ) -> LearningCampaignRecord:
        """Resume a paused or resource-waiting campaign from its persisted checkpoint."""
        now = timestamp or utc_now()
        camp = self._require_campaign(campaign_id)
        tasks = self._repo.list_campaign_tasks(campaign_id)
        # Requeue any interrupted RUNNING or WAITING_FOR_RESOURCES items left by a prior crash/stop.
        for t in tasks:
            if t.status in {"RUNNING", "WAITING_FOR_RESOURCES"}:
                self._repo.update_campaign_task(
                    t.model_copy(update={"status": "PENDING", "updated_at": now})
                )
        resumed = self.transition_status(
            campaign_id,
            "QUEUED",
            auth_context=auth_context,
            reason="Resumed from persisted checkpoint.",
            timestamp=now,
        )
        if executor is not None:
            return self.run_wave(campaign_id, executor=executor, auth_context=auth_context, timestamp=now)
        return resumed

    def cancel_campaign(
        self,
        campaign_id: str,
        *,
        auth_context: TrustedAuthContext,
        reason: str = "Cancelled by operator.",
        timestamp: datetime | None = None,
    ) -> LearningCampaignRecord:
        """Cancel a campaign and mark unexecuted queue tasks as CANCELLED."""
        return self.transition_status(
            campaign_id,
            "CANCELLED",
            auth_context=auth_context,
            reason=reason,
            timestamp=timestamp,
        )

    def run_wave(
        self,
        campaign_id: str,
        *,
        executor: TaskExecutorFn,
        auth_context: TrustedAuthContext,
        max_tasks: int | None = None,
        timestamp: datetime | None = None,
    ) -> LearningCampaignRecord:
        """Execute queued tasks sequentially up to wave limits with per-task SQLite checkpoints."""
        now = timestamp or utc_now()
        camp = self._require_campaign(campaign_id)
        if camp.status == "CANCELLED":
            raise ValueError(f"Campaign '{campaign_id}' is CANCELLED and cannot execute.")
        if camp.status == "PROPOSED":
            raise ValueError(f"Campaign '{campaign_id}' requires approval before execution.")

        tasks = self._repo.list_campaign_tasks(campaign_id)
        for item in tasks:
            # Recover interrupted RUNNING items cleanly after unexpected restart.
            if item.status == "RUNNING":
                self._repo.update_campaign_task(
                    item.model_copy(update={"status": "PENDING", "updated_at": now})
                )
        tasks = self._repo.list_campaign_tasks(campaign_id)
        pending = [t for t in tasks if t.status == "PENDING"]
        if not pending:
            final_status: CampaignStatus = "COMPLETED" if all(t.status in {"COMPLETED", "SKIPPED"} for t in tasks) else camp.status
            return self._repo.save_campaign(
                camp.model_copy(
                    update={
                        "status": final_status,
                        "progress": self._compute_progress(tasks),
                        "updated_at": now,
                        "completed_at": now if final_status == "COMPLETED" else camp.completed_at,
                    }
                )
            )

        camp = self.transition_status(
            campaign_id,
            "RUNNING",
            auth_context=auth_context,
            reason=None,
            timestamp=now,
        )
        wave_cap = min(max_tasks or camp.limits.max_tasks_per_wave, camp.limits.max_tasks_per_wave)
        tokens_used_in_wave = int(camp.checkpoint.get("tokens_in_wave") or 0)
        consecutive_failures = 0
        executed_in_wave = 0
        failed_in_wave = 0

        for task_item in pending:
            if executed_in_wave >= wave_cap:
                break
            latest_camp = self._require_campaign(campaign_id)
            if latest_camp.status in {"PAUSED", "CANCELLED", "WAITING_FOR_RESOURCES"}:
                return latest_camp

            if camp.limits.max_tokens_per_wave is not None and tokens_used_in_wave >= camp.limits.max_tokens_per_wave:
                return self.transition_status(
                    campaign_id,
                    "WAITING_FOR_RESOURCES",
                    auth_context=auth_context,
                    reason=(
                        f"Wave token limit reached ({tokens_used_in_wave}/{camp.limits.max_tokens_per_wave})."
                    ),
                    timestamp=utc_now(),
                )

            step_now = utc_now()
            running_item = self._repo.update_campaign_task(
                task_item.model_copy(
                    update={
                        "status": "RUNNING",
                        "attempt_count": task_item.attempt_count + 1,
                        "updated_at": step_now,
                    }
                )
            )
            outcome = self._execute_with_retry(
                camp=latest_camp,
                task_item=running_item,
                executor=executor,
                auth_context=auth_context,
            )
            executed_in_wave += 1
            if outcome.tokens_used is not None:
                tokens_used_in_wave += max(0, outcome.tokens_used)

            done_now = utc_now()
            is_resource_hit = outcome.resource_exhausted or _looks_like_resource_limit(
                outcome.error_code, outcome.error_message
            )

            next_task_status: CampaignTaskStatus
            if outcome.succeeded:
                next_task_status = "COMPLETED"
                consecutive_failures = 0
            elif is_resource_hit:
                next_task_status = "WAITING_FOR_RESOURCES"
                failed_in_wave += 1
                consecutive_failures += 1
            else:
                next_task_status = "FAILED"
                failed_in_wave += 1
                consecutive_failures += 1

            self._repo.update_campaign_task(
                running_item.model_copy(
                    update={
                        "status": next_task_status,
                        "runtime_task_id": outcome.runtime_task_id or running_item.runtime_task_id,
                        "experience_id": outcome.experience_id or running_item.experience_id,
                        "skill_id": outcome.skill_id or running_item.skill_id,
                        "outcome_summary": scrub_secret_text((outcome.outcome_summary or "")[:600]),
                        "tokens_used": outcome.tokens_used,
                        "error_message": scrub_secret_text((outcome.error_message or "")[:600]) if outcome.error_message else None,
                        "updated_at": done_now,
                    }
                )
            )
            all_tasks = self._repo.list_campaign_tasks(campaign_id)
            checkpoint = {
                "wave_number": running_item.wave_number,
                "last_completed_sequence": running_item.sequence_index,
                "last_task_id": running_item.campaign_task_id,
                "tokens_in_wave": tokens_used_in_wave,
                "consecutive_failures": consecutive_failures,
                "updated_at": done_now.isoformat(),
            }
            latest_camp = self._repo.save_campaign(
                latest_camp.model_copy(
                    update={
                        "checkpoint": checkpoint,
                        "progress": self._compute_progress(all_tasks),
                        "updated_at": done_now,
                    }
                )
            )

            if is_resource_hit:
                return self.transition_status(
                    campaign_id,
                    "WAITING_FOR_RESOURCES",
                    auth_context=auth_context,
                    reason=outcome.error_message or outcome.error_code or "Provider rate limit / quota exhausted.",
                    timestamp=done_now,
                )

            if consecutive_failures >= camp.limits.max_consecutive_failures:
                return self.transition_status(
                    campaign_id,
                    "PAUSED",
                    auth_context=auth_context,
                    reason=(
                        f"Auto-paused after {consecutive_failures} consecutive task failures."
                    ),
                    timestamp=done_now,
                )

            if executed_in_wave >= 2 and (failed_in_wave / executed_in_wave) > camp.limits.max_failure_rate:
                return self.transition_status(
                    campaign_id,
                    "NEEDS_REVIEW",
                    auth_context=auth_context,
                    reason=(
                        f"Wave failure rate exceeded limit ({failed_in_wave}/{executed_in_wave})."
                    ),
                    timestamp=done_now,
                )

        final_now = utc_now()
        all_tasks = self._repo.list_campaign_tasks(campaign_id)
        remaining_pending = [t for t in all_tasks if t.status == "PENDING"]
        if remaining_pending:
            return self.transition_status(
                campaign_id,
                "PAUSED",
                auth_context=auth_context,
                reason=f"Wave cap reached ({executed_in_wave} tasks completed); {len(remaining_pending)} remaining.",
                timestamp=final_now,
            )

        has_failures = any(t.status == "FAILED" for t in all_tasks)
        target: CampaignStatus = "NEEDS_REVIEW" if has_failures and not any(t.status == "COMPLETED" for t in all_tasks) else "COMPLETED"
        return self.transition_status(
            campaign_id,
            target,
            auth_context=auth_context,
            reason="All queued wave tasks processed." if target == "COMPLETED" else "Wave finished with failures requiring review.",
            timestamp=final_now,
        )

    def _execute_with_retry(
        self,
        *,
        camp: LearningCampaignRecord,
        task_item: LearningCampaignTaskRecord,
        executor: TaskExecutorFn,
        auth_context: TrustedAuthContext,
    ) -> CampaignTaskExecutionOutcome:
        max_attempts = 1 + max(0, camp.limits.max_retries_per_task)
        last_outcome = CampaignTaskExecutionOutcome(succeeded=False, error_message="Executor did not run.")
        for attempt_idx in range(max_attempts):
            try:
                last_outcome = executor(camp, task_item, auth_context)
            except Exception as exc:
                msg = scrub_secret_text(str(exc))
                is_res = _looks_like_resource_limit(None, msg)
                last_outcome = CampaignTaskExecutionOutcome(
                    succeeded=False,
                    error_code="RESOURCE_EXHAUSTED" if is_res else "CAMPAIGN_EXECUTOR_EXCEPTION",
                    error_message=msg,
                    resource_exhausted=is_res,
                )
            if last_outcome.succeeded:
                return last_outcome
            if last_outcome.resource_exhausted or _looks_like_resource_limit(
                last_outcome.error_code, last_outcome.error_message
            ):
                return last_outcome
            if attempt_idx + 1 < max_attempts:
                task_item = self._repo.update_campaign_task(
                    task_item.model_copy(
                        update={
                            "attempt_count": task_item.attempt_count + 1,
                            "updated_at": utc_now(),
                        }
                    )
                )
        return last_outcome

    def _require_campaign(self, campaign_id: str) -> LearningCampaignRecord:
        camp = self._repo.get_campaign(campaign_id)
        if camp is None:
            raise ValueError(f"Campaign '{campaign_id}' does not exist.")
        return camp

    @staticmethod
    def _compute_progress(tasks: Sequence[LearningCampaignTaskRecord]) -> dict[str, int]:
        counts = {
            "total": len(tasks),
            "pending": 0,
            "running": 0,
            "completed": 0,
            "failed": 0,
            "skipped": 0,
            "cancelled": 0,
            "waiting_for_resources": 0,
        }
        for t in tasks:
            key = t.status.lower()
            if key in counts:
                counts[key] += 1
        return counts

    def _emit(
        self,
        event_type: str,
        *,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
        payload: dict[str, Any],
    ) -> None:
        if self._journal is None:
            return
        try:
            self._journal.append(
                Event(
                    timestamp=timestamp,
                    event_type=event_type,  # type: ignore[arg-type]
                    source=actor_kind_to_event_source(auth_context.actor_kind),
                    actor_id=auth_context.actor_id,
                    redacted_payload=sanitize_event_payload(payload),
                )
            )
        except Exception as exc:
            logger.warning("LearningCampaignService failed to emit event '%s': %s", event_type, exc)


def _looks_like_resource_limit(error_code: str | None, error_message: str | None) -> bool:
    haystack = f"{error_code or ''} {error_message or ''}".upper()
    return any(marker in haystack for marker in _RESOURCE_ERROR_MARKERS)

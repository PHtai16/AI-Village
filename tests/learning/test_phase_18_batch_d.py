"""Tests for Phase 18 Batch D (P18.01 tool_grounded mode, P18.02 reliability spec, P18.03 A/B benchmark, P18.04 MASTERED criteria)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from api.learning_cli import build_parser
from core.governance.models import TrustedAuthContext
from core.learning.capabilities import qualifies_for_mastered
from core.learning.models import LearningExperienceRecord
from core.learning.skill_factory import SkillAbRunSample, evaluate_ab_benchmark
from engines.registry import EngineRegistry
from storage.db import get_schema_version
from tests.api.conftest import StubAntigravityAdapter, build_test_config


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _exp(
    idx: int,
    *,
    cap_id: str = "it_sqlite_schema_query",
    classification: str = "SUCCESSFUL",
    summary: str | None = None,
    mode: str = "tool_grounded",
    created_at: datetime | None = None,
) -> LearningExperienceRecord:
    ts = created_at or (datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc) + timedelta(minutes=idx))
    return LearningExperienceRecord(
        idempotency_key=f"idem_{idx}_{mode}_{classification}",
        task_id=f"task_exp_{idx}",
        department="it",
        classification=classification,  # type: ignore[arg-type]
        task_status="COMPLETED" if classification == "SUCCESSFUL" else "FAILED",
        qa_status="VERIFIED_PASS" if classification == "SUCCESSFUL" else "FAILED",
        capability_tags=[cap_id],
        summary=summary if summary is not None else f"Distinct scenario outcome #{idx}",
        execution_evidence_mode=mode,  # type: ignore[arg-type]
        created_at=ts,
    )


def test_p18_01_and_p18_02_tool_grounded_persistence_cli_and_reliability_spec(tmp_path: Path) -> None:
    cfg = build_test_config(tmp_path, "batch_d_01_02")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    c = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        with c.store.open_connection() as conn:
            assert get_schema_version(conn) >= 27
            exp_cols = {str(r["name"]) for r in conn.execute("PRAGMA table_info(learning_experiences);").fetchall()}
            task_cols = {str(r["name"]) for r in conn.execute("PRAGMA table_info(learning_campaign_tasks);").fetchall()}
            assert "execution_evidence_mode" in exp_cols
            assert "execution_evidence_mode" in task_cols

        parser = build_parser()
        assert parser.parse_args(["plan", "--track", "tool_grounded"]).track == "tool_grounded"
        assert parser.parse_args(["train", "--track", "tool_grounded"]).track == "tool_grounded"

        auth = _op_auth()
        camp = c.learning_campaigns.create_campaign(
            title="Tool-Grounded Reliability Check",
            goal="Verify P18.01 & P18.02 task generation and persistence.",
            auth_context=auth,
            target_departments=["it"],
        )

        std_tasks = c.task_generator.generate_wave(
            campaign_id=camp.campaign_id,
            departments=["it"],
            max_tasks=10,
            wave_number=1,
            track="standard",
        )
        c.learning_campaigns.enqueue_tasks(camp.campaign_id, std_tasks, auth_context=auth)

        tg_tasks = c.task_generator.generate_wave(
            campaign_id=camp.campaign_id,
            departments=["it"],
            max_tasks=10,
            wave_number=2,
            track="tool_grounded",
        )
        saved_tg = c.learning_campaigns.enqueue_tasks(camp.campaign_id, tg_tasks, auth_context=auth)
        assert len(saved_tg) == len(std_tasks)
        assert all(t.execution_evidence_mode == "tool_grounded" for t in saved_tg)
        assert all("Do NOT call read_file" not in t.prompt for t in saved_tg)
        assert all("max_tool_calls <= 8" in t.prompt for t in saved_tg)

        rel_std = next(t for t in std_tasks if t.capability_id == "it_reliability_recovery")
        rel_tg = next(t for t in saved_tg if t.capability_id == "it_reliability_recovery")
        for rel in (rel_std, rel_tg):
            assert "idempotency" in rel.prompt.lower()
            assert "wal_checkpoint" in rel.prompt.lower()
            assert "processing" in rel.prompt.lower()
            assert "knw_f31a055013054071" in rel.prompt
        assert "Do NOT call read_file" in rel_std.prompt
        assert "Do NOT call read_file" not in rel_tg.prompt

        reloaded = c.learning_campaigns.list_campaign_tasks(camp.campaign_id)
        tg_reloaded = [t for t in reloaded if t.capability_id == "it_reliability_recovery" and t.wave_number == 2]
        assert tg_reloaded[0].execution_evidence_mode == "tool_grounded"

        saved_exp = c.experience_capture.capture_from_task_outcome(
            task_id="task_tg_001",
            run_id="run_tg_001",
            task_title=rel_tg.title,
            task_description=rel_tg.prompt,
            task_status="COMPLETED",
            department="it",
            qa_status="VERIFIED_PASS",
            capability_tags=["it_reliability_recovery"],
            campaign_id=camp.campaign_id,
            campaign_task_id=rel_tg.campaign_task_id,
            execution_evidence_mode="tool_grounded",
            auth_context=auth,
        )
        assert saved_exp.execution_evidence_mode == "tool_grounded"
        fetched = c.store.learning.list_experiences(campaign_id=camp.campaign_id, limit=10)
        assert fetched[0].execution_evidence_mode == "tool_grounded"
    finally:
        shutdown_application(c)


def test_p18_03_ab_benchmark_evaluator_and_api_endpoint(tmp_path: Path) -> None:
    good_base = [
        SkillAbRunSample(case_id="c1", passed=False, quality_score=0.5, total_tokens=400),
        SkillAbRunSample(case_id="c2", passed=True, quality_score=0.7, total_tokens=420),
        SkillAbRunSample(case_id="c3", passed=True, quality_score=0.8, total_tokens=380),
    ]
    good_treat = [
        SkillAbRunSample(case_id="c1", passed=True, quality_score=0.9, total_tokens=410),
        SkillAbRunSample(case_id="c2", passed=True, quality_score=0.85, total_tokens=400),
        SkillAbRunSample(case_id="c3", passed=True, quality_score=0.95, total_tokens=390),
    ]
    ok_rep = evaluate_ab_benchmark(
        skill_id="skill_it_demo",
        version="1.0.0",
        baseline_runs=good_base,
        treatment_runs=good_treat,
    )
    assert ok_rep.recommend_approval is True
    assert ok_rep.auto_approved is False
    assert ok_rep.reasons == []

    small_rep = evaluate_ab_benchmark(
        skill_id="skill_it_demo",
        version="1.0.0",
        baseline_runs=good_base[:2],
        treatment_runs=good_treat[:2],
        min_holdout=3,
    )
    assert small_rep.recommend_approval is False
    assert any("below minimum" in r for r in small_rep.reasons)

    unpaired_rep = evaluate_ab_benchmark(
        skill_id="skill_it_demo",
        version="1.0.0",
        baseline_runs=good_base,
        treatment_runs=good_treat[:2],
    )
    assert unpaired_rep.recommend_approval is False
    assert any("Unpaired" in r for r in unpaired_rep.reasons)

    regressed_rep = evaluate_ab_benchmark(
        skill_id="skill_it_demo",
        version="1.0.0",
        baseline_runs=good_treat,
        treatment_runs=good_base,
    )
    assert regressed_rep.recommend_approval is False
    assert any("dropped below baseline" in r for r in regressed_rep.reasons)

    bloated_treat = [
        SkillAbRunSample(case_id="c1", passed=False, quality_score=0.5, total_tokens=700),
        SkillAbRunSample(case_id="c2", passed=True, quality_score=0.7, total_tokens=700),
        SkillAbRunSample(case_id="c3", passed=True, quality_score=0.8, total_tokens=700),
    ]
    bloat_rep = evaluate_ab_benchmark(
        skill_id="skill_it_demo",
        version="1.0.0",
        baseline_runs=good_base,
        treatment_runs=bloated_treat,
    )
    assert bloat_rep.recommend_approval is False
    assert any("Token usage increased" in r for r in bloat_rep.reasons)

    no_tok_rep = evaluate_ab_benchmark(
        skill_id="skill_it_demo",
        version="1.0.0",
        baseline_runs=[SkillAbRunSample(case_id=f"c{i}", passed=True, quality_score=0.8) for i in range(3)],
        treatment_runs=[SkillAbRunSample(case_id=f"c{i}", passed=True, quality_score=0.9) for i in range(3)],
    )
    assert no_tok_rep.recommend_approval is True
    assert no_tok_rep.baseline_avg_tokens is None
    assert no_tok_rep.treatment_avg_tokens is None
    assert no_tok_rep.token_delta_ratio is None

    cfg = build_test_config(tmp_path, "batch_d_03_api")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    c = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        app = create_api_app(
            c,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        with TestClient(app) as client:
            empty_res = client.get("/api/v1/skills/skill_it_sqlite_schema_query/benchmark")
            assert empty_res.status_code == 200
            assert empty_res.json()["benchmark_count"] == 0
            assert empty_res.json()["latest"] is None

            auth = _op_auth()
            pkg = c.skill_factory._create_candidate_package(
                skill_id="skill_it_sqlite_schema_query",
                name="SQLite Schema Query",
                description="Query SQLite schemas safely.",
                category="code_engineering",
                department="it",
                source_improvement_id=None,
                steps=["Inspect SQLite schema", "Verify DDL summary"],
                auth_context=auth,
                timestamp=datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc),
            )
            c.skill_factory.run_technical_and_qa_pipeline(
                skill_id=pkg.skill_id,
                version=pkg.version,
                auth_context=auth,
            )
            pop_res = client.get(f"/api/v1/skills/{pkg.skill_id}/benchmark")
            assert pop_res.status_code == 200
            body = pop_res.json()
            assert body["benchmark_count"] == 1
            assert body["latest"]["skill_id"] == pkg.skill_id
    finally:
        shutdown_application(c)


def test_p18_04_mastered_transfer_criteria_and_backwards_compat(tmp_path: Path) -> None:
    same_prompt = [_exp(1, summary="Identical summary text"), _exp(2, summary="identical   summary text")]
    ok_dup, _, reason_dup = qualifies_for_mastered(same_prompt)
    assert ok_dup is False
    assert "distinct" in reason_dup.lower()

    synth_only = [
        _exp(1, summary="Scenario alpha", mode="single_turn_synthesis"),
        _exp(2, summary="Scenario beta", mode="single_turn_synthesis"),
    ]
    ok_synth, _, reason_synth = qualifies_for_mastered(synth_only, require_tool_grounded=True)
    assert ok_synth is False
    assert "tool_grounded" in reason_synth

    failed_window = [
        _exp(1, summary="Scenario 1", classification="SUCCESSFUL"),
        _exp(2, summary="Scenario 2", classification="SUCCESSFUL"),
        _exp(3, summary="Scenario 3", classification="SUCCESSFUL"),
        _exp(4, summary="Scenario 4", classification="FAILED"),
        _exp(5, summary="Scenario 5", classification="FAILED"),
    ]
    ok_win, rate_win, _ = qualifies_for_mastered(failed_window, target_pass_rate=0.8, window_size=5)
    assert ok_win is False
    assert rate_win == 0.6

    valid_runs = [
        _exp(1, summary="Scenario alpha", mode="single_turn_synthesis"),
        _exp(2, summary="Scenario beta", mode="tool_grounded"),
        _exp(3, summary="Scenario gamma", mode="tool_grounded"),
    ]
    ok_good, rate_good, _ = qualifies_for_mastered(valid_runs, target_pass_rate=0.8)
    assert ok_good is True
    assert rate_good == 1.0

    cfg = build_test_config(tmp_path, "batch_d_04")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    c = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        c.capability_registry.ensure_seeded()
        auth = _op_auth()
        hist_cap = c.store.learning.get_capability("reception_brief_triage")
        assert hist_cap is not None
        c.store.learning.upsert_capability(
            hist_cap.model_copy(update={"status": "MASTERED", "transfer_score": 0.9})
        )

        target_cap = c.store.learning.get_capability("it_sqlite_schema_query")
        assert target_cap is not None
        c.store.learning.upsert_capability(
            target_cap.model_copy(update={"status": "VERIFIED", "transfer_score": 0.9, "current_score": 0.9})
        )
        c.store.learning.upsert_experience(_exp(10, cap_id="it_sqlite_schema_query", summary="Synth A", mode="single_turn_synthesis"))
        c.store.learning.upsert_experience(_exp(11, cap_id="it_sqlite_schema_query", summary="Synth B", mode="single_turn_synthesis"))
        c.capability_registry.run_initial_assessment(auth_context=auth, scope="batch_d_test_1")

        # Historical MASTERED remains intact, while non-tool-grounded candidate does not promote to MASTERED.
        assert c.store.learning.get_capability("reception_brief_triage").status == "MASTERED"  # type: ignore[union-attr]
        assert c.store.learning.get_capability("it_sqlite_schema_query").status != "MASTERED"  # type: ignore[union-attr]

        c.store.learning.upsert_experience(_exp(12, cap_id="it_sqlite_schema_query", summary="Tool C", mode="tool_grounded"))
        c.capability_registry.run_initial_assessment(auth_context=auth, scope="batch_d_test_2")
        assert c.store.learning.get_capability("it_sqlite_schema_query").status == "MASTERED"  # type: ignore[union-attr]
    finally:
        shutdown_application(c)

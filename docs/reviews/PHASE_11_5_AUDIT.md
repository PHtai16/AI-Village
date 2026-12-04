# Báo cáo Kiểm toán Nghiệm thu CHẶNG G.5 / PHASE 11.5 — Application Integration & Runtime Readiness

Tài liệu này tổng hợp bằng chứng kiểm chứng đầu-cuối cho toàn bộ `PHASE 11.5` (`11.5-A` tới `11.5-L`, cổng `G1` tới `G15` và `15` kịch bản E2E `#1` tới `#15`), đối chiếu trực tiếp với đặc tả [PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md](../PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md).

## 1. Tóm tắt Nghiệm thu

Toàn bộ `12` gói công việc `11.5-A`–`11.5-L`, `15/15` cổng nghiệm thu `G1`–`G15` và `15/15` kịch bản kiểm thử E2E (`14` kịch bản `P0` cùng Scenario `#11` mức `P1`) đạt trạng thái **PASS** ở mức xác minh **`OFFLINE_E2E_VERIFIED`**. Lớp Composition Root tại [api/bootstrap.py](../../api/bootstrap.py) kết nối đồng bộ toàn bộ phân hệ `PHASE 01`–`11` vào một `SQLiteRepositoryStore` duy nhất mỗi container, giữ nguyên ranh giới AST sạch hoàn toàn trên `core/` và mở khóa trực tiếp cho `PHASE 12 — API & Realtime`.

## 2. Chuỗi Commit Triển khai trên `main`

| Commit SHA | Phạm vi đóng góp |
| --- | --- |
| `741f14d` | Đăng ký đặc tả `PHASE 11.5` vào roadmap `docs/PROGRESS.md` |
| `ec029b0` | Tinh chỉnh tính nhất quán kiến trúc và hợp đồng dữ liệu trong đặc tả `PHASE 11.5` |
| `837e073` | Thêm migration SQLite `0021` và mở rộng repository tại `storage/repositories/` |
| `51e876b` | Triển khai Scheduler fencing, Worker 20-check preflight, Budget reservation, StartupRecovery, Timeline projection, `ProcessLearningReconciler`, `error_policy.py` và `ProviderManagementService` |
| `6d13c89` | Triển khai `ApplicationCoordinator` 20 bước, `UnifiedAgentRuntime`, `CustomAgentRuntime` bridge, 11 API DTO và `api/bootstrap.py` |
| `a5bd974` | Hoàn thiện toàn bộ `32` test unit/integration/E2E cùng bản sửa lỗi tích hợp thực tế và xác minh `32 passed` |

## 3. Ma trận Nghiệm thu 15 Cổng `G1`–`G15`

| Cổng | Ưu tiên | Thành phần mã nguồn chính | Bằng chứng kiểm thử xác minh thực tế | Kết quả |
| --- | --- | --- | --- | --- |
| `G1` Composition Root | `P0` | [api/bootstrap.py](../../api/bootstrap.py), [container_contracts.py](../../core/runtime/container_contracts.py), [core/runtime/\_\_init\_\_.py](../../core/runtime/__init__.py) | `test_composition_root_builds_isolated_containers_and_closes_cleanly`, `test_composition_root_rejects_unmigrated_database_when_strict`, `test_composition_root_accepts_mock_engine_and_tool_sandbox_overrides`, `test_ast_boundary_purity_all_core_modules` | PASS |
| `G2` Unified Runtime | `P0` | [unified_runtime.py](../../core/runtime/unified_runtime.py), [custom_runtime.py](../../core/runtime/custom_runtime.py), [coordinator.py](../../core/runtime/coordinator.py) | `test_e2e_scenario_01_simple_task_submission_unified_and_custom_runtime` | PASS |
| `G3` Multi-Worker Handoff | `P0` | [coordinator.py](../../core/runtime/coordinator.py), [handoff.py](../../core/orchestration/handoff.py) | `test_e2e_scenario_02_multi_worker_task_handoff` | PASS |
| `G4` Scheduler Fencing & TTL | `P0` | [scheduler.py](../../core/optimization/scheduler.py), [scheduler_repo.py](../../storage/repositories/scheduler_repo.py) | `test_scheduler_monotonic_fencing_token_and_heartbeat_renewal`, `test_expired_lease_recovery_frees_concurrency_slot`, `test_concurrent_lease_race_single_winner`, `test_e2e_scenario_03_lease_expiration_releases_slot`, `test_e2e_scenario_04_stale_worker_fencing_rejection` | PASS |
| `G5` Atomic Budget & Ledger | `P0` | [resources.py](../../core/departments/resources.py), [resources_repo.py](../../storage/repositories/resources_repo.py), [worker_sessions.py](../../core/orchestration/worker_sessions.py) | `test_20_check_worker_preflight_is_readonly_and_preserves_approval`, `test_concurrent_budget_reservation_begin_immediate_race`, `test_immediate_usage_ledger_preserves_none_telemetry_and_idempotency`, `test_e2e_scenario_05_insufficient_budget_blocks_before_engine`, `test_e2e_scenario_06_concurrent_budget_reservation_thread_safe` | PASS |
| `G6` Interrupt Cancellation | `P0` | [coordinator.py](../../core/runtime/coordinator.py), [pipeline.py](../../core/runtime/pipeline.py), [lifecycle.py](../../core/tasks/lifecycle.py) | `test_e2e_scenario_07_running_task_cancellation_confirms_and_cleans_up` | PASS |
| `G7` Error & Timeout Safety | `P0` | [error_policy.py](../../core/runtime/error_policy.py), [coordinator.py](../../core/runtime/coordinator.py) | `test_error_policy_matrix_and_non_idempotent_safe_retry_guard`, `test_e2e_scenario_08_provider_timeout_non_idempotent_blocks_blind_retry` | PASS |
| `G8` QA Gate Integrity | `P0` | [qa.py](../../core/departments/qa.py), [vault.py](../../storage/artifacts/vault.py), [coordinator.py](../../core/runtime/coordinator.py) | `test_e2e_scenario_09_qa_failure_forbids_completed_status` | PASS |
| `G9` Restart Vault Persistence | `P0` | [vault.py](../../storage/artifacts/vault.py), [sqlite_store.py](../../storage/repositories/sqlite_store.py) | `test_e2e_scenario_10_artifact_persistence_across_container_restart` | PASS |
| `G10` 7-Target Recovery | `P0` | [recovery.py](../../core/runtime/recovery.py), [storage/repositories/recovery.py](../../storage/repositories/recovery.py) | `test_startup_recovery_recovers_all_seven_targets_across_restart`, `test_e2e_scenario_12_restart_recovery_needs_reconciliation` | PASS |
| `G11` Process Handoff Reconciler | `P1` | [process_reconciler.py](../../core/runtime/process_reconciler.py), [cleanup.py](../../core/optimization/cleanup.py), [bootstrap.py](../../api/bootstrap.py) | `test_process_learning_reconciler_respects_0020_immutability_and_no_duplicates`, `test_e2e_scenario_11_p1_process_handoff_reconciliation_retry` | PASS |
| `G12` Governance & Idempotency | `P0` | [reception.py](../../core/departments/reception.py), [manager.py](../../core/governance/manager.py) | `test_e2e_scenario_13_duplicate_request_replay_and_conflict`, `test_e2e_scenario_14_permission_denial_and_path_traversal` | PASS |
| `G13` Timeline & Scrubbing | `P0` | [projections.py](../../core/events/projections.py), [identifiers.py](../../core/contracts/identifiers.py) | `test_activity_timeline_projection_and_secret_redaction`, `test_e2e_scenario_15_event_timeline_pause_resume_and_secret_scrubbing` | PASS |
| `G14` Providers & API DTOs | `P0` | [provider_manager.py](../../engines/provider_manager.py), [contracts_app.py](../../core/runtime/contracts_app.py), [application_services.py](../../core/runtime/application_services.py) | `test_composition_root_hydrates_connections_and_runs_startup_recovery`, `test_provider_manager_secret_rejection_capability_and_health_checks`, `test_all_11_api_contracts_validation_none_and_least_privilege` | PASS |
| `G15` Docs & Clean Regression | `P0` | [RUNTIME_ARCHITECTURE.md](../operations/RUNTIME_ARCHITECTURE.md), [RUNTIME_OPERATIONS_RUNBOOK.md](../operations/RUNTIME_OPERATIONS_RUNBOOK.md), [PROGRESS.md](../PROGRESS.md) | `python -m pytest tests -q -rs` cùng `git diff --check` và kiểm tra liên kết tài liệu Stage A | PASS |

## 4. Lỗi Tích hợp Thực tế Phát hiện và Xử lý tại Giai đoạn Kiểm chứng

Quá trình chạy thử tích hợp thật trên SQLite đã phát hiện và khắc phục triệt để các sai lệch hợp đồng thực tế tại tầng kết nối:

1. `core/contracts/identifiers.py`: Bộ lọc `_is_sensitive_key()` trước đây bắt nhầm từ khóa `"*_token"` trên bộ đếm epoch số nguyên `fencing_token`, khiến payload nhật ký bị che thành `"[REDACTED]"`; đã loại trừ rõ 3 khóa bộ đếm monotonic mà vẫn giữ nguyên che chắn `owner_token` và mọi bí mật xác thực.
2. `api/bootstrap.py`: Lỗi nạp danh sách provider từ `EngineRegistry.list_adapters()` và truyền nhầm `store.skills` thiếu `get_approved_skill()` cho `ProcessDepartmentService`; đã sửa dùng key dictionary `provider_id` và tiêm đúng `SkillLifecycleService`.
3. `core/optimization/scheduler.py` và `core/runtime/coordinator.py`: `reserve_next_execution()` trước đây chưa hỗ trợ lọc theo `task_filter` và `run_filter`, có thể lấy nhầm lease của Task khác vừa được đưa lại vào hàng đợi sau hết hạn TTL; `attempt == 0` từng dùng lại `step_ts` cũ trước `run.started` gây lỗi `TIMESTAMP_ORDER_ANOMALY` khi `recover_task()` tái dựng lịch sử; multi-step và retry dùng chung một `execution_id` gây `DuplicateEntityError`; `_finalize_and_cleanup()` chưa kiểm tra `cleanup_out.handoff is not None` và cần tái sử dụng bản ghi cleanup đã tạo khi `CANCEL` đồng thời. Toàn bộ các điểm trên đã được sửa và xác minh sạch qua `recover_task() -> VERIFIED_CLEAN`.
4. `core/runtime/unified_runtime.py` và `core/runtime/application_services.py`: Đồng bộ `ArtifactAcceptanceSpec.artifact_relpath`, trường `AgentRuntimeEvent` và `EngineArtifactVerificationResult`, đồng thời chuyển `get_qa_result()` sang `artifact_vault.list_artifacts()` cùng `evidence_vault.list_evidence()` và `get_resource_usage()` sang `e.recorded_at`.

## 5. Kết quả Lệnh Kiểm thử Thực tế & Phạm vi Trung thực

- Bộ test chuyên biệt `PHASE 11.5`: Lệnh `python -m pytest tests/runtime/ tests/integration/test_phase_11_5_runtime_e2e.py --tb=short -q` trên commit `a5bd974` trả về **`32 passed in 25.49s`**, không có test lỗi hay bỏ qua.
- Toàn kho mã nguồn sau khi cập nhật tài liệu vận hành: Lệnh `python -m pytest tests -q -rs` trả về **`373 passed, 25 skipped in 219.39s`**, exit code `0`.
- Danh sách 25 ca bỏ qua đều có lý do kiểm soát ngoài phạm vi offline:
  - `2` ca benchmark CrewAI tại `tests/benchmarks/p03_02/test_crewai_evaluation_unit.py` và `tests/integration/test_p03_02_crewai_benchmark_live.py` do môi trường Python chính không cài gói `crewai`.
  - `22` ca kiểm thử CLI/Provider live yêu cầu bật biến môi trường `AI_VILLAGE_RUN_LIVE=1`.
  - `1` ca Docker sandbox live tại [test_code_and_mcp_tools.py](../../tests/tools/test_code_and_mcp_tools.py) yêu cầu cả `AI_VILLAGE_RUN_LIVE=1` lẫn Docker Desktop đang chạy.
- Mức nghiệm thu ban đầu tại `612e629` là **`OFFLINE_E2E_VERIFIED`**. Sau đợt kiểm thử nghiệm thu vận hành thực tế trên `agy.exe 1.5.15` (`2026-12-01`) kèm 4 bản vá kiểm soát và 5 bài hồi quy mới tại [test_phase_11_5_runtime_fixes.py](../../tests/runtime/test_phase_11_5_runtime_fixes.py), bộ offline toàn kho đạt **`378 passed, 45 skipped in 230.17s`** và toàn bộ 20 kịch bản nghiệm thu tại [test_phase_11_5_live_runtime_acceptance.py](../../tests/integration/test_phase_11_5_live_runtime_acceptance.py) đều đạt; mức công bố cập nhật là **`LEVEL 3 — LIVE_ANTIGRAVITY_VERIFIED`** (chi tiết tại [PHASE_11_5_LIVE_RUNTIME_ACCEPTANCE_REPORT.md](PHASE_11_5_LIVE_RUNTIME_ACCEPTANCE_REPORT.md)).

## 6. Kết luận Sẵn sàng Chuyển Phase

`PHASE 11.5` đã đáp ứng đầy đủ tiêu chí thoát trước `PHASE 12` ở mức `LEVEL 3 — LIVE_ANTIGRAVITY_VERIFIED` (riêng mở rộng đa provider API `Gemini/OpenAI/Ollama` ghi nhận `BLOCKED` do thiếu credential/daemon cục bộ). Hệ thống sẵn sàng mở khóa **CHẶNG H / PHASE 12 — API & Realtime** bắt đầu từ `P12.01`.

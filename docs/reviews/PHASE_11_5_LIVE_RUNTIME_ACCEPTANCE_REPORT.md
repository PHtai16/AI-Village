# AI-VILLAGE — PHASE 11.5 LIVE RUNTIME & PRODUCTION-READINESS ACCEPTANCE REPORT

- **Ngày nghiệm thu:** `2026-12-01`
- **Nhánh Git & Baseline:** `main` tại commit `612e629` kèm tập bản vá kiểm soát sau kiểm thử live chưa commit
- **Bộ kiểm thử chấp nhận:** [test_phase_11_5_live_runtime_acceptance.py](../../tests/integration/test_phase_11_5_live_runtime_acceptance.py) và [test_phase_11_5_runtime_fixes.py](../../tests/runtime/test_phase_11_5_runtime_fixes.py)
- **Trạng thái công bố trung thực:** **`LEVEL 3 — LIVE_ANTIGRAVITY_VERIFIED`**

---

## 1. Executive Summary

Cuộc kiểm thử nghiệm thu vận hành thực tế cho **Phase 11.5** xác minh toàn bộ Application Runtime thông qua [bootstrap.py](../../api/bootstrap.py), [coordinator.py](../../core/runtime/coordinator.py), [unified_runtime.py](../../core/runtime/unified_runtime.py), [worker_sessions.py](../../core/orchestration/worker_sessions.py), [scheduler.py](../../core/optimization/scheduler.py), [resources.py](../../core/departments/resources.py), [cleanup.py](../../core/optimization/cleanup.py), [recovery.py](../../core/runtime/recovery.py) và [antigravity.py](../../engines/providers/antigravity.py).

Quá trình dò chạy live với `agy.exe` (`Antigravity CLI 1.5.15`) đã tái hiện và xử lý **4 lỗi thật trong mã nguồn Phase 11.5**: lỗi đường dẫn workspace dạng file làm `AntigravityEngineAdapter` không khởi chạy được, lỗi `CANCEL` không truyền tới tiến trình con `agy.exe`, lỗi `PAUSE`/`RESUME` kết hợp sai tên `error_code` khi retry `StaleStateError`, và lỗi `ValidationError` trên `ApprovalPolicyContext` cùng `request_fingerprint` khi kích hoạt cổng phê duyệt ngân sách. Sau các bản vá tối thiểu có kiểm soát, cả nhóm kịch bản live `agy.exe`, nhóm kiểm soát container SQLite thật và toàn bộ bộ kiểm thử offline (`378 passed, 45 skipped`) đều đạt 0 lỗi.

---

## 2. Acceptance Level Verdict

| Mức độ | Ý nghĩa tiêu chí | Kết quả thực tế | Lý do đánh giá |
|---|---|---|---|
| `LEVEL 1` | Offline Verified | ĐẠT | Toàn kho offline đạt `378 passed, 45 skipped`, bao gồm `AST` purity và 15 E2E nền tảng |
| `LEVEL 2` | Container Verified | ĐẠT | `ApplicationContainer` khởi tạo đầy đủ service dùng chung 1 `SQLiteRepositoryStore` |
| `LEVEL 3` | Live Antigravity Verified | **ĐẠT** | Chạy thật `agy.exe` qua Simple Task, JSON Artifact, 3-step DAG, Usage, Live Pause/Resume, Live Cancel kill process, Concurrent 2 tasks và Full E2E |
| `LEVEL 4` | Multi-Provider Production Ready | **CHƯA ĐẠT (`BLOCKED`)** | Thiếu API key Gemini/OpenAI và daemon Ollama để xác minh live đa provider; thiếu tầng HTTP/SSE của Phase 12 và UI 2D của Phase 13; chưa kiểm chứng Docker sandbox live trên luồng container |

---

## 3. Environment & Provider Matrix

| Thành phần | Giá trị quan sát thực tế | Trạng thái | Ghi chú kiểm chứng |
|---|---|---|---|
| Hệ điều hành / Shell | Windows PowerShell | Sẵn sàng | Thực thi trực tiếp trên `c:\DoCho\AI-Village` |
| Python | `3.13.13` | Sẵn sàng | Chạy từ interpreter chính của máy |
| Thư viện lõi | `pydantic 2.12.5`, `pytest 9.1.1`, `fastapi 0.135.3`, `uvicorn 0.44.0`, `playwright 1.65.2` | Sẵn sàng | Phiên bản lấy trực tiếp từ môi trường chạy |
| SQLite | `3.50.4` | Sẵn sàng | Schema áp dụng đến migration `0021` với chế độ WAL |
| Docker | `29.3.1` | Chưa kiểm chứng live | Ca Docker sandbox live trong `test_code_and_mcp_tools.py` bỏ qua khi chạy offline |
| **Antigravity CLI (`agy.exe`)** | `1.5.15` tại `C:\Users\taine\.gemini\bin\agy.exe` | **LIVE & AUTHENTICATED** | Không nằm trong `PATH` hệ thống nhưng hàm `discover()` tìm thấy và `agy.exe models` trả danh sách model `gemini-4-hydrogen-*` |
| Google Gemini API | `GEMINI_API_KEY` / `GOOGLE_API_KEY` không tồn tại | **BLOCKED** | Không có thông tin xác thực trong môi trường hoặc `.env` |
| OpenAI API | `OPENAI_API_KEY` không tồn tại; chưa có adapter | **BLOCKED** | Chưa cấu hình khóa và chưa có adapter triển khai |
| Ollama Local | `127.0.0.1:11434` không phản hồi; chưa có adapter | **BLOCKED** | Không có tiến trình Ollama chạy cục bộ |

### Đánh giá chi tiết Antigravity Adapter

1. `AntigravityEngineAdapter` bọc `AntigravityAdapter` tại [adapter.py](../../engines/antigravity/adapter.py), gọi CLI qua `agy.exe --output-format stream-json --mode ... --sandbox` bằng `subprocess.Popen` gắn Windows Job Object.
2. Dữ liệu đầu ra dùng NDJSON streaming có chuẩn hóa token usage (`input_tokens`, `output_tokens`, `thinking_tokens`, `cached_tokens`, `total_tokens`) với `telemetry_status="VERIFIED_MEASURED"` và giữ chi phí `None` kèm `cost_source="UNAVAILABLE_FROM_PROVIDER"`.
3. Cơ chế hủy qua `CoordinatorOwnedHandle` và `ProcessHandleController` nay đã truyền xuống `AntigravityEngineAdapter.execute_cancellable` và `AntigravityAdapter.stream_task`, xác nhận diệt tiến trình con `agy.exe` thật trong Scenario 10.
4. Về phân loại lỗi tại [error_policy.py](../../core/runtime/error_policy.py): `TIMED_OUT` ánh xạ sang `TIMEOUT`, `NETWORK_ERROR` và `PROVIDER_ERROR` sang `TRANSIENT_PROVIDER`, `QUOTA_EXCEEDED` sang `QUOTA_EXHAUSTED`, `AUTH_ERROR` sang `GOVERNANCE_DENIED`. Hai mã `INVALID_RESPONSE` và `CREDENTIAL_UNAVAILABLE` hiện rơi về `INTERNAL_FAILURE` với `retryable=False` và `requires_escalation=True`, vẫn đảm bảo fail-closed nhưng chưa tách nhãn riêng so với lỗi nội bộ ứng dụng.

---

## 4. Kết quả Kiểm toán Mã nguồn Trước khi Chạy (THINK Audit)

Kiểm tra trực tiếp 15 hạng mục kiến trúc Phase 11.5 cho thấy:

1. **Composition Root:** `build_application_container` khởi tạo toàn bộ repository và service dùng chung một thực thể `SQLiteRepositoryStore` không có biến toàn cục cấp module; `shutdown_application` đóng store sạch sẽ.
2. **Unified Runtime & Coordinator:** `UnifiedAgentRuntime.execute()` chuyển yêu cầu sang `ApplicationCoordinator.execute_pipeline()` qua đủ 20 bước từ Intake đến Process Handoff.
3. **Scheduler & Fencing:** `ExecutionSchedulerService` cấp Lease kèm `owner_token` ngẫu nhiên và `fencing_token` tăng đơn điệu; `WorkerSessionLifecycleService.run_execution_preflight()` thực hiện đủ 20 bước kiểm tra read-only gồm Lease và Budget trước khi chạy Engine.
4. **Budget Reservation:** `SQLiteResourcesRepository.reserve_budget_atomically()` dùng `BEGIN IMMEDIATE` chống cấp phát vượt ngân sách khi đồng thời; lưu ý phạm vi `TASK` chỉ khớp đúng `task_id` cụ thể chứ không hỗ trợ ký tự đại diện `"*"`, trong khi `CONNECTION`, `PROJECT`, `QUOTA_BUCKET` và `PROVIDER_MODEL` khớp ở cấp cấu hình dùng chung.
5. **Interrupts, QA & Vault:** QA kiểm tra độc lập bằng `verifier_auth_context` tách biệt với worker sản xuất; Vault băm SHA-256 và đối chiếu file thật trên đĩa; `PostTaskCleanupService` chỉ chạy sau khi Task/Run đạt terminal hoặc bị ép thu hồi khi hủy/lỗi.
6. **Phát hiện giới hạn đường dẫn môi trường:** [workspace.py](../../core/governance/workspace.py) chặn segment `.runtime` như vùng nhạy cảm và [sessions.py](../../engines/antigravity/sessions.py) chặn thư mục `%TEMP%` hệ điều hành. Vì vậy mọi bài test tạo thư mục làm việc thật cần đặt `workspace_root` dưới thư mục `workspace/` hợp lệ.

---

## 5. Ma trận Kiểm chứng 20 Kịch bản Nghiệm thu

Phân loại trung thực theo 3 tầng: **`LIVE_ANTIGRAVITY`** gọi `agy.exe` thật, **`REAL_CONTAINER`** dùng container và SQLite thật kiểm tra tầng kiểm soát không đốt quota vô ích, **`FAULT_INJECTED`** dùng adapter tiêm lỗi có kiểm soát để thử nhánh lỗi bất thường.

| ID | Kịch bản | Phân loại kiểm chứng | Trạng thái | Bằng chứng quan sát trực tiếp |
|---|---|---|---|---|
| **01** | Simple Task via Unified Runtime | `LIVE_ANTIGRAVITY` | **PASS** | `task_id=task_1d5355777a0f4855`, `run_id=run_1b84c9bbd561454d`, `status=DELIVERED`, `task_status=COMPLETED`, `qa_status=VERIFIED_PASS`, SHA-256 `9ba69b55...` |
| **02** | Structured JSON Artifact | `LIVE_ANTIGRAVITY` | **PASS** | `task_id=task_ad34d10f6e6f4090`, `report.json` (`67` bytes) parse JSON hợp lệ có khóa `component`, `scenario`, `status`, SHA-256 `fb234112...` khớp đĩa và Vault |
| **03** | Multi-step 3-Step DAG & Handoff | `LIVE_ANTIGRAVITY` | **PASS** | `task_id=task_3b605ddfd9574625` chạy đúng thứ tự `step_01_draft -> step_02_review -> step_03_finalize` qua 3 agent, 2 handoff `ACKNOWLEDGED`, 3 artifacts |
| **04** | Lease Validation & Fencing | `REAL_CONTAINER` | **PASS** | `lease1_id=lease_f33417bdda5243ff` với `fence1=1` vượt 20 check preflight; token lệch `fence1 - 1` bị preflight chặn fail-closed |
| **05** | Lease Expiration & Recovery | `REAL_CONTAINER` | **PASS** | Quá hạn TTL preflight từ chối, `recover_expired_leases` thu hồi slot, stale check trả `LEASE_NOT_ACTIVE`, lease mới `lease_9fb4c42a0fb3427e` nâng lên `fence2=2` |
| **06** | Budget Enforcement | `REAL_CONTAINER` | **PASS** | Chính sách `CONNECTION` giới hạn 100 token chặn yêu cầu 500 token với `BUDGET_EXCEEDED`, `task_status=BLOCKED`, `engine_calls=0` |
| **07** | Usage Accounting Telemetry | `LIVE_ANTIGRAVITY` | **PASS** | Đối khớp `AgentRuntimeTelemetry` với `ResourceLedger`: `input=33352`, `output=1372`, `total=34724` (`VERIFIED_MEASURED`), `actual_cost_usd=None`, `cost_source=UNAVAILABLE_FROM_PROVIDER` |
| **08** | Live Pause | `LIVE_ANTIGRAVITY` | **PASS** | Trong task 2 bước `task_67465c54702f401e`, gửi `PAUSE` khi bước 1 đang `ACTIVE` đưa `run_status=BLOCKED`, `task_status=BLOCKED`, `pause_kind=OPERATOR_HOLD`, bước 2 chưa chạy |
| **09** | Live Resume | `LIVE_ANTIGRAVITY` | **PASS** | Gửi `RESUME` chuyển `task_status=RUNNING`, `run_status=RUNNING`; `execute_pipeline` bỏ qua bước 1 đã `CLOSED`, chạy live bước 2 và đạt `COMPLETED` / `VERIFIED_PASS` |
| **10** | Live Cancel Killing Process | `LIVE_ANTIGRAVITY` | **PASS** | `task_id=task_d7d2c572220444aa`, gửi `CANCEL` khi `agy.exe` đang chạy trả `cancel_confirmed=True`, `task_status=CANCELLED`, `run_status=CANCELLED`, `lease_state=RELEASED`, `cleanup_id=clnp_4a04c7aceef8498d` |
| **11** | Duplicate Interrupt Idempotency | `REAL_CONTAINER` | **PASS** | Lặp `PAUSE` cùng `idempotency_key="dup-key-11"` trả bản 1 `CONFIRMED`, bản 2 `DEDUPLICATED` giữ nguyên `interrupt_id` |
| **12** | QA Rejection | `FAULT_INJECTED` | **PASS** | Thiết lập `qa_sandbox_passed=False` và defect tìm thấy dẫn tới `VERIFIED_FAIL`, `task_status=FAILED`, `delivery_id=None`, không bàn giao sản phẩm lỗi |
| **13** | Approval Enforcement | `REAL_CONTAINER` | **PASS** | Sau khi vá Bug #4, vượt ngưỡng ngân sách tạo `ApprovalRequest` `PENDING`, khóa `task_status=WAITING_APPROVAL`, `engine_calls=0`, chỉ giải quyết khi `operator.bob` duyệt độc lập |
| **14** | Permission Enforcement (Tool & Path) | `REAL_CONTAINER` | **PASS** | Gọi `tools.code.run_sandbox` bằng `it.artifact_worker` bị từ chối `DENIED` / `TOOL_NOT_IN_AGENT_ALLOWLIST` kèm sự kiện `tool.call_denied`; đọc `.env` ném `PermissionError: WORKSPACE_VIOLATION` |
| **15** | Application Restart Persistence | `FAULT_INJECTED` | **PASS** | Task hoàn tất `task_fe5f774faae94236` cùng artifact trên đĩa vẫn truy vấn khớp toàn vẹn sau khi đóng và mở lại `ApplicationContainer` mới trên cùng DB |
| **16** | Interrupted Execution Recovery | `FAULT_INJECTED` | **PASS** | Task/Run `RUNNING` (`task_ec52eed1cf1a4f69`) kèm lease hết hạn được `StartupRecoveryService` phát hiện vào `recovered_task_ids`, phát sự kiện `workflow.reconciliation_recorded` (`NEEDS_RECONCILIATION`) và chuyển lease sang `EXPIRED` |
| **17** | Process Learning Handoff | `FAULT_INJECTED` | **PASS** | `retrospective_status=DELIVERED_TO_PROCESS` ngay khi hoàn tất; gọi `reconcile_pending()` lần sau trả `reconciled_count=0`, không tạo retrospective trùng |
| **18** | Concurrent 2 Live Workers | `LIVE_ANTIGRAVITY` | **PASS** | Chạy song song 2 luồng `agy.exe` (`task_f3fdbae70abe4e51` và `task_f0f8e04e31414336`) hoàn tất cả 2 với lease và artifact độc lập (`34725` và `35165` tokens), không lỗi lock SQLite |
| **19** | Provider Failure Modes | `FAULT_INJECTED` | **PASS** | Tiêm 6 lỗi chuẩn `TIMED_OUT`, `NETWORK_ERROR`, `INVALID_RESPONSE`, `PROVIDER_ERROR`, `QUOTA_EXCEEDED`, `AUTH_ERROR`; với `safe_retry=False` giữ `call_count=1`, giải phóng lease sạch sẽ |
| **20** | Full Live E2E Pipeline | `LIVE_ANTIGRAVITY` | **PASS** | `task_id=task_d77f5c0b58044ddf`, đủ `delivery_id=dlv_1109af8d7cbb40ee`, `cleanup_id=clnp_9f92f26864654db1`, `handoff_id=phnd_156615b8d00d44a6`, `retrospective_id=ret_4dba9096d4b54b`, `62` events |
| **EXT** | Multi-Provider Live API Switching (Gemini / OpenAI / Ollama) | `LIVE_MULTI_PROVIDER` | **BLOCKED** | Môi trường không có API key và daemon cục bộ |

---

## 6. Đánh giá Telemetry Tài nguyên & Chi phí

Bảng số liệu thu trực tiếp từ log `[LIVE_METRIC]` của các lần chạy live `agy.exe`:

| Kịch bản | Input Tokens | Output Tokens | Total Tokens | Thời lượng (ms) | Telemetry Status | Chi phí USD (`actual` / `estimated`) |
|---|---|---|---|---|---|---|
| Scenario 01 & 07 | `33,352` | `1,372` | `34,724` | `45,977` | `VERIFIED_MEASURED` | `None` / `None` (`UNAVAILABLE_FROM_PROVIDER`) |
| Scenario 02 | n/a | n/a | `34,807` | đo trong run | `VERIFIED_MEASURED` | `None` / `None` (`UNAVAILABLE_FROM_PROVIDER`) |
| Scenario 03 (3 bước) | cộng dồn 3 bước | cộng dồn 3 bước | `88,336` | đo trong run | `VERIFIED_MEASURED` | `None` / `None` (`UNAVAILABLE_FROM_PROVIDER`) |
| Scenario 18 (Task A) | đo per-step | đo per-step | `34,725` | đo trong run | `VERIFIED_MEASURED` | `None` / `None` (`UNAVAILABLE_FROM_PROVIDER`) |
| Scenario 18 (Task B) | đo per-step | đo per-step | `35,165` | đo trong run | `VERIFIED_MEASURED` | `None` / `None` (`UNAVAILABLE_FROM_PROVIDER`) |
| Scenario 20 | `28,948` | `557` | `29,505` | đo trong run | `VERIFIED_MEASURED` | `None` / `None` (`UNAVAILABLE_FROM_PROVIDER`) |

Đo kiểm `DefaultHostMetricsSampler` trên Windows trả `cpu_seconds=1.5625` và `rss_memory_bytes=None` do chưa có module đọc `/proc/self/status` trên Windows khi thiếu `psutil`. Hệ thống bảo toàn tuyệt đối nguyên tắc không bịa chi phí USD hay RSS bộ nhớ.

---

## 7. Danh sách Lỗi Đã Tìm Thấy và Bản Vá Kiểm soát

| Mã lỗi | Tệp ảnh hưởng | Nguyên nhân gốc | Cách khắc phục tối thiểu | Kiểm thử hồi quy |
|---|---|---|---|---|
| **Bug #1** | [coordinator.py](../../core/runtime/coordinator.py), [worker_sessions.py](../../core/orchestration/worker_sessions.py) | Truyền đường dẫn file (`result.md`) làm `workspace_path` và chưa tạo thư mục bước trên đĩa trước preflight, làm `agy.exe` báo `Workspace directory does not exist` | Thêm `_resolve_engine_workspace_dir`, truyền đường dẫn tương đối trong prompt, tạo sẵn thư mục đích trong coordinator | `test_regression_workspace_dir_created_and_file_scope_resolved_to_dir` (`PASS`) |
| **Bug #2** | [pipeline.py](../../core/runtime/pipeline.py), [contract.py](../../engines/contract.py), [registry.py](../../engines/registry.py), [antigravity.py](../../engines/providers/antigravity.py), [adapter.py](../../engines/antigravity/adapter.py), [worker_sessions.py](../../core/orchestration/worker_sessions.py) | `CoordinatorOwnedHandle` và `EngineRegistry`/`AntigravityEngineAdapter` chưa nối `cancel_event` và callback dừng tiến trình con | Thêm `execute_cancellable`, truyền `cancel_event` và `ProcessHandleController` vào `stream_task(..., cancel_event, controller)` có kiểm tra signature giữ tương thích adapter giả lập cũ | `test_regression_cancel_propagates_to_antigravity_engine_adapter` (`PASS`) và Scenario 10 live (`PASS`) |
| **Bug #3** | [coordinator.py](../../core/runtime/coordinator.py), [worker_sessions.py](../../core/orchestration/worker_sessions.py) | `PAUSE` trên task 1 bước bị trôi xuống QA; `RESUME` bỏ qua kiểm tra `accepted=False` khi thiếu `context.run` khiến Task kẹt `BLOCKED`; retry `StaleStateError` kiểm tra `"STALE_STATE"` thay vì `"STALE_STATE_UPDATE"` | Kiểm tra `OPERATOR_HOLD` trước QA; tái sử dụng Run/Lease đang `RUNNING` và bỏ qua bước đã `CLOSED`; truyền `run=resumed_run` khi resume và kiểm tra `accepted`; khớp cả `"STALE_STATE_UPDATE"` | `test_regression_pause_on_single_step_preserves_blocked_hold_and_resumes`, `test_regression_pause_and_resume_skips_completed_steps` (`PASS`) và Scenario 08/09 live (`PASS`) |
| **Bug #4** | [coordinator.py](../../core/runtime/coordinator.py) | `_transition_task_to_waiting_approval` tạo `ApprovalPolicyContext` sai field (`rule_id`/`effect`/`reason` thay vì `reason_code`) và truyền `request_fingerprint` không đủ 64 ký tự hex | Chuẩn hóa `request_fingerprint` về SHA-256 hex 64 ký tự và khởi tạo `ApprovalPolicyContext` đúng `matched_rule_ids`, `rule_versions`, `reason_code` | `test_regression_budget_approval_gate_creates_valid_approval_request` (`PASS`) và Scenario 13 (`PASS`) |

---

## 8. Tổng hợp Kết quả Kiểm thử Sau Lần Sửa Mã Cuối

1. **Full Offline Suite:** `python -m pytest tests -q -rs --tb=short` đạt **`378 passed, 45 skipped in 230.17s (0:03:50)`**.
   - `45 skipped` gồm: `2` ca `crewai` chưa cài gói, `22` ca live CLI/Provider cũ và `20` ca chấp nhận mới trong [test_phase_11_5_live_runtime_acceptance.py](../../tests/integration/test_phase_11_5_live_runtime_acceptance.py) yêu cầu `AI_VILLAGE_RUN_LIVE=1`, cùng `1` ca Docker sandbox live.
2. **Targeted Regression & Adapter Compatibility Suite:** `python -m pytest tests/core/test_master_worker_spike_unit.py tests/engines/test_engine_provider_contract_unit.py tests/runtime/test_phase_11_5_runtime_fixes.py -v --tb=short` đạt **`33 passed in 22.98s`**.
3. **Live Antigravity Scenarios (`AI_VILLAGE_RUN_LIVE=1`):** Các kịch bản `01 & 07`, `02`, `03`, `08 & 09`, `10` (chạy xác nhận lại sau lần sửa cuối tại `adapter.py`/`antigravity.py` trong `14.54s`), `18` và `20` đều **`PASS`** trên `agy.exe 1.5.15`.
4. **Control & Recovery Scenarios (`AI_VILLAGE_RUN_LIVE=1`):** Các kịch bản `04 & 05`, `06`, `11`, `12`, `13`, `14`, `15–17`, `19` đều **`PASS`** trên container và SQLite thật.

---

## 9. Remaining Gaps, Risks & Production-Readiness Verdict

### Các khoảng trống còn tồn tại

1. **Multi-provider live API (`BLOCKED`):** Chưa có kiểm chứng live đối với Google Gemini API, OpenAI hoặc Ollama do thiếu credential và dịch vụ cục bộ.
2. **Docker Sandbox Live:** Chưa thực thi kiểm chứng `tools.code.run_sandbox` với Docker container thật ở chế độ `AI_VILLAGE_RUN_LIVE=1`.
3. **HTTP/SSE & 2D UI:** Cổng FastAPI cho 11 operation DTO và luồng SSE thuộc phạm vi Phase 12; giao diện thuộc Phase 13.
4. **Lease chưa hết hạn khi restart:** `StartupRecoveryService` thu hồi các lease đã hết TTL và gắn cờ `NEEDS_RECONCILIATION` cho Run gián đoạn, không tự cưỡng bức hủy lease còn hạn TTL nếu worker cũ chưa tắt hẳn.
5. **Phân tách nhóm lỗi `INVALID_RESPONSE` / `CREDENTIAL_UNAVAILABLE` và `rss_memory_bytes` Windows:** Hai mã lỗi trên hiện gộp vào `INTERNAL_FAILURE` và RSS trên Windows trả `None` khi thiếu `psutil`.

### Phán quyết Nghiệm thu

**CONDITIONAL GO (`LEVEL 3 — LIVE_ANTIGRAVITY_VERIFIED`) — ĐỦ ĐIỀU KIỆN MỞ KHÓA PHASE 12 (`P12.01 — API & Realtime`)** cho cấu hình runtime đơn nhà cung cấp `Antigravity CLI`. Hệ thống **chưa đạt `LEVEL 4`** cho triển khai đa nhà cung cấp thương mại cho đến khi bổ sung kiểm chứng live provider API thứ hai, Docker sandbox live và hoàn tất tầng API/UI ở Phase 12–13.

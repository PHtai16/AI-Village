---
trigger: always_on
description: Bộ nhớ dự án AI Village cập nhật trạng thái và ranh giới kỹ thuật sau khi hoàn tất PHASE 11.5 (Application Integration & Runtime Readiness)
---

# Bộ nhớ dự án AI Village sau PHASE 11.5

## Trạng thái tiến độ và kiểm chứng
- Dự án đã hoàn tất **Chặng A đến Chặng G (`PHASE 11` + `Gate G: PASS`)** và hoàn tất **CHẶNG G.5 / `PHASE 11.5 — APPLICATION INTEGRATION & RUNTIME READINESS` (`11.5-A`–`11.5-L`, `100/133` work packages)** ở mức `OFFLINE_E2E_VERIFIED`.
- Chuỗi commit triển khai `PHASE 11.5` trên `main`: `741f14d` và `ec029b0` cho đặc tả kỹ thuật, `837e073` cho migration `0021` và SQLite repositories, `51e876b` cho Scheduler fencing/budget/preflight/recovery/timeline/reconciler/providers, `6d13c89` cho pipeline 20 bước/Unified Runtime/Composition Root/DTO, và `a5bd974` cho xác minh 32 bài test unit/integration và toàn bộ 15 kịch bản E2E (`14` P0 cộng Scenario `#11` P1).
- Báo cáo kiểm toán nằm tại `docs/reviews/PHASE_11_5_AUDIT.md`, kèm hai tài liệu vận hành `docs/operations/RUNTIME_ARCHITECTURE.md` và `docs/operations/RUNTIME_OPERATIONS_RUNBOOK.md`.
- Trọng tâm kế tiếp: **CHẶNG H / PHASE 12 — API & Realtime** bắt đầu từ `P12.01`.

## Bản đồ thành phần hiện có trên đĩa
- `agents/`: có `agents/master/agent.yaml` và `agents/roles/it_artifact_worker/agent.yaml` dùng `connection_id: "default_antigravity"` và giữ `tools.allowed: []`, `skills.allowed: []`, cùng 9 manifest phòng ban tại `agents/departments/*/department.yaml`.
- `core/`: giữ thuần AST 100%, không import `sqlite3`, `storage`, `api`, `ui`, `fastapi`, `starlette`, `uvicorn`. `core/runtime/` đã đầy đủ `container_contracts.py`, `pipeline.py`, `coordinator.py`, `unified_runtime.py`, `custom_runtime.py`, `recovery.py`, `process_reconciler.py`, `error_policy.py`, `contracts_app.py`, `application_services.py` và export lười PEP 562 tại `core/runtime/__init__.py`.
- `engines/`: có `AntigravityEngineAdapter` đã kiểm chứng live trên `agy.exe`, `GoogleGeminiAdapter` mới kiểm chứng unit/contract, cùng `ProviderManagementService` trong `engines/provider_manager.py`. Chưa có adapter OpenAI, Anthropic hay Ollama.
- `tools/` và `sandbox/`: có 17 công cụ chuẩn đăng ký qua `tools/registry_bootstrap.py`, `GovernedMcpBridge` và `sandbox/Dockerfile`.
- `storage/`: SQLite migrations `0001` đến `0021`. `SQLiteRepositoryStore` đã gắn đủ repositories, `engine_connections`, fencing/heartbeat scheduler, `BEGIN IMMEDIATE` budget reservation và `recover_task` đối soát cả tái sử dụng artifact chéo Task.
- `api/`, `skills/`, `ui/`: `api/bootstrap.py` là Composition Root chính thức; `api/artifacts.py` giữ 2 endpoint đọc Gate E và toàn bộ 11 operation DTO đọc/ghi tại `core/runtime/application_services.py` đã sẵn sàng gắn FastAPI router tại Phase 12. `ui/` vẫn là scaffold React/Vite từ Chặng A.

## Điểm lưu ý khi triển khai CHẶNG H (PHASE 12–13)
- Controller tại `api/` chỉ gọi `ApplicationCommandService` và `ApplicationReadService` trong `core/runtime/application_services.py`, đọc cùng nguồn từ `ApplicationContainer.store`, tuyệt đối không viết logic điều phối trùng trong HTTP handler, không lộ `credential_ref`, secret hay quyền tool thô ra HTTP/SSE/browser, và giữ nguyên giá trị `None` khi Provider chưa cung cấp số liệu usage/chi phí.
- Giao diện 2D ở Phase 13 chỉ mở khóa triển khai sau khi Phase 12 hoàn tất HTTP read models, SSE event journal stream và chính sách kiểm soát quyền.

## Kỷ luật vận hành cục bộ
- Đọc tài liệu theo thứ tự `docs/architecture/SYSTEM_BLUEPRINT.md`, `docs/standards/`, `docs/PROGRESS.md`, rồi `AGENTS.md`.
- Shell mặc định là Windows PowerShell: nối lệnh bằng `;`, không dùng `&&`.
- Chỉ ghi nhận hoàn tất sau khi chạy `python -m pytest` và `git diff --check` sau chỉnh sửa cuối, sau đó commit chuẩn Conventional Commits và push lên `origin/main`.

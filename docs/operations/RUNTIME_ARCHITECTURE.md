# KIẾN TRÚC TÍCH HỢP RUNTIME AI VILLAGE (PHASE 11.5)

Tài liệu này mô tả cấu trúc lắp ghép phụ thuộc, ranh giới AST giữa các lớp, bảng tham số cấu hình và đường ống thực thi 20 bước của AI Village sau khi hoàn tất `PHASE 11.5` tại [api/bootstrap.py](../../api/bootstrap.py), [core/runtime/coordinator.py](../../core/runtime/coordinator.py) và [core/runtime/unified_runtime.py](../../core/runtime/unified_runtime.py).

## 1. Composition Root và Đồ thị Phụ thuộc

Tầng khởi tạo ứng dụng đặt ngoài `core/` tại [api/bootstrap.py](../../api/bootstrap.py) qua hai hàm công khai `build_application_container()` và `shutdown_application()`. Module này tuyệt đối không giữ biến store toàn cục ở cấp module và không tạo tệp hay mở kết nối SQLite lúc import.

Mỗi đối tượng `ApplicationContainer` sở hữu đúng một thực thể `SQLiteRepositoryStore` gắn với `db_path` trong `ApplicationConfig`. Quá trình khởi tạo lần lượt dựng `EventJournal`, `WorkflowLifecycleController`, `PermissionManager`, `ApprovalService`, `ArtifactVaultService`, `EvidenceAndKnowledgeService`, `EngineRegistry`, `ProviderManagementService`, `ToolRegistry`, `ToolRuntime`, các dịch vụ phòng ban `ReceptionDepartmentService`, `InterruptRoutingService`, `AgentRegistryService`, `MasterPlanningService`, `DynamicTeamBuilderService`, `WorkerSessionLifecycleService`, `ExecutionSchedulerService`, `ResourcesDepartmentService`, `QaDepartmentService`, `VaultDepartmentService`, `SkillLifecycleService`, `ProcessDepartmentService`, `PostTaskCleanupService`, `ProcessLearningReconciler`, `StartupRecoveryService`, `ApplicationCoordinator`, `UnifiedAgentRuntime`, `ApplicationCommandService` và `ApplicationReadService`.

```mermaid
flowchart TD
    Config["ApplicationConfig & ApplicationOverrides"] --> Bootstrap["api/bootstrap.py: build_application_container"]
    Bootstrap --> Store["SQLiteRepositoryStore duy nhất mỗi container"]
    Store --> Repos["Tasks, Runs, Events, Metadata, Reception, Interrupts, Scheduler, Resources, Cleanup, Process, Skills"]
    Repos --> Engines["EngineRegistry & ProviderManagementService"]
    Repos --> Governance["PermissionManager & ApprovalService"]
    Repos --> Services["Phòng ban & Điều phối: Reception, Interrupts, Planning, Team, WorkerSessions, Scheduler, Resources, QA, Vault, Cleanup, Skill, Process"]
    Services --> Recovery["StartupRecoveryService & ProcessLearningReconciler"]
    Services --> Coordinator["ApplicationCoordinator: Đường ống 20 bước"]
    Coordinator --> Unified["UnifiedAgentRuntime & CustomAgentRuntime bridge"]
    Coordinator --> Facade["ApplicationCommandService & ApplicationReadService"]
```

Khi đóng ứng dụng, `shutdown_application()` đóng kết nối cơ sở dữ liệu qua `store.close()` để giải phóng toàn bộ khóa tệp WAL trên Windows trước khi xóa thư mục tạm hoặc khởi chạy container mới trên cùng tệp DB. Hai container chạy song song trên hai cấu hình `ApplicationConfig` khác nhau cô lập hoàn toàn về bộ nhớ và lưu trữ.

## 2. Ranh giới AST và Nguyên tắc Cô lập Lớp

Ranh giới giữa các thư mục được kiểm soát tự động bằng kiểm tra AST trong bộ test:

| Thư mục | Vai trò kiến trúc | Ràng buộc phụ thuộc bắt buộc |
| --- | --- | --- |
| `core/` | Hợp đồng dữ liệu, máy trạng thái Task/Run, chính sách, điều phối pipeline 20 bước, read/command DTO | Cấm import `sqlite3`, `storage`, `api`, `ui`, `fastapi`, `starlette`, `uvicorn` |
| `api/` | Composition Root [api/bootstrap.py](../../api/bootstrap.py) và endpoint đọc Artifact [api/artifacts.py](../../api/artifacts.py) | Không chứa logic điều phối thay thế `core/`, chỉ tiêm port xuống service |
| `storage/` | Migrations `0001`–`0021`, `SQLiteRepositoryStore`, Artifact Vault, Evidence Vault và phục hồi `recover_task` | Thực thi các protocol do `core/` định nghĩa dưới giao dịch `BEGIN IMMEDIATE` |
| `engines/` | Hợp đồng `EngineAdapter`, `EngineRegistry`, `ConnectionRegistry`, `ProviderManagementService` | Chỉ giải mã `credential_ref` ngay trước lúc gọi transport/CLI |
| `tools/` | Đăng ký và thực thi 17 công cụ chuẩn cùng `GovernedMcpBridge` | Không gắn prompt hay nhân vật cụ thể |

Do `core/contracts` và `core/runtime` có liên kết chéo thông qua `governance`, [core/runtime/__init__.py](../../core/runtime/__init__.py) áp dụng xuất khẩu lười theo PEP 562 qua `__getattr__` nhằm giữ thứ tự import sạch và không gây vòng lặp khi nạp `core.contracts`.

## 3. Cấu hình `ApplicationConfig` và Kết nối Mặc định

Lớp Pydantic `ApplicationConfig` trong [core/runtime/container_contracts.py](../../core/runtime/container_contracts.py) khóa `extra="forbid"` và từ chối chuỗi bí mật tại trường định danh mô hình:

| Trường cấu hình | Giá trị mặc định | Mục đích |
| --- | --- | --- |
| `db_path` | Bắt buộc | Đường dẫn tệp SQLite chính của container |
| `workspace_root` | Bắt buộc | Thư mục gốc cô lập file làm việc của mọi Task |
| `output_root` | Bắt buộc | Thư mục xuất artifact và kết quả xác minh |
| `managed_temp_root` | Bắt buộc | Thư mục tệp tạm được phép dọn bởi `PostTaskCleanupService` |
| `runtime_dir` | Bắt buộc | Thư mục trạng thái runtime và vùng dữ liệu `skills` |
| `agents_dir` | `None` | Thư mục manifest YAML nạp Master, phòng ban và Worker |
| `default_provider_id` | `"antigravity"` | Provider mặc định khi `PipelineExecutionRequest` không chỉ định riêng |
| `default_connection_id` | `"default_antigravity"` | Kết nối mặc định khớp với manifest `core.master` và `it.artifact_worker` |
| `default_model_id` | `None` | Model mặc định kiểm tra `ensure_not_secret` |
| `default_lease_ttl_seconds` | `300` | Thời hạn lease mặc định từ `5` tới `86400` giây |
| `default_step_timeout_seconds` | `120.0` | Timeout mặc định cho mỗi bước thực thi |
| `enable_startup_recovery` | `True` | Bật chạy `StartupRecoveryService.recover_on_startup()` ngay lúc khởi tạo |
| `auto_migrate` | `True` | Tự áp dụng migration SQLite lên tới phiên bản `0021` |
| `register_default_tools` | `True` | Đăng ký đủ bộ 17 công cụ chuẩn vào `ToolRegistry` |
| `environment` | `"production"` | Ngữ cảnh vận hành `"production"`, `"test"` hoặc `"development"` |

## 4. Đường ống Thực thi 20 Bước và Cầu nối `AgentRuntime`

Mọi tác vụ chạy qua [ApplicationCoordinator](../../core/runtime/coordinator.py), [UnifiedAgentRuntime](../../core/runtime/unified_runtime.py) hoặc cầu nối `CustomAgentRuntime(..., coordinator=...)` đều đi qua cùng một đường ống chuẩn 20 bước:

1. Bước 1 tới Bước 3: `ReceptionDepartmentService.receive_user_request` tạo Task mới ở trạng thái `QUEUED` kèm khóa idempotency và cô lập hội thoại; từ chối `WORKSPACE_VIOLATION` nếu đường dẫn tham chiếu vượt ngoài `workspace_root`.
2. Bước 4 tới Bước 5: `MasterPlanningService` phân rã kế hoạch có kiểm chứng capability từ Registry đang `ACTIVE`; `DynamicTeamBuilderService` lập đề xuất nhóm nhân sự và ghim phiên bản manifest. Nếu brief quá ngắn hoặc thiếu thông tin bắt buộc, đường ống dừng sớm với `NEEDS_CLARIFICATION`.
3. Bước 6 tới Bước 7: `ExecutionSchedulerService` nạp mục vào hàng đợi và cấp `ExecutionLease` có `fencing_token` tăng đơn điệu gắn đúng `task_filter` và `run_filter` trong khi vẫn kiểm concurrency trên toàn bucket dùng chung.
4. Bước 8: `ResourcesDepartmentService.reserve_execution_budget` kiểm tra ngân sách `PROJECT` và `TASK` bằng giao dịch SQLite `BEGIN IMMEDIATE` trước khi gọi Engine, chuyển Task về `BLOCKED` nếu thiếu ngân sách.
5. Bước 9 tới Bước 13: Với từng bước theo thứ tự topo, `ApplicationCoordinator` cập nhật handle hủy riêng theo step và attempt, chạy `run_execution_preflight` 20 kiểm tra read-only, chuyển Task và Run sang `RUNNING`, xác nhận lease `ACTIVE`, gọi `WorkerSessionLifecycleService.execute_worker_step`, ghi sổ cái usage tức thì và kiểm lại `fencing_token` kèm gia hạn heartbeat trước khi ghi artifact hay chuyển giao `WorkerHandoffService`.
6. Bước 14 tới Bước 16: `VaultDepartmentService` lưu bản thể artifact vào Vault gắn SHA-256, `QaDepartmentService.verify_deliverables` kiểm định độc lập bởi actor khác người tạo để sinh `QaVerificationEvidence` đồng bộ trạng thái xác minh vào Vault, `CollaborationDeliveryService.compile_master_delivery` lập biên bản bàn giao.
7. Bước 17 tới Bước 20: `ResourcesDepartmentService.reconcile_execution_budget` đối chiếu dự phòng ngân sách, `WorkflowLifecycleController` kết thúc Run trước rồi kết thúc Task, giải phóng lease, `PostTaskCleanupService` dọn tệp tạm trong `managed_temp_root` và `ProcessLearningReconciler` hoàn tất liên kết retrospective sang Process khi được bật.

Thông số đặc tả nguồn đối chiếu tại [PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md](../PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md) và lộ trình dự án tại [PROGRESS.md](../PROGRESS.md).

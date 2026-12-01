# CẨM NANG VẬN HÀNH RUNTIME AI VILLAGE (PHASE 11.5)

Tài liệu này hướng dẫn vận hành, xử lý sự cố và kiểm thử cho lớp tích hợp runtime sau `PHASE 11.5`, bao phủ Scheduler Lease, Resource Budget, 6 hành động Interrupt, Startup Recovery, quản lý Provider, ma trận lỗi và kiểm thử trên Windows PowerShell.

## 1. Điều phối Scheduler, Lease Fencing và Gia hạn Heartbeat

`ExecutionSchedulerService` trong [core/optimization/scheduler.py](../../core/optimization/scheduler.py) cấp phát `ExecutionLease` có số hiệu `fencing_token` tăng đơn điệu cho từng cặp Task và Run:

1. Trước và ngay sau mỗi lượt thực thi Worker, `ApplicationCoordinator` gọi `validate_lease_fencing()` kiểm tra lease còn `ACTIVE` hoặc `RESERVED`, chưa quá `expires_at`, khớp `owner_token` và khớp chính xác `expected_fencing_token`.
2. Nếu một worker cũ giữ `fencing_token` lỗi thời gửi yêu cầu vào bước preflight hoặc ghi kết quả, check số 19 `scheduler_lease_valid` chặn fail-closed với mã `STALE_LEASE_FENCING_REJECTED` hoặc `LEASE_EXPIRED` và không làm biến đổi trạng thái Task hay Run.
3. Sau khi hoàn tất một bước hợp lệ, coordinator gọi `renew_lease_heartbeat()` để nới `expires_at` với giá trị TTL mới lớn hơn mốc hết hạn hiện tại.
4. Khi lease vượt quá TTL mà không nhận heartbeat, `recover_expired_leases()` chuyển lease sang `EXPIRED` và trả queue entry về trạng thái sẵn sàng điều phối lại hoặc giải phóng slot concurrency ngay cho các Task khác trong cùng bucket.
5. Khi chạy trong `ApplicationCoordinator.execute_pipeline()`, `reserve_next_execution()` nhận `task_filter` và `run_filter` đúng Task và Run hiện tại để không lấy nhầm lease của tác vụ khác đang chờ lại trong hàng đợi.

## 2. Ngân sách Tài nguyên và Quy tắc Trung thực Số liệu `None`

`ResourcesDepartmentService` tách hoàn toàn `PROJECT` và `TASK` budget khỏi `quota_bucket_key` của Scheduler tại [core/departments/resources.py](../../core/departments/resources.py):

- Kiểm tra và giữ chỗ trước thực thi ở Bước 8 chạy trong giao dịch SQLite `BEGIN IMMEDIATE` qua `reserve_budget_atomically()`, bảo đảm hai luồng cạnh tranh cùng lúc không bao giờ vượt trần ngân sách chung. Nếu tổng chi tiêu đã ghi cộng giữ chỗ đang `ACTIVE` và phần ước lượng mới vượt ngưỡng `budget_cost_usd_limit`, hệ thống chặn trước khi gọi Engine, ghi sự kiện `resources.budget_critical_triggered` vào Journal và giữ nguyên giá trị chi tiêu chưa phát sinh.
- Ngay sau mỗi lần gọi Engine ở Bước 11 kể cả khi thất bại hay timeout, `ApplicationCoordinator` ghi ngay một `ResourceLedgerEntry` với `idempotency_key` gắn theo `run_id`, `step_id`, `attempt` và nguồn đo thực tế.
- Nếu Provider không trả số liệu token hoặc chi phí như mô hình CLI hoặc adapter offline, các trường `input_tokens`, `output_tokens`, `total_tokens`, `estimated_cost_usd` và `actual_cost_usd` bắt buộc giữ nguyên `None` kèm `token_usage_status = "UNAVAILABLE_FROM_PROVIDER"` và `cost_source = "UNAVAILABLE_FROM_PROVIDER"`. Hệ thống chỉ ghi `0.0` khi adapter xác nhận rõ nguồn `LOCAL_FREE_ZERO`.

## 3. Sáu Hành động Interrupt của Người vận hành

`ApplicationCommandService.request_interrupt()` và `ApplicationCoordinator.request_interrupt()` hỗ trợ đủ 6 hành động trên máy trạng thái chính thức:

| Hành động | Chuyển trạng thái và cơ chế xử lý | Ghi chú vận hành |
| --- | --- | --- |
| `PAUSE` | Chuyển Task đang `RUNNING` về `BLOCKED` kèm payload `pause_kind = "OPERATOR_HOLD"` và `resumable = True` | Bảo toàn Run và dữ liệu dở dang để nối lại bằng `RESUME` |
| `CANCEL` | Gửi tín hiệu dừng handle sở hữu qua `WorkflowLifecycleController.request_cancel()`, đóng worker session mở, trả lease với trạng thái `CANCELLED`, chuyển Task và Run về `CANCELLED` và chạy dọn dẹp an toàn một lần | Nếu luồng chạy chính thoát sau khi `_handle_cancel_interrupt` đã dọn dẹp, `_finalize_and_cleanup` tái sử dụng bản ghi cleanup sẵn có |
| `RESUME` | Khôi phục Task đang `BLOCKED` về lại `RUNNING` cùng sự kiện xác nhận tiếp tục và giải quyết incident | Không cho resume nếu Task đã ở trạng thái kết thúc hoặc không thuộc diện giữ tạm |
| `BLOCK` | Chặn tác vụ và đẩy sự cố tới Master xử lý nguyên nhân vướng mắc | Chỉ mở khóa sau khi khắc phục nguyên nhân gốc |
| `REPLAN` | Chuyển yêu cầu chỉnh kế hoạch sang `InterruptRoutingService` để Master xem xét tạo kế hoạch sửa đổi | Giữ vết phiên bản kế hoạch cũ |
| `REASSIGN` | Chuyển yêu cầu đổi nhân sự xử lý; bước chạy mới bắt buộc chạy lại toàn bộ 20 bước preflight | Cấm dùng lại `approval_id` đã tiêu thụ |

Mọi `InterruptCommandRequest` có chứa chuỗi dạng secret hay API key ở trường `reason` bị từ chối fail-closed ngay tại tầng kiểm tra Pydantic trước khi chạm tới cơ sở dữ liệu hoặc Journal.

## 4. Phục hồi Khởi động 7 Hạng mục và Xử lý `NEEDS_RECONCILIATION`

Khi khởi động `build_application_container()` với `enable_startup_recovery=True`, [StartupRecoveryService](../../core/runtime/recovery.py) quét toàn bộ cơ sở dữ liệu theo 7 hạng mục và trả về `StartupRecoveryReport`:

1. Nhận diện Task đang `RUNNING` và Run đang `RUNNING` trước lúc sập tiến trình, tuyệt đối không tự bịa trạng thái `COMPLETED`.
2. Đánh dấu hết hạn các `ExecutionLease` quá `expires_at` qua `recover_expired_leases()`.
3. Đóng toàn bộ worker session đang `ACTIVE` còn kẹt sang trạng thái thất bại an toàn.
4. Giải phóng các giữ chỗ ngân sách `ACTIVE` mồ côi gắn với Task hoặc Run đã kết thúc hoặc bị khóa qua `expire_orphan_reservations()`.
5. Liệt kê các bàn giao học hỏi Process đang ở trạng thái `PENDING_PROCESS_LINK`.
6. Kiểm tra và chạy bổ sung dọn dẹp an toàn cho các Task kết thúc chưa có bản ghi cleanup.
7. Tổng hợp danh sách các sự cố interrupt còn mở để Master hoặc Operator quyết định.

Khi `recover_task()` trong [storage/repositories/recovery.py](../../storage/repositories/recovery.py) hoặc `reconcile_interrupted_task()` trả về `NEEDS_RECONCILIATION`, người vận hành kiểm tra `EventJournal`, xác minh sản phẩm trên đĩa thuộc `workspace/{task_id}/` rồi chọn một trong ba hướng: tạo `ApprovalRequest` xác nhận bù kết quả nếu sản phẩm hợp lệ, gọi `RESUME` nếu bước đó có `safe_retry = True`, hoặc phát lệnh `CANCEL` để dọn dẹp và đóng Task an toàn. Khi `ProcessLearningReconciler` chạy, mọi bản ghi `task_retrospectives` và liên kết `process_handoff_reconciliations` được chèn vào bảng bổ sung mới để giữ nguyên bất biến append-only của bảng `process_learning_handoffs` từ migration `0020`.

## 5. Quản lý Provider Connection và Kiểm tra Sức khỏe

`ProviderManagementService` trong [engines/provider_manager.py](../../engines/provider_manager.py) đồng bộ metadata kết nối giữa bảng SQLite `engine_connections` ở migration `0021` và `ConnectionRegistry`:

- Mọi thao tác đăng ký hoặc bật tắt kết nối đều đi qua `PermissionManager` và kiểm tra chống lưu mật khẩu thô. Cấu hình chỉ lưu `credential_ref`, ví dụ tên biến môi trường, tuyệt đối không đưa giá trị secret vào `AgentManifest`, `Event`, `TimelineEntry` hay read DTO.
- Hàm `check_connection_health(connection_id)` phân biệt trung thực giữa trạng thái `HEALTHY`, `DEGRADED`, `UNCONFIGURED`, `UNREACHABLE`, `DISABLED` và `NOT_VERIFIED` dựa trên kiểm tra thực tế `discover()` hoặc sự tồn tại của `credential_ref`.

## 6. Ma trận Phân loại Lỗi và Chính sách Retry

Hàm `classify_runtime_error()` tại [core/runtime/error_policy.py](../../core/runtime/error_policy.py) quy chuẩn việc retry và chuyển trạng thái cuối:

| Nhóm lỗi | Mã đại diện | Tự retry | Chuyển trạng thái đích |
| --- | --- | --- | --- |
| Lỗi tạm thời từ Provider hoặc mạng | `NETWORK_ERROR` | Có nếu `safe_retry=True` và chưa vượt `max_retries` kèm backoff | Hết lượt chuyển Task và Run về `FAILED` |
| Quá thời gian chờ có `safe_retry=True` | `TIMED_OUT` | Có theo backoff giới hạn | Hết lượt chuyển Run về `TIMED_OUT`, Task về `FAILED` |
| Quá thời gian chờ với `safe_retry=False` | Chuyển thành `UNVERIFIED_EXTERNAL_STATE` | Cấm tự retry | Chặn Run về `TIMED_OUT` và Task về `BLOCKED`, yêu cầu đối soát |
| Vượt tần suất gọi | `RATE_LIMITED` | Có theo exponential backoff bắt đầu từ `2.0` giây | Hết lượt chuyển Task và Run về `FAILED` |
| Hết hạn mức quota | `QUOTA_EXCEEDED` | Không | Chuyển Task về `BLOCKED` và Run về `FAILED`, cần leo thang |
| Từ chối quyền hoặc vượt rào thư mục | `PERMISSION_DENIED`, `WORKSPACE_VIOLATION` | Không | Chặn Fail-Closed sang Task `BLOCKED` và Run `FAILED` |
| Thiếu phê duyệt hợp lệ | `APPROVAL_REQUIRED` | Không | Đưa Task về `WAITING_APPROVAL` |
| Hết hạn lease hoặc sai `fencing_token` | `STALE_LEASE_FENCING_REJECTED` | Không | Khóa lượt ghi cũ, chuyển Task về `BLOCKED` và Run về `FAILED` |
| Kết quả đầu ra hoặc trạng thái không hợp lệ | `OUTPUT_INVALID`, `PARTIAL_EXECUTION` | Không | Chuyển Task và Run về `FAILED`, cần kiểm tra |

## 7. Truy vấn Activity Timeline và Kiểm thử trên Windows PowerShell

Read model `ApplicationReadService.get_task_timeline()` sử dụng [core/events/projections.py](../../core/events/projections.py) đọc các `JournalEntry` theo thứ tự `sequence_number`, giữ `allowlisted_details` như `lease_id`, `fencing_token`, `pause_kind` sau khi lọc qua `sanitize_event_payload()` và `scrub_secret_text()`. Khi tìm dấu vết thực thi, tra cứu trực tiếp bằng `task_id`, `run_id` hoặc `correlation_id` từ `PipelineExecutionResult`.

Trên Windows PowerShell, luôn nối lệnh bằng dấu `;` thay cho `&&`:

```powershell
# Chạy toàn bộ test offline mặc định của Phase 11.5 cùng 15 kịch bản E2E
python -m pytest tests/runtime/ tests/integration/test_phase_11_5_runtime_e2e.py -q

# Chạy toàn kho ở chế độ offline và xem rõ lý do mọi test live/Docker/CrewAI bị skip
python -m pytest tests -q -rs; git diff --check

# Khi cần kích hoạt kiểm chứng CLI hoặc Provider live có kiểm soát (chỉ bật khi có xác nhận môi trường và quota)
$env:AI_VILLAGE_RUN_LIVE = "1"; python -m pytest tests -q -rs
```

Các test live đối với Antigravity CLI, Google Gemini API và Docker Sandbox trong [test_code_and_mcp_tools.py](../../tests/tools/test_code_and_mcp_tools.py) mặc định được skip khi `AI_VILLAGE_RUN_LIVE` chưa bật hoặc Docker Desktop chưa chạy, bảo đảm không bao giờ đánh tráo kết quả kiểm thử `OFFLINE_E2E_VERIFIED` thành kiểm chứng live.

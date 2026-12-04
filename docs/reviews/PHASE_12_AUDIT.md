# Báo cáo Kiểm toán Phase 12: API & Realtime (`P12.01`–`P12.03`)

- **Phạm vi:** Triển khai tầng API HTTP, Unified Read Models (`P12.01`), kênh realtime SSE/WebSocket (`P12.02`) và chính sách xác thực/phân quyền cục bộ (`P12.03`) cho Mission Control mà không nhân bản logic điều phối ngoài `core/`.
- **Mức kiểm chứng công bố:** `OFFLINE_INTEGRATION_VERIFIED` (chạy trên `FastAPI TestClient` cùng SQLite thật và `StubAntigravityAdapter`; chưa bật `AI_VILLAGE_RUN_LIVE=1` để gọi `agy.exe` hay kiểm tra giao diện trình duyệt Phase 13).

## 1. Thành phần đã triển khai

1. **Migration & Lưu trữ (`storage/`):**
   - Bổ sung [0022_phase12_mission_control_state.sql](../../storage/db/migrations/0022_phase12_mission_control_state.sql) thêm hai bảng `app_settings` và `notification_reads` mà không chỉnh sửa các migration lịch sử `0001`–`0021`.
   - Mở rộng [approval_repo.py](../../storage/repositories/approval_repo.py) với `list_approvals` và [sqlite_store.py](../../storage/repositories/sqlite_store.py) với `list_runs`, `list_projects`, `mark_notification_read`, `list_notification_read_map`, `get_app_setting`, `list_app_settings`, `upsert_app_setting` (chặn secret trước khi ghi).
2. **Hợp đồng DTO & Read Facade (`core/runtime/`):**
   - Bổ sung nhóm Pydantic v2 DTO (`extra="forbid"`) trong [contracts_app.py](../../core/runtime/contracts_app.py) cho toàn bộ 18 thành phần Mission Control (Overview 7 khu vực, Checklist, Task Timing, Notifications, Action Inbox tách biệt, Approvals, Departments/Agents Explorer, Meetings, Scheduler, System Resources giữ nguyên `None`, Engine Status tách `CONFIGURED_NOT_CHECKED`, BYOK Connection an toàn, Skills, Trash bảo vệ tệp dùng chung, Global Search, System Settings).
   - Mở rộng `ApplicationReadService` trong [application_services.py](../../core/runtime/application_services.py) và nối đầy đủ tại [bootstrap.py](../../api/bootstrap.py). Sửa `_authorize_read` kiểm tra tường minh `decision.decision == "ALLOW"` trước khi cho đọc dữ liệu.
   - Bổ sung tra cứu `credential_status` trên `ProviderManagementService.check_connection_health` tại [provider_manager.py](../../engines/provider_manager.py) cho các kết nối mở rộng chưa có adapter.
3. **Tầng HTTP, Realtime & Bảo mật (`api/`):**
   - [auth.py](../../api/auth.py): `LocalPolicyAuthResolver` (hỗ trợ `AI_VILLAGE_API_TOKEN` so sánh constant-time hoặc loopback-only khi chạy local dev, từ chối tham số nhạy cảm trên query string, bỏ qua mọi header tự khai báo quyền), `execute_governed_action` đi qua `PermissionManager` và `ApprovalService` dùng một lần, cùng `assert_no_leaked_secrets_in_payload`.
   - [schemas.py](../../api/schemas.py): Pydantic v2 request models cho toàn bộ thao tác ghi.
   - [realtime.py](../../api/realtime.py): `GET /api/v1/events/stream` (SSE) và `WebSocket /api/v1/events/ws` đọc từ `EventJournal`, gửi frame `snapshot` đồng bộ trước khi phát delta, hỗ trợ `Last-Event-ID`, khử trùng lặp theo `event_id` và redact secret.
   - [routes_mission.py](../../api/routes_mission.py) và [routes_resources.py](../../api/routes_resources.py): đầy đủ endpoint `/api/v1/*` phục vụ 8 phân khu Mission Control; giữ nguyên nguyên vẹn hai endpoint đọc Gate E trong [artifacts.py](../../api/artifacts.py).
   - [app.py](../../api/app.py): `create_api_app` kèm `BackgroundTaskExecutor` thực thi pipeline nền và tùy chọn phục vụ static `ui/dist` cho Phase 13.

## 2. Kết quả kiểm chứng

- `python -m pytest tests/api -v`: **7 passed** gồm:
  - [test_p12_01_read_models_and_commands.py](../../tests/api/test_p12_01_read_models_and_commands.py): kiểm chứng toàn bộ read models, Kanban guard `409`, chat + interrupt cancel, meeting transcript + decision, artifact preview/download khớp SHA-256, compare, trash/restore + bảo vệ tệp dùng chung, notifications ack tách biệt action inbox, approval decision, global search và bền vững `settings` qua restart container.
  - [test_p12_02_realtime_sse_stream.py](../../tests/api/test_p12_02_realtime_sse_stream.py): kiểm chứng SSE snapshot-first, reconnect qua `Last-Event-ID`, không trùng `event_id`, redact secret và WebSocket stream.
  - [test_p12_03_api_auth_and_policy.py](../../tests/api/test_p12_03_api_auth_and_policy.py): kiểm chứng chặn token sai/thiếu (`401`), chặn query secret (`400`), chống giả mạo header leo thang quyền (`403`), BYOK connection qua Approval Gate không lộ `credential_ref` hay raw key, và kiểm tra AST purity trên `core/` và `api/`.
- Tổng kết mở khóa: Đủ điều kiện bước sang **PHASE 13 — Giao diện 2D Mission Control (`P13.01`–`P13.08`)** và **Gate H**.

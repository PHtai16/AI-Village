# Hướng dẫn Vận hành Mission Control AI Village

Tài liệu này hướng dẫn người vận hành khởi động hệ thống bằng một lệnh, theo dõi trạng thái thực thi trên Mission Control 2D và Làng 2.5D, xử lý thông báo, quản lý kết nối Provider, sao lưu dữ liệu và khắc phục sự cố thường gặp.

## 1. Khởi động một lệnh và kiểm tra phụ thuộc cục bộ

Chạy kiểm tra môi trường trước khi khởi động bằng trình kiểm tra tích hợp tại `api/launcher.py`:

```powershell
python -m api.launcher --check-only
```

Nếu muốn xuất kết quả dạng JSON để kiểm tra tự động hoặc kiểm tra nhanh trên Windows PowerShell:

```powershell
python -m api.launcher --check-only --json
.\start-ai-village.ps1 --check-only
```

Khi toàn bộ kiểm tra bắt buộc đạt `PASS`, khởi động Mission Control bằng một lệnh:

```powershell
python -m api.launcher
```

Hoặc truyền `--build-ui` để biên dịch lại giao diện React trước khi mở cổng `8000`:

```powershell
.\start-ai-village.ps1 --build-ui --open-browser
```

Những lỗi thường gặp khi khởi động và cách xử lý:

| Mã kiểm tra | Ý nghĩa | Cách khắc phục |
|---|---|---|
| `required_python_packages` ở `FAIL` | Thiếu gói lõi `pydantic`, `yaml`, `fastapi`, `uvicorn` hoặc `httpx` | Chạy `python -m pip install -e ".[stage-e,dev]"` |
| `ui_bundle` ở `WARN` | Chưa có tệp tĩnh `ui/dist/index.html` | Chạy `npm --prefix ui run build` hoặc thêm cờ `--build-ui` |
| `api_port` ở `FAIL` | Cổng TCP mặc định `8000` đang bị tiến trình khác chiếm giữ | Tắt tiến trình cũ hoặc chạy kèm `--port 8001` |
| `antigravity_cli` ở `WARN` | Chưa tìm thấy CLI trong `PATH` hoặc `ANTIGRAVITY_CLI_PATH` | Đặt biến `ANTIGRAVITY_CLI_PATH` trong `.env` cục bộ hoặc dùng kết nối API BYOK |

## 2. Điều hướng Mission Control 2D và Làng 2.5D

Giao diện phục vụ tại `http://127.0.0.1:8000` gồm 3 không gian chính trên thanh bên:

- `Workspace`: mở `#/workspace` cho luồng giao việc trực tiếp, `#/village` cho không gian văn phòng 2.5D đồng bộ trạng thái thật của 23 nhân sự, `#/home` cho bảng KPI tổng quan, `#/chat` cho hộp thoại với Master, và `#/tasks` cho Task Dashboard gồm Checklist Board, Kanban, Task Timing, Activity Journal, Scheduler cùng QA & Run Logs.
- `Flow Library`: mở `#/flows` để lưu, tìm kiếm, chạy lại và rollback quy trình tái sử dụng theo phiên bản, và `#/skills` để quản lý vòng đời 3 trạng thái của kỹ năng tự học.
- `System`: tập trung tại `#/system` gồm sơ đồ 3 tầng Role sang Subagent sang Skill, `#/agents` cho Agent Explorer, tab Học tập & Năng lực, Bộ nhớ dự án Markdown, `#/approvals` cho Approval Center, `#/vault` cho Kho Vault & QA, `#/meetings` cho Phòng họp đa Agent, và `#/resources` cho Tài nguyên & Kết nối.

## 3. Đọc Usage, Token và trạng thái chưa khả dụng từ Provider

Trong khung `Resource Snapshot` tại `#/home` và tab `Usage & Cost` tại `#/resources?tab=usage`, số liệu đo lường tuân theo quy tắc trung thực của `AGENTS.md`:

- `VERIFIED_MEASURED`: số lượng token đầu vào và đầu ra được ghi nhận thực tế từ adapter sau lượt chạy.
- `ESTIMATED`: giá trị ước lượng khi adapter chỉ trả về thông số gần đúng.
- `UNAVAILABLE_FROM_PROVIDER` kèm `Không có dữ liệu từ Provider` hoặc `null`: provider chưa trả về dữ liệu tiền tệ USD hoặc run dừng sớm vì timeout nên hệ thống giữ nguyên `null`, tuyệt đối không tự nhân hệ số để hiển thị chi phí giả.

Cột `Total Tokens` phản ánh tổng token đã đo hợp lệ tích lũy theo từng provider, connection và model, còn `Bản ghi sổ cái / Cảnh báo` thống kê số dòng sổ cái tài nguyên và số cảnh báo vượt ngưỡng đang mở.

## 4. Tách biệt Notifications, Action Inbox và Approval Center

Hệ thống phân tách rành mạch giữa tin chỉ đọc và yêu cầu bắt buộc con người quyết định tại `#/approvals`:

- Tab `Action Inbox`: chứa đầu việc cần bổ sung thông tin, nhiệm vụ đang ở `BLOCKED` hoặc `WAITING_INPUT`, yêu cầu QA chưa đạt trên tác vụ `FAILED` đang mở và bản ghi chờ phê duyệt.
- Tab `Phê duyệt`: hiển thị các yêu cầu có chữ ký bảo mật như `skill.activate`, `agent.change_permissions`, `trash.purge` hoặc chuyển trạng thái nhạy cảm. Người phê duyệt phải là `human_operator` khác với người gửi yêu cầu để thỏa mãn nguyên tắc chống tự phê duyệt.
- Tab `Thông báo`: chỉ chứa nhật ký thông báo sự kiện như hoàn thành tác vụ hoặc `RUN_FAILED` khi người dùng bấm hủy từ HUD 2.5D. Người vận hành dùng nút `Đã đọc` từng dòng hoặc nút `Đánh dấu tất cả đã đọc` trên đầu danh sách để làm sạch huy hiệu `Thông báo` mà không làm sai lệch `Action Inbox`.

## 5. Tìm kiếm, kiểm định SHA-256 và khôi phục Artifact trong Vault

Truy cập `#/vault` hoặc dùng thanh tìm kiếm toàn cục ở đầu trang:

- Tab `Artifact Cabinet`: liệt kê đầy đủ `artifact_id`, đường dẫn tương đối trong `workspace/`, nhãn `VERIFIED_PASS` hoặc `UNVERIFIED`, và hỗ trợ xem trước hoặc tải xuống tệp.
- Tab `QA Station`: đối chiếu chữ ký băm `SHA-256` cùng bằng chứng kiểm thử độc lập của QA.
- Tab `So sánh phiên bản`: đối chiếu nội dung giữa các phiên bản của cùng một `logical_key`.
- Tab `Thùng rác`: mọi artifact bị xóa tạm đều nằm tại đây với thao tác `Khôi phục`; hành động `Xóa vĩnh viễn` bắt buộc đi qua Approval Gate vì ảnh hưởng trực tiếp tới kho lưu trữ.

## 6. Quản lý Provider Connections và BYOK an toàn

Tại `#/resources?tab=providers` và `#/resources?tab=engines`:

- Mẫu cấu hình cho Engine mặc định `antigravity_cli`, cấu hình nhiều khóa Gemini và mẫu mở rộng tùy chọn OpenAI hoặc Ollama được lưu tại `docs/config/examples/`.
- Khi tạo kết nối mới qua giao diện hoặc API `POST /api/v1/providers/connections`, chỉ truyền tên tham chiếu biến môi trường vào trường `credential_ref`, ví dụ `env:GEMINI_API_KEY_PRIMARY`, và đặt khóa thật trong tệp `.env` cục bộ ngoài Git.
- Để kiểm tra sức khỏe kết nối thực tế, bấm nút `Kiểm tra ngay` tại tab `Engine Status` để gọi `POST /api/v1/providers/connections/{connection_id}/check` đưa trạng thái từ `CONFIGURED_NOT_CHECKED` sang `VERIFIED_AVAILABLE` khi sẵn sàng.

## 7. Sao lưu và Khôi phục SQLite cùng Kho Vault

Toàn bộ dữ liệu vận hành tập trung trong `.runtime/ai_village.db`, thư mục `workspace/` và `output/`:

1. Dừng tiến trình `uvicorn` đang mở cổng `8000` để bảo đảm không còn phiên ghi đồng thời lên SQLite.
2. Sao chép đồng bộ tệp `.runtime/ai_village.db`, `.runtime/ai_village.db-wal` nếu có, cùng thư mục `workspace/` và `output/` sang thư mục sao lưu ngoài kho Git.
3. Chạy kiểm tra toàn vẹn cơ sở dữ liệu sau khi sao lưu hoặc trước khi khôi phục:

```powershell
python -c "import sqlite3; c=sqlite3.connect('.runtime/ai_village.db'); print(c.execute('PRAGMA integrity_check;').fetchall()); c.close()"
```

4. Khi cần khôi phục, thay thế tệp DB trong trạng thái server đã tắt, đối chiếu lại `PRAGMA integrity_check` trả về `ok`, rồi khởi động lại bằng `python -m api.launcher --check-only` trước khi mở server.

## 8. Quản lý quyền, đồng bộ Registry và xử lý lỗi UI hoặc Realtime

- Mọi thao tác thay đổi quyền, giới hạn timeout hoặc kích hoạt kỹ năng đều đi qua `PermissionManager` và `ApprovalService`. Khi chỉnh sửa `agents/roles/*/agent.yaml` hoặc `engines/antigravity/specialist_roster_r1.json` trên đĩa, bắt buộc đồng bộ vào DB thông qua `AgentRegistryService.update_agent` kèm bước duyệt hợp lệ để `detect_manifest_drift` đạt `IN_SYNC`, tuyệt đối không chạy SQL `UPDATE` trực tiếp.
- Khi gặp sự cố hiển thị lặp event hoặc `seq` tăng liên tục lúc rảnh, kiểm tra kết nối `/api/v1/events/stream` có truyền `start_from_latest=true` ở lượt kết nối đầu tiên của client và kiểm tra `ui/dist/` đã được build lại sau khi sửa frontend bằng `npm --prefix ui run build`.
- Với các tác vụ `FAILED` lịch sử đã khắc phục xong hoặc đã có bản chạy lại đạt `COMPLETED`, sử dụng nút `Đánh dấu đã xử lý` trên `#/tasks` để đưa chỉ số sự cố đang mở về `0` mà vẫn giữ nguyên vẹn bản ghi `FAILED` làm bằng chứng kiểm toán.
- Tham khảo thêm `docs/operations/RUNTIME_OPERATIONS_RUNBOOK.md` cho cẩm nang Scheduler, Interrupt, Crash Recovery và `docs/operations/BUGFIX_LESSONS_LEARNED.md` cho sổ tay phòng tránh lỗi giao diện đã xử lý.

# Báo cáo Nghiệm thu Phát hành PHASE 17: Distribution & Documentation

**Trạng thái Gate cuối:** `PASS`  
**Mức xác minh:** `RELEASE_PACKAGE_VERIFIED`  
**Phiên bản phát hành:** `v0.17.0`  
**Commit mã nguồn:** `e01cdce4d042ed4a492c6b577845565e1756967c` trên nhánh `main`  
**Phạm vi hoàn tất lộ trình:** `133/133` hạng mục công việc từ Chặng A đến Chặng I

---

## 1. Phạm vi và thành phẩm bàn giao

Phase 17 hoàn thiện lớp đóng gói, cấu hình khởi chạy cục bộ, tài liệu vận hành Mission Control và quy trình tạo gói phát hành có kiểm chứng mã băm cho AI Village.

### P17.01: Một lệnh khởi động cục bộ và kiểm tra phụ thuộc

- [api/launcher.py](../../api/launcher.py): Triển khai `DependencyCheckItem`, `DoctorReport`, `load_dotenv_safe`, `is_port_available`, `run_doctor`, `format_doctor_report` và `main`. Lệnh chẩn đoán gọi `AntigravityAdapter().probe(timeout_seconds=8)` để kiểm tra trạng thái Antigravity CLI, phiên bản runtime, lược đồ SQLite tại `.runtime/`, gói build `ui/dist`, khả năng trống cổng mạng và biến môi trường `.env`.
- [start-ai-village.ps1](../../start-ai-village.ps1): Script PowerShell một lệnh cho phép chạy kiểm tra trước qua `--check-only` hoặc khởi động máy chủ Mission Control trên Windows.
- [pyproject.toml](../../pyproject.toml): Bổ sung entry point `[project.scripts]` gồm `ai-village = "api.launcher:main"` và `ai-village-release = "api.release:main"`.

### P17.02: Mẫu cấu hình Engine chính và mở rộng đa Provider

- [connections.antigravity-default.yaml](../config/examples/connections.antigravity-default.yaml): Mẫu kết nối mặc định `default_antigravity` dùng adapter `antigravity_cli` với `enabled: true`.
- [connections.gemini-multi-key.yaml](../config/examples/connections.gemini-multi-key.yaml): Mẫu hai kết nối `gemini_primary` và `gemini_secondary` sử dụng `provider_id: "google_gemini"`, `adapter_id: "gemini_api"`, tham chiếu khóa qua `credential_ref: "env:GEMINI_API_KEY_PRIMARY"` và `"env:GEMINI_API_KEY_SECONDARY"`.
- [connections.multi-provider-optional.yaml](../config/examples/connections.multi-provider-optional.yaml): Mẫu 5 kết nối gồm `default_antigravity`, `gemini_primary`, `gemini_secondary`, `openai_optional` và `ollama_local`. Các adapter mở rộng mặc định đặt `enabled: false` để an toàn khi chưa cấu hình khóa API.
- [docs/config/examples/README.md](../config/examples/README.md): Hướng dẫn nạp file YAML mẫu và nguyên tắc dùng `credential_ref` không lưu khóa thô.
- [.env.example](../../.env.example): Bổ sung `AI_VILLAGE_DEFAULT_CONNECTION`, `GEMINI_API_KEY_PRIMARY=`, `GEMINI_API_KEY_SECONDARY=`, `OLLAMA_BASE_URL=http://127.0.0.1:11434`, `AI_VILLAGE_API_TOKEN=`, `AI_VILLAGE_ENABLE_SCHEDULE_TICK=0`. Toàn bộ khóa nhạy cảm để trống.

### P17.03: Tài liệu vận hành Mission Control và Quickstart

- [MISSION_CONTROL_USER_GUIDE.md](../operations/MISSION_CONTROL_USER_GUIDE.md): Hướng dẫn đủ 8 chủ đề vận hành gồm khởi động và doctor, giao việc và giám sát 2.5D/2D, đọc usage khi giá trị là `null` hoặc chưa khả dụng, quản lý thông báo và hàng đợi phê duyệt, tìm và khôi phục artifact, quản lý kết nối Provider, sao lưu và khôi phục SQLite kèm quản lý quyền, cuối cùng là xử lý sự cố giao diện và luồng SSE Realtime.
- [README.md](../../README.md): Bổ sung mục Quickstart và liên kết trực tiếp tới tài liệu cấu hình và vận hành.

### P17.04: Bộ đóng gói phát hành xác định và kiểm tra tính nhất quán

- [api/release.py](../../api/release.py): Cài đặt `ReleaseSecurityError`, `ReleaseFileHash`, `ReleaseManifest`, `ReleaseBuildOutcome`, `is_excluded_release_path`, `compute_source_tree_sha256`, `build_release_package`, `verify_release_package` và `main`. Cơ chế đóng gói loại trừ `.git`, `.runtime`, `.env`, khóa bí mật, tính SHA-256 cho từng tệp và toàn bộ cây mã nguồn, sau đó đối chiếu lại chữ ký tệp trong gói zip.
- [test_p17_distribution.py](../../tests/release/test_p17_distribution.py): Bộ 4 bài kiểm thử xác minh launcher doctor, quy tắc an toàn không rò rỉ secret trong file `.env.example` và YAML mẫu, tài liệu vận hành và đóng gói release xác định.
- Cập nhật danh sách module hợp lệ trong [test_stage_a_baseline.py](../../tests/stage_a/test_stage_a_baseline.py) gồm `launcher.py`, `release.py` và mã `[x]` hợp lệ `17.01` đến `17.04` trong [test_standards_consistency.py](../../tests/standards/test_standards_consistency.py).

---

## 2. Kết quả kiểm chứng và thông số gói phát hành

### Kiểm tra dependency trước khởi động

Thực thi `python -m api.launcher --check-only --json` và `.\start-ai-village.ps1 --check-only` cho kết quả `exit code 0`, `ok: true` với tổng hợp `9 PASS, 1 WARN, 0 FAIL`:

- `antigravity_cli`: `PASS`, nhận diện `CLI ready (1.5.25)` trên đường dẫn Antigravity CLI cục bộ.
- `runtime_storage`: `PASS`, nhận diện SQLite `schema v24`.
- `ui_bundle`: `PASS`, tệp build giao diện `ui/dist` sẵn sàng phục vụ.
- `env_file`: `WARN` do chưa tạo file `.env` cục bộ từ `.env.example`, không chặn khởi chạy mặc định qua Antigravity CLI.

### Kiểm thử tự động

- Kiểm thử tập trung Phase 17 và chuẩn dự án: `python -m pytest tests/release/test_p17_distribution.py tests/stage_a/test_stage_a_baseline.py tests/standards/test_standards_consistency.py -v` đạt `17 passed in 7.68s`.
- Toàn bộ bộ kiểm thử offline sau chỉnh sửa mã nguồn cuối cùng: `python -m pytest -q` đạt `470 passed, 54 skipped in 343.23s`, `git diff --check` trả về mã thoát `0`. Trong số này, `54` bài kiểm thử bị bỏ qua có chủ đích do gắn marker môi trường hoặc yêu cầu khóa API bên ngoài chưa được nạp.
- Kiểm chứng vận hành thực tế tích lũy trước đóng gói gồm Wave 4 đạt `9/9 COMPLETED` trên Antigravity live và kiểm toán trình duyệt Playwright trên `27/27` tuyến đạt `delta=0` ở trạng thái idle SSE với `0` lỗi tràn khung hình.

### Thông số đóng gói Release Packager

Thực thi `python -m api.release --output-dir .runtime/releases --version 0.17.0 --verify-after --json` trên commit sạch `e01cdce4d042ed4a492c6b577845565e1756967c` cho kết quả sau:

| Thuộc tính | Giá trị thực tế |
| :--- | :--- |
| `commit_sha` | `e01cdce4d042ed4a492c6b577845565e1756967c` |
| `short_sha` | `e01cdce` |
| `branch` | `main` |
| `dirty` | `false` |
| `file_count` | `530` |
| `total_bytes` | `12360466` |
| `source_tree_sha256` | `e78f0460a029f649c2a81a9dd017d998ea8e901ae28b0972a72f360000eec5ac` |
| `archive_filename` | `ai-village-v0.17.0-e01cdce.zip` |
| `archive_sha256` | `09655d59667b4b8b28cbd5b8511ffeff391dd4017c0e276c6081261456387782` |
| `archive_bytes` | `2801618` |
| `verified` | `true` |
| `verify_errors` | `[]` |

---

## 3. Đánh giá Gate cuối và giới hạn môi trường

### Quyết định Gate cuối: `PASS`

Hệ thống đáp ứng đầy đủ điều kiện Gate cuối: có khả năng tiếp nhận tác vụ mới, thực thi công cụ trong ranh giới phê duyệt, điều phối Agent nhiều vai trò tạo ra artifact có kiểm chứng QA và hiển thị trung thực các trạng thái chạy, chờ phê duyệt, lỗi hoặc chưa khả dụng usage. Không có lỗi nghiêm trọng tồn đọng trong phạm vi offline và Antigravity CLI live.

### Giới hạn môi trường ghi nhận trung thực

1. Các bài kiểm thử live cho API đa mô hình như Gemini API, OpenAI và Anthropic hiện vẫn ở trạng thái `BLOCKED_BY_ENVIRONMENT` hoặc skipped do máy trạm chưa cấu hình `GEMINI_API_KEY`, `OPENAI_API_KEY` và `ANTHROPIC_API_KEY`. Trong cấu hình mẫu đa Provider, các kết nối `openai_optional` và `ollama_local` được giữ ở trạng thái `enabled: false` làm mẫu mở rộng.
2. Môi trường sandbox container theo `sandbox/Dockerfile` chưa được chạy nghiệm thu trực tiếp trên Docker daemon của máy trạm này.
3. Số `54` ca bỏ qua trong lệnh `pytest -q` toàn phần phản ánh đúng các ca phụ thuộc môi trường bên ngoài hoặc marker tùy chọn, không làm giảm phạm vi bao phủ của `470` ca kiểm thử offline đã vượt qua.

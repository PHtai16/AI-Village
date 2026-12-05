# PHASE 16.5 — CONTINUOUS LEARNING ARCHITECTURE & IMPLEMENTATION AUDIT

**Ngày kiểm toán:** `2026-12-05`
**Phạm vi:** Kiểm toán kiến trúc, hiện trạng trước/sau nâng cấp, kiểm soát rủi ro và ranh giới tầng cho hệ thống Continuous Learning trên AI-Village (`commits: 252e15e, 19c4e9c, 425203b`).

---

## 1. Ma trận trạng thái hệ thống (Trước & Sau PHASE 16.5)

| Phân hệ | Trước nâng cấp | Sau `PHASE 16.5` | Bằng chứng mã nguồn & runtime |
| --- | --- | --- | --- |
| **Process Learning** | Có Retrospective, Pattern Analysis và ProcessLearningReconciler, nhưng tách rời vòng đời luyện tập có mục tiêu. | Giữ nguyên `core/departments/process.py` (`_TRUSTED_SKILL_SOURCES`), nối `ExperienceCaptureService` sau mỗi task kết thúc để rút bài học và kích hoạt phân tích mẫu lặp định kỳ. | `core/learning/experience.py`, `core/runtime/coordinator.py` |
| **Skill System (Phase 10)** | Đầy đủ `CANDIDATE -> BENCHMARK -> PROPOSAL -> APPROVAL -> APPROVED` nhưng chưa có bộ khởi tạo wave luyện tập tự động hay cầu nối cross-model thực thi. | Tái sử dụng trọn vẹn `SkillService` và `skills/` 10 mục chuẩn Phương án C qua `SkillFactoryOrchestrator`, thêm `DeterministicContractBenchmarkRunner`, `skill_compatibility_matrix` và cầu nối đọc `APPROVED` skill khi chạy task. | `core/learning/skill_factory.py`, `engines/antigravity/skill_bridge.py`, `engines/providers/gemini.py` |
| **Governance & Approval** | Mọi kích hoạt skill rủi ro đều qua `PermissionManager` và `ApprovalService`. | Giữ nguyên toàn bộ chốt chặn `ApprovalService`. Skill Candidate do Learning Engine tạo ra bắt buộc đi qua IT Review + QA A/B Benchmark rồi dừng ở `PENDING` trong Approval Center để con người duyệt. | `storage/repositories/` + 5 bản ghi `approval_requests` (`PENDING`) cho `skill.activate` |
| **Runtime & Scheduler** | Chạy từng Task đơn lẻ qua `ApplicationCoordinator`; chưa có chiến dịch đa đợt có checkpoint. | Bổ sung `LearningCampaignService` điều phối các đợt `PRACTICE` / `RESEARCH` / `TRANSFER` với checkpoint/resume, giới hạn retry, auto-pause khi lỗi liên tiếp hoặc hết quota (`WAITING_FOR_RESOURCES`). | `core/learning/campaigns.py`, `api/routes_learning.py` |
| **Knowledge & Storage** | Có Vault artifacts, evidence, flow library và knowledge entries, chưa có kho kinh nghiệm học tập và năng lực 7 cấp. | Bổ sung Migration `0024` gồm 6 bảng có trigger bất biến và rollback SQL, repo `SQLiteLearningRepository` nối trực tiếp `SQLiteRepositoryStore.learning`. | `storage/db/migrations/0024_continuous_learning_engine.sql`, `storage/repositories/learning_repo.py` |
| **Department Integration** | 9 phòng ban có manifest chuẩn và 17 công cụ Phase 07; chưa có curriculum theo cấp độ. | Seed `29` năng lực Level 1–7 phủ 9 phòng ban bám sát đúng 17 `tools.*` hiện hữu; không tạo phòng ban thứ 10 hay hệ thống Skill thứ hai. | `core/learning/capabilities.py` (`DEFAULT_CURRICULUM_SPECS`) |
| **Mission Control UI & CLI** | Có `SkillLibraryView` cơ bản nhưng thiếu trung tâm theo dõi kinh nghiệm, ma trận năng lực và CLI chạy chiến dịch. | Bổ sung `LearningHubView` (sub-tab `Học tập & Năng lực`), nâng cấp `SkillLibraryView` hiển thị health + tương thích model + benchmark/rollback/disable, cùng `python -m api.learning_cli` hỗ trợ HTTP polling và `--direct`. | `ui/src/system/LearningHubView.jsx`, `ui/src/dashboard/SkillLibraryView.jsx`, `api/learning_cli.py` |

---

## 2. Sáu cấp độ thực tế của Skill System (Trước & Sau)

| Cấp độ | Mô tả năng lực | Trước `PHASE 16.5` | Sau `PHASE 16.5` |
| --- | --- | --- | --- |
| **L0 — Schema & Storage** | Lưu gói `SKILL.md` chuẩn 10 mục và hash SHA-256. | Đã có (`0019` + `SKILL_SPEC`). | Mở rộng `skill_compatibility_matrix`, `learning_experiences`, `capabilities` qua `0024`. |
| **L1 — Auto-Distillation** | Rút mẫu từ lỗi/thao tác lặp thực tế thành Candidate. | Có rời rạc qua `SuggestedImprovement`. | `extract-skills` + post-wave distiller tạo `CANDIDATE` có kiểm chứng chữ ký và hash. |
| **L2 — Independent QA Benchmark** | Chạy IT review và QA A/B benchmark độc lập trước đề xuất. | Phải kích hoạt thủ công từng bước. | Tự động hóa pipeline `review-and-benchmark` qua `SkillFactoryOrchestrator` + `DeterministicContractBenchmarkRunner`. |
| **L3 — Human Approval Gate** | Ngăn mọi kích hoạt tự ý vào production. | Đã có `ApprovalService`. | Đã kiểm chứng live: 5 candidate đều dừng ở `PENDING` trong `Action Inbox` / `Approval Center`. |
| **L4 — Cross-Agent Discovery & Invocation** | Agent mới tự tìm, nạp `APPROVED` skill và ghi event `skill.usage_observed`. | Host CLI đọc kỹ năng rời; chưa nối bảng `skill_packages` vào runtime. | `ApplicationCoordinator` gắn `skill_discovery_fn` ưu tiên `village_approved`, phát event nguồn `core_runtime`, không đụng `tools.allowed: []` ở manifest. |
| **L5 — Multi-Model & Curriculum Loop** | Giữ kỹ năng khi đổi model và theo dõi tiến bộ qua 7 cấp năng lực. | Thiếu curriculum và cross-model context builder. | Có 29 capability L1–L7, `AutonomousTaskGenerator` chống trùng SHA-256, `GoogleGeminiAdapter` inject `SKILL.md` (offline test PASS; live API chờ khóa). |

---

## 3. Các phát hiện kiểm toán & Bản vá trong phiên (`425203b`)

1. **Chữ ký Vault khi thu thập kinh nghiệm (`core/learning/experience.py`):**
   - Trong thực tế, `api/bootstrap.py` truyền `ArtifactVaultService` và `EvidenceAndKnowledgeService` cần tham số keyword `auth_context` và `timestamp`. Lỗi `TypeError` âm thầm trước đó khiến `exp_6a2199a1051f4a` (`reception`) ghi `0 artifact(s)`.
   - Bản vá trong `425203b` truyền đủ `auth_context=auth_context, timestamp=now, task_id=task_id` kèm fallback `TypeError` cho mock legacy và ghi log `DEBUG` khi bỏ qua ngoại lệ. Kết quả live ngay sau vá ở `service` (`exp_bac92ca2bd4e4c`, `task_0a9c09d2e4844550`) đã ghi chính xác `artifact_ids=["art_d88057e1b2fa4002"]` và `evidence_ids=["evd_6da8fa93c7324c95"]`.
2. **Chống nhân đôi số lần thử lại (`api/routes_learning.py`):**
   - Trước bản vá, `PipelineExecutionRequest` kế thừa mặc định `max_retries=1` bên trong `CampaignLimits.max_retries_per_task=1`, làm mỗi task chậm có thể chạy `2x2` lượt. Bản vá đặt `safe_retry=False, max_retries=0` trong request gửi từ Campaign để `LearningCampaignService` nắm quyền kiểm soát retry duy nhất.
3. **Ổn định CLI cho chiến dịch chạy lâu (`api/learning_cli.py`):**
   - Bổ sung parent parser chung để `--api-url` và `--direct` hoạt động cả trước lẫn sau subcommand, đồng thời chuyển `train`/`resume` HTTP mặc định sang `execute_mode="background"` kèm polling trạng thái (có cờ `--no-wait`, `--sync`, `--poll-interval`), tránh lỗi `httpx.ReadTimeout` trên các đợt chạy dài.

---

## 4. Ranh giới kiến trúc, Bảo mật & Khả năng Rollback

- **AST Purity:** Mô-đun `core/learning/` đạt 100% thuần miền nghiệp vụ (không import `sqlite3`, `storage`, `api`, `ui`, `fastapi`, `starlette`, `uvicorn`), được xác minh tự động bởi `test_core_learning_ast_purity`.
- **Bảo mật & Telemetry:** Toàn bộ tóm tắt lỗi và tên chiến dịch đi qua `scrub_secret_text`. Khi Provider không trả chi phí USD, `total_actual_cost_usd` được giữ nguyên `None` và hiển thị `"Không có dữ liệu từ Provider"` trên UI. `localStorage.length` và `sessionStorage.length` đều giữ ở `0`.
- **Chiến lược Rollback Migration `0024`:** Toàn bộ schema bổ sung (`learning_experiences`, `capabilities`, `capability_assessments`, `learning_campaigns`, `learning_campaign_tasks`, `skill_compatibility_matrix`, triggers và indexes) có thể gỡ sạch mà không chạm dữ liệu cốt lõi thông qua [docs/operations/sql/0024_continuous_learning_engine_rollback.sql](../operations/sql/0024_continuous_learning_engine_rollback.sql).

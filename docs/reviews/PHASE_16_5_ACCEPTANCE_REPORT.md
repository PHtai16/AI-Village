# PHASE 16.5 — CONTINUOUS LEARNING ACCEPTANCE REPORT

**Ngày nghiệm thu:** `2026-12-05`
**Commits thuộc Phase 16.5:** `252e15e`, `19c4e9c`, `425203b`
**Mức xác minh công bố:** `LIVE_ANTIGRAVITY_LEARNING_VERIFIED` (Antigravity CLI live qua `agy.exe`, kiểm thử offline toàn kho `443 passed, 54 skipped in 321.48s`)

---

## 1. Bảng đối chiếu tiêu chí nghiệm thu

| # | Tiêu chí kiểm chứng | Trạng thái | Bằng chứng thực tế |
| --- | --- | --- | --- |
| 1 | Kiến trúc giữ nguyên nhân sự/phòng ban hiện tại (9 phòng ban, 23 agent) | **PASS** | `asm_2a86fc3048334d`: `agents_active_count=23`, không tạo phòng ban thứ 10 |
| 2 | Guard manifest `tools.allowed == []` & 17 công cụ Phase 07 | **PASS** | `test_p05_01_agent_manifest.py` & `test_department_tool_matrix_and_all_tools.py` pass trong full suite |
| 3 | Tầng lõi `core/learning/` 100% thuần AST | **PASS** | `test_core_learning_ast_purity` pass, không import DB/HTTP/UI |
| 4 | Migration `0024` & SQL rollback khôi phục sạch | **PASS** | `test_migration_0024_and_rollback_sql` pass, `schema_version=24` trên `/api/v1/health` |
| 5 | Tự động thu thập `learning_experiences` từ runtime (khử trùng lặp) | **PASS** | `10` bản ghi thật trong `.runtime/ai_village.db` (từ `0` trước train) |
| 6 | Liên kết chính xác Vault Artifact & Evidence trong Experience | **PASS** | `exp_bac92ca2bd4e4c` (`service`) ghi nhận `art_d88057e1b2fa4002` & `evd_6da8fa93c7324c95` |
| 7 | Bảng 29 năng lực đa lĩnh vực L1–L7 trên 9 phòng ban | **PASS** | API overview xác nhận `29` capabilities (`2 VERIFIED`, `4 IN_PROGRESS`, `23 MISSING_SKILL`) |
| 8 | Đánh giá sẵn sàng hệ thống trước chiến dịch | **PASS** | `python -m api.learning_cli assess` -> `asm_2a86fc3048334d` (`ready_providers=["antigravity"]`) |
| 9 | Sinh đợt luyện tập tự động kèm chống lặp SHA-256 | **PASS** | Chiến dịch `cmp_ac1d4dc565db48` sinh 6 task phủ 6 phòng ban, test unit SHA-256 pass |
| 10 | Thực thi live đợt train #1 trên `agy.exe` & checkpoint | **PASS** | Wave 1 thực thi cả 6 task (`2 COMPLETED` `VERIFIED_PASS`, `4 FAILED` timeout 120s), `218,787` tokens |
| 11 | Nối tiếp chiến dịch (`resume`) từ checkpoint qua CLI polling | **PASS** | `python -m api.learning_cli resume cmp_ac1d4dc565db48 --poll-interval 5` exit `0` |
| 12 | Tự động dừng an toàn khi chạm giới hạn thất bại / tài nguyên | **PASS** | Wave dừng tại `NEEDS_REVIEW` lần 1 (`2/3`) và `PAUSED` lần 2 (`2 lỗi liên tiếp`) |
| 13 | Tái sử dụng Phase 10 Method C (`SKILL.md` 10 mục + SHA-256) | **PASS** | `extract-skills` + UI tạo gói `CANDIDATE` chuẩn `SKILL_SPEC` hợp lệ |
| 14 | IT Review + QA A/B Benchmark độc lập trước đề xuất | **PASS** | `5` candidate (`optimize_redundant_*`, `prevent_err_provider_error`, `workflow_read_file_run_command`) chuyển `UNDER_REVIEW` qua `review-and-benchmark` |
| 15 | Human Approval Gate (không tự kích hoạt vào production) | **PASS** | Tạo `5` yêu cầu `skill.activate` giữ nguyên trạng thái `PENDING` tại Approval Center |
| 16 | Bridge phát hiện Skill đã duyệt & event `skill.usage_observed` | **PASS** | Xác minh E2E qua `test_p16_5_full_learning_e2e.py` (`core_runtime`, ưu tiên `village_approved`) |
| 17 | Tiêm ngữ cảnh `SKILL.md` cho mô hình thay thế (Gemini) — Offline | **PASS** | `test_cross_model_gemini_skill_injection_and_budget_api` pass qua mock HTTP transport |
| 18 | Kiểm chứng đa mô hình live (`google_gemini` / API khác) | **BLOCKED_BY_ENVIRONMENT** | Biến `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OLLAMA_HOST` đều chưa cấu hình |
| 19 | Trung thực telemetry chi phí & token Provider | **PASS** | Đo thực tế `789,386` tokens tổng ledger; `total_actual_cost_usd` giữ nguyên `null` |
| 20 | Giao diện Mission Control: `Học tập & Năng lực` & `Skill Library` | **PASS** | Playwright Chromium live kiểm tra khớp số liệu DB, hiển thị `"Không có dữ liệu từ Provider"` |
| 21 | Bảo mật & không lưu trạng thái nhạy cảm trên trình duyệt | **PASS** | `localStorage.length === 0`, `sessionStorage.length === 0`, `0` lỗi console/HTTP `>=400` |
| 22 | Bộ hồi quy toàn kho & sạch Git diff | **PASS** | `python -m pytest -q`: `443 passed, 54 skipped in 321.48s (0:05:21)`, `git diff --check` exit `0` |

---

## 2. Biến thiên cơ sở dữ liệu `.runtime/ai_village.db` (Trước -> Sau Wave #1 + UI Audit)

| Bảng SQLite | Trước training | Sau Wave #1 & Benchmark + UI Audit |
| --- | --- | --- |
| `tasks` | `6` | `16` |
| `task_retrospectives` | `5` | `15` |
| `improvement_suggestions` | `0` | `5` |
| `knowledge_entries` | `0` | `2` |
| `learning_experiences` | `0` | `10` (`2 SUCCESSFUL`, `8 FAILED`) |
| `capabilities` | `29` (seed mới) | `29` (`2 VERIFIED`, `4 IN_PROGRESS`, `23 MISSING_SKILL`) |
| `capability_assessments` | `0` | `1` (`asm_2a86fc3048334d`) |
| `learning_campaigns` | `0` | `1` (`cmp_ac1d4dc565db48`, `PAUSED`) |
| `learning_campaign_tasks` | `0` | `6` (`2 COMPLETED`, `4 FAILED`) |
| `skill_packages` | `0` | `8` (`5 UNDER_REVIEW`, `3 CANDIDATE` từ thao tác kiểm tra nút UI) |
| `skill_compatibility_matrix` | `0` | `5` (`antigravity: COMPATIBLE`) |
| `approval_requests` | `0` | `5` (`PENDING`, action `skill.activate`) |
| `resource_ledger_entries` | `16` | `30` (tổng measured `789,386` tokens, `actual_cost_usd=None`) |
| `artifacts` | `17` | `18` |

---

## 3. Chi tiết từng Task trong Chiến dịch Live Wave #1 (`cmp_ac1d4dc565db48`)

| # | Phòng ban | Năng lực mục tiêu | Trạng thái | Task Runtime ID | QA | Tokens | Artifact / Lỗi |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | `it` | `file_workspace_handling` | `FAILED` | `task_f99823c7f95a4c6e` | `UNVERIFIED` | `0` | `[agy] print timeout after 2m0s` |
| 1 | `reception` | `reception_brief_triage` | `COMPLETED` | `task_bde08c89fd5747b9` | `VERIFIED_PASS` | `32,912` | `art_7aa05cd64703483b` |
| 2 | `marketing` | `research_source_synthesis` | `FAILED` | `task_ceaa030e4f3a4226` | `UNVERIFIED` | `84,330` | `[agy] print timeout after 2m0s` |
| 3 | `service` | `structured_data_cleaning` | `COMPLETED` | `task_0a9c09d2e4844550` | `VERIFIED_PASS` | `35,218` | `art_d88057e1b2fa4002` (Vault link OK) |
| 4 | `qa` | `qa_independent_verification` | `FAILED` | `task_2de975a8c4924ef8` | `UNVERIFIED` | `27,625` | `[agy] print timeout after 2m0s` |
| 5 | `process` | `process_skill_authoring` | `FAILED` | `task_07ca8326ace94aa7` | `UNVERIFIED` | `38,702` | `[agy] print timeout after 2m0s` |

Tổng tokens đo trong chiến dịch `cmp_ac1d4dc565db48`: **`218,787` tokens**, chi phí USD: **`None` (Provider không cung cấp)**.

---

## 4. Danh sách Skill Candidate & Hàng đợi phê duyệt (`PENDING`)

| Skill ID | Version | Trạng thái Package | Nguồn Improvement | Approval ID (`PENDING`) |
| --- | --- | --- | --- | --- |
| `optimize_redundant_read_file` | `1.0.0` | `UNDER_REVIEW` | `imp_16bdbc633ebc4d` | `apr_9e3b0b42820c40ee` |
| `prevent_err_provider_error` | `1.0.0` | `UNDER_REVIEW` | `imp_2f22b69db1be42` | `apr_f2bae8bc30114565` |
| `optimize_redundant_search_web` | `1.0.0` | `UNDER_REVIEW` | `imp_4c106ac29fc949` | `apr_2d72c00c1dd0486a` |
| `workflow_read_file_run_command` | `1.0.0` | `UNDER_REVIEW` | `imp_c7adae22a31649` | `apr_1899fd061bef4253` |
| `optimize_redundant_run_command` | `1.0.0` | `UNDER_REVIEW` | `imp_ec7706ccbfc04f` | `apr_761f5413cdf04611` |
| `skill_file_workspace_handling` | `1.0.0` | `CANDIDATE` | `null` (rút từ UI) | Chưa gửi benchmark |
| `skill_process_skill_authoring` | `1.0.0` | `CANDIDATE` | `null` (rút từ UI) | Chưa gửi benchmark |
| `skill_qa_independent_verification` | `1.0.0` | `CANDIDATE` | `null` (rút từ UI) | Chưa gửi benchmark |

---

## 5. Xác minh Giao diện Live (`http://127.0.0.1:8000`) qua Playwright

- Chạy Chromium headless trên máy chủ thật (`uvicorn`, `schema_version=24`, SSE `LIVE`).
- Kiểm tra Workspace (`[SERVICE]`, `[RECEPTION]`), `Flow Library` (`Sổ kinh nghiệm`), `System -> Học tập & Năng lực`, `System -> Đội ngũ & Kỹ năng -> Xem kho Skill`, và `System -> Duyệt & Hộp thư`.
- Kết quả bất biến DOM: `localStorage.length = 0`, `sessionStorage.length = 0`, `.nav-item[aria-current='page'] = 1`, `console_errors = []`, `page_errors = []`, `http_failures = []` (mọi request đều `< 400`).
- Thẻ chi phí trên `Học tập & Năng lực` hiển thị nguyên văn `"Không có dữ liệu từ Provider"` ứng với `total_actual_cost_usd = null`.

---

## 6. Bảng lệnh nhanh `python -m api.learning_cli`

```powershell
# Đánh giá toàn hệ thống (qua API đang chạy hoặc --direct khi server tắt)
python -m api.learning_cli assess --api-url http://127.0.0.1:8000
python -m api.learning_cli assess --direct

# Lập kế hoạch đợt train mới không chạy ngay
python -m api.learning_cli plan --departments it,reception,qa --max-tasks 4

# Khởi chạy đợt train giới hạn ngân sách (tự polling tiến độ nền)
python -m api.learning_cli train --departments reception,service,it --max-tasks 3 --poll-interval 5

# Xem trạng thái bộ nhớ hoặc chi tiết một chiến dịch
python -m api.learning_cli status --api-url http://127.0.0.1:8000
python -m api.learning_cli status --campaign-id cmp_ac1d4dc565db48

# Tiếp tục chiến dịch PAUSED / NEEDS_REVIEW từ checkpoint
python -m api.learning_cli resume cmp_ac1d4dc565db48 --api-url http://127.0.0.1:8000

# Trích xuất mẫu lặp & kinh nghiệm thành Skill Candidate
python -m api.learning_cli extract-skills --min-occurrences 2 --api-url http://127.0.0.1:8000
```

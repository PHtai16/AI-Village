# PHASE 16.5 — WAVE 2 ACADEMIC DEEP-SEARCH & MULTI-DEPARTMENT COLLABORATION REPORT

**Ngày hoàn tất:** `2026-12-05`
**Chuỗi Commit:** `252e15e`, `19c4e9c`, `425203b`, `54a96b2`, `9575a09`
**Kiểm thử toàn kho sau chỉnh sửa mã cuối:** `python -m pytest -q` -> **`445 passed, 54 skipped in 1055.69s (0:17:35)`**, `git diff --check` exit `0`. (Ở lượt chạy toàn kho trước đó dưới tải nặng có 2 ca timeout tạm thời đều đã pass khi chạy tách `7 passed in 84.50s`, và pass sạch ở lượt chạy đầy đủ cuối cùng.)

---

## 1. Nâng cấp kiến trúc học tập & Phối hợp đa phòng ban (`9575a09`)

1. **Academic Grounding & Track riêng (`core/learning/task_generator.py`):**
   - Bổ sung tham số `track` (`standard` hoặc `academic_research`) cho `AutonomousTaskGenerator.generate_wave(...)` với `_ACADEMIC_RESEARCH_SPECS` phủ toàn bộ 9 phòng ban và SHA-256 fingerprint tách biệt khỏi `standard`.
   - Chuẩn hóa mô hình thực thi 1 lượt phản hồi trực tiếp (`300–450` từ, bảng đối chiếu, trích dẫn nguồn Vault) sau khi đo log cho thấy gọi nhiều tool `search_web`/`read_file` trong cùng 1 phiên worker vượt trần `120s` của `agy.exe`.
2. **Nạp & Tiêm ngữ cảnh Knowledge Vault (`api/routes_learning.py`, `api/learning_cli.py`):**
   - Thêm endpoint `POST /api/v1/learning/knowledge` (khử trùng lặp theo `(title, department)`), lệnh CLI `ingest-doc`, và `_build_department_knowledge_context(..., max_chars=1800)` tự động đính kèm 2 tài liệu chuẩn của phòng ban vào mỗi prompt học tập.
   - Đặt ngưỡng `prompt=grounded_prompt[:1750]` gửi vào `PipelineExecutionRequest` để bảo toàn giới hạn `MasterWorkPlan.goal_summary <= 2000` ký tự trong khi giữ nguyên `step_spec.description[:3900]`.
3. **Truyền nội dung bàn giao liên phòng ban (`core/runtime/coordinator.py`, `core/learning/task_generator.py`):**
   - Bổ sung `_build_handoff_context_excerpt` đọc tối đa `1,000` ký tự đầu ra từ artifact bước trước (đã qua `scrub_secret_text`, tổng summary `<= 1950` ký tự), lưu vào `HandoffContextPackage.source_summary` và nối thẳng vào `additional_context` của bước sau.
   - Đăng ký 3 kịch bản DAG 3 bước phủ đủ 9 phòng ban (`research_pipeline`, `engineering_delivery`, `governance_optimization`) qua `POST /api/v1/learning/collaboration/run` và CLI `python -m api.learning_cli collaborate`, định tuyến bước phụ thuộc qua các chuyên gia R1 (`marketing.data_analyst`, `vault.knowledge_curator`, `qa.security_auditor`, `service.doc_intelligence`, `hr.role_architect`, `process.retrospective_coach`) có sẵn quyền `fs_read` trên `workspace/{task_id}/outputs/*` mà không sửa file manifest tĩnh.

---

## 2. 18 Tài liệu chuẩn & Nghiên cứu học thuật đã nạp vào Knowledge Vault (`30` tổng bản ghi)

Mỗi phòng ban đều được nạp **2 tài liệu** (1 tiêu chuẩn nền tảng + 1 nghiên cứu/bài báo học thuật đã kiểm chứng qua `search_web`):

| Phòng ban | ID Tài liệu #1 (Chuẩn nền tảng) | ID Tài liệu #2 (Bài báo / Học thuật) | Nguồn tham chiếu đã kiểm chứng |
| --- | --- | --- | --- |
| `it` | `knw_9154b3bc6eda4600` (`RFC 9457` & `SQLite WAL`) | `knw_4723592366de4256` (`ReAct`, Yao et al. 2022) | `https://www.rfc-editor.org/info/rfc9457`, `https://www.sqlite.org/wal.html`, `https://arxiv.org/abs/2210.03629` |
| `qa` | `knw_0043ca10a0524cc1` (`NIST SP 800-218 SSDF` & `OWASP Top 10`) | `knw_b7b8d6dbaa074fe8` (`Mutation Testing Survey`, Jia & Harman IEEE TSE 2011) | `https://csrc.nist.gov/pubs/sp/800/218/upd1/final`, `https://doi.org/10.6028/NIST.SP.800-218`, `https://owasp.org/www-project-top-ten/` |
| `marketing` | `knw_a4017ee501a842d6` (`PRISMA 2020`, 27 mục) | `knw_feb577b77abd4a09` (`RAG`, Lewis et al. NeurIPS 2020) | `https://www.prisma-statement.org`, `https://arxiv.org/abs/2005.11401` |
| `reception` | `knw_9ce12772ae974197` (`ITIL 4 Impact-Urgency`) | `knw_cc65d922ee4a46ea` (`Set-Valued Multi-Agent Task Routing & Query Triage`) | `https://www.iso25000.com/`, `https://arxiv.org/` |
| `service` | `knw_123d142c059f43c1` (`ISO/IEC 25012` 15 thuộc tính) | `knw_3e31efd23f474cd3` (`Minto Pyramid` + `IMRaD`) | `https://www.iso25000.com/`, `https://www.untools.co/minto-pyramid/` |
| `process` | `knw_efcca43d2d804dab` (`Google SRE Blameless Postmortem`) | `knw_60d060e47ee64c7a` (`Reflexion`, Shinn et al. 2023) | `https://sre.google/`, `https://arxiv.org/` |
| `resources` | `knw_1086ddbfb52349d9` (`FinOps Foundation Framework`) | `knw_cb334fffc71e455a` (`FrugalGPT`, Chen et al. 2023, `arXiv:2305.05176`) | `https://www.finops.org/`, `https://arxiv.org/` |
| `hr` | `knw_cd70cd5ab6f142bd` (`Bloom Revised` & `Dreyfus Model`) | `knw_cf55b4bde9884b3f` (`MetaGPT` Hong et al. 2023 & `AutoGen` Wu et al. 2023) | `https://www.w3.org/TR/prov-o/`, `https://arxiv.org/` |
| `vault` | `knw_3cf20615f702483d` (`FAIR Principles` & `W3C PROV-O`) | `knw_6c2ed263b3754f82` (`Wilkinson et al. 2016 Scientific Data`) | `https://www.go-fair.org/fair-principles/`, `https://www.w3.org/ns/prov`, `https://doi.org/10.1038/sdata.2016.18` |

---

## 3. Kết quả các đợt Train Học thuật theo Phòng ban (`9/9` đạt `VERIFIED_PASS`)

| Đợt / Chiến dịch | Trạng thái | Phòng ban & Task Runtime | QA & Artifact Vault | Tokens đo | Ghi chú kiểm chứng |
| --- | --- | --- | --- | --- | --- |
| `Wave 2A` (`cmp_1e965cc3fec848`) | `NEEDS_REVIEW` | `it` (`task_1aa754967ba244f8`), `marketing` (`task_c4e8a351624f4c21`) | `UNVERIFIED` / timeout | `57,766` | Trước bản tối ưu 1 lượt: chạy 2 `search_web` rồi chạm ngưỡng `120s` (`125.4s`, `126.4s`). |
| `Wave 2A-v2` (`cmp_f7a1c5b0d87c40`) | `COMPLETED` | `marketing` (`task_2b141f14fbad4590`) | `VERIFIED_PASS` / `art_773bb91ead194663` | `37,853` | Thành công sau khi bỏ tool lặp; `it`/`qa` chạm validation `goal_summary > 2000` (đã sửa `[:1750]`). |
| `Wave 2A-v2` (`cmp_f7a1c5b0d87c40`) | `COMPLETED` | `process` (`task_15b7badbd8a5410a`) | `VERIFIED_PASS` / `art_09910c651cb14331` | `35,840` | Tổng Wave `73,693` tokens. |
| `Wave 2B` (`cmp_22da2bbaf25540`) | `COMPLETED` | `vault` (`task_38563e2ad7bf4c85`) | `VERIFIED_PASS` / `art_1c35c80934424184` | `36,626` | Trích chuẩn FAIR/PROV-O. |
| `Wave 2B` (`cmp_22da2bbaf25540`) | `COMPLETED` | `resources` (`task_dac9e42f90824722`) | `VERIFIED_PASS` / `art_19552ff571a945fd` | `34,080` | Bảo toàn `actual_cost_usd=None`. |
| `Wave 2B` (`cmp_22da2bbaf25540`) | `COMPLETED` | `hr` (`task_a4be64c8122a4f2b`) | `VERIFIED_PASS` / `art_d14bcdd4ce2641db` | `34,924` | Tổng Wave `105,630` tokens (2 lỗi `it`/`qa` từ validation trước khi khởi động lại server). |
| `Wave 2C` (`cmp_33704c188b8049`) | `COMPLETED` (`4/4`) | `it` (`task_35cb5d248e884833`) | `VERIFIED_PASS` / `art_8a76df32c4574ae0` | `40,453` | Preview xác nhận trích nguồn RFC 9457, SQLite WAL, ReAct. |
| `Wave 2C` (`cmp_33704c188b8049`) | `COMPLETED` (`4/4`) | `reception` (`task_23641797b8414751`) | `VERIFIED_PASS` / `art_59615f157b11463f` | `36,508` | Chuẩn ITIL 4 + song ngữ. |
| `Wave 2C` (`cmp_33704c188b8049`) | `COMPLETED` (`4/4`) | `service` (`task_eba5fbaec6704de1`) | `VERIFIED_PASS` / `art_27224c297fc94853` | `39,774` | Chuẩn ISO/IEC 25012 + IMRaD. |
| `Wave 2C` (`cmp_33704c188b8049`) | `COMPLETED` (`4/4`) | `qa` (`task_0307d6fc6bae419d`) | `VERIFIED_PASS` / `art_3e5147816a1044a6` | `33,777` | Tổng Wave `150,512` tokens, `0` lỗi. |

---

## 4. Kết quả 3 Kịch bản Phối hợp Liên phòng ban 3 bước (`COLLABORATION DAGs`)

| Kịch bản & Task ID | Chuỗi 3 bước | Trạng thái & QA | Worker Handoffs | Artifacts | Tokens | Ghi chú thực tế |
| --- | --- | --- | --- | --- | --- | --- |
| `research_pipeline` (`task_572bccd82bdc4cb6`) | `reception.intake_clerk` -> `marketing.data_analyst` -> `vault.knowledge_curator` | `COMPLETED` (`3/3`, `VERIFIED_PASS`) | `2 ACKNOWLEDGED` (`hoff_1ad44376952e4cb2`, `hoff_4274ac381cdc4152`) | `3` (`art_8e7afc6f4bf9413b`, `art_188bd06f8ecf49a9`, `art_c4f610a49df64e64`) | `117,999` | `art_c4f610a49df64e64` ghi nhận `prov_wasDerivedFrom` nối đúng 2 artifact trước. |
| `engineering_delivery` (`task_c6a3d7093bcc41a2`) | `it.artifact_worker` -> `qa.security_auditor` -> `service.doc_intelligence` | `FAILED` (`PARTIAL` sau bước 2) | `2 ACKNOWLEDGED` (`hoff_7bacccd90a784f7d`, `hoff_0c2ed723d2764e4e`) | `2` (`art_d7028a28074e4b14`, `art_a2fdf7e809754928`) | `80,393` | Bước 1 (`it`) và bước 2 (`qa`) hoàn tất bàn giao; bước 3 (`service`) chạm timeout `120s`. |
| `governance_optimization` (`task_9ab034114fd64826`) | `resources.ledger_analyst` -> `hr.role_architect` -> `process.retrospective_coach` | `FAILED` | `0` (`worker_handoffs`) | `0` | `0` | Bước 1 (`resources`) chạm `[agy] print timeout after 2m0s`. |

---

## 5. Tiến bộ Năng lực, Skill Approvals & Giao diện Live

### Biến thiên đánh giá (`asm_2a86fc3048334d` -> `asm_7f69ea2f90564b`)
- **Trước Wave 1 (`asm_2a86fc3048334d`):** `0 MASTERED`, `0 VERIFIED`, `0 IN_PROGRESS`, `29 MISSING_SKILL`, `0` experiences, `0` skills.
- **Sau Wave 1:** `0 MASTERED`, `2 VERIFIED`, `4 IN_PROGRESS`, `23 MISSING_SKILL`, `10` experiences, `8` skills (`5` chờ duyệt).
- **Sau Wave 2 + Collaboration (`asm_7f69ea2f90564b`):** **`2 MASTERED`** (`reception_brief_triage`, `structured_data_cleaning`), **`8 VERIFIED`** (`file_workspace_handling`, `research_source_synthesis`, `vault_knowledge_structuring`, `qa_independent_verification`, `resources_usage_audit`, `hr_capability_gap_analysis`, `process_workflow_retrospective`, `multi_domain_research_report` ở cấp L6), **`2 IN_PROGRESS`** (`process_skill_authoring`, `cross_dept_multi_step_delivery`), **`17 MISSING_SKILL`**, `24` `learning_experiences` (`12 SUCCESSFUL`, `1 PARTIAL`, `11 FAILED`), `34` tasks, `30` `knowledge_entries`, `32` `artifacts`, `16` `worker_handoffs`, tổng **`1,375,379` tokens**, `total_actual_cost_usd=None`.

### Danh sách 11 Skill đã Benchmark chờ duyệt tại Approval Center (`PENDING`)
1. `apr_9e3b0b42820c40ee` -> `skill:optimize_redundant_read_file:1.0.0`
2. `apr_f2bae8bc30114565` -> `skill:prevent_err_provider_error:1.0.0`
3. `apr_2d72c00c1dd0486a` -> `skill:optimize_redundant_search_web:1.0.0`
4. `apr_1899fd061bef4253` -> `skill:workflow_read_file_run_command:1.0.0`
5. `apr_761f5413cdf04611` -> `skill:optimize_redundant_run_command:1.0.0`
6. `apr_06d420bcd3454e0c` -> `skill:skill_file_workspace_handling:1.0.0`
7. `apr_e203cc4002dd4822` -> `skill:skill_process_skill_authoring:1.0.0`
8. `apr_23c5c7f30b9242e7` -> `skill:skill_qa_independent_verification:1.0.0`
9. `apr_1e6ea9f9a2414e0f` -> `skill:skill_research_source_synthesis:1.0.0`
10. `apr_0a5b34ae88a343a1` -> `skill:skill_reception_brief_triage:1.0.0`
11. `apr_f97852e9b87c43ad` -> `skill:skill_structured_data_cleaning:1.0.0`

### Giao diện & Giới hạn môi trường
- Kiểm tra Playwright read-only trên `http://127.0.0.1:8000`: `0` lỗi console, `0` page error, `0` HTTP `>=400`, `localStorage.length = 0`, `sessionStorage.length = 0`, `.nav-item[aria-current='page'] = 1`, thẻ chi phí hiển thị nguyên văn `"Không có dữ liệu từ Provider"`, `Approval Center (11 chờ)`.
- Kiểm chứng live đa mô hình (`GoogleGeminiAdapter` / provider ngoài Antigravity CLI) vẫn giữ trạng thái `BLOCKED_BY_ENVIRONMENT` do các biến khóa API mở rộng chưa cấu hình.

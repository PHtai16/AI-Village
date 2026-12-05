# PHASE 16.5 : BÁO CÁO ĐỢT TRAIN WAVE 3 (L2–L7, TÁI SỬ DỤNG SKILL VÀ PHỐI HỢP ĐA PHÒNG BAN)

**Ngày thực hiện:** `2026-12-05`
**Mã đánh giá năng lực:** `asm_7f69ea2f90564b` chuyển sang `asm_6eb4e0b9ef5d4e` cùng snapshot tổng kết sau benchmark lúc `2026-12-05T16:22:42Z`
**Nền kiểm thử mã nguồn:** `python -m pytest -q` tại commit `9575a09` đạt `445 passed, 54 skipped` trong `1055.69s` với `git diff --check` bằng `0` ; đợt Wave 3 không sửa mã Python hay giao diện JS.

---

## 1. Kích hoạt 2 Skill đã được người vận hành phê duyệt và Kiểm chứng 6 mức

Hai đề xuất đã được `operator.local` chuyển `APPROVED` trước Wave 3 được kích hoạt chính thức qua API `POST /api/v1/skills/{skill_id}/{version}/activate`:

| Skill ID | Version | Proposal ID | Approval ID | Trạng thái Package | Active Pointer | Consumption Timestamp |
| --- | --- | --- | --- | --- | --- | --- |
| `skill_reception_brief_triage` | `1.0.0` | `sap_1bdbeffae0e643` | `apr_0a5b34ae88a343a1` | `APPROVED` | `1.0.0` (`evt_0e33bb57f8214521`) | `2026-12-05T15:38:11.067501Z` |
| `skill_structured_data_cleaning` | `1.0.0` | `sap_34f9c1758d974c` | `apr_f97852e9b87c43ad` | `APPROVED` | `1.0.0` (`evt_e3b432d4d5fa4de6`) | `2026-12-05T15:38:11.256911Z` |

### Đánh giá 6 mức độ trưởng thành của Skill trong Runtime thực tế

| Mức kiểm chứng | `skill_reception_brief_triage` | `skill_structured_data_cleaning` | Bằng chứng thực đo |
| --- | --- | --- | --- |
| 1. Có trong database | Đạt | Đạt | Bảng `skill_packages` |
| 2. Đã phê duyệt kích hoạt | Đạt | Đạt | `lifecycle_status = APPROVED`, `skill_active_pointers` có bản ghi |
| 3. Được khám phá từ Runtime | Đạt | Đạt | Xuất hiện trong `skills_invoked_json` của `9` lượt Wave 3 |
| 4. Được nạp và gắn vào Task | Đạt | Đạt | Sự kiện `skill.activated` = `2` và `skill.usage_observed` = `235` trong `events` |
| 5. Được thực thi & đo Health | Đạt | Đạt | `9` lần gọi, `6` pass, `3` fail do timeout `120s`, `degraded=False`, `KEEP_ACTIVE`; `skill_structured_data_cleaning`: `11` lần gọi, `8` pass, `3` fail, `KEEP_ACTIVE` |
| 6. Tốt hơn Baseline có kiểm chứng | Chưa đủ dữ liệu | Chưa đủ dữ liệu | `improvement_outcomes_count = 0` trên cả 2 skill qua `/health` |

---

## 2. Nạp thêm 6 tài liệu chuẩn L2–L4 vào Knowledge Vault

Qua `4` truy vấn `search_web` thực tế và endpoint `POST /api/v1/learning/knowledge`, `knowledge_entries` tăng từ `30` lên `36` trước khi chạy Wave 3, và đạt `45` sau khi tự động lưu tri thức từ kết quả Wave 3:

| Knowledge ID | Phòng ban | Loại | Tiêu đề | Nguồn tham chiếu kiểm chứng |
| --- | --- | --- | --- | --- |
| `knw_583324e74a404960` | `it` | `standard` | OpenAPI 3.1 & Contract-First REST API Governance | `https://spec.openapis.org/oas/latest.html` |
| `knw_12be74ec000043fa` | `it` | `standard` | SQLite Query Optimizer & Pytest Parametrized Testing | `https://www.sqlite.org/optoverview.html`, `https://www.sqlite.org/eqp.html`, `https://docs.pytest.org/en/stable/how-to/parametrize.html` |
| `knw_ba6d4392db604db0` | `marketing` | `research_finding` | Porter Five Forces Structured Competitive Analysis | Khung phân tích Michael E. Porter / Harvard Business Review |
| `knw_f6163ba3a15748d4` | `service` | `standard` | ISO/IEC 29500 OOXML Deterministic Document Delivery QA | Tiêu chuẩn quốc tế ISO/IEC 29500 Office Open XML |
| `knw_f62153127e6f4dee` | `qa` | `standard` | NIST SP 800-207 Zero Trust Architecture & Network Audit | `https://csrc.nist.gov/publications/detail/sp/800-207/final`, `https://doi.org/10.6028/NIST.SP.800-207` |
| `knw_ceea20a339c443db` | `resources` | `playbook` | Google SRE Error Budgets & Reliability Quota Governance | `https://sre.google/sre-book/embracing-risk/`, `https://sre.google/sre-book/service-level-objectives/` |

---

## 3. Kết quả 3 đợt chiến dịch thực hành `Wave 3A`, `Wave 3B`, `Wave 3C`

Tổng cộng `9/12` tác vụ đạt `COMPLETED` với `qa=VERIFIED_PASS` và tổng `334,672` tokens đo được trên 3 chiến dịch; toàn bộ `3` tác vụ lỗi đều do chạm trần `120s` mỗi lượt worker và không có bất kỳ lỗi giới hạn quota hay rate limit nào:

| Đợt chiến dịch | Task Runtime | Phòng ban & Năng lực | Trạng thái & QA | Thời gian | Tokens | Artifact / Lỗi |
| --- | --- | --- | --- | --- | --- | --- |
| `Wave 3A` `cmp_4cd4a4dc140342` | `task_701bd017e7d44396` | `it` : `file_workspace_handling` | `FAILED` / `UNKNOWN` | `143,740 ms` | `null` | Timeout streaming `120s` |
| `Wave 3A` `cmp_4cd4a4dc140342` | `task_10c40a095d2a4a38` | `marketing` : `research_source_synthesis` | `COMPLETED` / `VERIFIED_PASS` | `105,245 ms` | `37,275` | `art_8fd37a957177488c` |
| `Wave 3A` `cmp_4cd4a4dc140342` | `task_74661d5d4e3c4a12` | `service` : `service_docx_report_delivery` | `FAILED` / `UNKNOWN` | `134,524 ms` | `0` | Print timeout `2m0s` |
| `Wave 3A` `cmp_4cd4a4dc140342` | `task_647fc980e1584262` | `it` : `it_python_pytest_authoring` | `COMPLETED` / `VERIFIED_PASS` | `100,373 ms` | `36,620` | `art_258c64ca84124f8c` |
| `Wave 3B` `cmp_46c8cb62237a40` | `task_e5ae0d0eb54d43e6` | `qa` : `qa_independent_verification` | `COMPLETED` / `VERIFIED_PASS` | `104,297 ms` | `36,999` | `art_8078152e8ac84676` |
| `Wave 3B` `cmp_46c8cb62237a40` | `task_22e278e871ed4c81` | `service` : `service_pptx_presentation_build` | `COMPLETED` / `VERIFIED_PASS` | `119,813 ms` | `37,545` | `art_82d05266379f4eb9` |
| `Wave 3B` `cmp_46c8cb62237a40` | `task_7efea569e19b48a0` | `resources` : `resources_usage_audit` | `COMPLETED` / `VERIFIED_PASS` | `125,314 ms` | `38,899` | `art_f9678a96d47945ac` |
| `Wave 3B` `cmp_46c8cb62237a40` | `task_4cef6d7fb1df4a3d` | `process` : `process_skill_authoring` | `FAILED` / `UNKNOWN` | `141,700 ms` | `null` | Timeout streaming `120s` |
| `Wave 3C` `cmp_be75e387300f4a` | `task_71c8727f6c5c4665` | `it` : `it_api_contract_design` | `COMPLETED` / `VERIFIED_PASS` | `125,377 ms` | `39,506` | `art_f9273484d031406e` |
| `Wave 3C` `cmp_be75e387300f4a` | `task_536a0b016f3a4cc2` | `service` : `service_xlsx_spreadsheet_analysis` | `COMPLETED` / `VERIFIED_PASS` | `104,937 ms` | `36,268` | `art_761158f9d9424812` |
| `Wave 3C` `cmp_be75e387300f4a` | `task_1b3e3bc633cf4e05` | `qa` : `it_network_config_review` | `COMPLETED` / `VERIFIED_PASS` | `89,630 ms` | `35,220` | `art_cc7df8c3f24d42ed` |
| `Wave 3C` `cmp_be75e387300f4a` | `task_b8ef679b94a447e8` | `process` : `process_skill_authoring` | `COMPLETED` / `VERIFIED_PASS` | `94,619 ms` | `36,340` | `art_b377980a49834795` |

Kiểm tra nhanh nội dung xem trước qua `GET /api/v1/artifacts/art_f9273484d031406e/preview` cho thấy bài nộp `# Thiết kế Hợp đồng REST và Schema Pydantic v2` triển khai `extra="forbid"`, `str_strip_whitespace=True` và ánh xạ `ValidationError` sang `ContractError`.

---

## 4. Kết quả 3 chuỗi Phối hợp Đa phòng ban 3 bước (`COLLABORATION DAGs`)

| Kịch bản & Task ID | Chuỗi 3 bước | Trạng thái & Phân loại | Handoffs | Artifacts | Tokens | Ghi chú thực đo |
| --- | --- | --- | --- | --- | --- | --- |
| `engineering_delivery` `task_c2129eed726e4ed7` | `it.artifact_worker` -> `qa.security_auditor` -> `service.doc_intelligence` | `FAILED` / `PARTIAL` | `hoff_cfd0db142c6042ae` `ACKNOWLEDGED` | `art_2c7ce9409a964336` | `39,447` | Bước 1 hoàn tất đặc tả RFC 9457 và bàn giao excerpt sang `qa.security_auditor`, bước 2 chạm timeout `2m0s` |
| `governance_optimization` `task_fa59f956a9f044c6` | `resources.ledger_analyst` -> `hr.role_architect` -> `process.retrospective_coach` | `FAILED` / `FAILED` | `0` | `0` | `null` | Bước 1 chạm timeout `120s` sau `141,620 ms` |
| `conflict_arbitration` `task_1bd81328d2fa4135` | `reception.intake_clerk` -> `service.doc_intelligence` -> `qa.security_auditor` | `FAILED` / `PARTIAL` | `hoff_127b14cd74074c9a` `ACKNOWLEDGED` | `art_40b4ded14e0a4f00` | `38,975` | Bước 1 hoàn tất hồ sơ phân loại xung đột P0/P1 qua kiểm tra `art_40b4ded14e0a4f00/preview` và bàn giao sang `service.doc_intelligence`, bước 2 chạm timeout `2m0s` |

---

## 5. Tiến bộ Bộ nhớ, Rút Skill mới và Danh sách Chờ duyệt

### So sánh chỉ số trước và sau Wave 3

| Chỉ số hệ thống | Trước Wave 3 `asm_7f69ea2f90564b` | Sau Wave 3 `asm_6eb4e0b9ef5d4e` + Post-Benchmark `16:22:42Z` | Chênh lệch |
| --- | --- | --- | --- |
| Tổng `tasks` | `34` | `49` | `+15` |
| `task_retrospectives` | `29` | `44` | `+15` |
| `knowledge_entries` | `30` | `45` | `+15` |
| `learning_experiences` | `24` | `39` (`21 SUCCESSFUL`, `3 PARTIAL`, `15 FAILED`) | `+15` |
| `capabilities` ở mức `MASTERED` | `2` | `5` (`reception_brief_triage`, `structured_data_cleaning`, `research_source_synthesis`, `qa_independent_verification`, `resources_usage_audit`) | `+3` |
| `capabilities` ở mức `VERIFIED` | `8` | `12` | `+4` |
| `capabilities` ở mức `IN_PROGRESS` | `2` | `2` (`service_docx_report_delivery`, `complex_conflict_resolution`) | `0` |
| `capabilities` ở mức `MISSING_SKILL` | `17` | `10` | `-7` |
| `skill_packages` | `11` | `15` (`2 APPROVED`, `13 UNDER_REVIEW`) | `+4` |
| `artifacts` / `worker_handoffs` | `32` / `16` | `43` / `18` (`18 ACKNOWLEDGED`) | `+11` / `+2` |
| Tổng tokens đo từ Provider | `1,375,379` | `1,788,473` | `+413,094` |
| `total_actual_cost_usd` | `null` | `null` | Giữ nguyên `None` |

### 4 Skill Candidate mới rút trích ở Wave 3 đã Benchmark sang `UNDER_REVIEW` (`PENDING` tại Approval Center)

1. `apr_3a8307a0b46a494e` -> `skill:prevent_err_timed_out:1.0.0`
2. `apr_3722a489762d4458` -> `skill:skill_resources_usage_audit:1.0.0`
3. `apr_fec4be5b24ac4524` -> `skill:skill_complex_conflict_synthesis:1.0.0` : **Khuyến nghị TỪ CHỐI**, xem mục Phát hiện #3 bên dưới.
4. `apr_b0e498f8de264f4b` -> `skill:skill_cross_dept_multi_step_delivery:1.0.0` : **Khuyến nghị TỪ CHỐI**, xem mục Phát hiện #3 bên dưới.

Toàn bộ `13` yêu cầu `approval_requests` chưa xử lý gồm `9` mục từ các đợt trước và `4` mục mới đều được giữ nguyên ở trạng thái `PENDING`.

---

## 6. Phát hiện thực nghiệm cần xử lý trong batch kỹ thuật kế tiếp

Quá trình chạy thực tế trên dữ liệu Wave 3 làm lộ 4 điểm cần cải thiện ở vòng kỹ thuật sau, chưa sửa mã trong đợt train này để giữ đúng phạm vi:

1. **Quy trình 2 bước tại Approval Center:** Khi người vận hành bấm phê duyệt trên giao diện, bảng `approval_requests` chỉ đổi sang `APPROVED` với `consumed_at = NULL`, chưa tự kích hoạt `POST /api/v1/skills/{skill_id}/{version}/activate` nên skill vẫn nằm ở `UNDER_REVIEW` cho tới khi gọi bước kích hoạt tiếp theo.
2. **Đẩy trôi tài liệu học thuật do tri thức mới tự ghi:** Hàm `_build_department_knowledge_context` gọi `search_knowledge(query_text="", limit=2)` trả về các bản ghi mới nhất theo thời gian, khiến các tóm tắt `deliverable_summary` tự lưu từ kinh nghiệm trước che mất các tài liệu chuẩn học thuật nạp sớm hơn ở một số phòng ban như `service` hoặc `qa`.
3. **Bộ lọc rút Skill Candidate cần chặn kinh nghiệm timeout/stalled:** Lệnh `extract-skills` tổng hợp `skill_complex_conflict_synthesis` và `skill_cross_dept_multi_step_delivery` từ các lượt DAG `PARTIAL`/`FAILED` bị timeout `120s`, đưa thông báo `"stalled"` vào `execution_steps` nhưng phần mô tả vẫn ghi `"2 verified executions"`, đồng thời lượt benchmark mặc định đã chuyển `cross_dept_multi_step_delivery` lên `VERIFIED`. Do đó người vận hành nên **Từ chối** 2 yêu cầu `apr_fec4be5b24ac4524` và `apr_b0e498f8de264f4b`, đồng thời batch sửa lỗi tiếp theo cần siết điều kiện `classification == 'SUCCESSFUL'` và `qa_status == 'VERIFIED_PASS'` trước khi tạo Skill Candidate từ kinh nghiệm năng lực. Ngoài ra `governance_optimization` đang gắn nhãn `complex_conflict_synthesis` trong khi bảng năng lực dùng ID `complex_conflict_resolution`.
4. **Thứ tự ưu tiên hàng đợi năng lực:** `recommend_next_capabilities` lọc các mục chưa `MASTERED` theo `level ASC`, nên khi các năng lực L1 như `file_workspace_handling` hoặc `research_source_synthesis` đang ở `VERIFIED`, hệ thống quay lại luyện L1 thay vì ưu tiên các năng lực L2–L7 còn `MISSING_SKILL`.

---

## 7. Kiểm tra giao diện Playwright Read-Only và Giới hạn môi trường

Kết quả chạy Playwright không ghi dữ liệu trên `http://127.0.0.1:8000` sau Wave 3:

- **Chỉ số DOM & Mạng:** `0` console error, `0` page error, `0` phản hồi HTTP `>= 400`, `localStorage.length = 0`, `sessionStorage.length = 0`, `.nav-item[aria-current='page'] = 1`. Chuyển `wait_until="domcontentloaded"` thay cho `networkidle` vì ứng dụng giữ luồng SSE `/api/v1/events/stream` mở liên tục.
- **4 màn hình đã chụp và kiểm tra trực quan:**
  - `learning_hub.png`: Hiển thị đủ `Experiences 39`, `Capabilities đã xác minh 17 / 29`, `Chiến dịch train 8`, `Skill Approved / Candidate 2 / 13`, `Tri thức 45`, `Tokens đo thực tế 1.788.473`, `Chi phí Provider: Không có dữ liệu từ Provider`, cùng bảng 29 năng lực 7 cấp.
  - `skill_library.png`: Đã đợi tải đủ `15` dòng bảng kỹ năng không kẹt spinner; `skill_reception_brief_triage` (`9 lần gọi`) và `skill_structured_data_cleaning` (`11 lần gọi`) hiển thị `APPROVED` + `ACTIVE`. Ghi nhận lỗi tràn ngang nhẹ ở 2 nút `Rollback` / `Tạm tắt` mép phải bảng tại độ rộng `1440px`.
  - `approval_center.png`: Hiển thị `Approval Center (13 chờ)` khớp `13` bản ghi `PENDING` trong SQLite.
  - `usage.png`: Hiển thị `1499564 / 288909 / 1788473` tokens và giữ nguyên `"Không có dữ liệu từ Provider"` tại cả thẻ tổng lẫn dòng bảng `antigravity / default_antigravity`.
- **Giới hạn đa mô hình:** Các biến `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` và `OLLAMA_HOST` đều chưa cấu hình trên máy trạm nên kiểm chứng live cho `GoogleGeminiAdapter` và các Provider ngoài Antigravity CLI giữ nguyên trạng thái `BLOCKED_BY_ENVIRONMENT`. Các bất biến bảo mật `tools.allowed: []`, `timeout_seconds: 120`, `actual_cost_usd=None` và phạm vi `PHASE 17` được bảo toàn nguyên vẹn.

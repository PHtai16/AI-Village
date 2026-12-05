# Báo cáo Nghiệm thu Đợt Huấn luyện Wave 5: Tri thức Chuẩn, Kiểm chứng L4/L7 và Phối hợp Liên phòng ban

Đợt huấn luyện Wave 5 hoàn tất `7/7` tác vụ thực tế qua HTTP API cổng `8000` với `0` lỗi và `0` timeout, nâng tỷ lệ năng lực đạt chuẩn từ `25/29` lên `28/29` và sinh thêm `2` gói kỹ năng ứng viên mới ở trạng thái `CANDIDATE`.

## 1. Bồi đắp Tri thức Chuẩn Trước Khi Chạy

Hệ thống đã tìm kiếm tài liệu chính thống và nạp `4` tài liệu kỹ thuật vào Knowledge Vault qua lệnh `ingest-doc`, nâng tổng số tri thức từ `66` lên `70` trước khi chạy chiến dịch và đạt `77` mục sau khi ghi nhận tri thức rút ra từ các ca thực thi thành công:

| Mã Knowledge | Phòng ban | Loại tài liệu | Tiêu đề | Nguồn tham chiếu |
|---|---|---|---|---|
| `knw_9f8852e0be7b494c` | `it` | `standard` | `SQLite STRICT Tables, Foreign Keys, Integrity & Query Plan Validation` | https://www.sqlite.org/stricttables.html , https://www.sqlite.org/foreignkeys.html , https://www.sqlite.org/eqp.html |
| `knw_e0311e2980344a55` | `it` | `playbook` | `FastAPI Liveness, Readiness, Startup & Async Dependency Diagnostics` | https://github.com/fastapi/fastapi/discussions/16239 , https://dev.to/lisan_al_gaib/building-a-health-check-microservice-with-fastapi-26jo |
| `knw_f31a055013054071` | `it` | `architecture` | `SQLite WAL Crash Recovery, Checkpointing & Distributed Idempotency Keys` | https://www.sqlite.org/wal.html , https://tailscale.com/blog/sqlite-wal-reset-bug |
| `knw_cfa76a86e36e40dc` | `qa` | `research_finding` | `LLM Agent Cross-Task Generalization, Skill Transfer & Regression Evaluation` | https://arxiv.org/pdf/2608.00181 , https://arxiv.org/html/2507.20208v2 |

## 2. Kết quả Thực thi Wave 5A, Wave 5B và Wave 5C

Tổng mức tiêu thụ đo thực tế trên toàn bộ `7` tác vụ Wave 5 là `370,132` tokens trong tổng thời lượng `938,686 ms`, giữ nguyên `actual_cost_usd` là `null` do Antigravity CLI không trả về đơn giá tiền tệ.

### Wave 5A: Rèn luyện các Năng lực Còn thiếu `cmp_8c6176e70c5140`

| Task ID | Phòng ban | Năng lực / Giai đoạn | Thời lượng `ms` | Tokens đo được | Chi phí USD | QA & Artifact |
|---|---|---|---:|---:|---|---|
| `task_6988112ce1bd4e6b` | `it` | `it_sqlite_schema_query` / `TEST` | `101184` | `41642` | `null` | `VERIFIED_PASS`, `art_23610d77410a4b82` |
| `task_fe60f22a0e1a47fe` | `qa` | `skill_transfer_evaluation` / `PRACTICE` | `84660` | `38328` | `null` | `VERIFIED_PASS`, `art_38e13a6b24f44259` |
| `task_d745dd18765c476c` | `it` | `it_infra_diagnostics` / `PRACTICE` | `101205` | `40254` | `null` | `VERIFIED_PASS`, `art_e5db5acf594441b6` |
| `task_a9de65e4f93e45f5` | `qa` | `it_network_config_review` / `TRANSFER` | `90154` | `38794` | `null` | `VERIFIED_PASS`, `art_307a2420e31e49c8` |

### Wave 5B: Đào sâu Nghiên cứu Học thuật `cmp_4458383e83fd4b`

| Task ID | Phòng ban | Năng lực / Giai đoạn | Thời lượng `ms` | Tokens đo được | Chi phí USD | QA & Artifact |
|---|---|---|---:|---:|---|---|
| `task_86c93d699eb44782` | `it` | `it_sqlite_schema_query` / `RESEARCH` | `101830` | `40158` | `null` | `VERIFIED_PASS`, `art_143af17657034aa2` |
| `task_7bade5a5a86d4a2f` | `qa` | `it_network_config_review` / `RESEARCH` | `87676` | `38189` | `null` | `VERIFIED_PASS`, `art_9b4a1f2399f94b97` |

### Wave 5C: Phối hợp Liên phòng ban `engineering_delivery`

Tác vụ `task_f4e1ef94e2094844` hoàn tất chuỗi 3 bước giữa `it.artifact_worker`, `qa.security_auditor` và `service.doc_intelligence`, đạt `3/3` checklist hoàn thành trong `371,977 ms` với `132,767` tokens, `actual_cost_usd` là `null`, kinh nghiệm `exp_8621bfa6f4584c` đạt `SUCCESSFUL` và `VERIFIED_PASS` cùng `3` artifact đầu ra gồm `art_4fec39edd20d4a33`, `art_f5bb18c0bc054e02` và `art_e2aa4d55ac71410c`.

## 3. Chuyển dịch Ma trận Năng lực và Kỹ năng Ứng viên

Đánh giá tổng hợp `asm_6e08a9ec3a704e` sau `extract-skills` và `assess` ghi nhận `28/29` năng lực đã ở trạng thái `VERIFIED` hoặc `MASTERED`:

| Trạng thái năng lực | Trước Wave 5 | Sau Wave 5 | Biến động |
|---|---:|---:|---:|
| `MASTERED` | `6` | `6` | `0` |
| `VERIFIED` | `19` | `22` | `+3` |
| `IN_PROGRESS` | `1` | `0` | `-1` |
| `MISSING_SKILL` | `3` | `1` | `-2` |

Ba năng lực chuyển lên `VERIFIED` trong Wave 5 gồm `it_sqlite_schema_query`, `it_infra_diagnostics` và `skill_transfer_evaluation`. Ở trường hợp `it_sqlite_schema_query`, cả hai lượt thực hành mới đều đạt `COMPLETED` và `VERIFIED_PASS`, song hệ số thành công tích lũy hiện là `0.5` do còn `2` lượt hủy lịch sử trước đây trên tổng `4` lần thực hành. Trạng thái `VERIFIED` đã được mở khóa qua kỳ đánh giá `assess`, trong khi gói kỹ năng mới rút ra vẫn giữ ở hàng đợi phê duyệt của người vận hành.

Năng lực duy nhất còn ở trạng thái `MISSING_SKILL` là `it_reliability_recovery` ở mức L4 với `0` lượt thực hành; do điều kiện tiên quyết `it_sqlite_schema_query` vừa được mở khóa lên `VERIFIED` trong Wave 5, năng lực này đã đủ điều kiện triển khai trực tiếp ở Wave 6.

### Danh sách 5 kỹ năng `CANDIDATE` chờ phê duyệt

Không có gói `CANDIDATE` nào được tự động kích hoạt nhằm bảo toàn ranh giới `HUMAN-APPROVAL-001`. Toàn bộ kho kỹ năng hiện có `20` gói gồm `15` gói `APPROVED` và `5` gói `CANDIDATE`:

1. `skill_complex_conflict_resolution@1.0.0`
2. `skill_it_python_pytest_authoring@1.0.0`
3. `skill_service_docx_report_delivery@1.0.0`
4. `skill_it_network_config_review@1.0.0`
5. `skill_it_sqlite_schema_query@1.0.0`

## 4. Chỉ số Vận hành Sau Wave 5

Truy vấn `GET /api/v1/overview` và `GET /api/v1/learning/overview` sau Wave 5 ghi nhận `total_tasks = 71`, `completed_tasks = 46`, `open_failed_tasks = 0`, `resolved_failed_tasks = 18`, `queued_tasks = 0`, `active_tasks = 0`, `pending_approvals_count = 0`, `experience_count = 65` với `43` ca `SUCCESSFUL`, `3` ca `PARTIAL` và `19` ca `FAILED`, `knowledge_entry_count = 77` cùng tổng `3,051,254` tokens đo thực tế.

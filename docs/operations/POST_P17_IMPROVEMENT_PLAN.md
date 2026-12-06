# Kế hoạch Cải tiến và Hoàn thiện Hệ thống Sau Phase 17

Tài liệu này lập kế hoạch triển khai 5 phần cải tiến trọng điểm cho AI Village sau khi hoàn tất lộ trình `133/133` hạng mục đến Phase 17 và kết thúc đợt huấn luyện Wave 5. Phạm vi được chia thành 18 gói công việc từ `P18.01` đến `P18.18`, đóng vai trò bản thiết kế kỹ thuật chuẩn bị cho giai đoạn tối ưu sản xuất và kiểm chứng Gate J.

---

## Mục 0: Bối cảnh, Hiện trạng Baseline và Nguyên tắc Bất biến

### 0.1 Ảnh chụp hiện trạng hệ thống làm mốc đối chiếu

Số liệu dưới đây được ghi nhận trực tiếp trên commit `2a7d0feab8bd6a6a1a4269e8cda58cc9442f5041` phiên bản `v0.17.0` sau Wave 5:

| Thành phần đo lường | Giá trị hiện tại | Trạng thái và ghi chú |
|---|---|---|
| Trạng thái lộ trình | `133/133` hạng mục từ Phase 0 đến Phase 17 | `Gate cuối: PASS` |
| Kiểm thử offline `pytest -q` | `472 passed, 54 skipped` | `54` ca live, `crewai` và Docker đang bỏ qua theo môi trường |
| Cơ sở dữ liệu SQLite | Schema `v24`, `85` bảng tại `.runtime/ai_village.db` | `integrity_check: ok`, `fk_count: 0` |
| Tác vụ toàn hệ thống | `71` tác vụ | `46 COMPLETED`, `18` `FAILED` đã đóng, `7 CANCELLED`, `0` lỗi đang mở |
| Kinh nghiệm và Tri thức | `65` kinh nghiệm và `77` mục Knowledge Vault | `43 SUCCESSFUL`, `3 PARTIAL`, `19 FAILED` |
| Tìm kiếm Knowledge Vault | `search_mode: metadata_keyword` | `semantic_search_enabled: False` |
| Tiêu thụ và Chi phí | `3,051,254` tokens đo được | `actual_cost_usd: null` do CLI mặc định không trả đơn giá |
| Ma trận `29` năng lực | `6 MASTERED`, `22 VERIFIED`, `0 IN_PROGRESS`, `1 MISSING_SKILL` | Khoảng trống cuối là `it_reliability_recovery` mức L4 |
| Kho kỹ năng | `20` gói tổng cộng | `15 APPROVED`, `5 CANDIDATE` chờ người vận hành duyệt |
| Engine thực thi live | `1` adapter live là `antigravity_cli` | `gemini_api` mới đạt unit/contract test, `max_concurrent_agy = 2` |
| Môi trường Docker cục bộ | `docker info` thoát mã `1` | Docker Desktop chưa bật trên máy trạm |

Năm gói kỹ năng `CANDIDATE` hiện đang nằm trong hàng đợi duyệt gồm `skill_complex_conflict_resolution@1.0.0`, `skill_it_python_pytest_authoring@1.0.0`, `skill_service_docx_report_delivery@1.0.0`, `skill_it_network_config_review@1.0.0` và `skill_it_sqlite_schema_query@1.0.0`.

### 0.2 Nguyên tắc bất biến trong suốt quá trình cải tiến

1. **Giữ thuần tầng điều phối:** Thư mục `core/` tuyệt đối không nhập `sqlite3`, `storage`, `api`, `ui`, `fastapi`, `uvicorn` hay SDK nhà cung cấp. Mọi giao tiếp dữ liệu đi qua interface trừu tượng và Pydantic v2.
2. **Fail-closed và không bịa đặt số liệu:** Không giả lập chi phí USD khi provider không trả về. Nếu buộc phải tính ước lượng từ bảng giá cấu hình, hệ thống tách riêng hai trường `actual_cost_usd` và `estimated_cost_usd`, tuyệt đối không ghi đè lẫn nhau.
3. **Bảo vệ ranh giới phê duyệt con người:** Tuân thủ chính sách `HUMAN-APPROVAL-001`. Không tự động chuyển kỹ năng từ `CANDIDATE` sang `APPROVED` và không tự ý hợp nhất nhánh Git từ sandbox vào nhánh làm việc chính khi chưa có phê duyệt rõ ràng.
4. **Bảo vệ bí mật cấu hình:** Mọi API key dùng tham chiếu môi trường qua `credential_ref`, không ghi vào Git, không trả ra HTTP hoặc SSE, không đóng gói vào file release zip.

### 0.3 Sơ đồ phụ thuộc giữa 5 phần công việc

```mermaid
flowchart LR
    P5_BUG["P18.15 - P18.16: Vá CLI và Engine Status"] --> P3["Phần 3: P18.09 - P18.11 Giảm Token và Độ trễ"]
    P3 --> P2["Phần 2: P18.05 - P18.08 Đa Provider và Failover"]
    P5_KB["P18.17 - P18.18: FTS5 Vault, Kênh ngoài, Backup và Token"] --> P4["Phần 4: P18.12 - P18.14 Docker Sandbox và Git Worktree"]
    P4 --> P1["Phần 1: P18.01 - P18.04 Huấn luyện Đa lượt Dùng Tool Thật"]
    P2 --> P1
    P1 --> GATEJ["Cổng nghiệm thu Gate J"]
```

### 0.4 Ma trận mục tiêu đo lường

Bảng dưới đây tách biệt rõ số liệu đã đo thực tế tại mốc baseline và chỉ tiêu thiết kế mục tiêu sau khi hoàn tất đủ 5 phần:

| Chỉ số | Mốc baseline đã đo | Mục tiêu thiết kế sau Phase 18 | Ghi chú kiểm chứng |
|---|---|---|---|
| Năng lực `VERIFIED` hoặc `MASTERED` | `28/29` | `29/29` và ít nhất `15/29` đạt `MASTERED` | Bắt buộc qua thực thi có tool thật |
| Token trung bình mỗi tác vụ đơn bước | `38,189` đến `41,642` tokens | Dưới `18,000` tokens, giảm tối thiểu `50%` | Đo A/B cùng đề bài trên Antigravity CLI |
| Token trung bình DAG 3 bước | `132,767` tokens | Dưới `65,000` tokens | Nhờ cắt skill dư và tóm tắt handoff |
| Số skill nạp mỗi bước thực thi | Tối đa `18` mục trong `skills_invoked` | Giới hạn cứng `<= 3` skill/bước | So khớp ngữ cảnh bước và vai trò |
| Độ trễ tác vụ đơn bước | `84,660 ms` đến `101,830 ms` | Dưới `55,000 ms` với tác vụ chuẩn | Đánh giá trên tập benchmark chuẩn |
| Số provider adapter chạy live | `1` adapter là `antigravity_cli` | Tối thiểu `3` adapter gồm CLI, Gemini API và OpenAI hoặc Ollama | Kèm failover tự động khi hết quota |
| Cô lập sửa code song song | `1` slot workspace chia theo run | Git worktree riêng theo step và Docker sandbox bật mạng `none` | Dọn sạch worktree mồ côi khi khởi động |
| Tìm kiếm Knowledge Vault | `metadata_keyword`, `semantic: False` | Hỗ trợ FTS5 BM25 và hybrid semantic tùy chọn | Tự hạ cấp về FTS5 nếu thiếu model vector |

---

## Mục 1: Phần 1 `P18.01`–`P18.04`: Huấn luyện Đa lượt Dùng Công cụ Thật và Hoàn thiện Ma trận `29/29`

Hiện tại phần lớn tác vụ trong [task_generator.py](../../core/learning/task_generator.py) tại các dòng `21`, `306`, `324`, `341`, `366`, `383`, `400`, `425`, `442` và `459` đều chèn chỉ thị cấm agent gọi `read_file`, `search_web` hay `run_command` để hoàn tất trong một lượt, còn manifest [it_artifact_worker/agent.yaml](../../agents/roles/it_artifact_worker/agent.yaml) cũng giữ rỗng `tools.allowed: []` cho ngữ cảnh mặc định. Phần 1 giải quyết dứt điểm khoảng trống giữa kiểm chứng mô phỏng và năng lực làm việc thật.

### P18.01: Mở khóa và hoàn thiện năng lực cuối `it_reliability_recovery` đạt `29/29`

- **Mục tiêu cụ thể:** Thực thi đào tạo bài bản cho năng lực mức L4 cuối cùng `it_reliability_recovery` về cơ chế idempotency key, SQLite WAL checkpoint và phục hồi sự cố dựa trên điều kiện tiên quyết `it_sqlite_schema_query` vừa được mở khóa trong Wave 5, đưa ma trận lên `29/29` đạt chuẩn.
- **Tệp mã nguồn liên quan:** [core/learning/capabilities.py](../../core/learning/capabilities.py), [core/learning/task_generator.py](../../core/learning/task_generator.py), [api/learning_cli.py](../../api/learning_cli.py).
- **Thiết kế kỹ thuật:** Bổ sung khuôn mẫu bài tập riêng cho `it_reliability_recovery` yêu cầu thiết kế bảng `idempotency_keys`, xử lý xung đột `SQLITE_CONSTRAINT` và kiểm tra kịch bản crash recovery ở trạng thái `PROCESSING`. Kết nối trực tiếp tài liệu `knw_f31a055013054071` đã nạp từ Wave 5. Không thay đổi schema SQLite `v24`.
- **Kiểm thử bắt buộc:** Test đơn vị xác nhận `CapabilityRegistryService.select_training_targets()` ưu tiên chọn `it_reliability_recovery` khi `it_sqlite_schema_query` đã đạt `VERIFIED`, cùng kịch bản thất bại nếu thiếu tri thức tham chiếu hoặc timeout quá trần `240s`. Chạy chiến dịch Wave 6 thực tế qua `--api-url http://127.0.0.1:8000`.
- **Tiêu chí nghiệm thu DoD:** API `GET /api/v1/learning/capabilities` ghi nhận `0 MISSING_SKILL`, `0 IN_PROGRESS` và toàn bộ `29/29` năng lực đạt `VERIFIED` hoặc `MASTERED`.
- **Rủi ro và rollback:** Tác vụ sinh code SQLite dài dễ chạm trần thời gian `240s` nếu chọn nhầm mode quá nhiều vòng gọi ngoài. Giới hạn phạm vi bài luyện Wave 6 xuống tối đa `2` tác vụ tập trung trước khi chuyển sang track đa lượt ở `P18.02`.

### P18.02: Bổ sung chế độ huấn luyện `tool_grounded` cho phép gọi công cụ thật đa lượt

- **Mục tiêu cụ thể:** Thêm nhánh `--track tool_grounded` song song với `standard` và `academic_research` để agent buộc phải dùng `read_file`, truy vấn SQLite, chạy `pytest` trong sandbox và tạo artifact được kiểm chứng từ lệnh chạy thật.
- **Tệp mã nguồn liên quan:** [core/learning/models.py](../../core/learning/models.py), [core/learning/task_generator.py](../../core/learning/task_generator.py), [core/learning/campaigns.py](../../core/learning/campaigns.py), [api/learning_cli.py](../../api/learning_cli.py), [api/routes_learning.py](../../api/routes_learning.py).
- **Thiết kế kỹ thuật:** Mở rộng enum `CampaignTrack` thêm giá trị `"tool_grounded"`. Khối `tool_grounded` loại bỏ hoàn toàn câu lệnh cấm gọi tool tại dòng `21` của [task_generator.py](../../core/learning/task_generator.py), thay bằng hợp đồng yêu cầu cấp quyền tối thiểu theo từng bước cho `tools.files.read`, `tools.files.write` và `tools.code.run_sandbox` trong workspace cô lập. Bổ sung trường `execution_evidence_mode: Literal["single_turn_synthesis", "tool_grounded"]` vào `LearningExperienceRecord` và `CampaignTaskItem`, dự kiến nâng migration SQLite lên `0025` bằng cột mới có giá trị mặc định an toàn.
- **Kiểm thử bắt buộc:** Unit test kiểm tra prompt sinh ra cho track `tool_grounded` không chứa chuỗi cấm gọi tool; negative test kiểm tra từ chối chạy khi yêu cầu đường dẫn ngoài `workspace/{task_id}` và khi thiếu công cụ bắt buộc `tools.code.run_sandbox`; integration test kiểm tra bản ghi kinh nghiệm ghi đúng `tools_used` không rỗng.
- **Tiêu chí nghiệm thu DoD:** Chạy thử ít nhất `3` tác vụ `tool_grounded` live thành công trên `it_sqlite_schema_query`, `it_debugging_root_cause` và `it_python_pytest_authoring` với bằng chứng log chạy `pytest` thật lưu kèm SHA-256 trong artifact.
- **Rủi ro và rollback:** Thời gian chạy đa lượt tăng mạnh nên dễ vượt `240s` và tốn quota nhanh hơn. Áp đặt ngân sách `max_tool_calls <= 8`, `step_timeout_seconds = 360.0` và chỉ kích hoạt sau khi xong Phần 3 cắt giảm token.

### P18.03: Hệ thống benchmark A/B độc lập thẩm định `5` gói kỹ năng `CANDIDATE`

- **Mục tiêu cụ thể:** Xây dựng bộ chạy kiểm chứng chéo giữ đối chứng giữa phiên bản không gắn skill và phiên bản có gắn skill `CANDIDATE` nhằm cung cấp dữ liệu khách quan cho người vận hành quyết định duyệt 5 gói kỹ năng tồn đọng từ Wave 4 và Wave 5.
- **Tệp mã nguồn liên quan:** [core/learning/skill_factory.py](../../core/learning/skill_factory.py), [core/learning/models.py](../../core/learning/models.py), [api/routes_learning.py](../../api/routes_learning.py), [api/learning_cli.py](../../api/learning_cli.py).
- **Thiết kế kỹ thuật:** Tạo mô hình `SkillBenchmarkReport` lưu số lần chạy lặp `N >= 3` trên tập bài kiểm thử holdout khác đề bài huấn luyện gốc, đo 4 chỉ số gồm tỷ lệ qua QA độc lập, độ trễ trung vị `ms`, lượng token tiêu thụ và điểm tương thích công cụ. Hiển thị báo cáo này qua `GET /api/v1/skills/{skill_id}/benchmark` để người dùng bấm phê duyệt trong Approval Center. Giữ nguyên quy tắc không tự kích hoạt kỹ năng.
- **Kiểm thử bắt buộc:** Test kiểm tra thuật toán so sánh A/B từ chối khuyến nghị duyệt nếu bản có gắn skill làm giảm tỷ lệ pass hoặc tăng token quá `20%` mà không cải thiện chất lượng; test thất bại khi không đủ số ca holdout tối thiểu.
- **Tiêu chí nghiệm thu DoD:** Cả 5 gói `CANDIDATE` hiện hữu đều có biên bản `SkillBenchmarkReport` lưu trong DB để người vận hành phê duyệt hoặc loại bỏ có căn cứ.
- **Rủi ro và rollback:** Tốn gấp đôi số lượt chạy trong lúc benchmark A/B. Cho phép chạy offline bằng stub deterministic trong CI và chỉ chạy live khi người dùng chủ động gọi lệnh `benchmark`.

### P18.04: Nâng cấp tiêu chí từ `VERIFIED` lên `MASTERED` gắn bằng chứng chuyển giao chéo

- **Mục tiêu cụ thể:** Siết chặt đường nâng cấp từ `VERIFIED` lên `MASTERED` trong [capabilities.py](../../core/learning/capabilities.py) để đòi hỏi điểm `transfer_score >= target_pass_rate`, tối thiểu `2` lượt thành công trên ngữ cảnh đề bài khác nhau và ít nhất `1` lượt chạy bằng chế độ `tool_grounded`.
- **Tệp mã nguồn liên quan:** [core/learning/capabilities.py](../../core/learning/capabilities.py), [core/learning/experience.py](../../core/learning/experience.py).
- **Thiết kế kỹ thuật:** Giữ nguyên ngưỡng `target_pass_rate = 0.8`, nhưng bổ sung kiểm tra điều kiện đa dạng ngữ cảnh qua hash đề bài và cờ `execution_evidence_mode == "tool_grounded"` trong hàm xét thăng hạng `MASTERED`, đồng thời tính toán `it_sqlite_schema_query` minh bạch giữa tỷ lệ lịch sử và cửa sổ trượt `sliding_window_score` cho `5` lần chạy gần nhất mà không xóa lịch sử cũ.
- **Kiểm thử bắt buộc:** Unit test chứng minh 1 năng lực chạy lặp lại cùng một đề bài 3 lần vẫn không tự lên `MASTERED`; test xác nhận 2 đề bài lỗi lịch sử cũ không khóa vĩnh viễn khi chuỗi `5` lần gần nhất đều đạt trong track `tool_grounded`.
- **Tiêu chí nghiệm thu DoD:** Đạt mục tiêu ít nhất `15/29` năng lực lên `MASTERED` qua bài kiểm chứng chuyển giao độc lập.
- **Rủi ro và rollback:** Làm thay đổi trạng thái một số năng lực cũ nếu hồi tố. Áp dụng luật `tool_grounded` cho đợt nâng cấp mới và giữ nguyên các huy hiệu `MASTERED` lịch sử đã cấp kèm nhãn phiên bản tiêu chí.

---

## Mục 2: Phần 2 `P18.05`–`P18.08`: Đa Nhà cung cấp Thực thi Live, Định tuyến Failover và Đo Chi phí Thật

Trong thư mục [engines/providers/](../../engines/providers/), hiện mới có [antigravity.py](../../engines/providers/antigravity.py) chạy live ổn định dưới giới hạn `max_concurrent_agy = 2`, còn [gemini.py](../../engines/providers/gemini.py) mới qua kiểm thử unit và contract do thiếu khóa API. Phần 2 hoàn thiện lớp thực thi đa nguồn để hệ thống thoát khỏi phụ thuộc đơn điểm vào `agy.exe`.

### P18.05: Nghiệm thu live đa kết nối `GoogleGeminiAdapter` với hai khóa dự phòng

- **Mục tiêu cụ thể:** Xác minh đường chạy live thực tế của [gemini.py](../../engines/providers/gemini.py) trên cặp kết nối `gemini_primary` và `gemini_secondary` khai báo trong [connections.multi-provider-optional.yaml](../../docs/config/examples/connections.multi-provider-optional.yaml), đo chính xác token đầu vào, đầu ra và kiểm tra chuyển đổi key không gián đoạn.
- **Tệp mã nguồn liên quan:** [engines/providers/gemini.py](../../engines/providers/gemini.py), [engines/connections.py](../../engines/connections.py), [engines/provider_manager.py](../../engines/provider_manager.py), [tests/integration/test_engine_provider_contract_live.py](../../tests/integration/test_engine_provider_contract_live.py).
- **Thiết kế kỹ thuật:** Rà soát ánh xạ `usageMetadata` của Gemini API sang `EngineTelemetry` bảo đảm phân biệt `input_tokens`, `output_tokens` và `telemetry_status = "VERIFIED_MEASURED"`. Kiểm chứng tải file cấu hình kết nối vào `.runtime/` hoặc biến môi trường `.env` cục bộ với `GEMINI_API_KEY_PRIMARY` và `GEMINI_API_KEY_SECONDARY` hoàn toàn nằm ngoài Git.
- **Kiểm thử bắt buộc:** Integration test mô phỏng lỗi `HTTP 429` trên `gemini_primary` và xác nhận `ProviderManagementService` tự đánh dấu trạng thái cạn quota tạm thời; bài live test chạy khi biến khóa API có mặt trên môi trường.
- **Tiêu chí nghiệm thu DoD:** Thực hiện thành công tác vụ hoàn chỉnh qua `gemini_api` với kết quả QA đạt chuẩn và số token khớp phản hồi HTTP từ Google API.
- **Rủi ro và rollback:** Phụ thuộc vào việc máy vận hành có nạp API key thật hay không. Nếu chưa nạp key, toàn bộ bài test live giữ nguyên `pytest.skip` tường minh, kết nối giữ `enabled: false`.

### P18.06: Triển khai `OpenAICompatibleAdapter` và `OllamaLocalAdapter` đạt chuẩn `EngineContract`

- **Mục tiêu cụ thể:** Viết hai adapter mới dùng `httpx` theo giao thức chuẩn `EngineAdapter` trong [contract.py](../../engines/contract.py) gồm `OpenAICompatibleAdapter` cho OpenAI API hoặc các gateway tương thích OpenAI, và `OllamaLocalAdapter` cho mô hình chạy cục bộ tại `http://127.0.0.1:11434`.
- **Tệp mã nguồn liên quan:** Tạo mới `engines/providers/openai_compat.py` và `engines/providers/ollama.py`; cập nhật [engines/providers/__init__.py](../../engines/providers/__init__.py), [engines/registry.py](../../engines/registry.py), [api/bootstrap.py](../../api/bootstrap.py).
- **Thiết kế kỹ thuật:** Dùng `httpx.Client` bất đồng bộ hoặc stream SSE từ `/v1/chat/completions` cho OpenAI tương thích và `/api/chat` của Ollama. Mọi lỗi mạng, `401`, `429`, timeout đều ánh xạ chặt về `EngineErrorCode` chuẩn gồm `AUTH_ERROR`, `RATE_LIMITED`, `QUOTA_EXCEEDED`, `TIMED_OUT`, `PROVIDER_ERROR`. Bổ sung cờ kiểm tra nội bộ `redact_secrets` trước khi ghi log hoặc lưu DB. Với Ollama không dùng API key, trả `credential_status = "NOT_REQUIRED"` và đọc danh sách model khả dụng qua `/api/tags`.
- **Kiểm thử bắt buộc:** Bộ unit test giả lập `httpx.MockTransport` phủ đủ stream hoàn chỉnh, stream đứt đoạn giữa chừng, JSON hỏng, HTTP `401`/`429`/`503`, timeout kết nối và kiểm tra không lộ khóa xác thực trong thông báo lỗi; tích hợp với `EngineRegistry` kiểm tra `register_adapter`.
- **Tiêu chí nghiệm thu DoD:** Cả `openai_api` và `ollama_local` xuất hiện hợp lệ trong `GET /api/v1/engines/status` và vượt qua 100% bài kiểm thử hợp đồng `EngineContract`.
- **Rủi ro và rollback:** Khác biệt định dạng chunk SSE giữa các nhà cung cấp tương thích OpenAI. Gắn bộ parse phòng thủ bỏ qua chunk keep-alive rỗng và vẫn giữ mặc định `enabled: false` trên file cấu hình mẫu cho tới khi người dùng kích hoạt.

### P18.07: Bộ định tuyến theo độ phức tạp tác vụ và tự động failover khi hết quota

- **Mục tiêu cụ thể:** Nâng cấp lớp chọn engine để tự động chọn provider theo độ khó tác vụ và dự phòng chuyển sang kết nối kế tiếp khi kết nối chính gặp `QUOTA_EXCEEDED`, `RATE_LIMITED` hoặc `UNAVAILABLE`.
- **Tệp mã nguồn liên quan:** [engines/provider_manager.py](../../engines/provider_manager.py), [engines/connections.py](../../engines/connections.py), [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/runtime/error_policy.py](../../core/runtime/error_policy.py).
- **Thiết kế kỹ thuật:** Thêm bảng ánh xạ tuyến `TaskTierRoutingRule` gắn nhãn bước công việc thành `fast_cheap`, `balanced` hoặc `deep_reasoning`. Khi thực thi gặp mã lỗi thuộc nhóm cạn quota hoặc giới hạn tốc độ tạm thời, bộ điều phối áp dụng cooldown cho kết nối lỗi trong bộ nhớ hoặc bảng `engine_connections` và thử kết nối tiếp theo theo thứ tự `priority` tăng dần, ghi lại sự kiện chuyển tuyến vào `event_journal`. Ngăn chặn lặp vô hạn bằng giới hạn tối đa `2` lần failover trong cùng một bước và không failover nếu tác vụ đã ghi thay đổi ra file trước đó mà chưa dọn slot.
- **Kiểm thử bắt buộc:** Test xác nhận bước mức nhẹ ưu tiên model flash hoặc local trước bước suy luận sâu; test failover khi kết nối `priority=10` trả `QUOTA_EXCEEDED` tự chuyển sang kết nối `priority=20` thành công; test âm tính xác nhận nếu tất cả kết nối đều lỗi thì tác vụ dừng trung thực ở `FAILED` hoặc `PAUSED_WAITING_QUOTA`.
- **Tiêu chí nghiệm thu DoD:** Hoàn tất kịch bản diễn tập failover không mất trạng thái task và có sự kiện chuyển kết nối hiển thị rõ trên Task Timeline.
- **Rủi ro và rollback:** Chuyển từ model mạnh sang model yếu giữa đường có thể làm giảm chất lượng câu trả lời. Cho phép cấu hình `allow_tier_downgrade: false` ở mức từng bước đối với các bước QA hoặc kiểm toán bảo mật.

### P18.08: Bảng giá mô hình chuẩn và tách bạch `actual_cost_usd` với `estimated_cost_usd`

- **Mục tiêu cụ thể:** Cho phép tính tiền minh bạch cho các adapter API trực tiếp như OpenAI và Gemini khi trả đủ `input_tokens` và `output_tokens`, đồng thời bảo toàn tính trung thực `actual_cost_usd = null` cho CLI hoặc mô hình local.
- **Tệp mã nguồn liên quan:** [core/contracts/references.py](../../core/contracts/), [core/runtime/application_services.py](../../core/runtime/application_services.py), [storage/repositories/resources_repo.py](../../storage/repositories/resources_repo.py), [storage/db/migrations.py](../../storage/db/migrations.py).
- **Thiết kế kỹ thuật:** Tạo migration thêm cột `estimated_cost_usd REAL NULL` và `pricing_source TEXT NULL` vào bảng ledger tài nguyên để giữ nguyên ngữ nghĩa cột `actual_cost_usd`. Khi adapter trả hóa đơn chi phí thật từ API thì ghi `actual_cost_usd`; khi adapter chỉ trả token và có bảng giá tĩnh khớp `provider_id` + `model_id` trong file YAML cấu hình giá thì tính `estimated_cost_usd`; nếu dùng `antigravity_cli` theo quota tài khoản hoặc Ollama miễn phí thì giữ cả hai trường chi phí là `null` hoặc `0.0` cho local kèm nhãn rõ trên UI.
- **Kiểm thử bắt buộc:** Unit test kiểm tra làm tròn tiền chính xác theo triệu token, trường hợp model lạ không có trong bảng giá bắt buộc để `estimated_cost_usd = null`, và API `/api/v1/resources/usage` không trộn lẫn hai cột chi phí.
- **Tiêu chí nghiệm thu DoD:** Giao diện Mission Control phân tách hiển thị chi phí thực tế, chi phí ước tính và trạng thái `Chưa khả dụng` mà không vi phạm chuẩn trung thực telemetry.
- **Rủi ro và rollback:** Bảng giá nhà cung cấp thay đổi theo thời gian. Gắn ngày cập nhật hiệu lực vào YAML cấu hình giá và luôn ghi kèm `pricing_source` để kiểm toán.

---

## Mục 3: Phần 3 `P18.09`–`P18.11`: Tối ưu Token Tiêu thụ và Độ trễ Thực thi

Wave 5 cho thấy mỗi tác vụ 1 bước tiêu thụ `38,189` đến `41,642` tokens trong `85` đến `102` giây, và DAG 3 bước tốn `132,767` tokens trong `371,977 ms` kèm tới `18` mục trong `skills_invoked`. Phần 3 cắt mạnh chi phí ẩn này trước khi mở rộng quy mô chạy đa lượt.

### P18.09: Bộ chọn kỹ năng động theo ngữ cảnh bước với trần `top_k = 3`

- **Mục tiêu cụ thể:** Thay thế cơ chế nạp dàn trải toàn bộ danh sách skill khả dụng của vai trò và phòng ban bằng bộ lọc điểm tương đồng theo từ khóa, thẻ năng lực và công cụ của bước đang chạy, khống chế tối đa `3` kỹ năng được chiếu vào mỗi lượt.
- **Tệp mã nguồn liên quan:** [engines/antigravity/skill_bridge.py](../../engines/antigravity/skill_bridge.py), [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/departments/process.py](../../core/departments/process.py).
- **Thiết kế kỹ thuật:** Trong `AntigravitySkillBridge`, bổ sung phương thức `select_skills_for_step(role_id, step_title, step_description, capability_tags, max_skills=3)` chấm điểm danh sách `safe_skills` hiện có và chỉ copy hoặc liên kết đúng `<= 3` thư mục skill vào slot thực thi, đồng thời vẫn ưu tiên giữ các skill bắt buộc nếu prompt gọi trực tiếp qua cú pháp `/skill`. Ghi lại rõ hai tập `eligible_skills_count` và `injected_skills` để đo hiệu quả cắt giảm.
- **Kiểm thử bắt buộc:** Unit test trên vai trò có nhiều hơn 10 skill như `it` hoặc `qa` kiểm chứng kết quả chọn không vượt quá `3` skill, trừ trường hợp người dùng chỉ định tường minh nhiều hơn qua `/`; integration test xác nhận độ dài `skills_invoked` sau chạy khớp tập đã lọc.
- **Tiêu chí nghiệm thu DoD:** Giảm số mục `skills_invoked` trung bình từ `8`–`18` xuống còn `<= 3` cho mỗi bước chạy chuẩn mà không làm rớt tỷ lệ đạt QA.
- **Rủi ro và rollback:** Lọc sai có thể làm agent thiếu hướng dẫn cần thiết cho bước đặc thù. Cho phép đính kèm trường `pinned_skills` trên từng đề bài hoặc manifest vai trò để miễn lọc và giữ một biến cấu hình hoàn nguyên ngay về mức cũ.

### P18.10: Tinh gọn prompt hệ thống, áp dụng nạp tri thức theo lớp và kiểm soát độ dài ngữ cảnh

- **Mục tiêu cụ thể:** Giảm kích thước gói prompt gửi đi mỗi lượt bằng cách loại bỏ chỉ dẫn trùng lặp giữa khung master, phòng ban, manifest và tri thức Vault, thay bằng trích đoạn tóm tắt có giới hạn ký tự hoặc token.
- **Tệp mã nguồn liên quan:** [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/runtime/pipeline.py](../../core/runtime/pipeline.py), [core/learning/task_generator.py](../../core/learning/task_generator.py).
- **Thiết kế kỹ thuật:** Chuẩn hóa cấu trúc `PromptAssemblyBudget` đặt trần ký tự cho các khối tĩnh: hồ sơ vai trò tối đa `1,200` ký tự, tóm tắt Knowledge Vault tối đa `2` tài liệu gần nhất với `1,500` ký tự mỗi tài liệu thay vì nhồi toàn văn nhiều mục cũ, chỉ đính kèm tên và mục lục ngắn của skill thay vì toàn bộ file tham chiếu phụ trừ khi bước gọi trực tiếp. Loại bỏ câu lặp giữa `title`, `prompt` và `acceptance_criteria`.
- **Kiểm thử bắt buộc:** Unit test đo tổng số ký tự của prompt lắp ráp cho một bước mẫu phải thấp hơn ngưỡng cố định mới; kiểm thử xác nhận thông tin bảo mật, đường dẫn cho phép ghi và tiêu chí QA không bao giờ bị cắt xén khi vượt ngân sách.
- **Tiêu chí nghiệm thu DoD:** Tổng lượng token đầu vào ở tác vụ chuẩn giảm ít nhất `40%` so với mốc `38k`–`41k` của Wave 5.
- **Rủi ro và rollback:** Cắt bớt bối cảnh sâu có thể ảnh hưởng tới nhiệm vụ nghiên cứu học thuật dài. Tách cấu hình ngân sách riêng cho `academic_research` giữ giới hạn rộng hơn so với `standard`.

### P18.11: Tóm tắt bàn giao `handoff` có cấu trúc và đo đối chứng A/B token trên Wave 6

- **Mục tiêu cụ thể:** Chuẩn hóa payload truyền giữa các bước DAG để bước sau nhận bản tóm tắt có cấu trúc kèm mã đường dẫn và SHA-256 của artifact bước trước thay vì ghép nguyên văn toàn bộ nội dung tài liệu lớn vào prompt nối tiếp.
- **Tệp mã nguồn liên quan:** [storage/repositories/handoff_repo.py](../../storage/repositories/handoff_repo.py), [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/runtime/pipeline.py](../../core/runtime/pipeline.py).
- **Thiết kế kỹ thuật:** Bổ sung trường `compact_handoff_summary` tối đa `1,000` ký tự gồm 4 mục cố định là kết luận đạt được, danh sách đường dẫn artifact đầu ra, mã băm SHA-256 và danh sách điểm cần bước kế tiếp kiểm tra. Nếu bước kế tiếp chạy trong track `tool_grounded`, agent chủ động dùng `read_file` đọc phần cần thiết của artifact thay vì mang vác toàn bộ văn bản qua mọi bước.
- **Kiểm thử bắt buộc:** Test kiểm tra DAG 3 bước bảo toàn đủ đường dẫn đọc `allowed_read_paths` và SHA-256 tại bước 2 và bước 3; test chạy lại kịch bản chuẩn đối chứng token cho thấy mức tiêu thụ giảm rõ rệt từ mốc `132,767` tokens của `task_f4e1ef94e2094844`.
- **Tiêu chí nghiệm thu DoD:** Chạy lặp lại bài kiểm chứng DAG 3 bước đạt `VERIFIED_PASS` với tổng token giảm tối thiểu `45%` và thời gian hoàn thành dưới `200,000 ms`.
- **Rủi ro và rollback:** Bước sau dùng chế độ không được đọc file sẽ thiếu chi tiết nếu bản tóm tắt quá ngắn. Chỉ áp dụng tóm tắt nén cho artifact vượt quá `2,000` ký tự và cho phép cấu hình `full_inline` với tác vụ ngắn.

---

## Mục 4: Phần 4 `P18.12`–`P18.14`: Cô lập Thực thi Thực chiến bằng Docker Sandbox và Git Worktree

Tài liệu [sandbox/README.md](../../sandbox/README.md) và [sandbox/Dockerfile](../../sandbox/Dockerfile) đã tồn tại, nhưng bài kiểm tra [test_code_and_mcp_tools.py](../../tests/tools/test_code_and_mcp_tools.py) dòng `305` đang bị bỏ qua do Docker daemon trên máy trạm chưa bật (`DOCKER_EXIT=1`), còn việc tách nhánh sửa code song song giữa nhiều agent qua Git worktree vẫn chưa có lớp quản trị riêng.

### P18.12: Nghiệm thu chạy live `DockerSandboxRunner` kèm thông số siết chặt an toàn

- **Mục tiêu cụ thể:** Hoàn tất quy trình build image từ [Dockerfile](../../sandbox/Dockerfile), chạy thực thi lệnh kiểm thử Python bên trong container bị khóa mạng và khóa quyền hệ thống, mở khóa bài kiểm tra Docker đang bị skip.
- **Tệp mã nguồn liên quan:** [sandbox/Dockerfile](../../sandbox/Dockerfile), [sandbox/README.md](../../sandbox/README.md), [tools/code/code_tools.py](../../tools/code/code_tools.py), [tests/tools/test_code_and_mcp_tools.py](../../tests/tools/test_code_and_mcp_tools.py).
- **Thiết kế kỹ thuật:** Kiểm toán tham số chạy `docker run` của công cụ thực thi code bảo đảm luôn gắn đủ `--rm`, `--network=none`, `--read-only`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, giới hạn `--memory=512m`, `--cpus=1.0`, `--pids-limit=128`, chỉ mount vùng `workspace/{task_id}` ở chế độ đọc ghi cần thiết và vùng `/tmp` tạm giới hạn dung lượng. Bổ sung phát hiện rõ ràng khi Docker daemon tắt để chuyển về trạng thái báo `EXECUTION_BLOCKED` thay vì chạy chui ra shell thật nếu chính sách yêu cầu container.
- **Kiểm thử bắt buộc:** Unit test kiểm tra danh sách cờ `docker run` luôn chứa đủ cờ siết quyền và từ chối mount thư mục gốc dự án hoặc `.env`; bài test live tại dòng `305` của [test_code_and_mcp_tools.py](../../tests/tools/test_code_and_mcp_tools.py) phải chạy qua khi bật Docker Desktop.
- **Tiêu chí nghiệm thu DoD:** Build image thành công, thực thi lệnh Python đọc/ghi trong `workspace/{task_id}` sạch sẽ và thất bại đúng cách khi thử truy cập mạng hoặc ghi ra `/etc` trong container.
- **Rủi ro và rollback:** Người dùng không cài hoặc chưa bật Docker Desktop trên Windows. Giữ cấu hình chọn backend sandbox rõ ràng theo môi trường và cảnh báo sớm ngay trên `api/launcher.py doctor` khi tính năng sandbox container được bật.

### P18.13: Xây dựng `GitWorktreeManager` cô lập thư mục làm việc theo từng bước sửa code

- **Mục tiêu cụ thể:** Cho phép nhiều agent hoặc nhiều bước song song sửa mã nguồn trên cùng kho Git mà không xung đột file trên cây làm việc chính `main`, tự dọn dẹp các worktree mồ côi khi khôi phục sự cố.
- **Tệp mã nguồn liên quan:** Tạo mới `core/runtime/worktree_manager.py` hoặc module công cụ tại `tools/code/worktree.py`; tích hợp vào [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/runtime/process_reconciler.py](../../core/runtime/process_reconciler.py) và [engines/antigravity/sessions.py](../../engines/antigravity/sessions.py).
- **Thiết kế kỹ thuật:** Trước khi bước sửa code chạy, hệ thống tạo một nhánh tạm `ai-village/task-{task_id}-{step_id}` và gắn Git worktree vào `.runtime/worktrees/{task_id}/{step_id}` bên ngoài thư mục gốc. Adapter chạy với `cwd` trỏ đúng vào thư mục worktree này; bước kết thúc lưu kèm commit hash tạm, danh sách file thay đổi và diff thống kê vào artifact. Gắn hook dọn dẹp vào `process_reconciler.py` để gỡ bỏ worktree bị treo khi server khởi động lại sau crash và thêm quy tắc loại trừ `.runtime/worktrees/**` vào [api/release.py](../../api/release.py) nếu cần.
- **Kiểm thử bắt buộc:** Test tạo 2 worktree song song sửa cùng một file giả lập ở kho Git tạm, xác minh chúng không ghi đè lẫn nhau và không làm bẩn nhánh `main` của kho tạm; test recovery kiểm tra worktree mồ côi tự được gỡ sạch sau khi hủy task; test đường dẫn từ chối chạy trên repo có thay đổi chưa commit nếu cờ an toàn yêu cầu sạch.
- **Tiêu chí nghiệm thu DoD:** Chạy được 2 bước code song song từ một DAG trên cùng kho Git thử nghiệm mà không phát sinh race condition hay rác file.
- **Rủi ro và rollback:** Windows khóa file mở bên trong thư mục worktree làm `git worktree remove` lỗi. Thiết kế bộ dọn theo trình tự dừng tiến trình con trước, đợi giải phóng handle và ghi trạng thái cần dọn lại nếu vẫn bị hệ điều hành khóa.

### P18.14: Cổng kiểm tra `diff`, chạy `pytest` trong sandbox và phê duyệt trước khi hợp nhất

- **Mục tiêu cụ thể:** Tự động chạy kiểm tra `git diff --check`, bộ kiểm thử liên quan bên trong sandbox hoặc worktree, sinh báo cáo diff và dựng cổng phê duyệt `code.merge_worktree` trước khi áp dụng thay đổi về nhánh chính.
- **Tệp mã nguồn liên quan:** [api/routes_mission.py](../../api/routes_mission.py), [core/governance/approvals.py](../../core/governance/), [tools/code/code_tools.py](../../tools/code/code_tools.py), [ui/src/approvals/ApprovalCenterView.jsx](../../ui/src/approvals/ApprovalCenterView.jsx).
- **Thiết kế kỹ thuật:** Mọi worktree hoàn tất đều tự động phát hành một bản kiểm toán gồm phạm vi file chạm tới, số dòng thêm xóa, kết quả lệnh test sau chỉnh sửa cuối cùng và mã băm patch. Nếu patch chạm vào file bảo vệ như `.env`, `AGENTS.md` hoặc ngoài phạm vi cho phép thì chặn cứng ở mức chính sách. Chỉ sau khi nhận `APPROVED` cho hành động `code.merge_worktree`, hệ thống mới thực hiện apply patch hoặc cherry-pick có kiểm tra xung đột vào nhánh đích.
- **Kiểm thử bắt buộc:** Negative test xác nhận patch đụng vào file ngoài whitelist bị từ chối ở mức chính sách `GOVERNANCE_DENIED`; test chứng minh chưa có phê duyệt sẽ trả `409 APPROVAL_REQUIRED`; test e2e trên kho Git giả lập xác minh áp dụng patch thành công sau khi bấm duyệt.
- **Tiêu chí nghiệm thu DoD:** Có đầy đủ luồng sửa code trong worktree, chạy test độc lập, xem diff trên Mission Control và duyệt áp dụng an toàn.
- **Rủi ro và rollback:** Xung đột merge khi nhiều worktree chạm cùng đoạn code. Bắt buộc hợp nhất tuần tự và trả lỗi `409 CONFLICT` rõ ràng kèm bản patch thay vì tự ghi đè.

---

## Mục 5: Phần 5 `P18.15`–`P18.18`: Vá Hai Lỗi Kỹ thuật Nhỏ, Tìm kiếm Lai cho Vault, Kênh Ngoài và Sao lưu/Bảo mật

Phần này xử lý dứt điểm hai điểm kỹ thuật nhỏ đã chỉ ra trong mã nguồn hiện hành và nâng cấp các năng lực hạ tầng phục vụ vận hành liên tục.

### P18.15: Vá đồng bộ `timeout_seconds` ở CLI `--direct` và trạng thái `engines/status` khi khởi động

- **Mục tiêu cụ thể:** Xử lý triệt để hai lỗi nhỏ đã quan sát trong mã nguồn: thứ nhất là [learning_cli.py](../../api/learning_cli.py) dòng `583` và `597` vẫn gán cứng `timeout_seconds=120.0` cho nhánh `--direct collaborate` trong khi API HTTP dùng `240.0`; thứ hai là [application_services.py](../../core/runtime/application_services.py) dòng `1262` đến `1282` luôn trả `status: "CONFIGURED_NOT_CHECKED"` và `adapter_id: null` ở `GET /api/v1/engines/status` ngay cả khi launcher đã kiểm tra xong lúc khởi động.
- **Tệp mã nguồn liên quan:** [api/learning_cli.py](../../api/learning_cli.py), [core/runtime/application_services.py](../../core/runtime/application_services.py), [api/app.py](../../api/app.py), [engines/provider_manager.py](../../engines/provider_manager.py), [tests/api/test_p12_01_read_models_and_commands.py](../../tests/api/test_p12_01_read_models_and_commands.py).
- **Thiết kế kỹ thuật:** Với `learning_cli.py`, bổ sung tham số `--timeout` mặc định `240.0` cho lệnh `collaborate` và đọc `agent_limit` giống logic tại `api/routes_learning.py` dòng `688`–`689` để không bị cắt ngang ở mốc `120s`. Với `application_services.py`, sửa lỗi lấy `adapter_id` cho kết nối chưa probe bằng cách tra từ `ProviderManagementService` hoặc registry ngay lúc dựng `EngineStatusItemDTO` để không bị `null` khi adapter đã đăng ký, đồng thời chạy một luồng nền bất đồng bộ `warm_probe_enabled_connections()` trong `lifespan` của [api/app.py](../../api/app.py) ngay sau startup mà không làm chậm quá trình mở cổng HTTP.
- **Kiểm thử bắt buộc:** Unit test kiểm tra `collaborate --direct` truyền `timeout_seconds` tôn trọng cấu hình `240.0` hoặc cờ CLI thay vì `120.0`; API test kiểm tra `GET /api/v1/engines/status` trả đúng `adapter_id = "antigravity_cli"` trước probe và cập nhật `VERIFIED_AVAILABLE` ngay sau khi hoàn tất warm probe mà không chặn startup.
- **Tiêu chí nghiệm thu DoD:** Gọi `GET /api/v1/engines/status` trên server mới khởi động không còn thấy `adapter_id: null` hay `CONFIGURED_NOT_CHECKED` kéo dài đối với `default_antigravity`; `collaborate --direct` dùng chuẩn trần `240s`.
- **Rủi ro và rollback:** Warm probe khi startup gặp `agy.exe` chậm hoặc treo. Đặt timeout riêng `8s` trong thread nền và bắt mọi ngoại lệ để tuyệt đối không làm sập tiến trình khởi động FastAPI.

### P18.16: Nâng cấp tìm kiếm Knowledge Vault lên SQLite FTS5 BM25 và hybrid semantic tùy chọn

- **Mục tiêu cụ thể:** Thay thế chế độ `metadata_keyword` hiện tại ở [storage/knowledge/models.py](../../storage/knowledge/models.py) dòng `205` và [storage/knowledge/vault.py](../../storage/knowledge/vault.py) dòng `438` bằng tìm kiếm toàn văn SQLite FTS5 có xếp hạng BM25 làm lớp chuẩn không cần Internet, kèm lớp mở rộng vector embedding cục bộ tùy chọn qua Reciprocal Rank Fusion.
- **Tệp mã nguồn liên quan:** [storage/db/migrations.py](../../storage/db/migrations.py), [storage/knowledge/models.py](../../storage/knowledge/models.py), [storage/knowledge/vault.py](../../storage/knowledge/vault.py), [tests/storage/](../../tests/storage/).
- **Thiết kế kỹ thuật:** Thêm migration `0026` tạo bảng ảo `knowledge_fts USING fts5(knowledge_id UNINDEXED, title, tags, content_markdown, department, category)` cùng trigger đồng bộ tự động sau `INSERT`, `UPDATE`, `DELETE` trên bảng tri thức và câu lệnh backfill một lần khi chạy nâng cấp schema. Mở rộng `KnowledgeSearchResult.search_mode` thành `Literal["metadata_keyword", "fts5_bm25", "hybrid_fts5_vector"]`. Nếu cấu hình bật vector cục bộ thông qua Ollama embeddings hoặc mô hình nhúng cài sẵn thì tính thêm điểm cosine và gộp RRF; nếu thiếu engine vector thì tự động chạy `fts5_bm25` và đặt trung thực `semantic_search_enabled = False`.
- **Kiểm thử bắt buộc:** Test migration nâng cấp từ DB `v24` có sẵn `77` bản ghi sang bảng FTS5 mà không mất dữ liệu; test truy vấn tiếng Việt có dấu, không dấu và cụm từ nhiều từ đạt thứ hạng cao hơn so với tài liệu nhiễu; negative test giả lập engine embedding tắt hoặc không kết nối được vẫn tìm kiếm mượt mà bằng `fts5_bm25`.
- **Tiêu chí nghiệm thu DoD:** Truy vấn `GET /api/v1/learning/knowledge?query=...` trả kết quả xếp hạng BM25 trong dưới `30 ms` trên tập dữ liệu giả lập `2,000` tài liệu.
- **Rủi ro và rollback:** Cú pháp truy vấn người dùng gõ ký tự đặc biệt như dấu ngoặc kép hay dấu `*` dễ gây lỗi cú pháp FTS5. Luôn làm sạch và trích dẫn từng token truy vấn trước khi chuyển sang `MATCH`, kèm fallback về `LIKE` an toàn nếu chuỗi truy vấn đặc biệt rỗng.

### P18.17: Bộ tiếp nhận webhook và bot kênh ngoài tối giản kèm xác thực phê duyệt từ xa

- **Mục tiêu cụ thể:** Cho phép giao việc, nhận tóm tắt hoàn tất và xử lý duyệt hoặc từ chối tác vụ từ xa thông qua webhook chuẩn hóa và adapter nhẹ cho Telegram hoặc Slack hoặc GitHub Issue.
- **Tệp mã nguồn liên quan:** Tạo mới `api/channels/` gồm `models.py`, `inbound.py`, `outbound.py` và router `api/routes_channels.py`; tích hợp vào [api/app.py](../../api/app.py) và [api/auth.py](../../api/auth.py).
- **Thiết kế kỹ thuật:** Mọi kênh ngoài đi qua một tầng chuẩn hóa duy nhất `InboundChannelEvent` kiểm tra chữ ký HMAC hoặc secret token theo từng kênh trước khi chuyển sang `ApplicationCommandService.submit_task()` hoặc `decide_approval()`. Giới hạn danh sách `allowed_sender_ids` khai báo qua `.env` để người lạ không thể gửi lệnh điều khiển AI Village. Các thông báo hoàn thành, lỗi hoặc yêu cầu duyệt được phát đi qua hàng đợi bất đồng bộ nhẹ đọc từ sự kiện nội bộ, tuyệt đối không làm nghẽn vòng điều phối chính.
- **Kiểm thử bắt buộc:** Test bảo mật từ chối HTTP `401`/`403` khi sai chữ ký HMAC, sai token hoặc `sender_id` không nằm trong whitelist; test chống gửi trùng idempotency key khi webhook retry; test giả lập nút duyệt approval từ xa không cho phép phê duyệt chéo quyền.
- **Tiêu chí nghiệm thu DoD:** Mô phỏng trọn luồng gửi lệnh tạo task qua endpoint inbound nhận task ID và phát thông báo hoàn tất ra mock webhook đích thành công.
- **Rủi ro và rollback:** Lộ cổng webhook ra Internet làm tăng bề mặt tấn công. Mặc định tắt toàn bộ kênh ngoài nếu thiếu token và whitelist rõ ràng, khuyến cáo đặt sau reverse proxy TLS khi mở ngoài `127.0.0.1`.

### P18.18: Tự động sao lưu SQLite nóng, quay vòng nhật ký sự kiện và siết xác thực mạng LAN

- **Mục tiêu cụ thể:** Tự động hóa sao lưu cơ sở dữ liệu `.runtime/ai_village.db` không gián đoạn ghi WAL, cắt gọn sự kiện cũ có kiểm soát tránh phình DB, và hoàn thiện chế độ bảo vệ `AI_VILLAGE_API_TOKEN` cho giao diện khi mở truy cập trong mạng nội bộ.
- **Tệp mã nguồn liên quan:** [storage/db/connection.py](../../storage/db/connection.py), [storage/repositories/cleanup_repo.py](../../storage/repositories/cleanup_repo.py), [api/app.py](../../api/app.py), [api/auth.py](../../api/auth.py), [api/launcher.py](../../api/launcher.py), [ui/src/lib/apiClient.js](../../ui/src/lib/apiClient.js), [ui/src/lib/realtimeClient.js](../../ui/src/lib/realtimeClient.js).
- **Thiết kế kỹ thuật:**
  - Dùng hàm chuẩn `sqlite3.Connection.backup()` tích hợp sẵn của Python để sao lưu định kỳ ra `.runtime/backups/ai_village_YYYYMMDD_HHMMSS.db` mỗi ngày một lần hoặc theo lệnh CLI `python -m api.launcher backup`, giữ tối đa `7` bản gần nhất và chạy `PRAGMA integrity_check` trên bản sao trước khi xoay vòng xóa bản cũ.
  - Thêm chính sách lưu giữ cho `event_journal` và `run_logs` vượt quá ngưỡng tuổi cấu hình như `30` ngày sau khi xuất tệp nén lưu trữ ở `.runtime/archives/`, bảo đảm không xóa dữ liệu đang gắn với task chưa đóng hoặc kinh nghiệm chưa trích xuất.
  - Kiểm tra lại đường truyền token trên [apiClient.js](../../ui/src/lib/apiClient.js) và luồng SSE [realtimeClient.js](../../ui/src/lib/realtimeClient.js) khi `AI_VILLAGE_API_TOKEN` được bật trong `.env`, đồng thời ép [launcher.py](../../api/launcher.py) cảnh báo hoặc chặn bind `--host 0.0.0.0` nếu `AI_VILLAGE_API_TOKEN` còn rỗng.
- **Kiểm thử bắt buộc:** Test sao lưu nóng trong khi có luồng khác ghi song song vào SQLite xác nhận bản backup vượt qua `PRAGMA integrity_check`; test giữ lại bảo vệ dữ liệu đang chạy khi dọn log cũ; test bảo mật xác nhận launcher từ chối bind `0.0.0.0` khi thiếu token trừ phi gắn cờ ghi đè tường minh; test API trả `401` khi thiếu Bearer token đúng quy định.
- **Tiêu chí nghiệm thu DoD:** Chạy được quy trình backup và restore thử nghiệm trên bản copy DB sạch, giao diện vẫn đăng nhập mượt mà khi bật `AI_VILLAGE_API_TOKEN`.
- **Rủi ro và rollback:** Đĩa cứng đầy do lưu nhiều bản backup. Giới hạn số bản xoay vòng `keep = 7` và kiểm tra dung lượng đĩa tối thiểu trước khi ghi bản mới.

---

## Mục 6: Lộ trình Triển khai Đề xuất theo `4` Batch

Thứ tự dưới đây được sắp xếp để nhận lợi ích ngay lập tức: dọn lỗi nền tảng và giảm phân nửa lượng token trước khi cho hệ thống chạy các chiến dịch đa lượt hoặc nhiều provider, giảm mạnh rủi ro cạn quota giữa chừng. Thời lượng dưới đây chỉ mang tính **ước tính sơ bộ** cho một kỹ sư thực hiện tuần tự kèm viết đầy đủ kiểm thử:

### Batch A: Vá nhanh, Cắt giảm Token và Nâng chuẩn Vault: Mục tiêu hoàn thành nhanh

- **Bao gồm:** `P18.15` vá CLI và engine status, `P18.09` lọc `<= 3` skill động, `P18.10` tinh gọn prompt, `P18.11` nén handoff, và `P18.16` nâng cấp FTS5 BM25.
- **Ước tính thời lượng:** khoảng `3` đến `4` ngày làm việc.
- **Lý do đi trước:** Hiệu quả trực tiếp nhất là cắt mạnh token và độ trễ của mọi tác vụ sau đó, đồng thời sửa ngay hai lỗi trải nghiệm trong CLI và màn hình Engines. Không đòi hỏi cài đặt Docker hay API key ngoài.
- **Điểm kiểm tra dừng Batch:** Token trung bình mỗi tác vụ chuẩn hạ xuống dưới `20,000` tokens qua bài chạy đo thực tế; toàn bộ bộ pytest hiện có và mới đều xanh.

### Batch B: Đa Provider Live, Failover và Đo Chi phí: Mở khóa nguồn thực thi ngoài `agy`

- **Bao gồm:** `P18.05` nghiệm thu Gemini hai kết nối, `P18.06` OpenAI tương thích và Ollama local, `P18.07` định tuyến theo tầng và failover quota, `P18.08` tách biệt `actual_cost_usd` và `estimated_cost_usd`.
- **Ước tính thời lượng:** khoảng `4` đến `5` ngày làm việc.
- **Lý do xếp thứ hai:** Giải phóng hoàn toàn điểm nghẽn `max_concurrent_agy = 2` và quota chung của Antigravity, tạo đường dự phòng tự động trước khi chạy các đợt benchmark lớn ở Batch D.
- **Điểm kiểm tra dừng Batch:** Thử nghiệm failover mô phỏng hoặc live hoàn tất sạch sẽ; Ollama local hoặc Gemini API chạy trọn 1 tác vụ kiểm chứng QA qua hợp đồng `EngineAdapter`.

### Batch C: Cô lập Sandbox, Git Worktree, Sao lưu và Bảo mật: Chuẩn bị môi trường chạy nặng

- **Bao gồm:** `P18.12` nghiệm thu Docker sandbox, `P18.13` `GitWorktreeManager`, `P18.14` cổng diff và duyệt merge, `P18.18` backup nóng SQLite và bảo mật token LAN.
- **Ước tính thời lượng:** khoảng `4` đến `6` ngày làm việc.
- **Lý do xếp thứ ba:** Bảo đảm khi cho agent dùng công cụ thật ở Batch D để đọc ghi sửa mã nguồn hoặc chạy kiểm thử nặng, mọi thay đổi đều nằm gọn trong container khóa mạng và worktree tách biệt.
- **Điểm kiểm tra dừng Batch:** Chạy 2 bước sửa code song song trong 2 worktree khác nhau mà cây chính vẫn sạch; bản backup DB nóng qua kiểm tra toàn vẹn; test Docker live xanh khi Docker Desktop bật.

### Batch D: Hoàn thiện `29/29`, Benchmark Thật Dùng Tool và Kênh Ngoài: Đóng gói Gate J

- **Bao gồm:** `P18.01` hoàn thiện `it_reliability_recovery`, `P18.02` chế độ `tool_grounded`, `P18.03` benchmark A/B cho `5` kỹ năng `CANDIDATE`, `P18.04` tiêu chí `MASTERED` mới, và `P18.17` webhook/bot kênh ngoài tùy chọn.
- **Ước tính thời lượng:** khoảng `4` đến `5` ngày làm việc.
- **Lý do xếp cuối:** Lúc này đã có chi phí token nhẹ từ Batch A, đa provider dự phòng từ Batch B và sandbox an toàn từ Batch C nên việc chạy benchmark đa lượt dùng công cụ thật diễn ra ổn định và ít tốn kém nhất.
- **Điểm kiểm tra dừng Batch:** Hệ thống đạt `29/29` năng lực, có hồ sơ A/B cho các gói `CANDIDATE` để người vận hành bấm duyệt, toàn bộ kiểm thử đạt tiêu chuẩn Gate J.

---

## Mục 7: Cổng Nghiệm thu Gate J, Lệnh Kiểm chứng và Phạm vi Chủ động Không Làm

### 7.1 Danh sách kiểm tra Cổng nghiệm thu Gate J

- [ ] Toàn bộ bộ kiểm thử offline qua `pytest` đạt `0` thất bại, giữ nguyên quy tắc AST thuần của thư mục `core/` và cân bằng rào mã Markdown.
- [ ] Ma trận năng lực đạt `29/29` ở trạng thái `VERIFIED` hoặc `MASTERED`, trong đó tối thiểu `15/29` đạt `MASTERED` với bằng chứng chạy qua chế độ `tool_grounded` dùng công cụ thật.
- [ ] Mức tiêu thụ token trung bình trên tác vụ chuẩn và DAG 3 bước giảm ít nhất `40%` đến `50%` so với mức đo Wave 5 với tối đa `3` skill nạp mỗi bước.
- [ ] Có ít nhất `1` adapter API ngoài hoặc local như Gemini API, OpenAI tương thích hoặc Ollama đạt kiểm chứng live hoặc contract + diễn tập failover hoàn chỉnh; `actual_cost_usd` và `estimated_cost_usd` tách biệt trung thực.
- [ ] Docker sandbox chạy thành công kịch bản khóa mạng trên môi trường bật Docker và `GitWorktreeManager` cô lập được nhiều bước sửa code song song kèm cổng phê duyệt trước khi hợp nhất.
- [ ] Knowledge Vault hỗ trợ `fts5_bm25`, `learning_cli` đồng bộ trần `240s`, `engines/status` trả đủ `adapter_id`, và cơ chế backup nóng `.runtime/ai_village.db` xác minh toàn vẹn tự động.
- [ ] Gói phát hành từ `api.release` trên commit sạch trả về `verified: true` và không chứa bất kỳ khóa bí mật hay tệp `.env`, `.runtime` nào.

### 7.2 Bộ lệnh kiểm chứng chuẩn trên Windows PowerShell 5.1

```powershell
# 1. Kiem tra tinh sạch ma nguon va cu phap co ban
git status -s; git diff --check
python -m compileall -q core engines tools api storage skills

# 2. Chay bo kiem thu offline va chuan du an
python -m pytest -q -rs --tb=short

# 3. Kiem tra launcher doctor va sao luu nong SQLite
python -m api.launcher --port 8017 --check-only --json
python -m api.launcher backup --check-only

# 4. Build giao dien va kiem tra khong canh bao dong goi
npm --prefix ui run build

# 5. Chay kiem thu live (chi bat khi da cau hinh CLI/API key va Docker neu test sandbox)
$env:AI_VILLAGE_RUN_LIVE = '1'
python -m pytest tests/integration/test_antigravity_handshake_live.py tests/integration/test_engine_provider_contract_live.py tests/tools/test_code_and_mcp_tools.py -v
```

### 7.3 Phạm vi chủ động KHÔNG làm để tránh phình hệ thống

1. **Không di chuyển sang PostgreSQL, Redis hay Kubernetes:** Hệ thống định hướng chạy cục bộ gọn nhẹ một lệnh cho người dùng cá nhân hoặc nhóm nhỏ; SQLite WAL cùng FTS5 và bảng backup tự động đã dư sức xử lý hàng chục nghìn tác vụ nếu làm đúng chỉ mục và dọn log định kỳ.
2. **Không mở rộng giao diện 3D thành game nặng nhiều asset:** Chỉ bổ sung hiển thị tối giản cho trạng thái provider mới, diff merge worktree và báo cáo benchmark kỹ năng trên bảng 2D; giữ 3D làm bản đồ phản chiếu nhẹ.
3. **Không xóa bỏ quyền phê duyệt thủ công ở `CANDIDATE` skill hoặc merge code:** Tự động hóa chỉ dừng ở mức chạy benchmark, chấm điểm và kiểm tra diff thay con người; quyết định kích hoạt kỹ năng lâu dài và hợp nhất mã nguồn vẫn thuộc quyền người vận hành.

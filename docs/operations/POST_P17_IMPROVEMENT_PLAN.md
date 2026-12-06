# Kế hoạch Cải tiến và Hoàn thiện Hệ thống Sau Phase 17

Tài liệu này cập nhật lộ trình triển khai 5 nhóm cải tiến cho AI Village sau khi hoàn tất `133/133` hạng mục đến Phase 17, nâng cấp timeout chuẩn `600s` tại commit `b60159c`, hoàn thành nâng cấp Catalog 10 Provider kèm lưu khóa BYOK vào `.env` tại commit `255dd24`, và đồng bộ với trạng thái thực tế của hệ thống chuẩn bị cho cổng nghiệm thu Gate J.

---

## Mục 0: Bối cảnh, Hiện trạng Baseline và Nguyên tắc Bất biến

### 0.1 Ảnh chụp hiện trạng hệ thống làm mốc đối chiếu

Số liệu dưới đây được ghi nhận trực tiếp trên mã nguồn sau commit `255dd24` phiên bản `v0.17.0` và cơ sở dữ liệu `.runtime/ai_village.db`:

| Thành phần đo lường | Giá trị hiện tại | Trạng thái và ghi chú |
|---|---|---|
| Trạng thái lộ trình | `133/133` hạng mục từ Phase 0 đến Phase 17 | `Gate cuối: PASS` |
| Kiểm thử offline `pytest -q` | `483 passed, 54 skipped` | `54` ca live, `crewai` và Docker bỏ qua theo môi trường |
| Cơ sở dữ liệu SQLite | Schema `v25`, `85` bảng tại `.runtime/ai_village.db` | Đã áp dụng [0025_connection_enabled_models.sql](../../storage/db/migrations/0025_connection_enabled_models.sql), `integrity_check: ok` |
| Tác vụ toàn hệ thống | `74` tác vụ trong bảng `tasks` | `47 COMPLETED`, `20 FAILED`, `7 CANCELLED` |
| Kinh nghiệm và Tri thức | `68` mục `learning_experiences`, `78` mục `knowledge_entries` | `search_mode: metadata_keyword`, `semantic_search_enabled: False` |
| Tiêu thụ và Chi phí | `3,469,238` tokens trong `resource_ledger_entries` | `actual_cost_usd: null` khi provider không trả đơn giá |
| Ma trận `29` năng lực | `6 MASTERED`, `22 VERIFIED`, `0 IN_PROGRESS`, `1 MISSING_SKILL` | Khoảng trống cuối là `it_reliability_recovery` mức L4 |
| Kho kỹ năng | `20` gói trong `skill_packages` | `15 APPROVED`, `5 CANDIDATE` chờ duyệt; `skill_benchmarks` có `15` bản ghi |
| Engine Adapter đã đăng ký | `10` adapter tại [bootstrap.py](../../api/bootstrap.py) | `antigravity_cli` live kèm `9` HTTP adapter trong [http_adapters.py](../../engines/providers/http_adapters.py) |
| Catalog & BYOK | `10` provider trong [catalog.py](../../engines/catalog.py) | Có tick chọn `enabled_models`, live `/models`, lưu khóa vào `.env` cục bộ |
| Giới hạn thời gian bước | Mặc định `600s`, trần `3600s` | Đã đồng bộ từ commit `b60159c` trên toàn bộ `23/23` agent |
| Môi trường Docker cục bộ | `docker info` thoát mã `1` | Docker Desktop chưa bật trên máy trạm |

Mốc đo lịch sử từ Wave 5 tại commit `2a7d0fe` vẫn giữ làm tham chiếu hiệu năng cho `38,189` đến `41,642` tokens mỗi tác vụ đơn bước và `132,767` tokens mỗi DAG 3 bước. Năm gói kỹ năng `CANDIDATE` đang chờ duyệt gồm `skill_complex_conflict_resolution@1.0.0`, `skill_it_python_pytest_authoring@1.0.0`, `skill_service_docx_report_delivery@1.0.0`, `skill_it_network_config_review@1.0.0` và `skill_it_sqlite_schema_query@1.0.0`.

#### Bảng đánh số Migration SQLite tiếp nối từ `v25`

| Phiên bản | Tệp migration dự kiến | Gói công việc | Trạng thái |
|---|---|---|---|
| `0025` | `0025_connection_enabled_models.sql` | Đã triển khai ở `255dd24` | Đã áp dụng, thêm cột `enabled_models_json` vào `connections` |
| `0026` | `0026_knowledge_vault_fts5.sql` | `P18.16` Batch A | Dự kiến tạo `knowledge_fts`, trigger trên `knowledge_entries` và backfill `78` bản ghi |
| `0027` | `0027_learning_tool_grounded_mode.sql` | `P18.02` Batch D | Dự kiến thêm `execution_evidence_mode` cho kinh nghiệm và campaign |
| Không cần | Không tạo migration cho `P18.08` | `P18.08` Batch B | Bảng `resource_ledger_entries` đã có sẵn `estimated_cost_usd` và `cost_source` từ migration `0019` |

### 0.2 Nguyên tắc bất biến trong suốt quá trình cải tiến

1. **Giữ thuần tầng điều phối:** Thư mục `core/` tuyệt đối không nhập `sqlite3`, `storage`, `api`, `ui`, `fastapi`, `uvicorn` hay SDK nhà cung cấp. Mọi giao tiếp dữ liệu đi qua interface trừu tượng và Pydantic v2.
2. **Fail-closed và không bịa đặt số liệu:** Không giả lập chi phí USD khi provider không trả về. Khi tính ước lượng từ bảng giá cấu hình, hệ thống tách riêng hai cột `actual_cost_usd` và `estimated_cost_usd`, tuyệt đối không ghi đè lẫn nhau.
3. **Bảo vệ ranh giới phê duyệt con người:** Tuân thủ chính sách `HUMAN-APPROVAL-001`. Không tự động chuyển kỹ năng từ `CANDIDATE` sang `APPROVED`, không tự hợp nhất nhánh worktree vào `main` và không tắt sandbox khi chưa có phê duyệt tường minh.
4. **Bảo vệ bí mật cấu hình:** Mọi API key lưu cục bộ trong `.env` và truy cập qua `credential_ref`, không ghi vào Git, không lưu vào SQLite, không trả ra HTTP hoặc SSE và không đóng gói vào file release zip.

### 0.3 Sơ đồ phụ thuộc giữa các phần công việc

```mermaid
flowchart LR
    P5_BUG["P18.15: Vá CLI --timeout và Engine Status"] --> P3["Phần 3: P18.09 - P18.11 Giảm Token và Độ trễ"]
    P3 --> P2["Phần 2: P18.05 - P18.08 Streaming, Failover và Bảng giá"]
    P5_FTS["P18.16: FTS5 Knowledge Vault 0026"] --> P4["Phần 4: P18.12 - P18.14 Sandbox, Worktree và Self-Healing"]
    P5_OPS["P18.18: Backup nóng SQLite và Bảo mật LAN/SSE"] --> P4
    P4 --> P1["Phần 1: P18.01 - P18.04 Huấn luyện Đa lượt Tool Thật"]
    P2 --> P1
    P1 --> GATEJ["Cổng nghiệm thu Gate J"]
    GATEJ -.-> P18_17["Tùy chọn hậu Gate J: P18.17 Webhook và Bot kênh ngoài"]
```

### 0.4 Ma trận mục tiêu đo lường

Bảng dưới đây tách biệt rõ số liệu đã đo thực tế và chỉ tiêu mục tiêu cho Phase 18:

| Chỉ số | Mốc baseline hiện tại | Mục tiêu thiết kế sau Phase 18 | Ghi chú kiểm chứng |
|---|---|---|---|
| Năng lực `VERIFIED` hoặc `MASTERED` | `28/29` | `29/29` và ít nhất `15/29` đạt `MASTERED` | Bắt buộc qua thực thi có công cụ thật |
| Token trung bình mỗi tác vụ đơn bước | `38,189` đến `41,642` tokens | Dưới `18,000` tokens, giảm tối thiểu `50%` | Đo A/B cùng đề bài trên Antigravity CLI |
| Token trung bình DAG 3 bước | `132,767` tokens | Dưới `65,000` tokens | Nhờ lọc skill động và nén handoff |
| Số skill nạp mỗi bước thực thi | Tối đa `18` mục trong `skills_invoked` | Giới hạn cứng `<= 3` skill mỗi bước | Áp dụng chung cho CLI và mọi HTTP adapter |
| Độ trễ tác vụ đơn bước | `84,660 ms` đến `101,830 ms` | Dưới `55,000 ms` với tác vụ chuẩn | Đánh giá trên tập benchmark chuẩn |
| Hệ sinh thái Adapter và Live Execution | `10` adapter đã đăng ký; mới live `antigravity_cli` | Offline CI: `100%` hợp đồng + diễn tập failover; Live theo môi trường: tối thiểu `1` adapter API/local chạy thật khi có key hoặc Ollama, hướng tới `>= 3` nguồn chạy song song | Thống nhất giữa Mục 0.4 và Gate J Mục 7.1 |
| Cô lập sửa code song song | `1` slot workspace chia theo run | Git worktree riêng theo step + Docker `--network=none` + cổng duyệt merge + auto-rollback | Dọn sạch worktree mồ côi khi khởi động |
| Tìm kiếm Knowledge Vault | `metadata_keyword`, `semantic: False` | Hỗ trợ FTS5 BM25 và hybrid semantic tùy chọn | Tự hạ cấp về `fts5_bm25` nếu thiếu vector |

---

## Mục 1: Phần 1 `P18.01`–`P18.04`: Huấn luyện Đa lượt Dùng Công cụ Thật và Hoàn thiện Ma trận `29/29`

Hiện tại phần lớn tác vụ trong [task_generator.py](../../core/learning/task_generator.py) tại các dòng `21`, `306`, `324`, `341`, `366`, `383`, `400`, `425`, `442` và `459` đều chèn chỉ thị cấm agent gọi `read_file`, `search_web` hay `run_command` để hoàn tất trong một lượt, còn manifest [it_artifact_worker/agent.yaml](../../agents/roles/it_artifact_worker/agent.yaml) vẫn giữ rỗng `tools.allowed: []` cho ngữ cảnh mặc định. Phần 1 giải quyết dứt điểm khoảng trống giữa kiểm chứng một lượt và năng lực thực chiến.

### P18.01: Mở khóa và hoàn thiện năng lực cuối `it_reliability_recovery` đạt `29/29`

- **Mục tiêu cụ thể:** Thực thi đào tạo bài bản cho năng lực mức L4 cuối cùng `it_reliability_recovery` về cơ chế idempotency key, SQLite WAL checkpoint và phục hồi sự cố dựa trên điều kiện tiên quyết `it_sqlite_schema_query` vừa đạt ở Wave 5, đưa ma trận lên `29/29` đạt chuẩn.
- **Tệp mã nguồn liên quan:** [core/learning/capabilities.py](../../core/learning/capabilities.py), [core/learning/task_generator.py](../../core/learning/task_generator.py), [api/learning_cli.py](../../api/learning_cli.py).
- **Thiết kế kỹ thuật:** Bổ sung khuôn mẫu bài tập riêng cho `it_reliability_recovery` yêu cầu thiết kế bảng `idempotency_keys`, xử lý xung đột `SQLITE_CONSTRAINT` và kiểm tra kịch bản crash recovery ở trạng thái `PROCESSING`. Kết nối trực tiếp tài liệu `knw_f31a055013054071` đã nạp từ Wave 5. Không thay đổi schema SQLite `v25`.
- **Kiểm thử bắt buộc:** Unit test xác nhận `CapabilityRegistryService.select_training_targets()` ưu tiên chọn `it_reliability_recovery` khi `it_sqlite_schema_query` đã đạt `VERIFIED`, cùng kịch bản thất bại nếu thiếu tri thức tham chiếu hoặc vượt ngưỡng `timeout_seconds` mặc định `600s`. Chạy chiến dịch Wave 6 thực tế qua `--api-url http://127.0.0.1:8000`.
- **Tiêu chí nghiệm thu DoD:** API `GET /api/v1/learning/capabilities` ghi nhận `0 MISSING_SKILL`, `0 IN_PROGRESS` và toàn bộ `29/29` năng lực đạt `VERIFIED` hoặc `MASTERED`.
- **Rủi ro và rollback:** Tác vụ sinh code SQLite dài tốn thời gian nếu gọi ngoài nhiều lượt. Giới hạn phạm vi bài luyện Wave 6 xuống tối đa `2` tác vụ tập trung theo mặc định `600s` trước khi chuyển sang track đa lượt ở `P18.02`.

### P18.02: Bổ sung chế độ huấn luyện `tool_grounded` cho phép gọi công cụ thật đa lượt

- **Mục tiêu cụ thể:** Thêm nhánh `--track tool_grounded` song song với `standard` và `academic_research` để agent buộc phải dùng `read_file`, truy vấn SQLite, chạy `pytest` trong sandbox và tạo artifact được kiểm chứng từ lệnh chạy thật.
- **Tệp mã nguồn liên quan:** [core/learning/models.py](../../core/learning/models.py), [core/learning/task_generator.py](../../core/learning/task_generator.py), [core/learning/campaigns.py](../../core/learning/campaigns.py), [api/learning_cli.py](../../api/learning_cli.py), [api/routes_learning.py](../../api/routes_learning.py).
- **Thiết kế kỹ thuật:** Mở rộng enum `CampaignTrack` thêm giá trị `"tool_grounded"`. Khối `tool_grounded` loại bỏ câu lệnh cấm gọi tool tại dòng `21` của [task_generator.py](../../core/learning/task_generator.py), thay bằng hợp đồng cấp quyền tối thiểu theo từng bước cho `tools.files.read`, `tools.files.write` và `tools.code.run_sandbox` trong workspace cô lập. Bổ sung trường `execution_evidence_mode: Literal["single_turn_synthesis", "tool_grounded"]` vào `LearningExperienceRecord` và `CampaignTaskItem`, nâng schema lên migration `0027` bằng cột mới có giá trị mặc định an toàn.
- **Kiểm thử bắt buộc:** Unit test kiểm tra prompt sinh ra cho track `tool_grounded` không chứa chuỗi cấm gọi tool; negative test kiểm tra từ chối chạy khi yêu cầu đường dẫn ngoài `workspace/{task_id}` và khi thiếu công cụ bắt buộc `tools.code.run_sandbox`; integration test kiểm tra bản ghi kinh nghiệm ghi đúng `tools_used` không rỗng.
- **Tiêu chí nghiệm thu DoD:** Chạy thử ít nhất `3` tác vụ `tool_grounded` live thành công trên `it_sqlite_schema_query`, `it_debugging_root_cause` và `it_python_pytest_authoring` với bằng chứng log chạy `pytest` thật lưu kèm SHA-256 trong artifact.
- **Rủi ro và rollback:** Thời gian chạy đa lượt tăng mạnh và tiêu hao quota nhanh hơn. Áp đặt ngân sách `max_tool_calls <= 8`, dùng mặc định `timeout_seconds = 600.0` với trần `3600.0`, và chỉ kích hoạt sau khi xong Phần 3 cắt giảm token.

### P18.03: Hệ thống benchmark A/B độc lập thẩm định `5` gói kỹ năng `CANDIDATE`

- **Mục tiêu cụ thể:** Xây dựng bộ chạy kiểm chứng chéo đối chứng giữa phiên bản không gắn skill và phiên bản có gắn skill `CANDIDATE` nhằm cung cấp dữ liệu khách quan cho người vận hành quyết định duyệt 5 gói kỹ năng tồn đọng từ Wave 4 và Wave 5.
- **Tệp mã nguồn liên quan:** [core/learning/skill_factory.py](../../core/learning/skill_factory.py), [core/learning/models.py](../../core/learning/models.py), [api/routes_learning.py](../../api/routes_learning.py), [api/learning_cli.py](../../api/learning_cli.py).
- **Thiết kế kỹ thuật:** Tái sử dụng bảng `skill_benchmarks` đã có sẵn `15` bản ghi trong DB thay vì tạo bảng mới chồng chéo. Tạo mô hình `SkillBenchmarkReport` lưu số lần chạy lặp `N >= 3` trên tập bài kiểm thử holdout khác đề bài huấn luyện gốc, đo 4 chỉ số gồm tỷ lệ qua QA độc lập, độ trễ trung vị `ms`, lượng token tiêu thụ và điểm tương thích công cụ. Hiển thị báo cáo này qua `GET /api/v1/skills/{skill_id}/benchmark` để người dùng bấm phê duyệt trong Approval Center. Giữ nguyên quy tắc không tự kích hoạt kỹ năng.
- **Kiểm thử bắt buộc:** Test kiểm tra thuật toán so sánh A/B từ chối khuyến nghị duyệt nếu bản có gắn skill làm giảm tỷ lệ pass hoặc tăng token quá `20%` mà không cải thiện chất lượng; test thất bại khi không đủ số ca holdout tối thiểu.
- **Tiêu chí nghiệm thu DoD:** Cả 5 gói `CANDIDATE` hiện hữu đều có biên bản benchmark đối chứng A/B lưu trong bảng `skill_benchmarks` để người vận hành phê duyệt hoặc loại bỏ có căn cứ.
- **Rủi ro và rollback:** Tốn gấp đôi số lượt chạy trong lúc benchmark A/B. Cho phép chạy offline bằng stub deterministic trong CI và chỉ chạy live khi người dùng chủ động gọi lệnh `benchmark`.

### P18.04: Nâng cấp tiêu chí từ `VERIFIED` lên `MASTERED` gắn bằng chứng chuyển giao chéo

- **Mục tiêu cụ thể:** Siết chặt đường nâng cấp từ `VERIFIED` lên `MASTERED` trong [capabilities.py](../../core/learning/capabilities.py) để đòi hỏi điểm `transfer_score >= target_pass_rate`, tối thiểu `2` lượt thành công trên ngữ cảnh đề bài khác nhau và ít nhất `1` lượt chạy bằng chế độ `tool_grounded`.
- **Tệp mã nguồn liên quan:** [core/learning/capabilities.py](../../core/learning/capabilities.py), [core/learning/experience.py](../../core/learning/experience.py).
- **Thiết kế kỹ thuật:** Giữ nguyên ngưỡng `target_pass_rate = 0.8`, bổ sung kiểm tra điều kiện đa dạng ngữ cảnh qua hash đề bài và cờ `execution_evidence_mode == "tool_grounded"` trong hàm xét thăng hạng `MASTERED`, đồng thời tính toán minh bạch giữa tỷ lệ lịch sử và cửa sổ trượt `sliding_window_score` cho `5` lần chạy gần nhất mà không xóa lịch sử cũ.
- **Kiểm thử bắt buộc:** Unit test chứng minh 1 năng lực chạy lặp lại cùng một đề bài 3 lần vẫn không tự lên `MASTERED`; test xác nhận 2 đề bài lỗi lịch sử cũ không khóa vĩnh viễn khi chuỗi `5` lần gần nhất đều đạt trong track `tool_grounded`.
- **Tiêu chí nghiệm thu DoD:** Đạt mục tiêu ít nhất `15/29` năng lực lên `MASTERED` qua bài kiểm chứng chuyển giao độc lập.
- **Rủi ro và rollback:** Làm thay đổi trạng thái một số năng lực cũ nếu hồi tố. Áp dụng luật `tool_grounded` cho đợt nâng cấp mới và giữ nguyên các huy hiệu `MASTERED` lịch sử đã cấp kèm nhãn phiên bản tiêu chí.

---

## Mục 2: Phần 2 `P18.05`–`P18.08`: Streaming, Định tuyến Failover và Đo Chi phí Thật

Sau commit `255dd24`, thư mục [engines/providers/](../../engines/providers/) đã có đủ 10 adapter gồm [antigravity.py](../../engines/providers/antigravity.py), [gemini.py](../../engines/providers/gemini.py) và `8` adapter mới trong [http_adapters.py](../../engines/providers/http_adapters.py) gồm `anthropic_api`, `openai_api`, `deepseek_api`, `xai_api`, `mistral_api`, `groq_api`, `openrouter_api`, `ollama_api`, kèm hệ thống catalog và lưu khóa bền vững vào `.env`. Phần 2 hoàn thiện xác minh live, streaming hoặc hủy tác vụ, định tuyến failover và bảng giá tách bạch chi phí.

### P18.05: Nghiệm thu live đa kết nối `GoogleGeminiAdapter` với hai khóa dự phòng

- **Mục tiêu cụ thể:** Xác minh đường chạy live thực tế của [gemini.py](../../engines/providers/gemini.py) trên cặp kết nối `gemini_primary` và `gemini_secondary` khai báo trong [connections.multi-provider-optional.yaml](../../docs/config/examples/connections.multi-provider-optional.yaml), đo chính xác token đầu vào, đầu ra và kiểm tra chuyển đổi key không gián đoạn.
- **Tệp mã nguồn liên quan:** [engines/providers/gemini.py](../../engines/providers/gemini.py), [engines/connections.py](../../engines/connections.py), [engines/provider_manager.py](../../engines/provider_manager.py), [tests/integration/test_engine_provider_contract_live.py](../../tests/integration/test_engine_provider_contract_live.py).
- **Thiết kế kỹ thuật:** Rà soát ánh xạ `usageMetadata` của Gemini API sang `EngineTelemetry` bảo đảm phân biệt `input_tokens`, `output_tokens`, cập nhật `telemetry_status = "VERIFIED_MEASURED"`. Kiểm chứng nạp và xoay khóa qua UI `Provider & BYOK` xuống `.env` cục bộ với `GEMINI_API_KEY_PRIMARY` và `GEMINI_API_KEY_SECONDARY` hoàn toàn nằm ngoài Git.
- **Kiểm thử bắt buộc:** Integration test mô phỏng lỗi `HTTP 429` trên `gemini_primary` và xác nhận `ProviderManagementService` tự đánh dấu trạng thái cạn quota tạm thời; bài live test chạy khi biến khóa API có mặt trên môi trường.
- **Tiêu chí nghiệm thu DoD:** Thực hiện thành công tác vụ hoàn chỉnh qua `gemini_api` với kết quả QA đạt chuẩn và số token khớp phản hồi HTTP từ Google API.
- **Rủi ro và rollback:** Phụ thuộc vào việc máy vận hành có nạp API key thật hay không. Nếu chưa nạp key, toàn bộ bài test live giữ nguyên `pytest.skip` tường minh, kết nối giữ `enabled: false`.

### P18.06: Nâng cấp streaming, hủy chạy và kiểm chứng live trên `http_adapters.py` sẵn có

- **Mục tiêu cụ thể:** Hoàn thiện các adapter HTTP đã tạo trong [http_adapters.py](../../engines/providers/http_adapters.py) gồm `AnthropicMessagesAdapter` và `OpenAICompatibleAdapter` bằng tính năng đọc stream SSE, phát `text_delta`, hỗ trợ hủy giữa chừng `execute_cancellable`, và kiểm chứng live trên ít nhất một hãng như OpenAI, DeepSeek, Claude hoặc Ollama cục bộ. Không tạo tệp trùng lặp `openai_compat.py`, `ollama.py` hay đổi `adapter_id` sẵn có của `ollama_api`.
- **Tệp mã nguồn liên quan:** [engines/providers/http_adapters.py](../../engines/providers/http_adapters.py), [engines/providers/__init__.py](../../engines/providers/__init__.py), [engines/catalog.py](../../engines/catalog.py), [tests/engines/test_provider_catalog_and_adapters.py](../../tests/engines/test_provider_catalog_and_adapters.py).
- **Thiết kế kỹ thuật:** Bổ sung chế độ streaming qua `requests(..., stream=True)` trong [http_adapters.py](../../engines/providers/http_adapters.py) phát sự kiện `text_delta` theo từng chunk và kiểm tra `cancel_event.is_set()` giữa mỗi chunk để đóng socket kịp thời và trả trạng thái `CANCELLED`. Giữ nguyên bản đồ lỗi `EngineErrorCode` chuẩn gồm `AUTH_ERROR`, `RATE_LIMITED`, `QUOTA_EXCEEDED`, `INVALID_MODEL`, `TIMED_OUT`, `PROVIDER_ERROR` và kiểm tra `_scrub_secret` trên toàn bộ log stream. Hỗ trợ tùy chọn `/api/chat` cho `ollama_api` khi cần stream riêng của Ollama hoặc giữ `/v1/chat/completions` thống nhất.
- **Kiểm thử bắt buộc:** Unit test giả lập `http_post` trả chunk stream đầy đủ, stream đứt giữa chừng, chunk keep-alive rỗng, JSON lỗi và kịch bản kích hoạt `cancel_event` trả trạng thái `CANCELLED` với không rò rỉ khóa xác thực; chạy live smoke test với `ollama_api` hoặc API key khi môi trường có sẵn.
- **Tiêu chí nghiệm thu DoD:** Toàn bộ `10` adapter trong `GET /api/v1/engines/status` vượt qua 100% bài kiểm thử hợp đồng `EngineContract`, và có bản ghi streaming + cancellation đạt chuẩn.
- **Rủi ro và rollback:** Khác biệt định dạng chunk SSE giữa các nhà cung cấp như OpenRouter, DeepSeek và Anthropic. Bọc bộ phân giải từng dòng `data:` theo kiểu phòng thủ bỏ qua comment/keep-alive và cho phép tắt stream qua cấu hình request nếu cần fallback non-streaming.

### P18.07: Bộ định tuyến theo độ phức tạp tác vụ và tự động failover khi hết quota

- **Mục tiêu cụ thể:** Nâng cấp lớp chọn engine để tự động chọn provider theo độ khó tác vụ và dự phòng chuyển sang kết nối kế tiếp khi kết nối chính gặp `QUOTA_EXCEEDED`, `RATE_LIMITED` hoặc `UNAVAILABLE`.
- **Tệp mã nguồn liên quan:** [engines/provider_manager.py](../../engines/provider_manager.py), [engines/connections.py](../../engines/connections.py), [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/runtime/error_policy.py](../../core/runtime/error_policy.py).
- **Thiết kế kỹ thuật:** Thêm bảng ánh xạ tuyến `TaskTierRoutingRule` gắn nhãn bước công việc thành `fast_cheap`, `balanced` hoặc `deep_reasoning`, tận dụng `enabled_models` đã tick trong từng kết nối `connections`. Khi thực thi gặp mã lỗi thuộc nhóm cạn quota hoặc giới hạn tốc độ tạm thời, bộ điều phối áp dụng cooldown cho kết nối lỗi và thử kết nối tiếp theo theo thứ tự `priority` tăng dần, ghi sự kiện chuyển tuyến vào bảng `events`. Nếu tất cả kết nối đều lỗi hoặc cạn quota thì đưa task về trạng thái sẵn có `PAUSED` hoặc `BLOCKED` kèm `reason_code` như `QUOTA_EXHAUSTED` thay vì đặt enum mới chưa tồn tại. Ngăn lặp vô hạn bằng trần tối đa `2` lần failover trong cùng một bước và không failover nếu tác vụ đã ghi thay đổi ra file trước đó mà chưa dọn slot.
- **Kiểm thử bắt buộc:** Test xác nhận bước mức nhẹ ưu tiên model flash hoặc local trước bước suy luận sâu; test failover khi kết nối `priority=10` trả `QUOTA_EXCEEDED` tự chuyển sang kết nối `priority=20` thành công; negative test xác nhận nếu mọi kết nối đều lỗi thì tác vụ dừng trung thực ở `FAILED`, `BLOCKED` hoặc `PAUSED` với `reason_code` rõ ràng.
- **Tiêu chí nghiệm thu DoD:** Hoàn tất kịch bản diễn tập failover không mất trạng thái task và có sự kiện chuyển kết nối hiển thị rõ trên Task Timeline đọc từ bảng `events`.
- **Rủi ro và rollback:** Chuyển từ model mạnh sang model yếu giữa đường có thể làm giảm chất lượng câu trả lời. Cho phép cấu hình `allow_tier_downgrade: false` ở mức từng bước đối với các bước QA hoặc kiểm toán bảo mật.

### P18.08: Bảng giá mô hình chuẩn và tách bạch `actual_cost_usd` với `estimated_cost_usd`

- **Mục tiêu cụ thể:** Tính ước lượng chi phí minh bạch cho các adapter API trực tiếp khi trả đủ `input_tokens` và `output_tokens`, đồng thời bảo toàn tính trung thực `actual_cost_usd = null` cho CLI hoặc mô hình local.
- **Tệp mã nguồn liên quan:** [core/contracts/references.py](../../core/contracts/references.py), [core/runtime/application_services.py](../../core/runtime/application_services.py), [storage/repositories/resources_repo.py](../../storage/repositories/resources_repo.py), `docs/config/pricing.yaml`.
- **Thiết kế kỹ thuật:** Bảng `resource_ledger_entries` đã có sẵn các cột `actual_cost_usd`, `estimated_cost_usd`, `cost_source`, `pricing_table_ref`, `is_estimated` và `estimate_label` từ migration `0019`, nên **không tạo thêm migration mới** để tránh lỗi trùng cột. Khi adapter trả hóa đơn chi phí thật từ API thì ghi `actual_cost_usd`; khi adapter chỉ trả token và có bảng giá tĩnh khớp `provider_id` + `model_id` trong tệp YAML cấu hình giá thì tính `estimated_cost_usd` cùng `pricing_table_ref` và `is_estimated = 1`; nếu dùng `antigravity_cli` theo quota tài khoản thì giữ cả hai trường chi phí là `null`, còn Ollama local để `0.0` kèm nhãn miễn phí cục bộ nếu bật tùy chọn local.
- **Kiểm thử bắt buộc:** Unit test kiểm tra làm tròn tiền chính xác theo triệu token, trường hợp model lạ không có trong bảng giá bắt buộc giữ `estimated_cost_usd = null`, và API `/api/v1/resources/usage` không trộn lẫn hai cột chi phí.
- **Tiêu chí nghiệm thu DoD:** Giao diện Mission Control phân tách hiển thị chi phí thực tế, chi phí ước tính và trạng thái `Không có dữ liệu từ Provider` mà không vi phạm chuẩn trung thực telemetry.
- **Rủi ro và rollback:** Bảng giá nhà cung cấp thay đổi theo thời gian. Gắn ngày cập nhật hiệu lực vào YAML cấu hình giá và luôn ghi kèm `pricing_table_ref` để kiểm toán.

---

## Mục 3: Phần 3 `P18.09`–`P18.11`: Tối ưu Token Tiêu thụ và Độ trễ Thực thi

Mốc đo thực tế cho thấy mỗi tác vụ 1 bước tiêu thụ `38,189` đến `41,642` tokens trong `85` đến `102` giây, và DAG 3 bước tốn `132,767` tokens trong `371,977 ms` kèm tới `18` mục trong `skills_invoked`. Phần 3 cắt mạnh chi phí ẩn này trước khi mở rộng quy mô chạy đa lượt.

### P18.09: Bộ chọn kỹ năng động theo ngữ cảnh bước với trần `top_k = 3` trên mọi adapter

- **Mục tiêu cụ thể:** Thay thế cơ chế nạp dàn trải toàn bộ danh sách skill khả dụng của vai trò và phòng ban bằng bộ lọc điểm tương đồng theo từ khóa, thẻ năng lực và công cụ của bước đang chạy, khống chế tối đa `3` kỹ năng được chiếu vào mỗi lượt trên cả Antigravity CLI lẫn toàn bộ HTTP adapter.
- **Tệp mã nguồn liên quan:** [engines/antigravity/skill_bridge.py](../../engines/antigravity/skill_bridge.py), [engines/providers/gemini.py](../../engines/providers/gemini.py), [engines/providers/http_adapters.py](../../engines/providers/http_adapters.py), [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/departments/process.py](../../core/departments/process.py).
- **Thiết kế kỹ thuật:** Xây dựng hàm chọn skill dùng chung `select_skills_for_step(role_id, step_title, step_description, capability_tags, max_skills=3)` chấm điểm danh sách `safe_skills` hiện có và chỉ đưa đúng `<= 3` skill vào slot CLI hoặc khối `build_skill_context_block` của HTTP adapter, vẫn ưu tiên giữ các skill bắt buộc nếu prompt gọi trực tiếp qua cú pháp `/skill`. Ghi lại rõ hai tập `eligible_skills_count` và `injected_skills` để đo hiệu quả cắt giảm.
- **Kiểm thử bắt buộc:** Unit test trên vai trò có nhiều hơn 10 skill như `it` hoặc `qa` kiểm chứng kết quả chọn không vượt quá `3` skill cho cả CLI và `http_adapters.py`, trừ trường hợp người dùng chỉ định tường minh nhiều hơn qua `/`; integration test xác nhận độ dài `skills_invoked` sau chạy khớp tập đã lọc.
- **Tiêu chí nghiệm thu DoD:** Giảm số mục `skills_invoked` trung bình từ `8`–`18` xuống còn `<= 3` cho mỗi bước chạy chuẩn mà không làm rớt tỷ lệ đạt QA.
- **Rủi ro và rollback:** Lọc sai có thể làm agent thiếu hướng dẫn cần thiết cho bước đặc thù. Cho phép đính kèm trường `pinned_skills` trên từng đề bài hoặc manifest vai trò để miễn lọc và giữ một biến cấu hình hoàn nguyên ngay về mức cũ.

### P18.10: Tinh gọn prompt hệ thống, áp dụng nạp tri thức theo lớp và kiểm soát độ dài ngữ cảnh

- **Mục tiêu cụ thể:** Giảm kích thước gói prompt gửi đi mỗi lượt bằng cách loại bỏ chỉ dẫn trùng lặp giữa khung master, phòng ban, manifest và tri thức Vault, thay bằng trích đoạn tóm tắt có giới hạn ký tự hoặc token.
- **Tệp mã nguồn liên quan:** [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/runtime/pipeline.py](../../core/runtime/pipeline.py), [core/learning/task_generator.py](../../core/learning/task_generator.py).
- **Thiết kế kỹ thuật:** Chuẩn hóa cấu trúc `PromptAssemblyBudget` đặt trần ký tự cho các khối tĩnh: hồ sơ vai trò tối đa `1,200` ký tự, tóm tắt Knowledge Vault tối đa `2` tài liệu gần nhất với `1,500` ký tự mỗi tài liệu thay vì nhồi toàn văn nhiều mục cũ, chỉ đính kèm tên và mục lục ngắn của skill thay vì toàn bộ file tham chiếu phụ trừ khi bước gọi trực tiếp. Loại bỏ câu lặp giữa `title`, `prompt` và `acceptance_criteria`.
- **Kiểm thử bắt buộc:** Unit test đo tổng số ký tự của prompt lắp ráp cho một bước mẫu phải thấp hơn ngưỡng cố định mới; kiểm thử xác nhận thông tin bảo mật, đường dẫn cho phép ghi và tiêu chí QA không bao giờ bị cắt xén khi vượt ngân sách.
- **Tiêu chí nghiệm thu DoD:** Tổng lượng token đầu vào ở tác vụ chuẩn giảm ít nhất `40%` so với mốc `38k`–`41k`.
- **Rủi ro và rollback:** Cắt bớt bối cảnh sâu có thể ảnh hưởng tới nhiệm vụ nghiên cứu học thuật dài. Tách cấu hình ngân sách riêng cho `academic_research` giữ giới hạn rộng hơn so với `standard`.

### P18.11: Tóm tắt bàn giao `handoff` có cấu trúc và đo đối chứng A/B token trên Wave 6

- **Mục tiêu cụ thể:** Chuẩn hóa payload truyền giữa các bước DAG để bước sau nhận bản tóm tắt có cấu trúc kèm mã đường dẫn và SHA-256 của artifact bước trước thay vì ghép nguyên văn toàn bộ nội dung tài liệu lớn vào prompt nối tiếp.
- **Tệp mã nguồn liên quan:** [storage/repositories/handoff_repo.py](../../storage/repositories/handoff_repo.py), [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/runtime/pipeline.py](../../core/runtime/pipeline.py).
- **Thiết kế kỹ thuật:** Bổ sung trường `compact_handoff_summary` tối đa `1,000` ký tự gồm 4 mục cố định là kết luận đạt được, danh sách đường dẫn artifact đầu ra, mã băm SHA-256 và danh sách điểm cần bước kế tiếp kiểm tra. Nếu bước kế tiếp chạy trong track `tool_grounded`, agent chủ động dùng `read_file` đọc phần cần thiết của artifact thay vì mang vác toàn bộ văn bản qua mọi bước.
- **Kiểm thử bắt buộc:** Test kiểm tra DAG 3 bước bảo toàn đủ đường dẫn đọc `allowed_read_paths` và SHA-256 tại bước 2 và bước 3; test chạy lại kịch bản chuẩn đối chứng token cho thấy mức tiêu thụ giảm rõ rệt từ mốc `132,767` tokens của `task_f4e1ef94e2094844`.
- **Tiêu chí nghiệm thu DoD:** Chạy lặp lại bài kiểm chứng DAG 3 bước đạt `VERIFIED_PASS` với tổng token giảm tối thiểu `45%` và thời gian hoàn thành dưới `200,000 ms`.
- **Rủi ro và rollback:** Bước sau dùng chế độ không được đọc file sẽ thiếu chi tiết nếu bản tóm tắt quá ngắn. Chỉ áp dụng tóm tắt nén cho artifact vượt quá `2,000` ký tự và cho phép cấu hình `full_inline` với tác vụ ngắn.

---

## Mục 4: Phần 4 `P18.12`–`P18.14`: Cô lập Thực thi, Git Worktree và Tự sửa Mã nguồn Có Kiểm soát

Tài liệu [sandbox/README.md](../../sandbox/README.md) và [sandbox/Dockerfile](../../sandbox/Dockerfile) đã tồn tại, nhưng bài kiểm tra [test_code_and_mcp_tools.py](../../tests/tools/test_code_and_mcp_tools.py) dòng `305` đang bị bỏ qua do Docker daemon trên máy trạm chưa bật (`DOCKER_EXIT=1`), còn việc tách nhánh sửa code song song và cơ chế tự vá mã nguồn an toàn vẫn chưa có lớp quản trị riêng. Phần 4 hoàn thiện cả ba mảnh ghép này.

### P18.12: Nghiệm thu chạy live `DockerSandboxRunner` kèm thông số siết chặt an toàn

- **Mục tiêu cụ thể:** Hoàn tất quy trình build image từ [Dockerfile](../../sandbox/Dockerfile), chạy thực thi lệnh kiểm thử Python bên trong container bị khóa mạng và khóa quyền hệ thống, mở khóa bài kiểm tra Docker đang bị skip.
- **Tệp mã nguồn liên quan:** [sandbox/Dockerfile](../../sandbox/Dockerfile), [sandbox/README.md](../../sandbox/README.md), [tools/code/code_tools.py](../../tools/code/code_tools.py), [tests/tools/test_code_and_mcp_tools.py](../../tests/tools/test_code_and_mcp_tools.py).
- **Thiết kế kỹ thuật:** Kiểm toán tham số chạy `docker run` bảo đảm luôn gắn đủ `--rm`, `--network=none`, `--read-only`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, giới hạn `--memory=512m`, `--cpus=1.0`, `--pids-limit=128`, chỉ mount vùng `workspace/{task_id}` ở chế độ đọc ghi cần thiết và vùng `/tmp` tạm giới hạn dung lượng. Bổ sung phát hiện rõ ràng khi Docker daemon tắt để chuyển về trạng thái báo `EXECUTION_BLOCKED` thay vì chạy chui ra shell thật nếu chính sách yêu cầu container.
- **Kiểm thử bắt buộc:** Unit test kiểm tra danh sách cờ `docker run` luôn chứa đủ cờ siết quyền và từ chối mount thư mục gốc dự án hoặc `.env`; bài test live tại dòng `305` của [test_code_and_mcp_tools.py](../../tests/tools/test_code_and_mcp_tools.py) phải chạy qua khi bật Docker Desktop.
- **Tiêu chí nghiệm thu DoD:** Build image thành công, thực thi lệnh Python đọc/ghi trong `workspace/{task_id}` sạch sẽ và thất bại đúng cách khi thử truy cập mạng hoặc ghi ra `/etc` trong container.
- **Rủi ro và rollback:** Người dùng không cài hoặc chưa bật Docker Desktop trên Windows. Giữ cấu hình chọn backend sandbox rõ ràng theo môi trường và cảnh báo sớm ngay trên `api/launcher.py` doctor khi tính năng sandbox container được bật.

### P18.13: Xây dựng `GitWorktreeManager` cô lập thư mục làm việc theo từng bước sửa code

- **Mục tiêu cụ thể:** Cho phép nhiều agent hoặc chế độ tự sửa lỗi song song chỉnh sửa mã nguồn trên cùng kho Git mà không làm sập tiến trình đang chạy hoặc xung đột trên cây làm việc chính `main`, tự dọn dẹp các worktree mồ côi khi khôi phục sự cố.
- **Tệp mã nguồn liên quan:** Đặt phần gọi lệnh `git worktree` ở `tools/code/worktree.py` và chỉ giữ giao diện Protocol/Port thuần AST trong `core/runtime/` để bảo toàn ranh giới kiến trúc; tích hợp vào [core/runtime/coordinator.py](../../core/runtime/coordinator.py), [core/runtime/process_reconciler.py](../../core/runtime/process_reconciler.py) và [engines/antigravity/sessions.py](../../engines/antigravity/sessions.py).
- **Thiết kế kỹ thuật:** Trước khi bước sửa code chạy, `tools/code/worktree.py` tạo nhánh cô lập `ai-village/task-{task_id}-{step_id}` và gắn Git worktree tại `.runtime/worktrees/{task_id}/{step_id}`. Adapter chạy với `cwd` trỏ đúng vào worktree này; bước kết thúc lưu kèm commit hash tạm, danh sách file thay đổi và diff thống kê vào artifact. Gắn hook dọn dẹp vào [process_reconciler.py](../../core/runtime/process_reconciler.py) để gỡ bỏ worktree bị treo sau crash và bảo đảm `.runtime/worktrees/**` bị loại trừ khỏi gói phát hành ở [api/release.py](../../api/release.py).
- **Kiểm thử bắt buộc:** Test tạo 2 worktree song song sửa cùng một file giả lập ở kho Git tạm, xác minh chúng không ghi đè lẫn nhau và không làm bẩn nhánh `main` của kho tạm; test recovery kiểm tra worktree mồ côi tự được gỡ sạch sau khi hủy task; test từ chối chạy trên repo có thay đổi chưa commit nếu cờ an toàn yêu cầu sạch; kiểm tra AST purity cho `core/`.
- **Tiêu chí nghiệm thu DoD:** Chạy được 2 bước code song song từ một DAG trên cùng kho Git thử nghiệm mà không phát sinh race condition hay rác file.
- **Rủi ro và rollback:** Windows khóa file mở bên trong thư mục worktree làm `git worktree remove` lỗi. Thiết kế bộ dọn theo trình tự dừng tiến trình con trước, đợi giải phóng handle và ghi trạng thái cần dọn lại nếu vẫn bị hệ điều hành khóa.

### P18.14: Cổng kiểm tra `diff`, chạy `pytest`, phê duyệt hợp nhất và tự sửa lỗi có kiểm soát

- **Mục tiêu cụ thể:** Biến luồng worktree thành hệ thống tự vá mã nguồn an toàn cho AI Village mà không tháo bỏ sandbox: tự kiểm tra `git diff --check`, chạy `pytest` độc lập, khóa ghi vùng cấm, bắt buộc duyệt qua `code.merge_worktree`, và tự động quay lui nếu server khởi động lại gặp lỗi.
- **Tệp mã nguồn liên quan:** [api/routes_mission.py](../../api/routes_mission.py), [api/launcher.py](../../api/launcher.py), [core/governance/approvals.py](../../core/governance/approvals.py), [tools/code/code_tools.py](../../tools/code/code_tools.py), [ui/src/approvals/ApprovalCenterView.jsx](../../ui/src/approvals/ApprovalCenterView.jsx).
- **Thiết kế kỹ thuật:**
  - Thiết lập allowlist vùng được sửa gồm `core/`, `engines/`, `tools/`, `ui/src/`, `tests/` và blocklist cứng chặn `.env`, `.runtime/`, `.git/`, `core/governance/`, `AGENTS.md` cùng các tệp migration SQL đã áp dụng. Patch chạm vào vùng cấm bị chặn ngay ở mức chính sách trước bước test.
  - Mọi worktree hoàn tất đều tự động chạy `git diff --check`, bộ kiểm thử `pytest`, kiểm tra thuần AST `core/`, quét rò rỉ bí mật và `npm --prefix ui run build` nếu có thay đổi giao diện, phát hành biên bản đính kèm hash bản vá.
  - Chỉ sau khi người vận hành bấm `APPROVED` hành động `code.merge_worktree` trên diff thực tế ở Approval Center, hệ thống mới áp dụng patch vào nhánh đích. Nếu khởi động lại tiến trình sau khi merge mà kiểm tra `/api/v1/health` thất bại trong cửa sổ khởi động, launcher tự động `git revert` commit vừa ghép để khôi phục bản ổn định gần nhất.
- **Kiểm thử bắt buộc:** Negative test xác nhận patch đụng vào `.env`, `AGENTS.md` hoặc `core/governance/` bị từ chối với `GOVERNANCE_DENIED`; test chứng minh chưa có phê duyệt sẽ trả `409 APPROVAL_REQUIRED`; test e2e trên kho Git giả lập xác minh merge thành công khi test xanh và tự kích hoạt rollback khi health probe trả lỗi.
- **Tiêu chí nghiệm thu DoD:** Hoàn chỉnh vòng khép kín tự vá lỗi trong worktree cô lập, kiểm định tự động, xem diff trên Mission Control, duyệt hợp nhất và tự quay lui an toàn.
- **Rủi ro và rollback:** Xung đột merge khi nhiều worktree chạm cùng đoạn code. Bắt buộc hợp nhất tuần tự và trả lỗi `409 CONFLICT` rõ ràng kèm bản patch thay vì tự ghi đè.

---

## Mục 5: Phần 5 `P18.15`–`P18.18`: Vá Kỹ thuật, FTS5 Vault, Kênh Ngoài và Sao lưu/Bảo mật

### P18.15: Đồng bộ cờ `--timeout` CLI và khắc phục trạng thái `engines/status` khi khởi động

- **Mục tiêu cụ thể:** Phần ghim `120s` trong [learning_cli.py](../../api/learning_cli.py) đã được nâng lên `600.0s` ở commit `b60159c`. Hai điểm còn lại cần xử lý dứt điểm ở gói này là bổ sung cờ `--timeout` linh hoạt cho nhánh `collaborate --direct` trong `learning_cli.py`, và sửa [application_services.py](../../core/runtime/application_services.py) dòng `1262`–`1282` đang trả `status: "CONFIGURED_NOT_CHECKED"` cùng `adapter_id: null` ở `GET /api/v1/engines/status` trước khi người dùng bấm probe.
- **Tệp mã nguồn liên quan:** [api/learning_cli.py](../../api/learning_cli.py), [core/runtime/application_services.py](../../core/runtime/application_services.py), [api/app.py](../../api/app.py), [engines/provider_manager.py](../../engines/provider_manager.py), [tests/api/test_p12_01_read_models_and_commands.py](../../tests/api/test_p12_01_read_models_and_commands.py).
- **Thiết kế kỹ thuật:** Thêm tùy chọn `--timeout` mặc định `600.0` và giới hạn hợp lệ tới `3600.0` cho lệnh `collaborate` trong `learning_cli.py`, đồng bộ với `agent_limit` giống [routes_learning.py](../../api/routes_learning.py) dòng `688`–`689`. Trong `application_services.py`, tra ngược `adapter_id` từ `ProviderManagementService` hoặc `EngineRegistry` ngay khi dựng `EngineStatusItemDTO` để không bị `null` kể cả trước khi probe, đồng thời khởi chạy một luồng nền không chặn `warm_probe_enabled_connections()` trong `lifespan` của [api/app.py](../../api/app.py) với timeout `8s` để cập nhật `VERIFIED_AVAILABLE` ngay sau startup.
- **Kiểm thử bắt buộc:** Unit test kiểm tra `collaborate --direct --timeout 900` truyền đúng giá trị tới coordinator trong phạm vi trần `3600s`; API test kiểm tra `GET /api/v1/engines/status` trả đủ `adapter_id` trước probe và chuyển sang `VERIFIED_AVAILABLE` sau warm probe mà không chặn mở cổng HTTP.
- **Tiêu chí nghiệm thu DoD:** Gọi `GET /api/v1/engines/status` ngay sau khởi động server không còn thấy `adapter_id: null` hay trạng thái chờ probe kéo dài đối với `default_antigravity`; `learning_cli` nhận `--timeout` linh hoạt tới `3600s`.
- **Rủi ro và rollback:** Warm probe khi startup gặp tiến trình CLI chậm hoặc treo. Đặt timeout riêng `8s` trong thread nền và bắt mọi ngoại lệ để tuyệt đối không làm sập tiến trình khởi động FastAPI.

### P18.16: Nâng cấp tìm kiếm Knowledge Vault lên SQLite FTS5 BM25 và hybrid semantic tùy chọn

- **Mục tiêu cụ thể:** Thay thế chế độ `metadata_keyword` hiện tại ở [storage/knowledge/models.py](../../storage/knowledge/models.py) dòng `205` và [storage/knowledge/vault.py](../../storage/knowledge/vault.py) dòng `438` bằng tìm kiếm toàn văn SQLite FTS5 có xếp hạng BM25 làm lớp chuẩn không cần Internet, kèm lớp mở rộng vector embedding cục bộ tùy chọn qua Reciprocal Rank Fusion.
- **Tệp mã nguồn liên quan:** [storage/db/migrations.py](../../storage/db/migrations.py), [storage/knowledge/models.py](../../storage/knowledge/models.py), [storage/knowledge/vault.py](../../storage/knowledge/vault.py), [tests/storage/](../../tests/storage/).
- **Thiết kế kỹ thuật:** Thêm migration `0026` với tệp `0026_knowledge_vault_fts5.sql` tạo bảng ảo `knowledge_fts USING fts5(knowledge_id UNINDEXED, title, tags_json, content_markdown, department, category)` gắn trigger đồng bộ tự động sau `INSERT`, `UPDATE`, `DELETE` trên đúng bảng **`knowledge_entries`**, kèm câu lệnh backfill cho toàn bộ `78` bản ghi hiện hữu trên DB `v25`. Mở rộng `KnowledgeSearchResult.search_mode` thành `Literal["metadata_keyword", "fts5_bm25", "hybrid_fts5_vector"]`. Nếu cấu hình bật vector cục bộ thông qua Ollama embeddings hoặc mô hình nhúng cài sẵn thì tính thêm điểm cosine và gộp RRF; nếu thiếu engine vector thì tự động chạy `fts5_bm25` và đặt trung thực `semantic_search_enabled = False`.
- **Kiểm thử bắt buộc:** Test migration nâng cấp từ DB `v25` có sẵn `78` bản ghi sang bảng FTS5 mà không mất dữ liệu; test truy vấn tiếng Việt có dấu, không dấu và cụm từ nhiều từ đạt thứ hạng cao hơn so với tài liệu nhiễu; negative test giả lập engine embedding tắt hoặc không kết nối được vẫn tìm kiếm mượt mà bằng `fts5_bm25`.
- **Tiêu chí nghiệm thu DoD:** Truy vấn `GET /api/v1/learning/knowledge?query=...` trả kết quả xếp hạng BM25 trong dưới `30 ms` trên tập dữ liệu giả lập `2,000` tài liệu.
- **Rủi ro và rollback:** Cú pháp truy vấn người dùng gõ ký tự đặc biệt như dấu ngoặc kép hay dấu `*` dễ gây lỗi cú pháp FTS5. Luôn làm sạch và trích dẫn từng token truy vấn trước khi chuyển sang `MATCH`, kèm fallback về `LIKE` an toàn nếu chuỗi truy vấn đặc biệt rỗng.

### P18.17: Bộ tiếp nhận webhook và bot kênh ngoài kèm xác thực phê duyệt từ xa: Tùy chọn hậu Gate J

- **Mục tiêu cụ thể:** Cho phép giao việc, nhận tóm tắt hoàn tất và xử lý duyệt hoặc từ chối tác vụ từ xa thông qua webhook chuẩn hóa và adapter nhẹ cho Telegram, Slack hoặc GitHub Issue. Mục này được tách khỏi đường găng chính và triển khai sau khi đóng Gate J để không làm tăng bề mặt tấn công quá sớm.
- **Tệp mã nguồn liên quan:** Tạo mới `api/channels/` gồm `models.py`, `inbound.py`, `outbound.py` và router `api/routes_channels.py`; tích hợp vào [api/app.py](../../api/app.py) và [api/auth.py](../../api/auth.py). **Bắt buộc cập nhật allowlist `13` tệp `.py`** trong [test_stage_a_baseline.py](../../tests/stage_a/test_stage_a_baseline.py) dòng `132`–`152` khi thêm các mô-đun này vào `api/`.
- **Thiết kế kỹ thuật:** Mọi kênh ngoài đi qua một tầng chuẩn hóa duy nhất `InboundChannelEvent` kiểm tra chữ ký HMAC hoặc secret token theo từng kênh trước khi chuyển sang `ApplicationCommandService.submit_task()` hoặc `decide_approval()`. Giới hạn danh sách `allowed_sender_ids` khai báo qua `.env` để người lạ không thể gửi lệnh điều khiển AI Village. Thông báo hoàn thành, lỗi hoặc yêu cầu duyệt được phát qua hàng đợi bất đồng bộ nhẹ đọc từ bảng `events`.
- **Kiểm thử bắt buộc:** Test bảo mật từ chối HTTP `401`/`403` khi sai chữ ký HMAC, sai token hoặc `sender_id` không nằm trong whitelist; test chống gửi trùng idempotency key khi webhook retry; test giả lập nút duyệt approval từ xa không cho phép phê duyệt chéo quyền; test Stage A vẫn xanh sau khi cập nhật allowlist.
- **Tiêu chí nghiệm thu DoD:** Mô phỏng trọn luồng gửi lệnh tạo task qua endpoint inbound nhận task ID và phát thông báo hoàn tất ra mock webhook đích thành công.
- **Rủi ro và rollback:** Lộ cổng webhook ra Internet làm tăng bề mặt tấn công. Mặc định tắt toàn bộ kênh ngoài nếu thiếu token và whitelist rõ ràng, khuyến cáo đặt sau reverse proxy TLS khi mở ngoài `127.0.0.1`.

### P18.18: Tự động sao lưu SQLite nóng, quay vòng nhật ký sự kiện và siết xác thực mạng LAN/SSE

- **Mục tiêu cụ thể:** Tự động hóa sao lưu cơ sở dữ liệu `.runtime/ai_village.db` không gián đoạn ghi WAL, cắt gọn sự kiện và lượt chạy cũ có kiểm soát tránh phình DB, đồng thời khắc phục triệt để đường truyền xác thực SSE khi bật `AI_VILLAGE_API_TOKEN` cho mạng nội bộ.
- **Tệp mã nguồn liên quan:** [storage/db/connection.py](../../storage/db/connection.py), [storage/repositories/cleanup_repo.py](../../storage/repositories/cleanup_repo.py), [api/app.py](../../api/app.py), [api/auth.py](../../api/auth.py), [api/launcher.py](../../api/launcher.py), [ui/src/lib/apiClient.js](../../ui/src/lib/apiClient.js), [ui/src/lib/realtimeClient.js](../../ui/src/lib/realtimeClient.js).
- **Thiết kế kỹ thuật:**
  - Dùng `sqlite3.Connection.backup()` để sao lưu định kỳ ra `.runtime/backups/ai_village_YYYYMMDD_HHMMSS.db` mỗi ngày một lần hoặc theo lệnh CLI `python -m api.launcher backup`, giữ tối đa `7` bản gần nhất và chạy `PRAGMA integrity_check` trên bản sao trước khi xoay vòng xóa bản cũ. Giữ tương thích ngược cho `argparse` của [api/launcher.py](../../api/launcher.py) để lệnh mặc định `python -m api.launcher --host ... --port ...` vẫn hoạt động bình thường khi thêm subcommand `backup`.
  - Thêm chính sách lưu giữ cho các bảng thật là **`events`**, **`runs`** và **`run_executions`** vượt quá ngưỡng tuổi cấu hình như `30` ngày sau khi xuất tệp nén lưu trữ ở `.runtime/archives/`, bảo đảm không xóa dữ liệu đang gắn với task chưa đóng hoặc kinh nghiệm chưa trích xuất.
  - Khắc phục triệt để xác thực SSE tại [realtimeClient.js](../../ui/src/lib/realtimeClient.js) dòng `12`: hiện tại `new EventSource(url)` không gắn được header `Authorization: Bearer`, còn `api/auth.py` chặn query param `?token=` và `?api_key=` với HTTP `400`. Cần chuyển `realtimeClient.js` sang đọc stream SSE bằng `fetch` với header `Authorization: Bearer` qua `ReadableStream` hoặc thêm endpoint đổi token lấy cookie phiên `HttpOnly; SameSite=Strict`. Đồng thời ép `api/launcher.py` cảnh báo hoặc chặn bind `--host 0.0.0.0` khi `AI_VILLAGE_API_TOKEN` còn rỗng trừ phi gắn cờ ghi đè tường minh.
- **Kiểm thử bắt buộc:** Test sao lưu nóng trong khi luồng khác ghi song song vào SQLite xác nhận bản backup vượt qua `PRAGMA integrity_check`; test bảo vệ dữ liệu đang chạy khi dọn bảng `events`, `runs`, `run_executions`; test xác nhận `launcher.py` giữ nguyên hành vi cũ khi chạy không có subcommand `backup` và từ chối bind `0.0.0.0` khi thiếu token; test SSE có bật `AI_VILLAGE_API_TOKEN` kết nối thành công mà không dùng query param nhạy cảm.
- **Tiêu chí nghiệm thu DoD:** Chạy được quy trình backup và restore thử nghiệm trên bản copy DB sạch; giao diện và luồng realtime SSE hoạt động ổn định khi bật `AI_VILLAGE_API_TOKEN`.
- **Rủi ro và rollback:** Đĩa cứng đầy do lưu nhiều bản backup. Giới hạn số bản xoay vòng `keep = 7` và kiểm tra dung lượng đĩa tối thiểu trước khi ghi bản mới.

---

## Mục 6: Lộ trình Triển khai Đề xuất theo `4` Batch + Mở rộng Tùy chọn

Thứ tự dưới đây giúp dọn lỗi nền tảng và cắt phân nửa lượng token ngay từ đầu trước khi chạy các đợt benchmark đa lượt hoặc đa provider. Thời lượng chỉ mang tính ước tính sơ bộ cho một kỹ sư thực hiện tuần tự kèm viết đầy đủ kiểm thử:

### Batch A: Vá nhanh, Cắt giảm Token và FTS5 Vault

- **Bao gồm:** `P18.15` bổ sung `--timeout` CLI và sửa `adapter_id` + warm probe ở Engine Status, `P18.09` lọc `<= 3` skill động cho mọi adapter, `P18.10` tinh gọn prompt, `P18.11` nén handoff, và `P18.16` nâng cấp FTS5 BM25 bằng migration `0026`.
- **Ước tính thời lượng:** khoảng `3` đến `4` ngày làm việc.
- **Lý do đi trước:** Giảm ngay chi phí token và độ trễ của toàn bộ tác vụ kế tiếp, sửa triệt để hiển thị Engine Status và tìm kiếm tri thức mà chưa cần Docker hay API key ngoài.
- **Điểm kiểm tra dừng Batch:** Token trung bình mỗi tác vụ chuẩn hạ xuống dưới `20,000` tokens qua bài chạy đo thực tế; FTS5 tìm trên `knowledge_entries` xanh toàn bộ kiểm thử.

### Batch B: Streaming, Failover và Bảng giá trên Nền 10 Provider

- **Bao gồm:** `P18.06` thêm streaming SSE + cancellation trên `http_adapters.py`, `P18.07` định tuyến theo tầng và failover quota về `PAUSED`/`BLOCKED`, `P18.08` cấu hình bảng giá ghi vào cột sẵn có trên `resource_ledger_entries`, và `P18.05` nghiệm thu live Gemini hai kết nối.
- **Ước tính thời lượng:** khoảng `3` đến `4` ngày làm việc.
- **Lý do xếp thứ hai:** Giải phóng hoàn toàn điểm nghẽn `max_concurrent_agy = 2`, có failover và tách bạch chi phí trước khi chạy các đợt benchmark lớn ở Batch D.
- **Điểm kiểm tra dừng Batch:** Thử nghiệm streaming + hủy + failover đạt 100% ở CI offline; kiểm chứng live tối thiểu `1` adapter API hoặc Ollama khi môi trường có key hoặc model local.

### Batch C: Cô lập Sandbox, Git Worktree, Tự sửa Có Kiểm soát và Sao lưu/LAN Auth

- **Bao gồm:** `P18.12` nghiệm thu Docker sandbox, `P18.13` `GitWorktreeManager` đặt tại `tools/code/worktree.py`, `P18.14` cổng kiểm tra diff + khóa ghi vùng bảo vệ + `code.merge_worktree` + auto-rollback, và `P18.18` backup nóng SQLite + sửa xác thực SSE khi bật token.
- **Ước tính thời lượng:** khoảng `4` đến `6` ngày làm việc.
- **Lý do xếp thứ ba:** Bảo đảm khi cho agent dùng công cụ thật hoặc tự sửa lỗi mã nguồn ở Batch D, mọi thay đổi đều nằm gọn trong worktree và container khóa mạng, có kiểm soát hợp nhất và tự quay lui.
- **Điểm kiểm tra dừng Batch:** Hai bước sửa code song song trên 2 worktree không xung đột cây chính; patch vào vùng cấm bị chặn `GOVERNANCE_DENIED`; bản backup DB nóng qua `PRAGMA integrity_check`; SSE chạy qua token header không dùng URL query.

### Batch D: Hoàn thiện `29/29`, Chế độ `tool_grounded` và Benchmark A/B Đóng Gate J

- **Bao gồm:** `P18.01` hoàn thiện `it_reliability_recovery`, `P18.02` chế độ `tool_grounded` qua migration `0027`, `P18.03` benchmark A/B tái sử dụng `skill_benchmarks` cho `5` kỹ năng `CANDIDATE`, và `P18.04` tiêu chí `MASTERED` mới.
- **Ước tính thời lượng:** khoảng `3` đến `4` ngày làm việc.
- **Lý do xếp cuối đường găng:** Hưởng trọn lợi thế tiết kiệm token từ Batch A, đa provider dự phòng từ Batch B và sandbox an toàn từ Batch C nên việc chạy benchmark đa lượt ổn định và tiết kiệm nhất.
- **Điểm kiểm tra dừng Batch:** Hệ thống đạt `29/29` năng lực, có báo cáo A/B cho `5` gói `CANDIDATE` để người vận hành bấm duyệt, toàn bộ kiểm thử đạt tiêu chuẩn Gate J.

### Mở rộng tùy chọn hậu Gate J

- **Bao gồm:** `P18.17` bộ tiếp nhận webhook và bot kênh ngoài kèm cập nhật allowlist ở `tests/stage_a/test_stage_a_baseline.py`. Chỉ triển khai khi cần điều khiển AI Village từ Telegram, Slack hoặc GitHub Issue.

---

## Mục 7: Cổng Nghiệm thu Gate J, Lệnh Kiểm chứng và Phạm vi Chủ động Không Làm

### 7.1 Danh sách kiểm tra Cổng nghiệm thu Gate J

- [ ] Toàn bộ bộ kiểm thử offline qua `pytest` đạt `0` thất bại, giữ nguyên quy tắc AST thuần của thư mục `core/` và cân bằng rào mã Markdown.
- [ ] Ma trận năng lực đạt `29/29` ở trạng thái `VERIFIED` hoặc `MASTERED`, trong đó tối thiểu `15/29` đạt `MASTERED` với bằng chứng chạy qua chế độ `tool_grounded` dùng công cụ thật.
- [ ] Mức tiêu thụ token trung bình trên tác vụ chuẩn và DAG 3 bước giảm ít nhất `40%` đến `50%` so với mốc đo Wave 5, với trần tối đa `3` skill nạp mỗi bước trên cả CLI và HTTP adapter.
- [ ] Offline CI vượt qua `100%` bài kiểm thử hợp đồng của `10` adapter đăng ký kèm streaming, cancellation, failover mô phỏng và tách bạch `actual_cost_usd` với `estimated_cost_usd`; trên môi trường có cấu hình khóa API hoặc Ollama đạt nghiệm thu live tối thiểu `1` adapter ngoài CLI.
- [ ] Docker sandbox chạy thành công kịch bản khóa mạng khi bật Docker; `GitWorktreeManager` cô lập được nhiều bước sửa code song song kèm blocklist bảo vệ, cổng phê duyệt `code.merge_worktree` và auto-rollback qua `/api/v1/health`.
- [ ] Knowledge Vault hỗ trợ `fts5_bm25`, `learning_cli` nhận `--timeout` linh hoạt tới `3600s`, `engines/status` trả đủ `adapter_id` trước probe, và cơ chế backup nóng `.runtime/ai_village.db` kèm SSE Bearer token hoạt động ổn định.
- [ ] Gói phát hành từ `api.release` trên commit sạch trả về `verified: true` và không chứa bất kỳ khóa bí mật hay tệp `.env`, `.runtime` nào.

### 7.2 Bộ lệnh kiểm chứng chuẩn trên Windows PowerShell 5.1

```powershell
# 1. Kiem tra tinh sach ma nguon va cu phap co ban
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

1. **Không di chuyển sang PostgreSQL, Redis hay Kubernetes:** Hệ thống định hướng chạy cục bộ gọn nhẹ một lệnh; SQLite WAL cùng FTS5 và bảng backup tự động đã dư sức xử lý hàng chục nghìn tác vụ.
2. **Không mở rộng giao diện 3D thành game nặng nhiều asset:** Chỉ bổ sung hiển thị tối giản cho trạng thái provider mới, diff merge worktree và báo cáo benchmark kỹ năng trên bảng 2D; giữ 3D làm bản đồ phản chiếu nhẹ.
3. **Không xóa bỏ quyền phê duyệt thủ công ở `CANDIDATE` skill hoặc merge code:** Tự động hóa chỉ dừng ở mức chạy benchmark, kiểm tra test/diff trong worktree và tự quay lui khi health check lỗi; quyết định kích hoạt kỹ năng lâu dài và hợp nhất mã nguồn vẫn thuộc quyền người vận hành.

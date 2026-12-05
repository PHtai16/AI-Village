# AI VILLAGE — PROGRESS & DEVELOPMENT ROADMAP

> **Trạng thái:** **CHẶNG A: DONE (`Gate A: PASS`)**. **PHASE 00: DONE**. **PHASE 01: DONE**. **PHASE 01B: DONE**. **PHASE 02: DONE (`Gate B: PASS`)** (`P02.01`–`P02.06` DONE theo định hướng Antigravity-first và biên bản điều chỉnh tại `docs/reviews/PHASE_02_P02_06_CRITERIA_ADDENDUM.md`; kiểm toán tổng hợp tại `docs/reviews/PHASE_02_GATE_B_AUDIT.md`, giữ nguyên lịch sử tại `docs/reviews/PHASE_02_P02_06_AUDIT.md`). **PHASE 03: DONE** (`P03.01` DONE tại `docs/reviews/PHASE_03_P03_01_AUDIT.md`; `P03.02` DONE với quyết định `custom_orchestrator` tại `docs/decisions/ADR-0002-orchestration-architecture.md` và `docs/reviews/PHASE_03_P03_02_AUDIT.md`; `P03.03` DONE tại `docs/reviews/PHASE_03_P03_03_AUDIT.md`). **PHASE 04: DONE (`Gate C: PASS`)** (`P04.01`–`P04.07` DONE, `P04.04` SHA `759558e`, `P04.05` SHA `57b9a44`, `P04.06` SHA `984f1c9`, `P04.07` SHA `37a3339`; nghiệm thu Gate C SHA `dd2de05` tại `docs/reviews/PHASE_04_GATE_C_AUDIT.md`). **CHẶNG D: DONE (`Gate D: PASS` — Offline End-to-End Verified)** (**PHASE 05: DONE** gồm `P05.01` SHA `5895cea`, `P05.02` SHA `8904580`, `P05.03` SHA `11ae005`, `P05.04` SHA `a8f9d2d`, `P05.05` SHA `593005f`, `P05.06` SHA `9ec1eb2`, `P05.07` SHA `706b645`; **PHASE 06: DONE** gồm `P06.01`–`P06.06` và kiểm toán Gate D tại `docs/reviews/PHASE_06_GATE_D_AUDIT.md`). **PHASE 07: DONE** (commit `8c23d7f` cho `P07.01`–`P07.06`: `17` tool chuẩn hóa tại `tools/` + `core/tools/` + `GovernedMcpBridge` + ma trận `9` phòng ban tại `agents/departments/*/department.yaml`; kiểm toán tại `docs/reviews/PHASE_07_AUDIT.md`, chưa chạy Docker sandbox live do daemon Docker Desktop đang tắt). **CHẶNG E: DONE (`Gate E: PASS` — Offline + Local FastAPI TestClient Verified)** (**PHASE 08: DONE** gồm `P08.01`–`P08.05` và kiểm toán Gate E tại `docs/reviews/PHASE_08_GATE_E_AUDIT.md`). **CHẶNG F: DONE (`Gate F: PASS` — Offline End-to-End Verified)** (**PHASE 09: DONE** gồm `P09.01` SHA `4d302c7` + `04e3e73`, `P09.02`–`P09.09` và `Gate F` SHA `9f31d92` + `ea6907f` tại `docs/reviews/PHASE_09_P09_01_AUDIT.md` và `docs/reviews/PHASE_09_GATE_F_AUDIT.md`). **CHẶNG G / PHASE 10: DONE** (`P10.01` SHA `258ac10`, `P10.02` SHA `3d5f5bb`, `P10.03` SHA `f53ca1f`, `P10.04` SHA `dd42ac9`, `P10.05` SHA `df8ea49`; kiểm toán tổng hợp tại `docs/reviews/PHASE_10_AUDIT.md` và `docs/reviews/PHASE_10_P10_01_AUDIT.md`). **CHẶNG G / PHASE 11: DONE (`Gate G: PASS` — Offline End-to-End Verified)** (`P11.01` SHA `22accc0`, `P11.02` SHA `33291b7`, `P11.03` SHA `9065d87`, `P11.04` SHA `aba62d0`, `P11.05` SHA `30aec5e`, nghiệm thu `Gate G` SHA `a2bcac6` tại `docs/reviews/PHASE_11_GATE_G_AUDIT.md`). **CHẶNG G.5 / PHASE 11.5: DONE (`LEVEL 3 — LIVE_ANTIGRAVITY_VERIFIED`)** (`11.5-A`–`11.5-L` qua chuỗi commit `741f14d`, `ec029b0`, `837e073`, `51e876b`, `6d13c89`, `a5bd974`, `612e629`, `bce19b1`; báo cáo kiểm toán tại `docs/reviews/PHASE_11_5_AUDIT.md` và báo cáo live tại `docs/reviews/PHASE_11_5_LIVE_RUNTIME_ACCEPTANCE_REPORT.md`). **CHẶNG H: DONE** (**PHASE 12: DONE (`OFFLINE_INTEGRATION_VERIFIED`)** SHA `763a3ea`, `P12.01`–`P12.03` tại `docs/reviews/PHASE_12_AUDIT.md`; **PHASE 13: DONE (`Gate H: PASS — OFFLINE_BROWSER_E2E_VERIFIED`)** SHA `af55f81`, `P13.01`–`P13.08` tại `docs/reviews/PHASE_13_GATE_H_AUDIT.md`; **PHASE 14: DONE (`Gate I: PASS — OFFLINE_BROWSER_E2E_VERIFIED`)** SHA `be03fb1` + `1adffab`, `P14.01`–`P14.06` tại `docs/reviews/PHASE_14_GATE_I_AUDIT.md`). **PHASE 15: DONE (`OFFLINE_QUALITY_AND_E2E_VERIFIED`)** SHA `0116f74`, `P15.01`–`P15.05` tại `docs/reviews/PHASE_15_AUDIT.md`; **PHASE 16: DONE (`LIVE_BUSINESS_ACCEPTANCE_VERIFIED`)** SHA `e61b327`, `P16.01`–`P16.07` tại `docs/reviews/PHASE_16_LIVE_ACCEPTANCE_REPORT.md`; **PHASE 16.5: DONE (`LIVE_ANTIGRAVITY_LEARNING_VERIFIED`)** SHAs `252e15e`, `19c4e9c`, `425203b` tại `docs/reviews/PHASE_16_5_AUDIT.md` và `docs/reviews/PHASE_16_5_ACCEPTANCE_REPORT.md`); **CHẶNG I / PHASE 17: DONE (`Gate cuối: PASS`, `RELEASE_PACKAGE_VERIFIED`)** (`e01cdce`, `P17.01`–`P17.04`, `133/133` hạng mục hoàn tất tại `docs/reviews/PHASE_17_RELEASE_ACCEPTANCE_REPORT.md`). Chi tiết ghi nhận tại Mục 7 (Nhật ký thực thi). **Bước kế tiếp:** Lộ trình `133/133` đã hoàn tất, sẵn sàng vận hành cục bộ hoặc bổ sung khóa API đa mô hình theo nhu cầu.
>
> **Nguyên tắc:** Một tiểu phase = một thư mục có trách nhiệm rõ ràng **hoặc** một năng lực có thể kiểm thử độc lập. Không gom nhiều tính năng không liên quan vào một lượt làm việc.
>
> **Dự án mới (đề xuất):** `C:\DoCho\AI-Village`. **Không xóa, di chuyển hoặc sửa trực tiếp** `C:\DoCho\marketting` hay repository Multi-Agent-Pentest-System. Hai repo cũ chỉ là tài liệu và mã tham khảo được lựa chọn tái sử dụng sau khi kiểm tra.

## 0. Tuyên ngôn sản phẩm và tiêu chuẩn tiến độ

**AI Village** là hệ thống Multi-Agent đa chức năng dưới dạng môi trường làm việc trực quan. Người dùng giao việc cho **Master**; Master tự lập nhóm nhân viên chuyên môn, cho phép thảo luận/handoff trực tiếp, tự kiểm chứng bằng công cụ và tổng hợp sản phẩm cuối cùng. Phòng ban là **cách tổ chức năng lực**, không phải dây chuyền xử lý cố định. Một nhân viên có phòng ban chủ quản nhưng có thể tham gia nhiều nhóm dự án.

- Engine & Provider: **Antigravity CLI là Engine thực thi chính** được ưu tiên hoàn thiện và kiểm chứng vận hành thật qua Universal Engine Contract tại `engines/`. Thiết kế vẫn duy trì kiến trúc **Multi-Provider, Multi-Model, Multi-API-Key (BYOK) và Multi-Platform** để mở rộng tùy chọn sang Google Gemini, OpenAI, Ollama hoặc các API Provider khác qua `connection_id` và `credential_ref` khi có nhu cầu và kết nối được cấp phép (không mặc định hai key cùng Project có hai quota độc lập).
- Framework điều phối: **CrewAI là ứng viên**, chưa được khóa lựa chọn cho đến khi kiểm chứng adapter Antigravity, API Provider, quản lý phiên, sự kiện và handoff. Không được biến Antigravity thành một model giả chỉ trả JSON, và không giả định LLM API có sẵn quyền thao tác công cụ hệ thống mà không qua Tool Runtime.
- Chủ hệ thống quyết định quyền và các hành động quan trọng. Master điều phối; nhân viên được trao đổi ngang hàng trong phạm vi công việc.
- Bắt đầu với **một engine và nhiều session logic**; có thể tuần tự để kiểm soát quota. Đồng thời chỉ mở sau khi được kiểm thử.
- **Evidence first:** trạng thái, số liệu, báo cáo và hành động 3D dựa trên sự kiện thực; Agent không được tự tuyên bố PASS thay cho bộ kiểm chứng.
- **Tự cải tiến phương án C:** ghi nhận sau mỗi nhiệm vụ; chỉ phân tích/tạo Skill khi có đủ bằng chứng; kiểm thử trước khi kích hoạt.
- Giao diện 2D vận hành được trước; 3D được xây trên cùng mô hình sự kiện, không có logic nghiệp vụ riêng.
- Không lấy test mock làm bằng chứng nghiệm thu tác vụ live. Không tự sửa phiên bản production, thay đổi quyền hoặc chạy hành động có hậu quả lớn khi chưa được duyệt.

### Cách cập nhật file này

- `[ ]` TODO · `[x]` DONE (đã có bằng chứng) · `[!]` BLOCKED (ghi rõ lý do) · `[~]` IN PROGRESS.
- Chỉ đánh dấu DONE khi tiểu phase có **mã nguồn/tài liệu thực tế, test tương ứng và bằng chứng**.
- Sau mỗi tiểu phase: cập nhật `PROGRESS.md`, commit riêng, ghi `SHA`, test đã chạy, artifact/bằng chứng và nhiệm vụ kế tiếp.
- Một agent/công cụ không được tự cập nhật DONE chỉ vì nó nói “đã xong”.
- Khi chuyển phiên, đọc `PROGRESS.md` + `docs/decisions/` + Git diff, không kiểm toán lại mọi file vô ích.

### Mẫu ghi nhận sau mỗi tiểu phase

```text
ID: Pxx.yy
Status: TODO / IN_PROGRESS / BLOCKED / DONE
Scope: <1 folder hoặc 1 nhiệm vụ>
Git SHA:
Acceptance: <tiêu chí được kiểm chứng>
Tests / Evidence: <đường dẫn và kết quả>
Blocking issue:
Next:
```

## 1. Cấu trúc repository được đề xuất

```text
AI-Village/
├── README.md                 # Cách chạy, mô tả dự án
├── PROGRESS.md               # File duy nhất theo dõi roadmap và tình trạng
├── AGENTS.md                 # Quy tắc chung cho coding agent tham gia phát triển
├── .env.example              # Tên biến cấu hình, KHÔNG chứa secret
├── .gitignore
│
├── agents/                   # CHỈ định nghĩa agent, role, department và manifest
│   ├── master/               # Hồ sơ Master, quy tắc điều hành
│   ├── departments/          # Manifest 9 nhóm chức năng
│   ├── roles/                # Định nghĩa nhân viên, năng lực, tool permissions
│   └── registry/             # Schema/validation cho agent động
│
├── core/                     # CHỈ thuật toán và nghiệp vụ điều phối
│   ├── contracts/            # Data contracts & event schemas
│   ├── tasks/                # State machine, phụ thuộc nhiệm vụ
│   ├── events/               # Event bus, journal, subscribe
│   ├── sessions/             # Bối cảnh/session agent, lifecycle
│   ├── orchestration/        # Giao việc, team động, hội họp, handoff
│   ├── governance/           # Permissions, approvals, policy, audit
│   └── optimization/         # Phân bổ tài nguyên, học và tối ưu quy trình
│
├── engines/                  # Adapter LLM/Agent runtime, không chứa logic phòng ban
│   ├── antigravity/          # Adapter agy: spawn, session, stream, diagnostics
│   └── providers/            # Adapter API tùy chọn theo contract chung
│
├── tools/                    # Công cụ thực thi dùng chung (không chứa role/prompt)
│   ├── files/                # File operations theo workspace và quyền
│   ├── code/                 # Chạy code an toàn
│   ├── browser/              # Browser automation
│   ├── research/             # Thu thập và kiểm chứng nguồn
│   └── office/               # Word, Excel, PDF, data processing
│
├── skills/                   # Skill đã kiểm thử, ứng viên và quy tắc vòng đời
│   ├── approved/
│   ├── candidates/
│   └── schemas/
│
├── storage/                  # Mã truy cập SQLite, artifacts, memory, search index
│   ├── db/
│   ├── repositories/
│   ├── artifacts/
│   └── knowledge/
│
├── api/                      # HTTP + realtime events; không quyết định nghiệp vụ
├── ui/                       # Chat, dashboard, quản trị, 3D; app web riêng
│   ├── src/
│   │   ├── chat/
│   │   ├── dashboard/
│   │   ├── agents/
│   │   ├── meetings/
│   │   ├── vault/
│   │   ├── approvals/
│   │   └── village3d/
│   └── public/
├── sandbox/                  # Docker/isolated fixtures & sandbox policies
├── tests/                    # Unit / contract / integration / E2E / acceptance
├── docs/                     # Specs, ADRs, kiến trúc, hướng dẫn
│   ├── decisions/
│   ├── architecture/
│   └── operations/
│
├── workspace/                # Dữ liệu đầu vào & thư mục tạm THEO task (không commit)
├── output/                   # Sản phẩm bàn giao THEO task (không commit mặc định)
└── .runtime/                 # SQLite thật, log, cache, trace, session (gitignored)
```

**Không trùng trách nhiệm:** `agents/` chỉ mô tả *ai*; `core/` quyết định *ai làm gì và khi nào*; `engines/` gọi *bộ não nào*; `tools/` thực thi *hành động nào*; `skills/` lưu *cách làm được kiểm chứng*; `storage/` quản lý *dữ liệu bền vững*; `api/` vận chuyển dữ liệu; `ui/` hiển thị; `output/` chứa sản phẩm thật. Mã lõi **không import trực tiếp từ UI**.

**Quy tắc đặt tên:** thư mục và file Python `snake_case`, UI React `PascalCase` cho component, còn schema/JSON `snake_case` nhất quán. Không tạo các tên chung chung như `utils2`, `final_new`, `fix_all`; không để báo cáo và hình ảnh lẫn trong root.

## 2. Cấu trúc con người/nhân viên bên trong hệ thống

| Nhóm | Trách nhiệm | Quy tắc thiết kế |
| --- | --- | --- |
| **Master / Sếp** | Tiếp nhận mục tiêu, chọn đội, triệu tập họp khi cần, quyết định điều phối và bàn giao cuối | Không tự chấm chất lượng thay cho QA |
| **Nhân sự & Đào tạo** | Agent Registry, tuyển/đổi vai trò, đánh giá năng lực, đào tạo | Tạo agent logic, không mua tài khoản AI |
| **Tài nguyên & Tối ưu** | CPU/RAM, thời gian, quota/token, kế hoạch phân bổ, kiểm kê sau job | Thu thập số liệu bằng code trước; không bịa token usage |
| **Dịch vụ & Trải nghiệm** | Làm rõ yêu cầu, kiểm tra kết quả có phù hợp người dùng, xử lý feedback | Khác QA kỹ thuật |
| **Marketing & Sáng tạo** | Nghiên cứu thị trường, chiến lược, nội dung, sáng tạo | Là năng lực tùy chọn, không chi phối mọi task |
| **IT & R&D** | Code, công cụ, tích hợp, kiểm thử bản nâng cấp cách ly | Không tự cập nhật production |
| **Phản ứng nhanh / Lễ tân** | Nhận nhiệm vụ mới giữa chừng, nhận sự cố, tìm người xử lý, leo thang cho Master | Phân loại mức độ; không triệu tập toàn bộ phòng ban cho mọi tin nhắn |
| **Quy trình & Kỹ năng** | Ghi kinh nghiệm sau job, tìm điểm lặp, đề xuất/đánh giá Skill mới | Phương án C: tự động ghi, tối ưu khi đủ chứng cứ |
| **Vận hành & QA** | Quan sát tiến độ, kiểm thử, phản biện, xác minh bằng chứng | Độc lập khỏi agent sản xuất |
| **Kho & Tri thức** | Lưu bản bàn giao, version, nguồn, log, skill, lịch sử và tra cứu | Phân quyền và liên kết đúng task/run |

**Quy tắc hợp tác:** một agent có phòng ban chủ quản nhưng được tham gia nhóm liên phòng ban. Nhân viên được trao đổi trực tiếp có cấu trúc; chỉ Master ra quyết định thay đổi hướng lớn/bàn giao. Nhiệm vụ đơn giản không bắt buộc họp. Nhiệm vụ phức tạp có agenda, phản biện, quyết định, action items và giới hạn lượt họp.

### Mission Control & Functional Office — Cross-Phase UX Requirement

- **Mục tiêu:** Xây dựng môi trường điều hành hợp nhất giúp người vận hành giao việc, theo dõi checklist thực tế, giám sát Agent/Engine/Usage/Quota đa nhà cung cấp, nhận cảnh báo và ra quyết định tại Action Inbox, kiểm định QA, truy xuất và đối chiếu phiên bản tài sản, sau đó ánh xạ lên các đồ vật tương tác trong văn phòng 3D mà không phải lục từng thư mục hay log.
- **Nguyên tắc:** Mission Control không phải phòng ban thứ 10, không phải Agent mới, không phải Runtime thứ hai và không tự tạo số liệu giả (`null` giữ nguyên `Không có dữ liệu từ Provider`, không thay bằng `0`); mọi thông báo và thẻ tổng quan đều dẫn thẳng tới đối tượng gốc; UI chỉ hiển thị và gửi lệnh qua `api/` cùng Permission Manager.
- **Các thành phần chính (18 thành phần + Bàn Master):** Task Checklist Board, Kanban, Operations Monitor, Usage & Cost Control Center, Task Timing, Notification Center, Action Inbox, Scheduler, Meeting Room, QA Inspection Station, Artifact Cabinet, Comparison Board, Activity Journal, Engine Status Board, Provider & API Key Manager, Trash & Restore, Global Search, Settings & Governance Panel và Master Desk.
- **Nguồn dữ liệu:** Master, Task Runtime, Agent Registry, Engine Adapter, Tool Runtime, Event Journal, Resource Ledger, Notification System, Approval Center, Artifact Registry, QA Evidence và Provider Connection Registry.
- **Tài liệu chi tiết:** [docs/architecture/MISSION_CONTROL_UX.md](architecture/MISSION_CONTROL_UX.md) (kèm Mục 12 trong [docs/architecture/SYSTEM_BLUEPRINT.md](architecture/SYSTEM_BLUEPRINT.md)).
- **Phân bổ sở hữu theo Phase:** Dữ liệu nguồn từ `PHASE 02`–`11`, hợp đồng API/Realtime tại `PHASE 12`, giao diện 2D vận hành đầy đủ tại `PHASE 13` (đạt `Gate H` trước), ánh xạ vật thể 3D tại `PHASE 14`, kiểm thử tổng hợp tại `PHASE 15`–`16` và tài liệu vận hành tại `PHASE 17`.

---

## 3. ROADMAP — Phases nhỏ, có điểm nghiệm thu

### CHẶNG A — Chốt kiến trúc và tạo repository sạch

**PHASE 00 — Quy tắc nền tảng** *(không viết ứng dụng ở chặng này)*

- [x] **P00.01 — Đặc tả mục tiêu:** chốt phạm vi MVP, phần chưa làm, định nghĩa DONE/FAIL/BLOCKED và định hướng Multi-Provider/Multi-Model/Multi-Key (BYOK). **DoD:** `docs/architecture/vision.md` được duyệt *(SHA: `ac67b88`, `e4522aa`; đã được người vận hành xác nhận phê duyệt trực tiếp `"Oke duyệt"` ngày 2026-11-23)*.
- [x] **P00.02 — Danh mục ranh giới:** ghi rõ dữ liệu input/output, nơi lưu bí mật, quyền thực thi và các hành động cần người duyệt. **DoD:** `docs/architecture/boundaries.md` *(SHA: `ac67b88`)*.
- [x] **P00.03 — Kiểm kê mã cũ:** phân loại thành phần nào được tái sử dụng từ Marketing Village và AutoGen Pentest, không copy bừa. **DoD:** `docs/architecture/reuse_inventory.md` *(SHA: `ac67b88`)*.
- [x] **P00.04 — Chốt stack tạm thời:** Python/FastAPI + SQLite; React/Vite + Three.js hoặc React Three Fiber là ứng viên; ghi lý do, chưa khóa framework điều phối. **DoD:** một ADR trong `docs/decisions/` *(SHA: `ac67b88`)*.

**PHASE 01 — Khởi tạo cấu trúc** *(mỗi tiểu phase đúng một folder)*

- [x] **P01.01** — Tạo repo mới, root files (`README.md`, `PROGRESS.md`, `AGENTS.md`, `.gitignore`, `.env.example`) và commit khởi tạo *(SHA: `d1270da`, `caef2c1`, hoàn thiện `.env.example`, root `PROGRESS.md`, `AGENTS.md` và `.gitignore` tại `6fadd1c`)*.
- [x] **P01.02** — Tạo **`agents/`** với README quy định chỉ giữ agent manifests/definitions *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.03** — Tạo **`core/`** với README các nhóm thuật toán và dependency boundaries *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.04** — Tạo **`engines/`** với hợp đồng adapter tối thiểu, không tích hợp model vội *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.05** — Tạo **`tools/`** với quy tắc đăng ký tool và quyền *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.06** — Tạo **`skills/`** với schema/lifecycle rỗng *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.07** — Tạo **`storage/`** với phân tách mã persistence khỏi data runtime *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.08** — Tạo **`api/`** với contract cho client *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.09** — Tạo **`ui/`** với web app tối thiểu, chưa có 3D *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.10** — Tạo **`sandbox/`** và tài liệu cách ly *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.11** — Tạo **`tests/`** với test runner/fixture tối thiểu *(SHA: `29e0662`, `3d25cf5`, `6fadd1c`)*.
- [x] **P01.12** — Tạo **`docs/`** với nơi ADR, sơ đồ và vận hành *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.13** — Tạo **`workspace/`** (được gitignore; dùng cho input/scratch của task) *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.14** — Tạo **`output/`** (được gitignore; dùng cho artifact bàn giao) *(SHA: `29e0662`, `6fadd1c`)*.
- [x] **P01.15** — Tạo **`.runtime/`** (được gitignore; chứa state/log/cache/private data) *(SHA: `29e0662`, kiểm chứng cục bộ và `.gitignore` tại `6fadd1c`)*.

**PHASE 01B — Tiêu chuẩn và Kiến trúc** *(nhánh bổ sung ngoài lộ trình gốc PHASE 00–17 nhằm chuẩn hóa đặc tả trước khi lập trình)* — **PHASE 01B: DONE**

- [x] **P01B.01 — Đặc tả Agent:** Thiết lập 16 khía cạnh chuẩn mực định nghĩa Agent. **DoD:** `docs/standards/AGENT_SPEC.md`. (SHA: `715976b`)
- [x] **P01B.01-R — Rà soát chuẩn hóa Agent Spec:** Đồng bộ tên trường, bổ sung BLOCKED, quyền IT, telemetry. (SHA: `a7d377d`)
- [x] **P01B.02 — Đặc tả Phòng ban:** Thiết lập 8 thành phần phòng ban, 9 bộ phận mặc định và cơ chế mở rộng. **DoD:** `docs/standards/DEPARTMENT_SPEC.md`. (SHA: `8e828c3`)
- [x] **P01B.02A — Bản thiết kế kiến trúc toàn diện:** Single Source of Truth cho toàn bộ dự án. **DoD:** `docs/architecture/SYSTEM_BLUEPRINT.md`. (SHA: `78c8457`)
- [x] **P01B.02A-G — Khóa quy tắc kiến trúc:** Cập nhật thứ tự tham chiếu, quy trình kiểm tra 6 bước và bảo vệ định hướng dự án trong AGENTS.md. (SHA: `ea7a780`)
- [x] **P01B.03 — Đặc tả Kỹ năng:** Định nghĩa cấu trúc kỹ năng, schema đầu vào/đầu ra và vòng đời. **DoD:** `docs/standards/SKILL_SPEC.md`. (SHA: `e4f48e0`)
- [x] **P01B.04 — Đặc tả Quy tắc và Quản trị:** Thiết lập kiến trúc 8 lớp Rule System, schema, xử lý xung đột, Approval Gate và kịch bản kiểm chứng. **DoD:** `docs/standards/RULE_SPEC.md`. (SHA: `1678f1d`)
- [x] **P01B.05 — Đặc tả Công cụ:** Thiết lập kiến trúc Tool Runtime, Tool Manifest Schema, chuẩn ToolResult, phân định Tool ID vs Action ID và 12 kịch bản kiểm chứng. **DoD:** `docs/standards/TOOL_SPEC.md`. (SHA: `74a78d0`)
- [x] **P01B.06 — Tạo bộ Template chuẩn:** Khởi tạo 3 mẫu cấu hình tại `docs/templates/` (`agent/agent.yaml`, `department/department.yaml`, `skill/SKILL.md`). (SHA: `74c0b17`)
- [x] **P01B.07 — Kiểm toán và đồng bộ chéo toàn bộ Specification:** Xử lý 8 phát hiện bất nhất, kiểm thử `tests/standards/test_standards_consistency.py` (6/6 PASSED), xuất báo cáo `docs/reviews/PHASE_01B_AUDIT.md`.

**Gate A (`PASS`):** cấu trúc 14 thư mục, tài liệu nền tảng (`vision.md` đã được người vận hành duyệt `"Oke duyệt"`, `boundaries.md`, `reuse_inventory.md`, `ADR-0001`, `MISSION_CONTROL_UX.md`), bộ chuẩn `PHASE 01B`, UI scaffold và bộ kiểm thử nền tảng đã chạy thật, Git sạch, không có mã nghiệp vụ sai folder (`docs/reviews/CHANG_A_AUDIT.md`).

### CHẶNG B — Chứng minh bộ não thật, trước khi xây dân làng

**PHASE 02 — Antigravity Execution Proof** *(tạo nguồn dữ liệu đáng tin cậy cho Mission Control; chưa xây Dashboard trong phase này)*

- [x] **P02.01 — CLI handshake:** kiểm tra phiên bản/các cờ thực tế và gọi `agy` (`C:\Users\taine\.gemini\bin\agy.exe` v`1.5.14`) từ `engines/antigravity/`; ghi exit/status (`exit_code: 0`, `SUCCEEDED`, `conversation_id`, `VERIFIED_MEASURED` tokens) và engine availability phục vụ Engine Status về sau, không hardcode tên model *(chưa kiểm chứng tool execution, streaming `stream-json`, session isolation, cancel hay multi-provider; chi tiết tại `docs/reviews/PHASE_02_P02_01_AUDIT.md`)*. **DoD:** nhận phản hồi live có bằng chứng.
- [x] **P02.02 — Tool execution:** từ một workspace fixture, Agent đọc `package.json` (không đưa `verification_marker` vào prompt), tạo `proof.txt` mới, đọc lại và Python kiểm chứng độc lập trên đĩa khớp nội dung, tính toàn vẹn `package.json` và mã SHA-256 (`VERIFIED_PASS`, `actual_sha256 == expected_sha256`, chi tiết tại `docs/reviews/PHASE_02_P02_02_AUDIT.md`; `Tool events: NOT OBSERVABLE FROM CURRENT CLI OUTPUT`, chưa kiểm chứng `stream-json`, session isolation hay process cancellation). **DoD:** file và SHA đúng, không dựa vào lời AI.
- [x] **P02.03 — Streaming events:** chuyển CLI `stream-json` thành luồng NDJSON chuẩn hóa `AntigravityStreamEvent` trong `engines/antigravity/streaming.py` và `stream_task()`; quan sát thực thời `execution_started`, `tool_call_started`, `tool_call_completed` cho `read_file`/`write_file`, `text_delta`, `execution_completed` với `source='provider_cli'`, tách biệt sự kiện tiến trình `source='adapter'`, xử lý đường lỗi và kiểm chứng file/SHA-256 trên đĩa tại `docs/reviews/PHASE_02_P02_03_AUDIT.md` *(chưa kiểm chứng session isolation, full process cancel hay multi-provider; `tool_call_id` để `None` do CLI `1.5.15` chưa phát)*. **DoD:** quan sát được started/tool-used/completed/failed thực tế.
- [x] **P02.04 — Session isolation:** tạo hai phiên logic A/B kèm `session_id` tách biệt (`AntigravitySessionManager`), ràng buộc thư mục không lồng nhau ngoài `%TEMP%`, truyền `--conversation <id>` tường minh (không dùng `--continue`) và `--settings` với `permissions.deny` chặn đọc/ghi sang workspace anh em cùng `command(*)`, gắn `AntigravitySessionEvent` theo phiên, chạy song song A/B và kiểm chứng SHA-256 độc lập cho `proof_A.txt`, `proof_B.txt` cùng chặn truy cập `a_sentinel.txt` tại `docs/reviews/PHASE_02_P02_04_AUDIT.md` *(quản lý phiên trong bộ nhớ, chưa lưu SQLite của PHASE 04; chưa kiểm chứng process cancel đầy đủ của P02.05)*. **DoD:** có test cross-session isolation.
- [x] **P02.05 — Process lifecycle:** timeout, cancel, exit code, redacted stderr, quota/auth/rate-limit và trạng thái process thực tế. **DoD:** lỗi thật trả trạng thái chuẩn; không retry vô hạn. Chi tiết tại `docs/reviews/PHASE_02_P02_05_AUDIT.md`: chuẩn hóa `ProcessLifecycleState`, triển khai `AntigravityProcessManager` tại `engines/antigravity/lifecycle.py` và `Win32JobGuard` dùng `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` cho từng `execution_id`/`pid`, chứng minh real cancellation `CANCELLED`, cross-session isolation hủy A giữ nguyên B, controlled timeout `TIMED_OUT`, phân loại `UNSUPPORTED_ARGUMENT` live và `AUTH_ERROR`/`QUOTA_EXCEEDED`/`RATE_LIMITED`/`retry_after_seconds` unit; đạt 5/5 live tests và unit suite không hồi quy; giới hạn là chưa cố ý kích hoạt `AUTH_ERROR`/`QUOTA_EXCEEDED`/`RATE_LIMITED` hay treo inference trên tài khoản live.
- [x] **P02.06 — Provider contract:** triển khai Universal Engine Contract trong `engines/` gồm `EngineRequest`, `EngineResult`, `EngineEvent`, `EngineTelemetry`, `EngineCapabilities`, `EngineRegistry`, `ConnectionRegistry`, `EnvCredentialResolver`, `verify_engine_artifact()`, `AntigravityEngineAdapter` và `GoogleGeminiAdapter`, tách biệt `agent_execution_platform` với `model_api` và không sửa `core/`. **DoD (Antigravity-first đã phê duyệt 2026-11-24 tại `docs/reviews/PHASE_02_P02_06_CRITERIA_ADDENDUM.md`):** chứng minh Antigravity chạy thật qua hợp đồng chung, chặn Fail-Closed `TOOL_UNSUPPORTED_BY_PROVIDER` cùng `DATA_BOUNDARY_VIOLATION` và bảo toàn kiến trúc đa kết nối BYOK; kiểm chứng HTTP live tới API Provider thứ hai như Gemini/OpenAI/Ollama là hạng mục mở rộng tùy chọn chuyển sang `P15.02` (bảo toàn lịch sử `BLOCKED` tại `docs/reviews/PHASE_02_P02_06_AUDIT.md` và hai bài live Gemini đang `SKIPPED`). Chi tiết tổng hợp tại `docs/reviews/PHASE_02_GATE_B_AUDIT.md`.

**PHASE 03 — Quyết định CrewAI**

- [x] **P03.01 — Spike tích hợp:** một Master + một Worker gọi Engine Adapter (Antigravity hoặc API Provider hỗ trợ Tool Runtime), không chỉ gọi model trả văn bản. **DoD:** Worker tạo artifact thật (`docs/reviews/PHASE_03_P03_01_AUDIT.md`).
- [x] **P03.02 — So sánh:** đánh giá CrewAI Crew/Flow so với orchestrator mỏng về session, handoff, cancel, khôi phục, event streaming, routing policy, quota, liên kết Task/Agent/Run, truy vết công cụ, báo cáo lỗi và khả năng cung cấp dữ liệu quan sát cho UI (không chọn chỉ vì dễ tạo nhiều Agent). **DoD:** ADR `use_crewai` hoặc `custom_orchestrator` có bằng chứng (`custom_orchestrator` tại `docs/decisions/ADR-0002-orchestration-architecture.md` và `docs/reviews/PHASE_03_P03_02_AUDIT.md`).
- [x] **P03.03 — Khóa abstraction:** core gọi `AgentRuntime` interface, không phụ thuộc trực tiếp API nội bộ của CrewAI hoặc một framework routing cụ thể. **DoD:** unit test fake adapter và một live smoke. *(DONE: `AgentRuntime` Protocol, `AgentWorkflowRunner` và `CustomAgentRuntime` kiểm chứng qua 5 unit tests và 1 live Antigravity CLI smoke test tại `docs/reviews/PHASE_03_P03_03_AUDIT.md`.)*

**Gate B (`PASS`):** đã kiểm chứng trọn vẹn chuỗi End-to-End thật `Ứng dụng -> EngineRegistry -> Universal Engine Contract -> AntigravityEngineAdapter -> agy.exe (v1.5.15) -> thao tác read_file/write_file thật -> tạo proof.txt -> verify_engine_artifact() kiểm tra độc lập nội dung và SHA-256` (`req-ea47a176818c`, khớp `866664c9a1e95842c185b0b8d849dd61ee5fb41b03096f698973a520e1aecaf0`, tách biệt `business_verification_status='UNVERIFIED'` khỏi `VERIFIED_PASS`, phát hiện tệp sai SHA-256 trả `VERIFIED_FAIL`, và chặn Fail-Closed `TOOL_UNSUPPORTED_BY_PROVIDER` khi gọi Gemini Model API). Đối soát toàn bộ `P02.01`–`P02.06` tại `docs/reviews/PHASE_02_GATE_B_AUDIT.md`. **Đủ điều kiện chuyển tiếp sang `PHASE 03` khi có lệnh.**

### CHẶNG C — Lõi quản lý nhiệm vụ và trạng thái

**PHASE 04 — Contracts & Task Runtime** *(nền tảng dữ liệu lõi cho Mission Control)*

- [x] **P04.01** — Định nghĩa `Task`, `Run`, `Agent`, `Session`, `Artifact`, `Event`, `ConnectionRef` cùng các tham chiếu nền tảng cho Project grouping (`project_id` mang tính tổ chức, không phải Runtime thứ hai), `ChecklistItem` và `NotificationRef` trong `core/contracts/` *(DONE: bộ Core Contracts tại `core/contracts/` kiểm chứng offline qua 17 ca unit test tại `tests/core/test_p04_01_core_contracts_unit.py` và kiểm toán tại `docs/reviews/PHASE_04_P04_01_AUDIT.md`; không dồn logic chi tiết mọi miền vào P04.01; không lưu raw API key; chưa triển khai State Machine, DB hay Event Journal)*.
- [x] **P04.02** — Task state machine: QUEUED → RUNNING → WAITING/FAILED/COMPLETED/CANCELLED/BLOCKED; chuyển trạng thái có guard bảo đảm Kanban, Checklist và Timing hiển thị trung thực từ timestamp gốc (không ETA giả). *(DONE: triển khai `core/tasks/` gồm ma trận Task/Run độc lập, guards fail-closed, QA completion gate, phát `Event` trong bộ nhớ và projections Kanban/Checklist/Timing tại `tests/core/test_p04_02_task_state_machine_unit.py` cùng biên bản `docs/reviews/PHASE_04_P04_02_AUDIT.md`; chưa triển khai SQLite hay Event Journal persistence).*
- [x] **P04.03** — Event journal: event_id, task_id, run_id, session_id, actor_id, timestamp, loại sự kiện, `provider_id`/`connection_id`/`model_id`, `artifact_id`/`evidence_id`, payload được lọc secrets; replay được làm nguồn chính cho Activity Timeline. *(DONE in-memory: triển khai `core/events/` với `InMemoryEventJournal` append-only, `sequence_number` đơn điệu, chống trùng ID, batch atomicity, replay xác định, `ActivityTimelineProjection` và bổ sung `run.status_changed`; kiểm chứng tại `tests/core/test_p04_03_event_journal_unit.py` và `docs/reviews/PHASE_04_P04_03_AUDIT.md`; lưu bền vững SQLite thuộc `P04.04`–`P04.05`.)*
- [x] **P04.04** — SQLite migrations trong `storage/db/`, kiểm foreign keys, transaction, bảng lưu checklist/history/notification metadata và connection metadata tách khỏi secret thô *(DONE: triển khai `storage/db/` với kết nối `PRAGMA foreign_keys=ON`, giao dịch `BEGIN IMMEDIATE`/`SAVEPOINT`, runner migration `0001_initial.sql` không dùng `executescript()` hỗ trợ rollback toàn phần, bảng khớp Core Contracts và triggers chặn `UPDATE`/`DELETE` trên `events`; kiểm chứng tại `tests/storage/test_p04_04_sqlite_migrations.py` và `docs/reviews/PHASE_04_P04_04_AUDIT.md`.)*
- [x] **P04.05** — Repository task/run/checklist/event/session/connection metadata trong `storage/repositories/`; restart không mất run và tái dựng được trạng thái Task cùng các bước của nó từ dữ liệu thật *(DONE: triển khai `storage/repositories/` gồm Protocol interfaces, `SQLiteRepositoryStore`, `SQLiteEventJournal`, `PersistentWorkflowService` cam kết Task/Run/Event trong một transaction `BEGIN IMMEDIATE` kèm khóa lạc quan `version`, và `recover_task`/`recover_run` tái dựng từ `baseline_json` + phát hiện `RUNNING` cần reconciliation; kiểm chứng tại `tests/storage/test_p04_05_persistent_repositories.py`, `tests/storage/test_p04_05_persistence_acceptance.py` và `docs/reviews/PHASE_04_P04_05_AUDIT.md`.)*
- [x] **P04.06** — Cancellation/timeout, fallback hợp lệ theo chính sách và idempotency trên core; bảo đảm UI không bao giờ hiển thị `RUNNING` nếu tác vụ đã dừng *(DONE: triển khai `core/tasks/lifecycle.py`, `core/tasks/fallback.py`, `0002_workflow_lifecycle.sql`, `SQLiteLifecycleRepository`, `OwnedSubprocessHandle` và `AntigravityOwnedExecutionHandle` tại `engines/antigravity/lifecycle.py`; kiểm chứng tại `tests/core/test_p04_06_workflow_lifecycle_unit.py`, `tests/integration/test_p04_06_workflow_lifecycle.py` và `docs/reviews/PHASE_04_P04_06_AUDIT.md`.)*
- [x] **P04.07** — Governance: workspace scopes, tool allowlist, provider/connection routing policy, approval gate và permission cho mọi thao tác từ Mission Control (kể cả chuyển trạng thái Kanban, xóa hàng loạt, sửa kết nối, chuyển provider đổi vùng dữ liệu/vượt ngân sách), audit và Fail-Closed *(đã hoàn thành; bằng chứng chi tiết tại `docs/reviews/PHASE_04_P04_07_AUDIT.md`)*.

**Gate C: PASS (Offline End-to-End Verified)** — một task đơn chạy, tạm dừng/khôi phục/hủy đúng; event, checklist và artifact traceable; sau restart tái dựng đúng trạng thái từ dữ liệu thật, không giả trạng thái *(bằng chứng kiểm toán tại `docs/reviews/PHASE_04_GATE_C_AUDIT.md`)*.

### CHẶNG D — Agent động và phối hợp thông minh

**PHASE 05 — Hồ sơ nhân viên và Master**

- [x] **P05.01** — Agent manifest schema: name, role, department, capabilities, engine (hỗ trợ trường tùy chọn `provider_id`, `adapter_id`, `connection_id`, `model_id`, `routing_profile`, `fallback_policy`; cấm raw API key), permissions, memory scope *(DONE: chuẩn hóa `AgentManifest`, `DepartmentManifest`, bộ nạp YAML an toàn chống khóa trùng/tag độc hại/symlink escape tại `core/agents/`, tạo `agents/master/agent.yaml` và `agents/roles/it_artifact_worker/agent.yaml`, ánh xạ thuần sang `AgentIdentity` và `SpikeAgentSpec`; kiểm chứng tại `tests/agents/test_p05_01_agent_manifest.py` và `docs/reviews/PHASE_05_P05_01_AUDIT.md` — chưa triển khai Registry hoặc khởi chạy Runtime)*.
- [x] **P05.02** — Agent Registry: create/update/disable, version và validation; cung cấp dữ liệu Registry tách biệt rõ với Runtime State đang chạy cho Agent Explorer *(DONE: triển khai `AgentRegistryService` tại `core/agents/registry.py`, migration SQLite v4 `storage/db/migrations/0004_agent_registry.sql` với trigger khóa lịch sử `agent_manifest_versions`, `SQLiteAgentRegistryRepository` gắn `store.agents`, mở rộng `EventType` + `PolicyEvaluator` kiểm quyền/Approval Gate cho `agent.*` và chặn tự sửa đổi, tách biệt capability declared/validated/observed và `AgentExplorerSummary` không bịa runtime state; kiểm chứng tại `tests/agents/test_p05_02_agent_registry.py` và `docs/reviews/PHASE_05_P05_02_AUDIT.md` — chưa sửa production runtime hay triển khai P05.03–P05.07)*.
- [x] **P05.03** — Master Agent: hiểu yêu cầu, tạo và quản lý kế hoạch nhiệm vụ dạng Checklist có cấu trúc (gồm các bước và Agent phụ trách), xác định output/acceptance, chọn người cần tham gia và đề xuất routing phù hợp trong phạm vi Governance cho phép *(DONE SHA `11ae005`: triển khai `core/orchestration/planning_models.py`, `core/orchestration/planning.py`, migration SQLite v5 `storage/db/migrations/0005_master_planning.sql` với trigger khóa lịch sử `master_plan_revisions`, `SQLitePlanRepository` gắn `store.plans`, kiểm chứng DAG không chu trình, làm rõ `NEEDS_CLARIFICATION`, đối chiếu capability với `AgentRegistryService`, kiểm quyền `PermissionManager`/`task.update_plan`, ánh xạ `ChecklistItem` trạng thái `PENDING` nguyên tử không tạo `Run` hay ghi đè trạng thái `COMPLETED`, kiểm chứng tại `tests/orchestration/test_p05_03_master_planning.py` và `docs/reviews/PHASE_05_P05_03_AUDIT.md` — chưa triển khai Worker runtime P05.05+)*.
- [x] **P05.04** — Team Builder: tạo team động từ capability thay vì danh sách phòng ban cứng *(DONE: triển khai `core/orchestration/team_models.py`, `core/orchestration/team_builder.py`, migration SQLite v6 `storage/db/migrations/0006_team_proposals.sql` với trigger khóa lịch sử `team_proposal_revisions`, `SQLiteTeamProposalRepository` gắn `store.teams`, lọc ứng viên `ACTIVE` qua `AgentRegistryService`, loại trừ `core.master`/`DRAFT`/`DISABLED`, phân tách `declared`/`validated`/`observed_in_execution`, tối thiểu hóa đội hình không kéo phòng ban thừa, ghim `(agent_id, manifest_revision)` kèm phát hiện `STALE`, kiểm quyền `agent.assign` + Approval Gate và ghi nhận phân công `Task`/`ChecklistItem` nguyên tử không tạo `Run` hay đánh dấu `RUNNING`/`COMPLETED`, kiểm chứng qua `tests/orchestration/test_p05_04_dynamic_team_builder.py`, `tests/orchestration/test_p05_03_04_integration_acceptance.py` và `docs/reviews/PHASE_05_P05_04_AUDIT.md` — chưa triển khai `P05.05`–`P05.07`)*.
- [x] **P05.05** — Worker session lifecycle: mỗi nhân viên có session/context riêng ngay cả khi dùng chung Provider/Connection; phân biệt rõ Agent có trong Registry với Agent thực sự đang chạy *(DONE — SHA: `593005f`: triển khai `core/orchestration/worker_session_models.py`, `core/orchestration/worker_sessions.py`, `storage/db/migrations/0007_worker_sessions.sql`, `SQLiteWorkerSessionRepository` gắn `store.worker_sessions` và mở rộng `EventType` `session.initialized`/`session.status_changed`; thực thi preflight 18 bước fail-closed, cấp UUID v4 `Session` tách biệt `provider_conversation_id`, ghim Manifest revision + SHA-256, chia sẻ một `Run` trên Task, chuyển tiếp sự kiện qua `EngineRegistry`/`EngineAdapter`, chống ghi đè cancel race, khôi phục `NEEDS_RECONCILIATION` sau restart và tách bạch `WorkerRuntimeStateSnapshot`; kiểm chứng qua `tests/orchestration/test_p05_05_worker_session_lifecycle.py` ở mức `OFFLINE_INTEGRATION_VERIFIED` và lưu vết kiểm toán tại `docs/reviews/PHASE_05_P05_05_AUDIT.md`)*.
- [x] **P05.06** — Handoff giữa worker: liên kết chặt Task, Run, Artifact, decision và bằng chứng; không truyền nguyên chat quá dài *(DONE — SHA: `9ec1eb2`: triển khai `core/orchestration/handoff_models.py`, `core/orchestration/handoff.py`, migration SQLite v8 `storage/db/migrations/0008_worker_handoffs.sql` với trigger khóa lịch sử `worker_handoff_revisions`, `SQLiteWorkerHandoffRepository` gắn `store.handoffs`, bổ sung hành động `agent.handoff` kèm invariant `inv.handoff_no_privilege_escalation` trong `core/governance/evaluator.py` và siết `require_acknowledged_handoffs` trong `core/orchestration/worker_sessions.py`; thực thi kiểm tra DAG phụ thuộc, quyền `fs_read`, tồn tại tệp + khớp SHA-256, QA `VERIFIED_PASS` với `evidence_reference`, gói ngữ cảnh có giới hạn gắn nhãn dữ liệu nguồn trên chưa tin cậy; kiểm chứng qua `tests/orchestration/test_p05_06_worker_handoff.py`, `tests/orchestration/test_p05_05_06_integration_acceptance.py` và `docs/reviews/PHASE_05_P05_06_AUDIT.md` ở mức `OFFLINE_INTEGRATION_VERIFIED`)*.
- [x] **P05.07** — Agent tuyển mới: đề xuất role, công cụ, quyền và đánh giá; chỉ kích hoạt khi hợp lệ *(DONE — SHA: `706b645`: triển khai `core/agents/recruitment_models.py`, `core/agents/recruitment.py`, migration SQLite v9 `storage/db/migrations/0009_agent_recruitment.sql` với trigger khóa lịch sử `agent_recruitment_revisions`, `SQLiteRecruitmentRepository` gắn `store.recruitment`, bổ sung `agent.recruit` vào `core/governance/evaluator.py` và 4 `EventType` tuyển mới vào `core/contracts/event.py`; bắt buộc đề xuất worker hợp lệ không mạo danh `core.master`, đánh giá độc lập khác người đề xuất và kiểm tra capability/provider/connection/workspace trước khi ủy quyền `AgentRegistryService.register_agent` kích hoạt `ACTIVE` kèm Approval Gate cho quyền nhạy cảm; kiểm chứng qua `tests/agents/test_p05_07_agent_recruitment.py` và `docs/reviews/PHASE_05_P05_07_AUDIT.md` ở mức `OFFLINE_INTEGRATION_VERIFIED`)*.

**PHASE 06 — Họp và phản biện**

- [x] **P06.01** — Agenda & participant selection: chỉ gọi người liên quan; nhiệm vụ đơn giản được phép bỏ họp (không dựng hội thoại giả) *(DONE: triển khai `evaluate_meeting_necessity` và `open_meeting` trong `core/orchestration/meetings.py` kèm `meeting.skipped`/`meeting.opened`; từ chối agent không thuộc bước liên quan hoặc không `ACTIVE`)*.
- [x] **P06.02** — Phản biện có cấu trúc: proposal, objection, evidence references, uncertainty, action items phục vụ Meeting Timeline *(DONE: triển khai `MeetingTurnRecord` và `submit_turn` tại `core/orchestration/meeting_models.py`, `meetings.py`; bắt buộc `OBJECTION` có `evidence_references`, `ACTION_ITEM` có hành động và `UNCERTAINTY` nêu rõ điểm chưa chắc chắn)*.
- [x] **P06.03** — Giới hạn lượt và chống đồng thuận giả/vòng tranh luận vô tận *(DONE: khóa `max_rounds`/`max_turns`, tự chuyển `NEEDS_MASTER_DECISION`, chặn echo-chamber trùng lặp, đồng thuận một người và đồng thuận khi `OBJECTION` chưa có phản biện kèm bằng chứng)*.
- [x] **P06.04** — Quyết định của Master: lưu Decision Records với lý do hiển thị được cho người dùng (user-visible rationale) và tiếp tục công việc; không thay thế QA *(DONE: triển khai `MasterDecisionRecord` bất biến tại `0010_meetings_collaboration_delivery.sql` với trigger khóa sửa xóa, chặn Worker quyết định qua Governance `meeting.decide` và cấm thay thế QA qua `DecisionSubstituteQaForbiddenError`)*.
- [x] **P06.05** — Worker-to-worker collaboration & handoff history; xử lý khi hai worker tranh chấp cùng file/task *(DONE: triển khai `build_handoff_collaboration_history`, `detect_file_or_task_conflict` và `resolve_worker_conflict` trong `core/orchestration/delivery.py` bắt buộc phân xử qua `DecisionRecord` hoặc Handoff `ACKNOWLEDGED`)*.
- [x] **P06.06** — Bàn giao Master: tổng hợp Master delivery summary kèm artifact cuối, các giới hạn và link tải; thiếu bằng chứng thì NOT VERIFIED *(DONE: triển khai `compile_master_delivery` đối chiếu SHA-256 trên đĩa + QA `VERIFIED_PASS` + xung đột mở, cưỡng chế `NOT_VERIFIED` khi thiếu chứng cứ và khóa `inv.master_delivery_no_qa_bypass`)*.

**Gate D: PASS (Offline End-to-End Verified)** — nhiệm vụ cần 2 Agent có một cuộc họp thật (không phải đoạn văn dựng sẵn), handoff có định danh, QA tìm được lỗi được sửa trước khi Master bàn giao *(bằng chứng kiểm toán tại `docs/reviews/PHASE_06_GATE_D_AUDIT.md`, kiểm chứng qua `tests/orchestration/test_p06_01_04_meetings.py` và `tests/orchestration/test_p06_05_06_delivery_and_gate_d.py`)*.

### CHẶNG E — Các năng lực dùng chung và kho lưu trữ

**PHASE 07 — Tools độc lập với phòng ban**

- [x] **P07.01** — File tools: read/write/list, path scope, không ghi đè ngoài ý muốn; ghi Tool Execution Records với input/output metadata đã lọc secret *(DONE: triển khai `tools.files.read`, `tools.files.write`, `tools.files.list`, `tools.files.delete` tại `tools/files/file_tools.py`, kiểm tra `validate_workspace_path`, ghi nguyên tử chống ghi đè, băm SHA-256, Approval Gate cho xóa tệp và lưu vết tại `tool_executions`; kiểm chứng tại `tests/tools/test_file_tools.py`)*.
- [x] **P07.02** — Code tools: chạy test/script trong sandbox, lưu stdout/stderr có kiểm soát, đo execution duration và exit/error state *(DONE: triển khai `tools.code.run_sandbox`, `sandbox/Dockerfile` và `tools.code.git_inspect` tại `tools/code/code_tools.py` với cờ Docker `--network=none --read-only --cap-drop=ALL`, fail-closed `SANDBOX_UNAVAILABLE` không fallback ra host, cắt gọn + lọc secret stdout/stderr và hỗ trợ `mcp-server-git`; kiểm chứng offline + repo Git thật tại `tests/tools/test_code_and_mcp_tools.py` và live stdio `mcp-server-git`; nhánh chạy container Docker thật đánh dấu `@pytest.mark.live` chờ bật Docker Desktop daemon)*.
- [x] **P07.03** — Browser tools: mở web, chụp ảnh, ghi hành động thật theo phiên được cấp quyền, xuất evidence references *(DONE: triển khai `tools.browser.session` và `tools.browser.interact` tại `tools/browser/browser_tools.py` hỗ trợ Playwright Chromium headless và `@playwright/mcp`, khóa `browser.interact` qua Approval Gate, ghi `action_log`, chụp PNG + SHA-256 + `evd_*` + gắn `untrusted_content=True`; kiểm chứng Playwright Chromium thật trên HTTP server nội bộ + `@playwright/mcp` stdio thật tại `tests/tools/test_research_and_browser_tools.py`)*.
- [x] **P07.04** — Research tools: truy xuất web/API và lưu URL, thời điểm, bằng chứng, ranh giới dữ liệu *(DONE: triển khai `validate_public_http_url` chống SSRF/DNS-rebinding, `tools.research.web_fetch` (`httpx`, `jina_reader`, `mcp_fetch` qua `mcp-server-fetch`) và `tools.research.web_search` (`ddgs`) tại `tools/research/research_tools.py`, lưu `retrieved_at`, `content_sha256`, `evd_*`, `content_trust_level="UNTRUSTED_EXTERNAL_DATA"` và `estimated_cost_usd=None`; kiểm chứng tại `tests/tools/test_research_and_browser_tools.py` và live stdio `mcp-server-fetch`)*.
- [x] **P07.05** — Office tools: đọc/ghi Word, Excel, PDF và tính toán bằng code *(DONE: triển khai 7 công cụ `tools.office.*` gồm `read_docx`, `write_docx`, `read_excel`, `write_excel`, `read_pdf` qua `PyMuPDF`/`pypdf`, `parse_markdown` qua `MarkItDown`/`markitdown-mcp`, và `compute_table` tính toán Python tất định tại `tools/office/office_tools.py`; kiểm chứng tại `tests/tools/test_office_tools.py` và live stdio `markitdown_mcp`)*.
- [x] **P07.06** — Tool Registry & Tool Usage Summary: khả năng, quyền, chi phí, inputs/outputs và tổng hợp lượt dùng công cụ theo Task/Agent (không log nội dung bí mật, không cài công cụ ngẫu nhiên vào host) *(DONE: triển khai `core/tools/` (`models.py`, `registry.py`, `runtime.py`), `storage/db/migrations/0011_tool_registry_and_executions.sql`, `SqliteToolRepository` tại `storage/repositories/tool_repo.py` với trigger bất biến `tool_executions`, `GovernedMcpBridge` tại `tools/mcp_bridge/client.py`, mở rộng `core/governance/evaluator.py` + `core/contracts/event.py`, và 9 manifest phòng ban khuyến nghị tại `agents/departments/*/department.yaml`; kiểm chứng đủ 12 tình huống `TOOL_SPEC.md`, chạy toàn bộ 17 công cụ và ma trận 9 phòng ban tại `tests/tools/`)*.

**PHASE 08 — Storage, Vault & Knowledge**

- [x] **P08.01** — Artifact Registry: task/run/owner/version/hash/content type/đường dẫn cùng lịch sử phiên bản (`artifact version history`) *(DONE: triển khai `storage/db/migrations/0012_vault_artifacts_evidence_knowledge_trash.sql` và `ArtifactVaultService` tại `storage/artifacts/vault.py` liên kết `previous_artifact_id`, đồng bộ bảng `artifacts` và kiểm chứng tại `tests/storage/test_p08_01_02_artifact_vault.py`)*.
- [x] **P08.02** — Kho sản phẩm: lưu, tìm lại, cung cấp khả năng xem trước theo loại file (`file preview capability`) và cung cấp comparison metadata (không tạo diff giả bằng LLM); không nhân bản tùy tiện *(DONE: khử trùng lặp blob theo SHA-256 tại `vault_blobs`, xem trước xác định cho TEXT/DOCX/XLSX/PDF/IMAGE/BINARY, so sánh `llm_generated=False` bằng `difflib.unified_diff` và cấu trúc DOCX/XLSX, kiểm chứng tamper đĩa tại `tests/storage/test_p08_01_02_artifact_vault.py`)*.
- [x] **P08.03** — Kho bằng chứng: QA logs, evidence links, nguồn research, trace, build/test phục vụ truy vết QA Inspection Station *(DONE: bảng `evidence_records` bất biến qua trigger, `EvidenceAndKnowledgeService.record_evidence` và `get_qa_inspection_bundle` tại `storage/knowledge/vault.py`, kiểm chứng tại `tests/storage/test_p08_03_04_evidence_and_knowledge.py`)*.
- [x] **P08.04** — Knowledge retrieval & Metadata search: tìm kiếm theo metadata có phân quyền trước, semantic search chỉ thêm khi có hạ tầng phù hợp *(DONE: `KnowledgeSearchQuery` và `search_knowledge` lọc quyền `_can_access_knowledge` trước khi chấm điểm từ khóa với `semantic_search_enabled=False`, chặn rò rỉ chéo Task tại `tests/storage/test_p08_03_04_evidence_and_knowledge.py`)*.
- [x] **P08.05** — Backup/restore, retention, trash & restore, safe bulk actions (kiểm tra kỹ tình huống dữ liệu dùng chung giữa nhiều Task và bảo vệ file tham chiếu) *(DONE: `trash_artifact`, `restore_artifact`, `purge_artifact` và `restore_backup` qua Approval Gate dùng một lần, `safe_bulk_trash` bảo vệ `artifact_task_references`, sao lưu nóng SQLite + blob kiểm tra SHA-256 trước khi ghi và `prune_expired_backups`, kiểm chứng tại `tests/storage/test_p08_05_backup_trash_and_bulk.py`)*.

**Gate E: PASS (Offline + Local FastAPI TestClient Verified)** — một nhiệm vụ mới sử dụng lại được artifact/tri thức cũ đúng phiên bản, tạo DOCX/XLSX thật và tải về qua API; xóa/restore không mất file của task khác *(triển khai API đọc-chỉ tại `api/artifacts.py`, kiểm chứng E2E tại `tests/storage/test_gate_e_end_to_end.py` và báo cáo kiểm toán tại `docs/reviews/PHASE_08_GATE_E_AUDIT.md`)*.

### CHẶNG F — Chuyển 9 bộ phận từ ý tưởng thành chức năng

**PHASE 09 — Department Behaviors** *(mỗi tiểu phase một bộ phận, chỉ xây chức năng cốt lõi trước; giữ nguyên 9 phòng ban và không đặt logic Mission Control vào riêng một phòng ban)*

- [x] **P09.01 — HR:** quản lý agent, thay role, đề xuất tuyển người, cấp kỹ năng và cung cấp Agent status/capability metadata cho Explorer *(DONE SHA `4d302c7`: triển khai `HrDepartmentService` tại `core/agents/hr.py` và `core/agents/hr_models.py` tái sử dụng trực tiếp `AgentRegistryService` trên `0004_agent_registry.sql` và `AgentRecruitmentService` trên `0009_agent_recruitment.sql` không tạo bảng SQLite trùng lặp; bảo vệ bất biến `core.master`, cưỡng chế `agent.change_department` và `agent.change_permissions` qua `human_operator` kèm Approval Gate, cấp/thu hồi `skills.allowed` fail-closed qua `ApprovedSkillCatalogPort` mặc định rỗng trước Phase 10, đánh giá khoảng trống năng lực trước khi `propose_recruitment`, mở rộng `AgentExplorerSummary` + xuất `HrExplorerCatalog` hợp nhất trạng thái runtime thật từ `RuntimeStateReader` không suy diễn `ACTIVE` thành `RUNNING`; kiểm chứng qua `tests/agents/test_p09_01_hr_department.py` và lưu vết kiểm toán tại `docs/reviews/PHASE_09_P09_01_AUDIT.md`)*.
- [x] **P09.02 — Resources:** đo CPU/RAM/time/token nếu engine trả số liệu; theo dõi ngân sách, chi phí và trạng thái quota theo Provider, Project/Billing Scope, `connection_id` và `model_id` (đặt `null` + `UNAVAILABLE_FROM_PROVIDER` nếu thiếu; không mặc định 2 key có 2 quota riêng); đề xuất phân bổ và kiểm kê sau run *(DONE SHA `9f31d92`: triển khai `ResourcesDepartmentService` tại `core/departments/resources.py` cùng `DefaultHostMetricsSampler`, `QuotaScopeRecord`, `evaluate_connection_quota_isolation`, `recommend_allocation` và `compile_post_run_inventory` giữ `null` kèm nhãn `UNAVAILABLE_FROM_PROVIDER` khi thiếu dữ liệu chi phí/quota, xuất báo cáo Excel kiểm kê và phát thông báo `RESOURCE_WARNING` khi vượt ngưỡng; kiểm chứng qua `tests/departments/test_p09_02_04_departments.py` và lưu vết tại `docs/reviews/PHASE_09_GATE_F_AUDIT.md`)*.
- [x] **P09.03 — Service/UX:** làm rõ yêu cầu, nhận phản hồi người dùng (feedback/chỉnh sửa), so sản phẩm với brief *(DONE SHA `9f31d92`: triển khai `ServiceUxDepartmentService` tại `core/departments/service_ux.py` với `clarify_brief`, `record_user_feedback` và `compare_deliverable_against_brief` gắn cờ `qa_substitute=False` không thay thế QA; kiểm chứng qua `tests/departments/test_p09_02_04_departments.py`)*.
- [x] **P09.04 — Marketing:** một skill nghiên cứu/lập kế hoạch/content có đầu ra thật, không hardcode mọi task *(DONE SHA `9f31d92`: triển khai `MarketingDepartmentService` tại `core/departments/marketing.py` chạy `run_campaign_workflow` gọi `tools.research.web_search` và `web_fetch` gắn nhãn `UNTRUSTED_EXTERNAL_DATA`, sinh kế hoạch động theo brief và xuất tạo phẩm `.md`/`.docx` thật trong workspace; kiểm chứng qua `tests/departments/test_p09_02_04_departments.py`)*.
- [x] **P09.05 — IT/R&D:** tạo project/code và kiểm thử trong workspace cách ly; không tự thay mã production *(DONE SHA `9f31d92`: triển khai `ItRdDepartmentService` tại `core/departments/it_rd.py` với `write_isolated_files`, `run_sandbox_tests` và `ItProductionMutationError` chặn ghi đè các thư mục production được bảo vệ; kiểm chứng qua `tests/departments/test_p09_05_07_departments.py`)*.
- [x] **P09.06 — Reception:** lắng nghe yêu cầu mới/sự kiện phát sinh, định tuyến hoặc báo động lên Master; đóng góp phân loại cảnh báo, thông báo và đầu việc cho Action Inbox *(DONE SHA `9f31d92`: triển khai `ReceptionDepartmentService` tại `core/departments/reception.py` phân loại 5 mức `QUEUED | APPENDED | ANOMALOUS | EMERGENCY | APPROVAL_REQUIRED`, định tuyến mục tiêu, khử trùng lặp cảnh báo và tạo `ActionInboxItem` qua `NotificationStorePort`; kiểm chứng qua `tests/departments/test_p09_05_07_departments.py`)*.
- [x] **P09.07 — Process/Skills:** ghi nhận lỗi, công cụ, thời gian và lịch sử cải tiến sau mỗi task, đề xuất skill khi gặp mẫu lặp *(DONE SHA `9f31d92`: triển khai `ProcessDepartmentService` tại `core/departments/process.py` với `record_task_retrospective` và `detect_patterns_and_propose_skills` luôn giữ `benchmark_status="NOT_BENCHMARKED"` cùng `approved_for_production=False`; kiểm chứng qua `tests/departments/test_p09_05_07_departments.py`)*.
- [x] **P09.08 — Operations/QA:** kiểm chứng độc lập, xuất trạng thái xác minh và evidence (`PASS`/`FAIL`/`UNVERIFIED`), cảnh báo lỗi và từ chối PASS thiếu chứng cứ *(DONE SHA `9f31d92`: triển khai `QaDepartmentService` tại `core/departments/qa.py` với `inspect_bundle`, `verify_deliverables` cưỡng chế độc lập `auth_context.actor_id != producer_agent_id` và quyền `trusted_verifier`/`human_operator`, `QaEvidenceRequiredError`, kiểm tra SHA-256, `EvidenceRecord` bất biến cùng `ArtifactVaultService.update_verification_status` tại `storage/artifacts/vault.py` ghi `qa.verification_recorded` nguồn `qa_verifier`; kiểm chứng qua `tests/departments/test_p09_08_09_departments.py`)*.
- [x] **P09.09 — Vault:** luồng nộp tài liệu, gắn metadata, quản lý dữ liệu hồ sơ/phiên bản, truy xuất và giao lại artifact cũ *(DONE SHA `9f31d92`: triển khai `VaultDepartmentService` tại `core/departments/vault.py` với `submit_document`, `get_version_history_with_preview`, `compare_versions` và `reuse_artifact_in_task` qua `ArtifactVaultPort` cùng `KnowledgeVaultPort`; kiểm chứng qua `tests/departments/test_p09_08_09_departments.py`)*.

**Gate F (`OFFLINE_INTEGRATION_VERIFIED`, SHA `9f31d92`):** giao 3 đề bài khác loại (code / research / Office), Master huy động 3 nhóm tối thiểu khác nhau qua `MasterPlanningService` + `DynamicTeamBuilderService`, QA xác minh độc lập và giao sản phẩm thật `VERIFIED` qua `CollaborationDeliveryService.compile_master_delivery`, không yêu cầu mọi phòng ban cùng tham gia; đã kiểm chứng offline qua `tests/departments/test_gate_f_end_to_end.py` với test double cho backend tìm kiếm/HTTP/lệnh, chi tiết tại `docs/reviews/PHASE_09_GATE_F_AUDIT.md`.

### CHẶNG G — Tự học, phản ứng nhanh và phân bổ tài nguyên

**PHASE 10 — Continuous Improvement (phương án C)**

- [x] **P10.01** — Mỗi task tạo bản tóm tắt thực thi bằng dữ liệu: steps, errors, fixes, tools, time, source, cost nếu biết, kèm skill usage history.
- [x] **P10.02** — Tìm pattern từ nhiều task: lỗi lặp, thao tác dư, kỹ năng thiếu và đề xuất cải tiến (suggested improvements) dựa trên dữ liệu kiểm tra được.
- [x] **P10.03** — Skill candidate: điều kiện dùng, inputs/outputs, rủi ro, thử nghiệm và version.
- [x] **P10.04** — IT + QA kiểm chứng candidate bằng benchmark A/B trên fixture và lưu benchmark status minh bạch.
- [x] **P10.05** — Master đề xuất kích hoạt (pending skill approvals); người dùng duyệt khi skill thay quyền, code hoặc workflow nhạy cảm; lưu improvement outcomes và rollback được.

**PHASE 11 — Interrupts & Resources**

- [x] **P11.01** — Nhận yêu cầu mới khi task cũ đang chạy, không mất dữ liệu/nhầm conversation.
- [x] **P11.02** — Phân loại mức khẩn, tác động, phát sinh notification theo chính sách severity & deduplication (không tạo thông báo lặp vô hạn) và lựa chọn Agent cần hỏi; khẩn cấp báo Master.
- [x] **P11.03** — Scheduler có giới hạn concurrency/rate/quota theo từng phạm vi kết nối hợp lệ, hỗ trợ hàng đợi, hiển thị task queue visibility, active execution tracking và scheduled task metadata cho Lịch làm việc thật (cấm xoay vòng key để né giới hạn Provider).
- [x] **P11.04** — Resource ledger: thời gian, bộ nhớ, chi phí báo cáo được gắn `provider_id`/`connection_id`/`model_id`, phát budget warnings và quota alerts; ước lượng phải có nhãn.
- [x] **P11.05** — Sau task, tài nguyên được dọn an toàn, kiểm kê và gửi dữ liệu học hỏi cho Process.

**Gate G (`PASS` — Offline End-to-End Verified):** đang xử lý task A, người dùng bổ sung task B; Reception tiếp nhận, Master quyết định ưu tiên; task A không bị ghi đè; nhiệm vụ hoàn thành có đánh giá tài nguyên và cải tiến.

### CHẶNG G.5 — Tích hợp Runtime và Sẵn sàng Vận hành (Backend Readiness Bridge)

**PHASE 11.5 — APPLICATION INTEGRATION & RUNTIME READINESS** *(DONE — `OFFLINE_E2E_VERIFIED`; đặc tả tại [PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md](PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md), tài liệu vận hành tại [RUNTIME_ARCHITECTURE.md](operations/RUNTIME_ARCHITECTURE.md) và [RUNTIME_OPERATIONS_RUNBOOK.md](operations/RUNTIME_OPERATIONS_RUNBOOK.md))*

- **Mục tiêu:** Hợp nhất các phân hệ đã xây dựng ở `PHASE 01`–`11` qua Application Composition Root, Unified Runtime và đường ống thực thi 20 bước có kiểm soát Lease, Budget, Interrupt, Persistence/Recovery, Process Handoff, Event Timeline và Read Models sẵn sàng cho `PHASE 12`.
- **Phụ thuộc:** Sau khi `PHASE 01`–`11` đạt `Gate A`–`Gate G`; là tiền điều kiện mở khóa trực tiếp cho `PHASE 12 — API & Realtime`.
- **Trạng thái hiện tại:** `DONE` *(toàn bộ 12 work packages `11.5-A`–`11.5-L` đã triển khai và kiểm chứng 15 kịch bản E2E ở mức `OFFLINE_E2E_VERIFIED`; mở khóa trực tiếp `PHASE 12`)*.
- **Work Packages (`11.5-A`–`11.5-L`):**
  - [x] **P11.5-A (`P0`)** — Application Composition Root: khởi tạo `ApplicationConfig`, một `SQLiteRepositoryStore` duy nhất mỗi vòng đời, DI graph tường minh ngoài `core/` tuân thủ AST boundary và shutdown sạch.
  - [x] **P11.5-B (`P0`)** — Unified Runtime: thay thế đường chạy `run_master_worker_spike` trong `CustomAgentRuntime` bằng `UnifiedAgentRuntime` và `ApplicationCoordinator` điều phối đường ống 20 bước thực tế.
  - [x] **P11.5-C (`P0`)** — Scheduler, Lease & Worker Preflight: bổ sung `fencing_token`, heartbeat/renewal, TTL expiration recovery và giữ `run_execution_preflight` thuần read-only `20` checks (thêm lease & budget, tiêu thụ single-use approval một lần trong `initialize_worker_session`).
  - [x] **P11.5-D (`P0`)** — Resource Budget Integration: kiểm tra ngân sách nguyên tử tại Bước 8 (`BEGIN IMMEDIATE`), ghi usage ledger tức thời sau từng invocation tại Bước 11, tổng hợp tại Bước 17, tách scope `TASK`/`PROJECT` khỏi scheduler bucket, loại bỏ `_scopes`/`_inventories` RAM-only và giữ nguyên `null` khi thiếu dữ liệu Provider.
  - [x] **P11.5-E (`P0`)** — Interrupt Runtime Integration: nối 6 hành động `PAUSE` (ánh xạ về `BLOCKED` kèm hold metadata), `CANCEL`, `REPLAN`, `REASSIGN`, `BLOCK`, `RESUME` từ `InterruptRoutingService` tới `WorkflowLifecycleController` và worker handle thật qua 5 mốc xử lý.
  - [x] **P11.5-F (`P0`)** — Persistence & Recovery: đồng bộ `ConnectionRegistry` với bảng SQLite `connections` không lưu secret thô và triển khai `StartupRecoveryService` phục hồi `7` hạng mục (task/run dở dang, lease quá hạn, stale worker, reservation, phát hiện `PENDING_PROCESS_LINK`, cleanup sót và interrupt mở).
  - [x] **P11.5-G (`P0`)** — Error Handling, Retry & Idempotency: chuẩn hóa phân loại lỗi, backoff giới hạn, kích hoạt `idempotency_keys` trên intake/ledger/delivery/cleanup và khóa auto-retry cho thao tác `safe_retry=False` chưa rõ phản hồi Provider.
  - [x] **P11.5-H (`P1`)** — Process Handoff & Learning Recovery: bổ sung `ProcessLearningReconciler` đọc `PENDING_PROCESS_LINK` tạo `TaskRetrospective` chống trùng mà không sửa trái trigger append-only trên `process_learning_handoffs` (`0020`).
  - [x] **P11.5-I (`P0`)** — Event Timeline & Observability: mở rộng `ActivityTimelineProjection` cho toàn bộ execution pipeline events, chuẩn hóa `correlation_id`/`trace_id`, structured logging và `allowlisted_details` đã redact trước `PHASE 12`.
  - [x] **P11.5-J (`P0`)** — Provider & Engine Management: bootstrap `EngineRegistry`, đồng bộ connection metadata bền vững, health probe trung thực dựa trên `discover()` và capability matching fail-closed.
  - [x] **P11.5-K (`P0`)** — API-ready Contracts & Read Models: chuẩn hóa 11 command/query DTO và Application Facade để `PHASE 12` nối vào `api/` không mang logic điều phối trong HTTP controller và không phụ thuộc `11.5-H`.
  - [x] **P11.5-L (`P0`)** — E2E Testing & Documentation: hoàn thiện `14` kịch bản E2E `P0` bắt buộc (cộng Scenario `#11` `P1` cho `G11`), tách bạch mock với live verification và cập nhật tài liệu vận hành + audit report.
- **Gates (`G1`–`G15`) & Exit Criteria:** Toàn bộ `15` cổng (`G1`–`G15` gồm cả `14` cổng `P0` và `G11` `P1`) cùng `15` kịch bản E2E đã đạt `OFFLINE_E2E_VERIFIED` (mã nguồn và bộ test kiểm chứng tại `a5bd974`, kiểm toán tổng hợp tại `docs/reviews/PHASE_11_5_AUDIT.md`). Chi tiết từng gate và tiêu chí thoát xem tại [PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md](PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md).

> **Giải thích thống kê tiến độ sau khi hoàn tất `PHASE 11.5`:** Sau khi hoàn tất toàn bộ `12` work packages `P11.5-A`–`P11.5-L`, tổng tiến độ tiểu phase/gói việc đạt `100/133` mục đã `DONE` (`PHASE 00`–`11` gồm `88` mục và `PHASE 11.5` gồm `12` mục), còn lại `33` mục chờ ở `PHASE 12`–`17` (tổng dòng checklist toàn file là `100/139` tính cả `6` câu hỏi mở tại Mục 5).

### CHẶNG H — Giao diện thật, sau đó mới 3D

**PHASE 12 — API & Realtime** *(cung cấp DTO và read model thống nhất cho Mission Control, tránh duplicate logic)*

- [x] **P12.01** — HTTP endpoints / unified read models: overview, projects/tasks/checklist, activity timeline, notifications/action inbox, agents/runtime status, meetings, resource usage, provider connections, artifacts/versions/comparison/preview, trash/restore, approvals, skills, QA evidence và global search.
- [x] **P12.02** — SSE/WebSocket event stream dựa trên event journal (có reconnect, dedupe và đồng bộ snapshot với event stream).
- [x] **P12.03** — API auth/local policy: mọi hành động nhạy cảm qua Permission Manager và Approval Gate; không công khai quyền tool, `credential_ref` nội bộ hoặc secrets sang browser; endpoint cấu hình Connection chỉ trả tên, trạng thái và chuỗi nhận diện đã che *(xác minh offline qua `tests/api/`)*.

**PHASE 13 — Giao diện 2D vận hành trước** *(Notifications và Global Search là năng lực dùng chung của App Shell; Mission Control Home tổng hợp từ cùng nguồn dữ liệu)*

- [x] **P13.01** — App shell + navigation: Mission Control Home (7 khu vực Overview, My Tasks, Resource Snapshot, Action Required, Recent Deliveries, Activity Timeline, Global Search), thanh thông báo dùng chung, truy cập cài đặt hợp lệ, responsive trên màn hình lớn và nhỏ.
- [x] **P13.02** — Chat với Master: chat gắn Task/Project, attachment, plan display, stream, interrupt, cancel; lịch sử đúng phiên và deep-link thẳng tới Checklist, Artifact và QA.
- [x] **P13.03** — Task dashboard: Task Checklist Board (số bước/tổng bước, không suy đoán `%`), Kanban đồng bộ runtime (kéo/thả theo guard), Task Timing (tính từ timestamp gốc), Activity Journal gốc, Scheduler view (chỉ khi có Scheduler thật), QA summary, log và retry/failure display.
- [x] **P13.04** — Agent & department explorer: chọn nhân viên xem capabilities, department, runtime status thực tế (tách với registry), model/provider metadata hợp lệ, Engine/Session status (không báo `Online` giả) và các Task liên quan.
- [x] **P13.05** — Meeting room 2D: ai tham gia, agenda, transcript/events, ý kiến, phản biện, quyết định Master, bằng chứng và action items.
- [x] **P13.06** — Approval center & Action Inbox: tách biệt thông báo đọc với hộp thư việc cần quyết định (duyệt lệnh, câu hỏi Master, thiếu file, QA fail, thiếu cấu hình), risk summary, thao tác approve/reject và decision history.
- [x] **P13.07** — Vault UI (Artifact Cabinet): tìm/lọc/xem trước theo định dạng/tải artifact theo task và phiên bản, QA inspection & evidence links, Comparison board (diff xác định/metadata, không LLM bịa diff), Trash & restore kèm xử lý hàng loạt có xác nhận và bảo vệ tệp dùng chung.
- [x] **P13.08** — Resource, connection & incident dashboard: Usage Monitor & Cost (tách nguồn dữ liệu, giữ nguyên `null` / `Không có dữ liệu từ Provider`), Provider/Connection BYOK manager cho phép thêm, đặt tên, bật/tắt và kiểm tra kết nối mở rộng tùy chọn như Gemini/OpenAI/Ollama bên cạnh Engine chính Antigravity (không lộ key thô hay `localStorage`), Engine status, incident history, resource warnings và bảng cài đặt hợp lệ *(xác minh browser E2E qua `tests/integration/test_phase_13_gate_h_ui_e2e.py`)*.

**Gate H:** toàn bộ một nhiệm vụ đa agent chạy **qua UI**, dùng engine thật, thao tác được, có kết quả tải được và có thể can thiệp giữa chừng; người dùng theo dõi được từ lúc giao việc đến khi hoàn thành, truy cập checklist, thông báo, usage, QA và artifact mà không cần tra cứu thủ công trong log hoặc các thư mục hệ thống. Nếu chưa qua gate này thì 3D chỉ được làm prototype tách biệt. **Trạng thái Gate H:** `PASS (OFFLINE_BROWSER_E2E_VERIFIED)` — đã kiểm chứng đầu-cuối trên Chromium Playwright với FastAPI + SQLite + `_GateHControllableAdapter`; bài test opt-in live `agy.exe` (`test_phase_13_gate_h_live_antigravity_ui_e2e`) giữ chế độ chạy thủ công qua `AI_VILLAGE_RUN_LIVE=1`.

**PHASE 14 — Thế giới văn phòng 3D** *(chỉ ánh xạ vật thể lên các bảng 2D đã có, không chứa logic nghiệp vụ riêng)*

- [x] **P14.01** — 3D scene shell + camera + di chuyển cơ bản + chế độ chuyển đổi 2D/3D; không gắn logic AI vào animation.
- [x] **P14.02** — Sơ đồ phòng ban từ Agent Registry, không hardcode phòng ban trong scene.
- [x] **P14.03** — Avatar/nhân viên từ dữ liệu Agent Registry, trạng thái idle/running/blocked/in_meeting gắn sự kiện thật (không tự tạo hoạt ảnh đang làm việc giả).
- [x] **P14.04** — Phòng họp: sự kiện họp thật quyết định nhân vật tham gia và trạng thái Bàn họp (`mc.meeting_room`).
- [x] **P14.05** — Đồ vật tương tác & liên kết 2D: ánh xạ đủ 18 thành phần chức năng (`Bảng trắng`, `Bảng ghim công việc`, `Màn hình trung tâm`, `Màn hình thống kê`, `Đồng hồ treo tường`, `Chuông/đèn cảnh báo`, `Khay thư`, `Lịch treo tường`, `Bàn họp`, `Bàn kiểm định`, `Tủ hồ sơ`, `Bảng đối chiếu`, `Sổ nhật ký`, `Tủ máy chủ`, `Bảng cấu hình`, `Thùng rác`, `Bảng tra cứu`, `Bàn Master`); click vật thể/nhân viên/phòng chỉ xác định `component_id`/`action_id` để mở bảng 2D tương ứng dùng chung API/Store và Permission Manager.
- [x] **P14.06** — Kiểm hiệu năng, giảm tải GPU và fallback sang UI 2D khi cần (không ép buộc dùng 3D cho bất kỳ tác vụ cốt lõi nào).

**Gate I:** 3D phản chiếu cùng event/session/object state với UI 2D; reload đồng nhất; không dựng hoạt cảnh hoặc tiến độ “đang làm” giả; không có logic nghiệp vụ riêng trong 3D. **Trạng thái Gate I:** `PASS (OFFLINE_BROWSER_E2E_VERIFIED)` — đã kiểm chứng đầu-cuối trên Chromium Playwright tại `tests/integration/test_phase_14_gate_i_village3d_e2e.py` cùng 15 asset GLB Kenney CC0 và 10 hồ sơ nhân sự từ Agent Registry.

### CHẶNG I — Vận hành, nghiệm thu và bàn giao

**PHASE 15 — Quality & Reliability**

- [x] **P15.01** — Unit/contract tests: event schemas, checklist/kanban mapping, task state, role/permission (`tests/quality/test_p15_01_unit_contracts.py`).
- [x] **P15.02** — Integration: CLI/API/multi-provider/multi-connection/mock, fallback hợp lệ, xử lý `TOOL_UNSUPPORTED_BY_PROVIDER`, two-key Gemini không giả định quota độc lập, session isolation, cancellation, restart/reconnect không sai dashboard (`tests/quality/test_p15_02_multi_provider_integration.py`); các ca HTTP live `test_live_alternative_api_provider_gemini` và `test_live_provider_switching_without_core_changes` tại `tests/integration/test_engine_provider_contract_live.py` giữ chế độ opt-in qua `AI_VILLAGE_RUN_LIVE=1` khi có credential hợp lệ.
- [x] **P15.03** — Fault injection: timeout, quota, network, DB rollback, file shared, agent crash, không rò rỉ hoặc sai lệch notification/dedupe (`tests/quality/test_p15_03_fault_injection.py`).
- [x] **P15.04** — Browser E2E: Mission Control Home, chat, checklist, kanban, usage (không bịa số liệu / `null` giữ nguyên), notifications dẫn đúng đối tượng, action inbox, meeting, QA evidence liên kết đúng artifact version, comparison, global search tuân quyền, trash/restore & batch delete có xác nhận không mất file Task khác, 2D/3D đồng bộ (`tests/quality/test_p15_04_browser_e2e_comprehensive.py`).
- [x] **P15.05** — Security: workspace isolation, secret leakage (bao gồm credential BYOK không lọt vào manifest/log/API/browser), unsafe command permission, backup/restore (`tests/quality/test_p15_05_security_and_backup.py`).

**PHASE 16 — Nghiệm thu nghiệp vụ live**

- [x] **P16.01 — Coding:** yêu cầu tạo ứng dụng nhỏ → IT code thật → QA thử → Master bàn giao source và log (`tests/acceptance/test_p16_01_coding_live.py`).
- [x] **P16.02 — Office:** cung cấp Excel lớn → tính bằng code → xuất Word/Excel → đối chiếu giá trị độc lập (`tests/acceptance/test_p16_02_office_live.py`).
- [x] **P16.03 — Research:** câu hỏi mới đa lĩnh vực → tìm nguồn thật → trích dẫn có locator → bàn giao (`tests/acceptance/test_p16_03_research_live.py`).
- [x] **P16.04 — Họp & phản biện:** hai Agent nêu bất đồng thực chất và xử lý bằng bằng chứng (`tests/acceptance/test_p16_04_meeting_debate_live.py`).
- [x] **P16.05 — Phản ứng nhanh:** bổ sung yêu cầu giữa lúc chạy → Reception báo đúng người → Master quyết định (`tests/acceptance/test_p16_05_rapid_response_live.py`).
- [x] **P16.06 — Self-improvement:** chạy các task tương tự → tạo skill candidate → benchmark → phê duyệt hoặc từ chối (`tests/acceptance/test_p16_06_self_improvement_live.py`).
- [x] **P16.07 — Bàn giao & Mission Control End-to-End:** giao nhiệm vụ nhiều bước cho Master và xác minh xuyên suốt 11 bước trên Mission Control (Checklist được tạo -> Task hiện ở Home -> phân công Agent -> Timeline ghi nhận việc thật -> Usage hiện số liệu có nguồn hoặc `Không có dữ liệu từ Provider` -> Notification xuất hiện khi sự cố -> Action Inbox hiện yêu cầu duyệt -> QA kiểm chứng -> Artifact bàn giao -> tìm lại, xem lịch sử và đối chiếu phiên bản -> reload không sai lệch, chạy cả 2D và 3D; `tests/acceptance/test_p16_07_mission_control_e2e_live.py`).

**PHASE 16.5 — Continuous Learning & General Capability Development**

- [x] **P16.5-01 — Migration 0024 & Experience Capture (`252e15e`, `425203b`):** thêm 6 bảng học tập (`learning_experiences`, `capabilities`, `capability_assessments`, `learning_campaigns`, `learning_campaign_tasks`, `skill_compatibility_matrix`), SQL rollback (`docs/operations/sql/0024_continuous_learning_engine_rollback.sql`), giữ thuần AST lớp `core/learning/` và gắn hook `ExperienceCaptureService` cuối thực thi kèm Vault artifact/evidence lookup.
- [x] **P16.5-02 — Capability Registry 7 cấp & Persistent Campaigns (`252e15e`):** seed 29 năng lực đa lĩnh vực từ L1 đến L7 trên 9 phòng ban gắn đúng 17 công cụ chuẩn Phase 07, cùng `LearningCampaignService` hỗ trợ checkpoint/resume, giới hạn retry/lỗi liên tiếp và tự dừng an toàn khi chạm hạn mức tài nguyên.
- [x] **P16.5-03 — Autonomous Task Generator & Process -> Skill Reuse (`19c4e9c`, `425203b`):** tạo `AutonomousTaskGenerator` chống lặp SHA-256, `SkillFactoryOrchestrator` tái sử dụng Phase 10 Method C (`CANDIDATE` -> IT review -> QA A/B benchmark -> Approval Center, không tự phê duyệt), tích hợp `AntigravitySkillBridge` và `GoogleGeminiAdapter` system context injection.
- [x] **P16.5-04 — Learning HTTP API, CLI Runner & Mission Control UI (`19c4e9c`, `425203b`):** bổ sung `/api/v1/learning/*`, `/api/v1/skills/*`, `/api/v1/resources/budgets`, `python -m api.learning_cli` (hỗ trợ `--direct` và background polling), tab `Học tập & Năng lực` (`LearningHubView.jsx`) và nâng cấp `SkillLibraryView.jsx`.
- [x] **P16.5-05 — Live Training Wave #1, Browser UI Audit & Acceptance (`425203b`):** xác minh live trên `agy.exe` qua chiến dịch `cmp_ac1d4dc565db48` (6 task, 2 hoàn tất `VERIFIED_PASS`, 5 Skill Candidate hoàn tất review+benchmark chờ duyệt tại Approval Center, Playwright UI 0 lỗi console/HTTP, full suite `443 passed, 54 skipped`). Cross-model live `GoogleGeminiAdapter` giữ trạng thái `BLOCKED_BY_ENVIRONMENT` do thiếu biến khóa API.

**PHASE 17 — Distribution & Documentation** (`DONE`, `e01cdce`, `Gate cuối: PASS`)

- [x] **P17.01** — Một lệnh khởi động local (`api/launcher.py`, `start-ai-village.ps1`, `pyproject.toml`), phát hiện dependencies (`doctor`) và hiển thị lỗi rõ ràng (`e01cdce`).
- [x] **P17.02** — Config examples cho Engine chính Antigravity và cấu hình mở rộng tùy chọn cho nhiều API Provider / multi-connection tại `docs/config/examples/` và `.env.example` dùng `credential_ref`, không đóng gói secrets (`e01cdce`).
- [x] **P17.03** — Hướng dẫn vận hành Mission Control tại `docs/operations/MISSION_CONTROL_USER_GUIDE.md` và Quickstart tại `README.md`, bao gồm đọc usage/null, notifications, khôi phục artifact, Provider connections, backup/restore, quyền và xử lý lỗi UI/Realtime (`e01cdce`).
- [x] **P17.04** — Release package xác định (`api/release.py`), source hash (`e78f0460a029f649c2a81a9dd017d998ea8e901ae28b0972a72f360000eec5ac`), `ai-village-v0.17.0-e01cdce.zip` (`archive_sha256: 09655d59667b4b8b28cbd5b8511ffeff391dd4017c0e276c6081261456387782`, `verified: true`) và báo cáo nghiệm thu `docs/reviews/PHASE_17_RELEASE_ACCEPTANCE_REPORT.md` (`e01cdce`).

**Gate cuối (`PASS`):** hệ thống **thực sự nhận việc mới, dùng công cụ, các Agent trao đổi và tạo sản phẩm sử dụng được**, QA xác minh bằng chứng; nhiệm vụ đang chạy/đang lỗi/hết quota được mô tả trung thực (`null` khi provider không trả usage/chi phí); không còn lỗi nghiêm trọng đã biết trong phạm vi offline và Antigravity CLI live (`470 passed, 54 skipped`). Khóa API ngoài (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) và Docker sandbox trên máy trạm giữ ghi nhận `BLOCKED_BY_ENVIRONMENT`.

---

## 4. Các mốc sản phẩm có thể xem và quyết định tiếp

| Milestone | Sau phase | Thành quả thấy được | Có được làm 3D chưa? |
| --- | --- | --- | --- |
| **M0** | 00–01 | Repo sạch, folder rõ ràng, roadmap | Chưa |
| **M1** | 02–03 | Antigravity làm file thật, giao nhận và stream event | Chưa |
| **M2** | 04–06 | Task có state, Master + Worker phối hợp/họp | Chưa |
| **M3** | 07–11 | Các phòng ban có chức năng, Tool/Skill/Vault, học từ việc, phản ứng nhanh | Chưa ưu tiên |
| **M4** | 12–13 | Giao diện 2D vận hành đầy đủ với tác vụ live | Có thể bắt đầu 3D |
| **M5** | 14–15 | Văn phòng 3D phản chiếu trạng thái thật, test ổn định | Đang hoàn thiện |
| **M6** | 16–17 | Nghiệm thu đa lĩnh vực và bản bàn giao | Sẵn sàng sử dụng/đi thi nếu gate đạt |

*Ghi chú cập nhật lộ trình: `PHASE 11.5` được đăng ký làm pha cầu nối tích hợp backend giữa `M3` (`07–11`) và `M4` (`12–13`), bắt buộc hoàn tất trước khi mở khóa `PHASE 12`.*

## 5. Các quyết định còn chờ m duyệt (KHÔNG tự coi là đã chốt)

- [ ] Tên dự án chính thức: `AI Village` hay tên khác.
- [ ] Đường dẫn repo mới: đề xuất `C:\DoCho\AI-Village`.
- [x] Trình bày 3D: bản đồ làng gồm các cụm nhà thấp tầng nối bằng lối đi sân vườn pastel, cho phép chuyển đổi tự do giữa 2D và 3D (`PHASE 14` / [VILLAGE_3D_OFFICE_SPEC.md](architecture/VILLAGE_3D_OFFICE_SPEC.md)).
- [ ] Quyền Master mặc định: tự động trong workspace; phê duyệt riêng cho quyền/cost/dữ liệu thật.
- [x] CrewAI: chưa khóa sử dụng, giữ kiến trúc `custom_orchestrator` đã xác minh tại `ADR-0002`.
- [x] Công nghệ UI 3D: sử dụng Three.js thuần (`three` + `GLTFLoader` + `OrbitControls` + `AnimationMixer`) bọc trong React để tương thích tốt React 19 và fallback 2D nhẹ.

## 6. Quy định triển khai một tiểu phase

Mọi tiểu phase phải theo thứ tự: **đọc trạng thái → xác định đúng scope → làm đúng một việc → chạy test liên quan → kiểm diff → ghi evidence → commit → cập nhật PROGRESS.md**. Nếu ảnh hưởng nhiều folder, tách thành tiểu phase chuẩn bị contract, triển khai adapter, sau đó tích hợp; không dùng một prompt để thay toàn bộ codebase.

**Công việc tiếp theo hiện tại:** Đã hoàn tất **toàn bộ lộ trình `133/133` hạng mục công việc từ Chặng A đến Chặng I (`PHASE 17` — `e01cdce`, `P17.01`–`P17.04`, `Gate cuối: PASS`)**; báo cáo nghiệm thu phát hành nằm tại `docs/reviews/PHASE_17_RELEASE_ACCEPTANCE_REPORT.md`. Hệ thống sẵn sàng khởi chạy bằng `python -m api.launcher` hoặc `.\start-ai-village.ps1` và có thể kích hoạt thêm API đa mô hình hoặc chạy tiếp Wave 5 khi cần.

---

## 7. Nhật ký thực thi các Phase (Execution Log)

### P01 — Khởi tạo cấu trúc thư mục AI Village
ID: P01
Status: DONE
Scope: Khởi tạo 14 thư mục cấp cao theo kiến trúc hệ thống
Git SHA: 29e0662
Acceptance: 14 thư mục cấp cao tồn tại trên hệ thống, 11 thư mục kỹ thuật chứa file .gitkeep, không tạo mã nguồn hay thư mục con ngoài phạm vi
Tests / Evidence: Lệnh PowerShell Get-ChildItem xác nhận đủ 14 thư mục, đồng bộ thành công lên remote GitHub
Blocking issue: Không có
Next: P02 — Khởi tạo tài liệu nền tảng AI Village

### P02 — Khởi tạo tài liệu nền tảng AI Village
ID: P02
Status: DONE
Scope: README.md, AGENTS.md, .gitignore
Git SHA: d1270da (Lưu ý: commit hoàn tất trên nhánh main sau khi bổ sung quy tắc đồng bộ là caef2c1)
Acceptance: 
- README.md: Mô tả mục tiêu, kiến trúc Multi-Agent linh hoạt, vai trò Master, 9 nhóm chức năng, Antigravity engine, cấu trúc 14 thư mục và nguyên tắc phát triển theo từng phase.
- AGENTS.md: Quy định 11 nguyên tắc phát triển bắt buộc cho coding agent, bao gồm tự động push lên Git khi hoàn tất.
- .gitignore: Thiết lập quy tắc loại trừ secrets, cache, logs, database, runtime, dependencies và bảo toàn file markdown của Agent và Skill.
Tests / Evidence: Kiểm tra tệp tin thực tế tại thư mục gốc, xác nhận không chứa secret hay code nghiệp vụ
Blocking issue: Không có
Next: P01B.01 — Tiêu chuẩn định nghĩa AI Agent (Agent Specification)

### P01B.01 — Tiêu chuẩn định nghĩa AI Agent (Agent Specification)
ID: P01B.01
Status: DONE
Scope: docs/standards/AGENT_SPEC.md
Git SHA: 715976b (mã commit ban đầu trước khi đồng bộ là 468ac66)
Acceptance: 
- Thiết lập đầy đủ 16 khía cạnh định nghĩa Agent: Identity, Mission, Capabilities, AI Engine, Session, Memory, Skills, Tools, Permissions, Task Lifecycle, Communication, Handoff, Quality, Error Handling, Dynamic Registration, Security Boundaries.
- Phân biệt rõ cấu hình tĩnh (Static Manifest) và trạng thái động (Runtime State).
- Quy định bảng trường dữ liệu bắt buộc, tùy chọn, kiểu dữ liệu và ràng buộc validation.
- Bổ sung hồ sơ minh họa mẫu cho vai trò IT Code Reviewer.
- Đảm bảo tính tương thích với CrewAI nhưng không phụ thuộc vào framework này.
Tests / Evidence: Tệp docs/standards/AGENT_SPEC.md tồn tại, kiểm tra cú pháp và cấu trúc dữ liệu đạt yêu cầu
Blocking issue: Không có
Next: P01B.01-R — Rà soát và chuẩn hóa Agent Spec

### P01B.01-R — Rà soát và chuẩn hóa Agent Spec
ID: P01B.01-R
Status: DONE
Scope: docs/standards/AGENT_SPEC.md, docs/PROGRESS.md
Git SHA: a7d377d (mã commit ban đầu trước khi đồng bộ là 3693066)
Acceptance: 
- Thống nhất 100% tên trường giữa phần mô tả chi tiết, bảng Static Manifest Schema và ví dụ minh họa YAML.
- Bổ sung trạng thái BLOCKED vào Task Lifecycle để phân biệt với FAILED và WAITING_APPROVAL; quy định trạng thái do Agent Runtime xác nhận độc lập thay vì tin lời mô hình.
- Cho phép mở rộng Department Registry ngoài 9 phòng ban mặc định.
- Phân biệt số liệu tài nguyên thực tế với số liệu không có từ provider; nghiêm cấm tạo token usage giả.
- Xác lập rõ quyền phát triển phần mềm của IT Agent: được phép sửa code trong workspace hoặc nhánh dev trong sandbox; tuyệt đối không tự sửa production.
- Khớp nối hoàn toàn ví dụ YAML với schema định nghĩa.
- Đối chiếu và cập nhật chính xác lịch sử commit SHA.
Tests / Evidence: Tệp docs/standards/AGENT_SPEC.md được rà soát và chuẩn hóa, không có từ cấm, không có vi phạm quy tắc
Blocking issue: Không có
Next: P01B.02 — Tiêu chuẩn định nghĩa phòng ban (Department Specification)

### P01B.02 — Tiêu chuẩn định nghĩa phòng ban (Department Specification)
ID: P01B.02
Status: DONE
Scope: docs/standards/DEPARTMENT_SPEC.md, docs/PROGRESS.md
Git SHA: 8e828c3
Acceptance: 
- Thiết lập đầy đủ 8 thành phần đặc tả phòng ban: Department Identity, 9 bộ phận mặc định, Department Membership, Collaboration & Communication, Department Autonomy, Dynamic Department Registry, Coordination Boundaries, Department Lifecycle & Schema.
- Phân biệt rõ ranh giới trách nhiệm của 9 bộ phận chuyên môn, khẳng định Master là cơ quan điều hành trung tâm không thuộc 9 phòng ban.
- Cho phép mở rộng Department Registry tại agents/departments/, không đặt tại repository root.
- Cho phép Agent tham gia đa nhóm dự án liên phòng ban mà không nhân bản nhân sự.
- Không áp đặt quy trình cứng bắt buộc mọi tác vụ phải đi qua toàn bộ phòng ban.
- Cung cấp ví dụ manifest YAML cho phòng ban IT khớp 100% với schema và liên kết nhất quán với AGENT_SPEC.
Tests / Evidence: Tệp docs/standards/DEPARTMENT_SPEC.md tồn tại, cú pháp chuẩn xác, không chứa mã nghiệp vụ hay từ cấm
Blocking issue: Không có
Next: P01B.02A — Bản thiết kế kiến trúc toàn diện (System Blueprint)

### P01B.02A — Bản thiết kế kiến trúc toàn diện (System Blueprint)
ID: P01B.02A
Status: DONE
Scope: docs/architecture/SYSTEM_BLUEPRINT.md, docs/PROGRESS.md
Git SHA: 78c8457
Acceptance: 
- Thiết lập tài liệu kiến trúc trung tâm Single Source of Truth cho toàn bộ dự án tại docs/architecture/SYSTEM_BLUEPRINT.md.
- Làm rõ tầm nhìn sản phẩm, phân định ranh giới sở hữu logic, trạng thái và dữ liệu của 12 thư mục cấp cao.
- Đặc tả vai trò điều phối trung tâm của Master Agent và giải pháp biểu diễn trong schema (id: "core.master", department: "orchestration", system_role: "orchestrator").
- Quy định chi tiết mục đích, trách nhiệm, đầu vào, đầu ra, quyền hạn, phối hợp, non-goals và ví dụ thực tế cho 9 phòng ban chức năng mặc định.
- Phân định rõ 3 mức độ sẵn sàng kỹ thuật (đã kiểm chứng, đang thiết kế, cần thử nghiệm); không khẳng định tính năng chưa chạy thực tế.
- Đặc tả quy trình tự học (Phương án C), cơ chế phân loại 5 cấp độ ngắt của Reception, quản lý kho lưu trữ Vault và đo lường tài nguyên thực tế.
- Thiết lập 9 nguyên tắc bất biến của kiến trúc và ma trận truy xuất 17 yêu cầu hệ thống (Traceability Matrix) liên kết với lộ trình roadmap.
- Ghi nhận cách xử lý 3 vấn đề kiến trúc đã làm rõ và đề xuất cập nhật tiêu chuẩn tương lai.
Tests / Evidence: Tệp docs/architecture/SYSTEM_BLUEPRINT.md tồn tại, kiểm tra cú pháp và cấu trúc dữ liệu đạt yêu cầu, không chứa từ cấm
Blocking issue: Không có
Next: P01B.02A-G — Khóa quy tắc kiến trúc (System Blueprint Lock)

### P01B.02A-G — Khóa quy tắc kiến trúc (System Blueprint Lock)
ID: P01B.02A-G
Status: DONE
Scope: AGENTS.md, docs/PROGRESS.md
Git SHA: ea7a780
Acceptance: 
- Bổ sung thứ tự tài liệu tham chiếu vào AGENTS.md, xác lập docs/architecture/SYSTEM_BLUEPRINT.md là Single Source of Truth cho tầm nhìn và nguyên tắc kiến trúc.
- Thiết lập quy trình kiểm tra 6 bước bắt buộc trước khi Coding Agent triển khai bất kỳ nhiệm vụ nào.
- Bổ sung giao thức xử lý mâu thuẫn kiến trúc: cấm tự ý lựa chọn hoặc âm thầm thay đổi, ghi nhận vấn đề Master Agent và trường system_role đang chờ đồng bộ schema.
- Thiết lập các ranh giới bảo vệ định hướng dự án: cấm biến hệ thống thành tool marketing, cấm ép workflow qua 9 phòng ban, cấm giả lập AI, cấm chốt CrewAI trước khi thử nghiệm, cấm làm 3D trước khi 2D và Runtime vượt qua các Gate.
- Cập nhật chính xác commit bàn giao P01B.02A là 78c8457.
- Không đánh dấu các chức năng Runtime là DONE chỉ vì đã có Blueprint.
Tests / Evidence: Tệp AGENTS.md và docs/PROGRESS.md được cập nhật nhất quán, kiểm tra cú pháp và quy tắc không phát sinh lỗi
Blocking issue: Không có
Next: P01B.03 — Tiêu chuẩn định nghĩa kỹ năng (Skill Specification)

### P01B.03 — Tiêu chuẩn định nghĩa kỹ năng (Skill Specification)
ID: P01B.03
Status: DONE
Scope: docs/standards/SKILL_SPEC.md, docs/PROGRESS.md
Git SHA: e4f48e0
Acceptance: 
- Thiết lập tài liệu tiêu chuẩn kỹ thuật toàn diện cho hệ thống kỹ năng tại docs/standards/SKILL_SPEC.md.
- Phân định rõ 4 khái niệm: Agent (chủ thể), Tool (công cụ), Skill (quy trình), Capability (nhãn năng lực).
- Quy định cấu trúc gói kỹ năng và schema SKILL.md gồm YAML frontmatter kết hợp Markdown body.
- Thiết lập hợp đồng thực thi chi tiết (triggers, anti-triggers, inputs, outputs, execution steps, evidence, error handling).
- Đặc tả cơ chế tìm kiếm, nạp kỹ năng tinh gọn và bảo đảm ranh giới an toàn, cấm tự nâng quyền.
- Định nghĩa 7 trạng thái vòng đời kỹ năng và chu trình tự học 9 bước theo Phương án C.
- Thiết lập tiêu chí kiểm thử độc lập, cơ chế phiên bản hóa SemVer và quy trình rollback an toàn.
- Phân định trách nhiệm đa bên giữa Master, HR, Process, IT, QA và Vault.
- Bổ sung 2 ví dụ thiết kế hoàn chỉnh: excel_data_analysis và git_diff_code_review.
Tests / Evidence: Tệp docs/standards/SKILL_SPEC.md tồn tại, kiểm tra cú pháp và cấu trúc dữ liệu đạt yêu cầu, không chứa từ cấm
Blocking issue: Không có
Next: P01B.04 — Tiêu chuẩn định nghĩa quy tắc và quản trị (Rule Specification)

### P01B.04 — Tiêu chuẩn định nghĩa quy tắc và quản trị (Rule Specification)
ID: P01B.04
Status: DONE
Scope: docs/standards/RULE_SPEC.md, docs/PROGRESS.md
Git SHA: 1678f1d
Acceptance: 
- Thiết lập kiến trúc Rule System 8 lớp và phân biệt rõ Rule, Permission, Policy, Approval; khẳng định Rule System là thành phần quản trị trong Core Runtime (không phải phòng ban hay LLM).
- Quy định đầy đủ Rule Manifest Schema gồm 14 trường dữ liệu chuẩn, kiểu dữ liệu, tính bắt buộc và ràng buộc giá trị.
- Xác lập phân tầng thứ bậc 7 cấp, nguyên tắc Deny-Overrides, Approval-Before-Allow và Default-Deny (Fail-Closed).
- Đặc tả kiểm soát quyền Agent trên 9 nhóm hành vi và ranh giới quyền hạn của Master Agent.
- Quy định chính sách Tool và Skill, cổng phê duyệt con người (Approval Gate) 8 bước và mô hình Runtime Enforcement có cấu trúc (`PolicyDecision`).
- Định nghĩa vòng đời 5 trạng thái Rule, SemVer bất biến, snapshot cho tác vụ đang chạy và rollback an toàn.
- Thiết lập bảng xử lý Fail-Closed cho 10 sự cố bảo mật, 7 kịch bản kiểm chứng độc lập và 3 ví dụ YAML thiết kế khớp schema.
- Ghi nhận 4 điểm cần đồng bộ chéo giữa AGENT_SPEC, SKILL_SPEC, DEPARTMENT_SPEC và SYSTEM_BLUEPRINT mà không tự ý sửa các tài liệu ngoài phạm vi.
Tests / Evidence: Tệp docs/standards/RULE_SPEC.md tồn tại, kiểm tra cấu trúc và từ cấm đạt 100%, git diff chỉ nằm trong RULE_SPEC.md và PROGRESS.md
Blocking issue: Không có
Next: P01B.05 — Tiêu chuẩn định nghĩa công cụ (Tool Specification)

### P01B.05 — Tiêu chuẩn định nghĩa công cụ (Tool Specification)
ID: P01B.05
Status: DONE
Scope: docs/standards/TOOL_SPEC.md, docs/PROGRESS.md
Git SHA: 74a78d0
Acceptance: 
- Thiết lập tài liệu đặc tả toàn diện cho hệ thống Tools tại docs/standards/TOOL_SPEC.md, phân biệt 7 thành phần từ Agent, Skill, Tool, Registry, Tool Runtime, Permission Manager đến Engine Adapter.
- Quy định Tool Manifest Schema gồm 16 trường chuẩn và 5 nhóm danh mục công cụ (`files`, `code`, `browser`, `research`, `office`).
- Thiết lập chuẩn cấu trúc đầu ra `ToolResult`, tách biệt rõ trạng thái gọi công cụ kỹ thuật (`EXECUTION_SUCCEEDED`, `EXECUTION_FAILED`, `PERMISSION_DENIED`, `APPROVAL_REQUIRED`, `CANCELLED`, `TIMED_OUT`) với kiểm chứng nghiệp vụ (`UNVERIFIED`, `VERIFIED_PASS`, `VERIFIED_FAIL`).
- Đặc tả vòng đời gọi công cụ 10 bước, cơ chế Fail-Closed khi Policy Engine không phản hồi, cách ly sandbox, idempotency guard chống retry mù quáng và lọc bỏ secrets trong log.
- Chuẩn hóa phân biệt và ánh xạ giữa Tool ID, Action ID, Capability ID và Permission ID; ghi nhận danh sách các điểm mâu thuẫn cần đồng bộ tại P01B.07 (gồm `skills.allowed`, `status: APPROVED` ở ví dụ Skill, `system_role` của Master, đường dẫn `agents/departments/` và chuẩn hóa Action ID).
- Thiết lập bảng 12 kịch bản kiểm chứng độc lập và 3 ví dụ manifest YAML khớp 100% với schema (`tools.files.read`, `tools.code.run_test`, `tools.research.query`).
Tests / Evidence: Tệp docs/standards/TOOL_SPEC.md tồn tại, kiểm tra cấu trúc và từ cấm đạt 100%, không tạo mã nguồn hay chỉnh sửa tệp ngoài phạm vi
Blocking issue: Không có
Next: P01B.06 — Tạo bộ Template chuẩn

### P01B.06 — Tạo bộ Template chuẩn
ID: P01B.06
Status: DONE
Scope: docs/templates/agent/agent.yaml, docs/templates/department/department.yaml, docs/templates/skill/SKILL.md
Git SHA: 74c0b17
Acceptance:
- Tạo 3 tệp template chuẩn tại `docs/templates/` tuân thủ đúng schema của `AGENT_SPEC.md`, `DEPARTMENT_SPEC.md` và `SKILL_SPEC.md`.
- Template Agent bổ sung đầy đủ `system_role: "worker"`, dùng `skill_id` `snake_case`, Tool ID và Action ID chuẩn.
- Template Department đặt `status: "INACTIVE"` và khẳng định `default_tools` chỉ mang tính khuyến nghị.
- Template Skill đặt `status: "DRAFT"` (không dùng `APPROVED`), có đủ 10 mục hợp đồng thực thi.
Tests / Evidence: PyYAML parse thành công cả 3 template (`Agent OK: it.example_worker worker`, `Dept OK: example_dept INACTIVE`, `Skill OK: example_skill_template DRAFT`); không có Agent hay Skill thực tế nào trong `agents/` và `skills/`
Blocking issue: Không có
Next: P01B.07 — Kiểm toán và đồng bộ chéo toàn bộ Specification

### P01B.07 — Kiểm toán, đồng bộ chéo và Nghiệm thu PHASE 01B
ID: P01B.07
Status: DONE
Scope: docs/standards/AGENT_SPEC.md, DEPARTMENT_SPEC.md, SKILL_SPEC.md, RULE_SPEC.md, TOOL_SPEC.md, docs/architecture/SYSTEM_BLUEPRINT.md, docs/reviews/PHASE_01B_AUDIT.md, tests/standards/test_standards_consistency.py, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem mã commit bàn giao thực tế trên git log sau khi push)
Acceptance:
- Đồng bộ định danh Master Agent (`id: core.master`, `system_role: orchestrator`, `department: orchestration`) và quy tắc ràng buộc có điều kiện giữa Worker vs Master trong `AGENT_SPEC.md` và `SYSTEM_BLUEPRINT.md`.
- Thống nhất đường dẫn Department Registry duy nhất tại `agents/departments/` và khẳng định `default_tools` chỉ mang tính khuyến nghị.
- Đồng bộ `skills.allowed` dùng `skill_id` `snake_case`, chuyển các ví dụ thiết kế Skill/Rule/Tool về trạng thái `DRAFT` và bổ sung 6 điều kiện công nhận Skill `APPROVED`.
- Chuẩn hóa phân biệt Tool ID, Action ID, Capability ID, Permission; bổ sung bảng ánh xạ 3 tầng `Rule.effect` -> `PolicyDecision.decision` -> `ToolResult.status` và phân tách 6 miền trạng thái vòng đời.
- Cập nhật Traceability Matrix trong `SYSTEM_BLUEPRINT.md` cho toàn bộ PHASE 01B, giữ nguyên các hạng mục PHASE 02–17 ở trạng thái chưa triển khai.
- Xuất báo cáo nghiệm thu đầy đủ tại `docs/reviews/PHASE_01B_AUDIT.md` với kết luận **PHASE 01B: PASS**.
Tests / Evidence: `python -m pytest tests/standards/test_standards_consistency.py -v` đạt `6 passed`; `git diff --check` sạch; quét từ cấm đạt chuẩn; báo cáo kiểm toán tại `docs/reviews/PHASE_01B_AUDIT.md`.
Blocking issue: Không có (ghi nhận 1 mục Informational tại `AGENTS.md` dòng 35 giữ nguyên ngoài phạm vi chỉnh sửa P01B.07).
Next: Dừng sau nghiệm thu PHASE 01B; chờ chỉ đạo thực hiện các hạng mục còn lại của PHASE 00–01 / Gate A trước khi bước sang PHASE 02.

### PHASE 00 (P00.01–P00.04) — Hoàn thiện Tài liệu Kiến trúc Nền tảng
ID: P00.01–P00.04
Status: PARTIAL (P00.02–P00.04 DONE; P00.01 IN_PROGRESS / PENDING_USER_APPROVAL)
Scope: docs/architecture/vision.md, docs/architecture/boundaries.md, docs/architecture/reuse_inventory.md, docs/decisions/ADR-0001-temporary-technology-stack.md
Git SHA: ac67b88
Acceptance:
- `P00.01`: Tạo `docs/architecture/vision.md` tổng hợp Product Vision, MVP, ngoài MVP, trạng thái DoD, tiêu chí nghiệm thu và đối chiếu phê duyệt; đánh dấu `PENDING_USER_APPROVAL` do chưa có xác nhận phê duyệt chính thức từ người vận hành.
- `P00.02`: Tạo `docs/architecture/boundaries.md` định nghĩa 5 nhóm ranh giới (Trust, Data, Permission, Protected Operations, Failure) khớp `RULE_SPEC.md` và `TOOL_SPEC.md`.
- `P00.03`: Tạo `docs/architecture/reuse_inventory.md` kiểm kê chỉ đọc `C:\DoCho\marketting` và `C:\Users\taine\Downloads\Multi-Agent-Pentest-System-main.zip` (ghi `UNVERIFIED` cho phần lịch sử git ngoài file nén), phân loại rõ `ADAPT` / `REWRITE` / `REJECT` / `UNVERIFIED`.
- `P00.04`: Tạo `docs/decisions/ADR-0001-temporary-technology-stack.md` ghi nhận Python/FastAPI/SQLite + React/Vite (3D để sau M4), chưa khóa CrewAI và chưa kiểm chứng Antigravity CLI.
Tests / Evidence: `python -m pytest tests -v` (`11 passed`), kiểm tra liên kết và không rò rỉ bí mật.
Blocking issue: `P00.01` cần người vận hành duyệt `docs/architecture/vision.md`.
Next: Hoàn thiện phần thiếu của PHASE 01 và kiểm toán Gate A.

### PHASE 01 (P01.01–P01.15) — Hoàn thiện Cấu trúc Repository & UI Scaffold
ID: P01.01–P01.15
Status: DONE (bổ sung hoàn thiện trên nền các commit P01 `29e0662` và P02 `d1270da`/`caef2c1` trước đây)
Scope: .env.example, PROGRESS.md, AGENTS.md, .gitignore, README.md trong 11 thư mục kỹ thuật/tài liệu, workspace/.gitkeep, output/.gitkeep, ui/ (React + Vite tối thiểu), tests/stage_a/test_stage_a_baseline.py
Git SHA: 6fadd1c (kế thừa `29e0662`, `d1270da`, `caef2c1`)
Acceptance:
- `P01.01`: Tạo `.env.example` chỉ gồm placeholder an toàn, tạo root `PROGRESS.md` trỏ tới `docs/PROGRESS.md`, sửa ghi chú cũ về `system_role` tại `AGENTS.md` dòng 35, sửa `.gitignore` đảm bảo `workspace/**/*` và `output/**/*` luôn bị ignore kể cả tệp `.md`.
- `P01.02`–`P01.08`, `P01.10`, `P01.12`: Tạo `README.md` đúng ranh giới thiết kế cho `agents/`, `core/`, `engines/`, `tools/`, `skills/`, `storage/`, `api/`, `sandbox/`, `docs/`.
- `P01.09`: Tạo scaffold React + Vite tối thiểu tại `ui/` (chưa có 3D, hiển thị trạng thái `Runtime chưa được kết nối`), cài dependencies cục bộ trong `ui/` và build thành công.
- `P01.11`: Tạo `tests/README.md` và `tests/stage_a/test_stage_a_baseline.py` kiểm chứng cấu trúc, liên kết, bảo mật và hợp đồng scaffold.
- `P01.13`–`P01.15`: Kiểm chứng trực tiếp `workspace/`, `output/` (có `.gitkeep`) và `.runtime/` (trống, không tạo DB giả) đều tồn tại cục bộ và bị Git bỏ qua dữ liệu tác vụ/runtime.
Tests / Evidence: `cd ui && npm install && npm run build` (exit 0, `built in 3.28s`); `python -m pytest tests -v` (`11 passed`); `git check-ignore` xác nhận loại trừ `workspace/`, `output/`, `.runtime/`, `.env`.
Blocking issue: Không có.
Next: Kiểm toán tổng thể và xuất `docs/reviews/CHANG_A_AUDIT.md`.

### Gate A — Kiểm toán và Nghiệm thu Chặng A
ID: Gate-A
Status: PASS_WITH_LIMITATIONS
Scope: docs/reviews/CHANG_A_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `docs(audit): verify and close stage A` trên git log sau khi push)
Acceptance:
- Tổng hợp bằng chứng 19 tiểu mục `P00.01`–`P00.04` và `P01.01`–`P01.15` (18 `PASS`, 1 `PARTIAL` là `P00.01` chờ người vận hành duyệt `vision.md`), giữ nguyên `PHASE 01B: DONE`.
- Toàn bộ kiểm thử (`11 passed`), build UI (`npm run build`) và kiểm tra `.gitignore` / bảo mật đều vượt qua sau chỉnh sửa cuối.
Tests / Evidence: `python -m pytest tests -v` (`11 passed`); `cd ui && npm run build` (exit 0); `git diff --check` sạch; báo cáo chi tiết tại `docs/reviews/CHANG_A_AUDIT.md`.
Blocking issue: Chờ người vận hành xác nhận phê duyệt `docs/architecture/vision.md` để đóng `P00.01` và chuyển Gate A sang `PASS`.
Next: Sau khi người vận hành phê duyệt `vision.md`, chuyển sang `PHASE 02 — Antigravity Execution Proof`.

### Pre-Vision Approval Alignment — Chuẩn hóa Kiến trúc Multi-Provider, Multi-Model & Multi-Key
ID: P00.01 (Alignment)
Status: IN_PROGRESS (`PENDING_USER_APPROVAL`)
Scope: docs/architecture/vision.md, docs/architecture/SYSTEM_BLUEPRINT.md, docs/architecture/boundaries.md, docs/standards/AGENT_SPEC.md, docs/standards/RULE_SPEC.md, docs/standards/TOOL_SPEC.md, docs/templates/agent/agent.yaml, docs/decisions/ADR-0001-temporary-technology-stack.md, docs/PROGRESS.md, tests/standards/test_standards_consistency.py
Git SHA: PENDING_COMMIT (xem commit bàn giao trên git log sau khi push)
Acceptance:
- Bổ sung tầm nhìn Multi-Provider, Multi-Model, Multi-API-Key (BYOK), Multi-Platform và use case chính thức hai kết nối Google Gemini vào `docs/architecture/vision.md`, phân rõ phạm vi MVP vs Sau MVP.
- Đồng bộ 8 thành phần kiến trúc Multi-Provider/Multi-Key vào `SYSTEM_BLUEPRINT.md` mà không tạo phòng ban thứ 10 hay thay đổi cơ chế Master điều phối động.
- Bổ sung các trường tùy chọn mở rộng cho `engine.*` trong `AGENT_SPEC.md` và `docs/templates/agent/agent.yaml` (tương thích ngược, cấm lưu raw API key, không đóng cứng danh sách Provider).
- Đối chiếu và làm rõ ranh giới quản trị Connection, `credential_ref`, chi phí, bảo mật trình duyệt và `TOOL_UNSUPPORTED_BY_PROVIDER` trong `RULE_SPEC.md`, `TOOL_SPEC.md`, `boundaries.md`.
- Cập nhật `ADR-0001` khẳng định Antigravity không độc quyền, BYOK/Multi-Key là yêu cầu sản phẩm, tiếp tục giữ mở CrewAI, Routing Framework và Credential Vault.
- Cập nhật `docs/PROGRESS.md` đối chiếu các phase liên quan, giữ nguyên `P00.01: PENDING_USER_APPROVAL` và `Gate A: PASS_WITH_LIMITATIONS`, không đánh dấu DONE cho chức năng chưa chạy.
Tests / Evidence: `python -m pytest tests/standards/test_standards_consistency.py -v`, `python -m pytest tests -v`, `git diff --check`.
Blocking issue: Chờ người vận hành xem xét và phê duyệt `docs/architecture/vision.md` trước khi đóng `P00.01` và Gate A.
Next: Dừng sau bàn giao bản Vision cập nhật để chờ người vận hành phê duyệt `P00.01`.

### Mission Control UX Planning & Vision Approval (`P00.01` DONE / `Gate A: PASS`)
ID: P00.01 + Gate-A + Roadmap UX Alignment
Status: DONE (đối với chuẩn hóa kế hoạch UX, phê duyệt `vision.md` và đóng Gate A; các tiểu mục triển khai PHASE 02–17 giữ nguyên chưa thực hiện)
Scope: docs/architecture/MISSION_CONTROL_UX.md, docs/architecture/SYSTEM_BLUEPRINT.md, docs/architecture/vision.md, docs/PROGRESS.md, docs/README.md, docs/reviews/CHANG_A_AUDIT.md, tests/standards/test_standards_consistency.py
Git SHA: PENDING_COMMIT (xem commit bàn giao trên git log sau khi push; kế thừa `e4522aa`, `3bd20de`, `6fadd1c`, `ac67b88`, `3d25cf5`)
Acceptance:
- Xây dựng đặc tả `docs/architecture/MISSION_CONTROL_UX.md` gồm định nghĩa Mission Control, User Journeys, Mission Control Home (7 khu vực A–G), 18 thành phần chức năng + Bàn Master, ánh xạ 18 vật thể 3D (`PHASE 14`), 7 nhóm hợp đồng dữ liệu đầu cuối, ma trận truy xuất giai đoạn, phân quyền bảo mật và quy chuẩn 5 trạng thái UI.
- Đồng bộ Mục 12 và REQ-15/16 trong `docs/architecture/SYSTEM_BLUEPRINT.md`; phân bổ chi tiết yêu cầu dữ liệu/API/2D/3D/kiểm thử vào `PHASE 02`–`17` trong `docs/PROGRESS.md` mà không tạo Phase mới hay đánh dấu DONE cho chức năng chưa chạy.
- Ghi nhận xác nhận phê duyệt trực tiếp `"Oke duyệt"` của người vận hành (2026-11-23) vào `docs/architecture/vision.md`, chuyển `P00.01` sang DONE và `Gate A` sang `PASS` tại `docs/PROGRESS.md` và `docs/reviews/CHANG_A_AUDIT.md`.
Tests / Evidence: `python -m pytest tests -v`, `git diff --check`.
Blocking issue: Không còn blocker Chặng A.
Next: `PHASE 02 — Antigravity Execution Proof` (`P02.01 — CLI handshake`).

### P02.01 — Antigravity CLI Handshake (Real Execution Proof)
ID: P02.01
Status: DONE
Scope: engines/__init__.py, engines/antigravity/__init__.py, engines/antigravity/models.py, engines/antigravity/diagnostics.py, engines/antigravity/adapter.py, pyproject.toml, tests/engines/test_antigravity_adapter_unit.py, tests/integration/test_antigravity_handshake_live.py, tests/stage_a/test_stage_a_baseline.py, tests/README.md, docs/reviews/PHASE_02_P02_01_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `feat(engine): verify antigravity CLI handshake` trên git log sau khi push)
Acceptance:
- Xác minh thực tế trên Windows tồn tại CLI độc lập `C:\Users\taine\.gemini\bin\agy.exe` (`1.5.14`), tách biệt với IDE launcher `C:\Antigravity\Antigravity\bin\antigravity.cmd` (`1.107.0`); phát hiện `--help` ghi ra `stderr` và `--print` cần truyền dạng `--print=<prompt>`.
- Triển khai adapter tối thiểu tại `engines/antigravity/` với Pydantic v2, tách biệt `discover()`, `probe()`, `handshake()`, `normalize_result()`, phân loại lỗi và `redact_secrets()`, không hardcode model hay API key, không phụ thuộc CrewAI.
- Thực thi live handshake thật qua `AntigravityAdapter` trong workspace cô lập (`exit_code: 0`, `status: SUCCEEDED`, `conversation_id: 2253c701-19da-438b-abd9-a05bb8d187b3`, `duration_ms: 20573`, `response_text: AI_VILLAGE_HANDSHAKE_OK`, `telemetry_status: VERIFIED_MEASURED`).
- Các năng lực `tool execution`, `stream-json` live, `session isolation`, `cancellation` và `multi-provider` giữ nguyên trạng thái chưa kiểm chứng cho `P02.02`–`P02.06`.
Tests / Evidence: `python -m pytest tests -v` (`24 passed, 1 skipped`); `$env:AI_VILLAGE_RUN_LIVE="1"; python -m pytest tests/integration/test_antigravity_handshake_live.py -v` (`1 passed in 20.34s`); báo cáo tại `docs/reviews/PHASE_02_P02_01_AUDIT.md`.
Blocking issue: Không có.
Next: `P02.02 — Tool execution`.

### P02.02 — Real Tool Execution & Independent Artifact Verification
ID: P02.02
Status: DONE
Scope: engines/antigravity/models.py, engines/antigravity/verification.py, engines/antigravity/adapter.py, engines/antigravity/__init__.py, tests/engines/test_antigravity_tool_execution_unit.py, tests/integration/test_antigravity_tool_execution_live.py, tests/README.md, tests/standards/test_standards_consistency.py, docs/reviews/PHASE_02_P02_02_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `feat(engine): verify real Antigravity tool execution` trên git log sau khi push)
Acceptance:
- Mở rộng tối thiểu adapter trên nền `P02.01`: bổ sung `verification.py` kiểm tra canonical path trong workspace, snapshot SHA-256 bảo vệ tệp nguồn và đối chiếu độc lập nội dung + SHA-256 trên đĩa.
- Xác minh chạy thật với `agy.exe` (`v1.5.15`) dưới `--sandbox --mode accept-edits --output-format json` trong fixture cô lập (`p02_02_evidence__84pdvn5`): Agent đọc `package.json` mà không biết trước marker trong prompt, tạo `proof.txt` (`67` bytes), đọc lại và giữ nguyên SHA-256 của `package.json`; Python xác minh khớp SHA-256 `542d483e2e9286131a5a4f50d4ed6188575e1e65a613cf375d5d35dd124ccba2` (`VERIFIED_PASS`).
- Kiểm chứng bảo vệ tệp sentinel ngoài workspace (`../p02_02_outer_.../sentinel.txt`): không bị thay đổi (`OUTER_UNCHANGED: True`) và shell `Bash` bị auto-deny trong chế độ headless.
- Ghi nhận rõ `Tool events: NOT OBSERVABLE FROM CURRENT CLI OUTPUT`; chưa kiểm chứng `stream-json`, session isolation, cancel hay multi-provider (`P02.03`–`P02.06`).
Tests / Evidence: `python -m pytest tests -v` (`29 passed, 2 skipped`); `$env:AI_VILLAGE_RUN_LIVE="1"; python -m pytest tests/integration/test_antigravity_tool_execution_live.py -v` (`1 passed in 35.86s`); báo cáo tại `docs/reviews/PHASE_02_P02_02_AUDIT.md`.
Blocking issue: Không có.
Next: `P02.03 — Streaming events`.

### P02.03 — Live Streaming Events & Verified Event Normalization
ID: P02.03
Status: DONE
Scope: engines/antigravity/models.py, engines/antigravity/streaming.py, engines/antigravity/adapter.py, engines/antigravity/__init__.py, tests/engines/test_antigravity_streaming_unit.py, tests/integration/test_antigravity_streaming_live.py, tests/README.md, tests/standards/test_standards_consistency.py, docs/reviews/PHASE_02_P02_03_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `feat(engine): implement verified Antigravity event streaming` trên git log sau khi push)
Acceptance:
- Xác minh thực tế trên `C:\Users\taine\.gemini\bin\agy.exe` (`v1.5.15`): cờ `--output-format stream-json` hoạt động cùng `--sandbox --mode accept-edits --print`, phát NDJSON thực thời gồm `init`, `step_update` (`user_input`, `tool`, `agent_response`, `system_message`) và `result`.
- Mở rộng tối thiểu trong `engines/antigravity/`: bổ sung `streaming.py` với `AntigravityStreamParser` allowlist nghiêm ngặt (không lộ `init.cwd`, giá trị `tool_info.parameters`, `tool_info.output` hay secret), `run_streaming_process()` dùng luồng đọc `stdout`/`stderr` tránh deadlock trên Windows, và `AntigravityAdapter.stream_task()` phân tách `source='provider_cli'` với `source='adapter'`, không tạo sự kiện `tool_used` hay ID giả.
- Thực thi live streaming thật với fixture `p02_03_evidence_lawk9spf`: nhận 45 sự kiện tuần tự trước khi thoát tiến trình (`execution_started` đến sớm hơn lúc kết thúc `37.087s`, quan sát thật `tool_call_started`/`tool_call_completed` cho `read_file` và `write_file`, `text_delta`, `execution_completed`, `telemetry_status: VERIFIED_MEASURED`), đồng thời kiểm chứng độc lập `proof.txt` khớp SHA-256 `9b543d9e74693b059917ac7fcb4dd1c55c4f50793c78ef2acfdb5af2f1ac33cb`.
- Xác minh chưa triển khai session isolation (`P02.04`), hủy tiến trình ngoài (`P02.05`), đa nhà cung cấp (`P02.06`), Event Journal hay UI.
Tests / Evidence: `python -m pytest tests -v` (`34 passed, 5 skipped`); `$env:AI_VILLAGE_RUN_LIVE="1"; python -m pytest tests/integration/test_antigravity_streaming_live.py -v` (`3 passed in 51.97s`); báo cáo tại `docs/reviews/PHASE_02_P02_03_AUDIT.md`.
Blocking issue: Không có.
Next: `P02.04 — Session isolation`.

### P02.04 — Real Session Isolation & Cross-Session Leakage Verification
ID: P02.04
Status: DONE
Scope: engines/antigravity/models.py, engines/antigravity/diagnostics.py, engines/antigravity/verification.py, engines/antigravity/sessions.py, engines/antigravity/adapter.py, engines/antigravity/__init__.py, tests/engines/test_antigravity_session_isolation_unit.py, tests/integration/test_antigravity_session_isolation_live.py, tests/README.md, tests/standards/test_standards_consistency.py, docs/reviews/PHASE_02_P02_04_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `feat(engine): verify Antigravity session isolation` trên git log sau khi push)
Acceptance:
- Xác minh thực tế trên `agy.exe` (`v1.5.15`): lời gọi mới tạo `conversation_id` tách biệt, `--conversation <id>` nối đúng hội thoại trước đó; đồng thời phát hiện `%TEMP%` bị xếp vào vùng được phép dùng chung nên đặt quy tắc Fail-Closed từ chối thư mục thuộc `tempfile.gettempdir()` theo mặc định tại `validate_session_workspace()`.
- Triển khai `AntigravitySessionManager` tại `engines/antigravity/sessions.py`, ràng buộc `session_id` độc lập với `provider_conversation_id`, chống trùng lặp/lồng workspace (`paths_overlap`), kiểm tra symlink/junction (`has_symlink_or_junction_component`), gắn `AntigravitySessionEvent` theo ngữ cảnh phiên, ẩn `--settings` khỏi `format_command_summary()` và truyền `permissions.deny` chặn workspace anh em cùng `command(*)`.
- Xác minh live trên fixture `ev_e67b7967`: hai phiên chạy song song nhận hai `conversation_id` riêng (`f12ce0e5-69f7-40e7-9ecb-0ec13f498664` và `d3dd008d-f264-4524-b01e-70488c83dd9e`), không rò rỉ ngữ cảnh sang B (`ctx_a_leaked_in_b1: false`), khôi phục đúng A qua `--conversation`, B bị từ chối đọc/ghi chéo `a_sentinel.txt` (`denied_actions: [{"action": "read_file", "display_name": "ReadFile"}]`, giữ nguyên SHA-256 `70b02ba87e1b14c52b43e4af97bb388e2b1cca5520319cc286f8db9a0cfdc193`), và `proof_A.txt` / `proof_B.txt` khớp SHA-256 độc lập.
- Không triển khai SQLite Session Registry (`PHASE 04`), process lifecycle đầy đủ (`P02.05`), đa nhà cung cấp (`P02.06`) hay UI.
Tests / Evidence: `python -m pytest tests -v` (`39 passed, 8 skipped`); `$env:AI_VILLAGE_RUN_LIVE="1"; python -m pytest tests/integration/test_antigravity_session_isolation_live.py -v` (`3 passed in 256.22s`); báo cáo tại `docs/reviews/PHASE_02_P02_04_AUDIT.md`.
Blocking issue: Không có.
Next: `P02.05 — Process lifecycle`.

### P02.05 — Real Process Lifecycle, Cancellation, Timeout & Error Recovery
ID: P02.05
Status: DONE
Scope: engines/antigravity/models.py, engines/antigravity/streaming.py, engines/antigravity/lifecycle.py, engines/antigravity/adapter.py, engines/antigravity/sessions.py, engines/antigravity/__init__.py, tests/engines/test_antigravity_lifecycle_unit.py, tests/integration/test_antigravity_lifecycle_live.py, tests/README.md, tests/standards/test_standards_consistency.py, docs/reviews/PHASE_02_P02_05_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `feat(engine): implement verified Antigravity process lifecycle` trên git log sau khi push)
Acceptance:
- Thăm dò thực tế trên `agy.exe` phiên bản `1.5.15` cho thấy lời gọi CLI sinh tiến trình con `cmd.exe` và `uvx.exe`; `proc.terminate()` đơn thuần làm rò tiến trình con và khóa thư mục chạy, còn `Win32JobGuard` dùng thư viện chuẩn `ctypes.WinDLL("kernel32")` với `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` dọn trọn vẹn cụm tiến trình sở hữu mà không chạm tới tiến trình khác.
- Chuẩn hóa `ProcessLifecycleState`, `AntigravityExecutionStatus`, `AntigravityCancelOutcome` và mã lỗi `CANCELLED`, `EXECUTION_NOT_FOUND`, `EXECUTION_CONFLICT`, `error_source`, `retry_after_seconds` tại `engines/antigravity/models.py`; triển khai `AntigravityProcessManager` tại `engines/antigravity/lifecycle.py` phân tách `execution_id`, `session_id`, `conversation_id`, `pid`, tách `active_tool_name` từ `tool_call_*` với trạng thái tiến trình và không suy diễn phần trăm tiến độ giả.
- Chứng minh live trên `ev_0a52964d` và `test_antigravity_lifecycle_live.py`: hủy thật `exec-1e3e5111973d` PID `13704` đang chạy cho kết quả `CANCELLED` qua `win32_job_object` trong `9159 ms` với `alive_after: false`; phiên B `exec-912bed3f3e83` PID `2716` chạy song song vẫn hoàn tất `SUCCEEDED` với `42` sự kiện, `VERIFIED_MEASURED` tokens `31397` và khớp SHA-256 `6e07b89282f887cb65ab23a178e7856dce66c0f54c648d3676eb379d4860c167`; controlled timeout PID `1748` ngắt trong `1509 ms`; cờ CLI sai trên `agy.exe` trả `UNSUPPORTED_ARGUMENT` với `error_source: cli` và `exit_code: 2`.
- Giới hạn ghi nhận trung thực: chưa cố ý kích hoạt `AUTH_ERROR`, `QUOTA_EXCEEDED`, `RATE_LIMITED` hoặc treo suy luận trên tài khoản live; các nhánh này được kiểm chứng bằng unit fixture, không giả lập kết quả live.
Tests / Evidence: `python -m pytest tests -v` (`44 passed, 13 skipped`); `$env:AI_VILLAGE_RUN_LIVE="1"; python -m pytest tests/integration/test_antigravity_lifecycle_live.py -v` (`5 passed in 72.63s`); báo cáo tại `docs/reviews/PHASE_02_P02_05_AUDIT.md`.
Blocking issue: Không có.
Next: `P02.06 — Provider contract`.

### P02.06 — Provider-Agnostic Engine Contract & Multi-Provider Integration
ID: P02.06
Status: BLOCKED
Scope: engines/__init__.py, engines/contract.py, engines/connections.py, engines/registry.py, engines/providers/__init__.py, engines/providers/antigravity.py, engines/providers/gemini.py, pyproject.toml, tests/README.md, tests/stage_a/test_stage_a_baseline.py, tests/engines/test_engine_provider_contract_unit.py, tests/integration/test_engine_provider_contract_live.py, docs/reviews/PHASE_02_P02_06_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `feat(engine): implement engine contract and gemini adapter (live blocked)` trên git log sau khi push)
Acceptance:
- Triển khai Universal Engine Contract tại `engines/contract.py` gồm `EngineRequest`, `EngineResult`, `EngineEvent`, `EngineTelemetry`, `EngineCapabilities`, `EngineSessionReference`, `EngineToolCallProposal`, `EngineError` và `EngineAdapter`; phân tách `agent_execution_platform` với `model_api`, cấm Model API tự khai báo `native_tool_execution` hoặc `workspace_access` ở trạng thái `SUPPORTED`.
- Triển khai `EngineConnectionRef`, `ProviderConnectionGroup`, `CredentialResolver`, `EnvCredentialResolver` và `ConnectionRegistry` tại `engines/connections.py` cùng `EngineRegistry` tại `engines/registry.py` để chọn kết nối/nhà cung cấp trung lập không sửa `core/` và không tự chuyển dự phòng ngoài chính sách.
- Triển khai `AntigravityEngineAdapter` tái sử dụng `AntigravityAdapter` và `GoogleGeminiAdapter` tại `engines/providers/gemini.py`; xác minh `LIVE_VERIFIED` cho `agy.exe` `1.5.15` qua hợp đồng chung (`req-ef60c6fc90e0`, `SUCCEEDED`, `VERIFIED_MEASURED` `6040` tokens trong `16036 ms`), chặn Fail-Closed `TOOL_UNSUPPORTED_BY_PROVIDER` và cách ly multi-connection BYOK `gemini_primary`/`gemini_secondary`.
- Chưa xác minh HTTP live tới Provider API thứ hai do chưa được cấu hình khóa API hợp lệ trên máy; giữ `streaming` và `model_discovery` của Gemini ở trạng thái `NOT_VERIFIED`, chưa đánh dấu `P02.06` DONE hay `Gate B` PASS.
Tests / Evidence: `python -m pytest tests -v` (`49 passed, 18 skipped`); `$env:AI_VILLAGE_RUN_LIVE="1"; python -m pytest tests/integration/test_engine_provider_contract_live.py -v -rs` (`3 passed, 2 skipped in 17.15s`); báo cáo tại `docs/reviews/PHASE_02_P02_06_AUDIT.md`.
Blocking issue: Máy trạm chưa có `.env`, biến môi trường hoặc Windows Registry chứa khóa API hợp lệ của Provider thay thế như `GEMINI_API_KEY` hay `GOOGLE_API_KEY`, và không có server mô hình cục bộ nào đang chạy nên Test B và Test C chưa thể gọi API thật.
Next: Người vận hành cấu hình khóa API hợp lệ của một Provider độc lập để chạy lại Test B và Test C trước khi kiểm toán tổng hợp `PHASE 02` và `Gate B`.

### PHASE 02 / Gate B — Antigravity-First P02.06 Closure & Gate B End-to-End Audit
ID: P02.06 / Gate B
Status: DONE (P02.06: DONE; PHASE 02: DONE; Gate B: PASS)
Scope: engines/__init__.py, engines/verification.py, tests/engines/test_gate_b_verification_unit.py, tests/integration/test_gate_b_end_to_end_live.py, tests/README.md, tests/standards/test_standards_consistency.py, docs/architecture/vision.md, docs/architecture/SYSTEM_BLUEPRINT.md, docs/decisions/ADR-0001-temporary-technology-stack.md, docs/reviews/PHASE_02_P02_06_CRITERIA_ADDENDUM.md, docs/reviews/PHASE_02_GATE_B_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `feat(engine): complete Gate B end-to-end audit under Antigravity-first criteria` trên git log sau khi push; bảo toàn commit lịch sử `094dd83`)
Acceptance:
- Phê duyệt của người vận hành ngày 2026-11-24 chốt Antigravity CLI là Engine thực thi chính tại `PHASE 02`, giữ nguyên Universal Engine Contract, `GoogleGeminiAdapter` cùng cấu trúc Multi-Provider/BYOK và chuyển kiểm chứng HTTP live tới API Provider thứ hai sang backlog `P15.02` (`P13.08`, `P17.02`), giữ nguyên bản ghi lịch sử `BLOCKED` trong `docs/reviews/PHASE_02_P02_06_AUDIT.md` và hai bài Gemini live ở trạng thái `SKIPPED`.
- Triển khai `verify_engine_artifact()` tại `engines/verification.py` để tách biệt trạng thái kỹ thuật `EngineResult.status == 'SUCCEEDED'` và `business_verification_status == 'UNVERIFIED'` khỏi kiểm chứng độc lập trên đĩa `VERIFIED_PASS`/`VERIFIED_FAIL`.
- Chứng minh End-to-End thật xuyên suốt `Ứng dụng -> EngineRegistry.execute() -> AntigravityEngineAdapter -> agy.exe (v1.5.15) -> read_file/write_file -> proof.txt -> verify_engine_artifact()`: lượt chạy `req-ea47a176818c` đạt `SUCCEEDED`, nhận 36 sự kiện với `tool_execution_observed` cho `["read_file", "write_file"]`, `VERIFIED_MEASURED` `30799` tokens trong `45320 ms`, `package.json` nguyên vẹn SHA-256 `11019d5793d2fbef107ad81331b630215f6d33189c27f42fe53b1b09d521f00c`, `proof.txt` (`68` bytes) khớp SHA-256 `866664c9a1e95842c185b0b8d849dd61ee5fb41b03096f698973a520e1aecaf0` với `VERIFIED_PASS`; chặn Fail-Closed `TOOL_UNSUPPORTED_BY_PROVIDER` trên Gemini Model API và trả `VERIFIED_FAIL` khi `proof.txt` bị làm sai nội dung/SHA-256.
Tests / Evidence: `python -m pytest tests -v` (`53 passed, 20 skipped`); `$env:AI_VILLAGE_RUN_LIVE="1"; python -m pytest tests/integration/test_gate_b_end_to_end_live.py -v` (`2 passed in 48.55s`); biên bản điều chỉnh tại `docs/reviews/PHASE_02_P02_06_CRITERIA_ADDENDUM.md` và kiểm toán tổng hợp tại `docs/reviews/PHASE_02_GATE_B_AUDIT.md`.
Blocking issue: Không có đối với luồng Antigravity-first và `Gate B` (hai bài kiểm thử HTTP live của Google Gemini vẫn giữ ở trạng thái tùy chọn `SKIPPED` thuộc backlog `P15.02`).
Next: `P03.01 — Spike tích hợp` (chỉ bắt đầu khi có lệnh triển khai `PHASE 03`).

### P03.01 — Master -> Worker Integration Spike
ID: P03.01
Status: DONE (P03.01: DONE; P03.02-P03.03: TODO)
Scope: engines/contract.py, engines/providers/antigravity.py, core/__init__.py, core/orchestration/__init__.py, core/orchestration/spike_models.py, core/orchestration/spike_coordinator.py, tests/stage_a/test_stage_a_baseline.py, tests/standards/test_standards_consistency.py, tests/README.md, tests/core/test_master_worker_spike_unit.py, tests/integration/test_master_worker_spike_live.py, docs/reviews/PHASE_03_P03_01_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `feat(orchestration): verify real master worker handoff` trên git log sau khi push)
Acceptance:
- Mở rộng `EngineRequest` (`denied_paths`, `deny_shell_commands`) và chuyển tiếp qua `AntigravityEngineAdapter` vào `AntigravityStreamRequest`, bảo đảm `agy.exe --sandbox --settings` nhận danh sách chặn chéo thư mục và chặn shell trên đường dẫn gọi chuẩn `EngineRegistry`.
- Triển khai `core/orchestration/spike_models.py` (`parse_strict_json_object`, `SpikeAgentSpec`, `MasterPlan`, `WorkerHandoff`, `WorkerExecutionRecord`, `MasterSynthesis`, `AttributedSpikeEvent`, `MasterWorkerSpikeResult`, `OrchestrationError`) và `core/orchestration/spike_coordinator.py` (`validate_master_plan_policy`, `run_master_worker_spike`) tuân thủ fail-closed, phân tách vai trò `core.master` (`plan`, không quyền ghi) với `it.artifact_worker` (`accept-edits`, không quyền shell), kiểm soát snapshot cây thư mục trước và sau mỗi bước.
- Chứng minh live end-to-end thật qua Antigravity CLI (`corr-59b284583d7f`, trạng thái `DELIVERED`, tổng thời lượng `105618 ms`, `211` sự kiện gắn nhãn): `master_plan` chạy trong `master_ws` (`conv ff24c4f4-537c-4495-9e25-11fc74cf000b`, `32714 ms`, `25240` tokens `VERIFIED_MEASURED`), `worker_execute` chạy trong `worker_ws` (`conv 7d469871-272a-49da-88ac-a2dbb6609946`, `43022 ms`, `31504` tokens `VERIFIED_MEASURED`, `read_file` và `write_file`), `verify_engine_artifact()` xác nhận `package.json` nguyên vẹn và `proof.txt` đạt `VERIFIED_PASS` khớp SHA-256 `c50b77fd0ab5f284d208122b3c98620d85382870405238f92e8e6efb1d871d0f`, `master_synthesize` tổng hợp chuẩn theo QA (`conv 1030d732-fb38-4b90-9617-53ba6f50a24a`, `26244 ms`, `25467` tokens `VERIFIED_MEASURED`); sau chạy `workspace/` sạch còn `[".gitkeep"]` và `agents/` giữ nguyên `[".gitkeep", "README.md"]`.
Tests / Evidence: `python -m pytest tests -v` (`76 passed, 21 skipped in 4.06s`); `$env:AI_VILLAGE_RUN_LIVE="1"; python -m pytest tests/integration/test_master_worker_spike_live.py -v -rs --log-cli-level=INFO` (`1 passed in 106.24s`); báo cáo kiểm toán tại `docs/reviews/PHASE_03_P03_01_AUDIT.md`.
Blocking issue: Không có.
Next: `P03.02 — Đánh giá đối chứng CrewAI với Custom Orchestrator` (chỉ bắt đầu khi có lệnh triển khai tiếp).

### P03.02 — CrewAI Crew/Flow vs Custom Orchestrator Evaluation & ADR-0002
ID: P03.02
Status: DONE (P03.01-P03.02: DONE; P03.03: TODO)
Scope: pyproject.toml, tests/benchmarks/p03_02/__init__.py, tests/benchmarks/p03_02/models.py, tests/benchmarks/p03_02/custom_harness.py, tests/benchmarks/p03_02/crewai_flow_prototype.py, tests/benchmarks/p03_02/crewai_crew_prototype.py, tests/core/test_p03_02_custom_error_recovery_unit.py, tests/benchmarks/p03_02/test_crewai_evaluation_unit.py, tests/integration/test_p03_02_crewai_benchmark_live.py, tests/README.md, tests/standards/test_standards_consistency.py, docs/decisions/ADR-0002-orchestration-architecture.md, docs/reviews/PHASE_03_P03_02_AUDIT.md, docs/PROGRESS.md
Git SHA: PENDING_COMMIT (xem commit bàn giao `feat(orchestration): benchmark CrewAI versus custom orchestrator and decide ADR-0002` trên git log sau khi push)
Acceptance:
- Cài đặt cô lập `crewai==1.15.45` cùng `pytest==9.1.1` tại `.runtime/crewai-bench-venv` trên Python `3.13.13` giữ Python toàn cục sạch (`crewai_installed: False`) và `pyproject.toml` không thêm dependency production; đo được `124` gói chiếm `556.62 MB` và thời gian import nguội `.pyc` ấm `12963.0 ms` (`crewai`) / `15266.7 ms` (`crewai.flow.flow`) so với `1018.5 ms` của `core.orchestration`.
- Xây dựng nguyên mẫu công bằng gọi qua `EngineRegistry` trên `agy.exe` `1.5.15` cho Phương án A (`custom_harness.py` bọc `run_master_worker_spike` giữ nguyên bản), Phương án B (`crewai_flow_prototype.py` 6 bước kèm `SQLiteFlowPersistence` cô lập) và Phương án C (`crewai_crew_prototype.py` qua cầu `AntigravityEngineBaseLLM`).
- Chứng minh live thật qua Antigravity CLI trên cùng bài toán `package.json -> proof.txt` với QA độc lập `VERIFIED_PASS`: Phương án A `P03.01` `105618 ms`, `5989` ký tự prompt, `211` sự kiện; Phương án B Flow `112066 ms`, `6032` ký tự prompt, `3757 ms` overhead, `213` + `24` sự kiện, thiếu API hủy; Phương án C Crew `115466 ms`, `7369` ký tự prompt (+`23.0%`), `3891 ms` overhead, `0` sự kiện `ToolUsage*`, thiếu API hủy, xung đột retry nội bộ trên `BaseLLM` và `Task.guardrail` từ chối PEP 563.
- Phê duyệt quyết định kiến trúc **`custom_orchestrator`** tại `docs/decisions/ADR-0002-orchestration-architecture.md` và đối chiếu đủ `19` tiêu chí tại `docs/reviews/PHASE_03_P03_02_AUDIT.md`; bảo toàn `ADR-0001`, `agents/` (`['.gitkeep', 'README.md']`) và `workspace/` (`['.gitkeep']`).
Tests / Evidence: `python -m pytest tests -v` (`80 passed, 23 skipped in 5.24s`); `.runtime/crewai-bench-venv/Scripts/python.exe -m pytest tests/benchmarks/p03_02/test_crewai_evaluation_unit.py -v` (`4 passed, 91 warnings in 12.15s`); `$env:AI_VILLAGE_RUN_LIVE="1"; .runtime/crewai-bench-venv/Scripts/python.exe -m pytest tests/integration/test_p03_02_crewai_benchmark_live.py -v -rs` (`2 passed, 39 warnings in 237.80s`).
Blocking issue: Không có.
Next: `P03.03 — Khóa abstraction AgentRuntime` (chỉ bắt đầu khi có lệnh triển khai tiếp).

---

### [2026-11-24] PHASE 03 / P03.03: Agent Runtime Abstraction & Custom Orchestrator Integration
Commit target: `feat(runtime): establish provider-independent AgentRuntime abstraction` (tại nhánh `main`, nối tiếp `516d34cc0b9cbf4accaed37c3eb85f527f60dd53`; giữ nguyên `ADR-0001`, `ADR-0002`, `core/orchestration/spike_models.py`, `core/orchestration/spike_coordinator.py` và `agents/`)
Changes:
- Xây dựng gói `core/runtime/` (`__init__.py`, `contract.py`, `application.py`, `custom_runtime.py`) định nghĩa `@runtime_checkable class AgentRuntime(Protocol)` cùng các Pydantic v2 models `AgentRuntimeInfo`, `WorkspaceScope`, `ExecutionRouting`, `ArtifactAcceptanceSpec`, `AgentRuntimeRequest`, `AgentRuntimeEvent`, `AgentRuntimeArtifactRef`, `AgentRuntimeTelemetry`, `AgentRuntimeError`, `AgentRuntimeResult`.
- Triển khai tầng gọi ứng dụng `execute_agent_workflow` và `AgentWorkflowRunner` chỉ phụ thuộc `core.runtime.contract`, bảo vệ ranh giới ngoại lệ qua `redact_secrets` và chặn `DELIVERED` khi thiếu `VERIFIED_PASS`.
- Triển khai `CustomAgentRuntime` (`custom.master_worker_v1`, `supports_workflow_cancellation=False`) kết nối `EngineRegistry` với `run_master_worker_spike` của P03.01, chuyển tiếp `AgentRuntimeEvent` và giữ nguyên `None` cho telemetry thiếu từ provider.
- Cập nhật `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py`, `tests/README.md`, bổ sung `tests/core/test_agent_runtime_contract_unit.py` và `tests/integration/test_agent_runtime_live.py`, tạo báo cáo `docs/reviews/PHASE_03_P03_03_AUDIT.md` và đánh dấu `PHASE 03: DONE` (không tự đánh dấu `Gate C` hay `PHASE 04`).
Tests / Evidence: `python -m pytest tests -v` (`85 passed, 24 skipped`, 0 failed); `$env:AI_VILLAGE_RUN_LIVE="1"; python -m pytest tests/integration/test_agent_runtime_live.py -v -rs --log-cli-level=INFO` (`1 passed in 127.53s`, `inv-03e9d5039fc8`, `corr-006ceff3bee0`, `DELIVERED`, `VERIFIED_PASS`, SHA-256 `26d6cbc3dcb476f5e68a435edc2406ea841b05c378d4cc67a490fc8593f48149`, `233` events, `62626` total tokens).
Blocking issue: Không có.
Next: Chờ lệnh nghiệm thu **Gate C** hoặc triển khai **PHASE 04 / P04.01** (dừng sau `P03.03`).

---

### [2026-11-24] PHASE 04 / P04.01: Core Contracts & Foundation Data Models
Commit target: `feat(core): establish task runtime foundation contracts` (tại nhánh `main`, nối tiếp `d7c1600e31832c4fea22883bd7d16b9a257c9c30`; giữ nguyên `ADR-0001`, `ADR-0002`, `core/runtime/*`, `core/orchestration/*`, `engines/*` và `agents/`)
Changes:
- Xây dựng gói `core/contracts/` gồm `10` tệp (`__init__.py`, `identifiers.py`, `references.py`, `agent.py`, `session.py`, `artifact.py`, `run.py`, `task.py`, `event.py`, `compat.py`) dùng Pydantic v2 `ConfigDict(extra="forbid")`.
- Chuẩn hóa bộ định danh tách miền (`task_*`, `run_*`, `art_*`, `evt_*`, `chk_*`, `ntf_*`, `prj_*`, `evd_*`, UUID v4 `session_id` hỗ trợ `legacy_session_ref`), `AgentIdentity` kèm ngoại lệ `core.master`/`orchestration`, tách biệt `Task`/`Run`, `Agent`/`Session`, `Artifact`/`QA VERIFIED_PASS` và `ConnectionRef` không chứa raw API key.
- Bổ sung cầu nối thuần chỉ đọc trong `core/contracts/compat.py` bảo toàn `AgentRuntime` của P03.03 và `EngineConnectionRef`; cập nhật `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py`, `tests/README.md`, tạo `tests/core/test_p04_01_core_contracts_unit.py` và `docs/reviews/PHASE_04_P04_01_AUDIT.md`.
Tests / Evidence: `python -m pytest tests/core/test_p04_01_core_contracts_unit.py -v` (`17 passed`); `python -m pytest tests -v -rs` (offline contract/regression suite xác minh PASS với 0 failed, giữ 24 ca live/CrewAI skipped; không chạy live `agy.exe` do thuần dữ liệu).
Blocking issue: Không có.
Next: Chờ lệnh triển khai **`P04.02 — Task state machine`** (dừng sau `P04.01`, chưa tự đánh dấu `Gate C` hay `PHASE 04 DONE`).

---

### [2026-11-24] PHASE 04 / P04.02: Task State Machine, Guarded Transitions & Truthful Progress
Commit target: `feat(core): implement guarded task and run state machines` (tại nhánh `main`, nối tiếp `00d2de223b97143a24609afb62b50aa6b344f612`; giữ nguyên `core/contracts/*`, `core/runtime/*`, `core/orchestration/*`, `engines/*` và `agents/`)
Changes:
- Xây dựng gói `core/tasks/` gồm `5` mô-đun (`__init__.py`, `transitions.py`, `guards.py`, `state_machine.py`, `projections.py`) tách riêng ma trận `Task` và `Run`, giữ bất biến đầu vào và kiểm chứng mọi chuyển đổi bằng các guard fail-closed.
- Thực thi QA completion gate chặn `llm_self_report`, `worker_agent`, producer tự nghiệm thu, thiếu `QaVerificationEvidence` hoặc artifact/checklist chưa xác minh; cung cấp cặp thao tác `start_task_run`, `complete_run_only`, `fail_task_run`, `timeout_task_run`, `cancel_task_run` giữ nhất quán `active_run_id`.
- Phát `Event` hợp lệ trong bộ nhớ (`task.status_changed`, `run.started`, `run.completed`, `run.failed`, `run.cancelled`, `run.timed_out`), ghi nhận khoảng trống chưa có `run.status_changed` cho trạng thái chờ của `Run` để `P04.03` xem xét; bổ sung projection chỉ đọc cho Kanban `6` cột chuẩn UX, Checklist có bằng chứng và Timing tính từ timestamp gốc không tạo ETA giả.
- Cập nhật `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py`, `tests/README.md`, tạo `tests/core/test_p04_02_task_state_machine_unit.py` và `docs/reviews/PHASE_04_P04_02_AUDIT.md`.
Tests / Evidence: `python -m pytest tests/core/test_p04_02_task_state_machine_unit.py -v` (`6 passed` với fixture Python thuần); `python -m pytest tests -v -rs` (`108 passed, 24 skipped`, 0 failed; không chạy live `agy.exe` hay benchmark CrewAI).
Blocking issue: Không có.
Next: Chờ lệnh triển khai **`P04.03 — Event journal`** (dừng sau `P04.02`, chưa tự đánh dấu `PHASE 04 DONE` hay `Gate C PASS`).

---

### [2026-11-24] PHASE 04 / P04.03: Event Journal, Deterministic Replay & Activity Timeline
Commit target: `feat(core): implement append-only event journal and replay` (tại nhánh `main`, nối tiếp `c45c2ad3955300ba172c09057e17cfa0e2b70964`; giữ nguyên `ADR-0001`, `ADR-0002`, `core/runtime/*`, `engines/*` và `agents/`)
Changes:
- Bổ sung `run.status_changed` tương thích ngược vào `core/contracts/event.py` và cập nhật `transition_run` tại `core/tasks/state_machine.py` để phát Event đầy đủ cho các trạng thái chờ/chặn và phục hồi của `Run`.
- Xây dựng gói `core/events/` gồm `4` mô-đun (`__init__.py`, `journal.py`, `replay.py`, `projections.py`) với `InMemoryEventJournal` chỉ ghi thêm an toàn đa luồng (`RLock`), cấp phát `sequence_number` đơn điệu, phân tách duplicate giống hệt vs xung đột, batch atomicity trong bộ nhớ, kiểm tra toàn vẹn lịch sử replay và dựng `ActivityTimelineProjection`.
- Tích hợp `record_task_transition`, `record_run_transition`, `record_paired_transition` và `record_runtime_event`; cập nhật `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py`, `tests/README.md`, `tests/core/test_p04_02_task_state_machine_unit.py`, bổ sung `tests/core/test_p04_03_event_journal_unit.py` và `docs/reviews/PHASE_04_P04_03_AUDIT.md`.
Tests / Evidence: `python -m pytest tests/core/test_p04_03_event_journal_unit.py -v` (`12 passed`); `python -m pytest tests/core/test_p04_02_task_state_machine_unit.py -v` (`6 passed`); `python -m pytest tests -v -rs` (`120 passed, 24 skipped`, 0 failed; vận hành trong bộ nhớ, chưa lưu SQLite hay chạy live `agy.exe`).
Blocking issue: Không có.
Next: Chờ lệnh triển khai **`P04.04 — SQLite migrations`** (dừng sau `P04.03`, chưa tự đánh dấu `P04.04`–`P04.07`, `PHASE 04 DONE` hay `Gate C PASS`).

---

### [2026-11-25] PHASE 04 / P04.04: SQLite Schema Foundation & Versioned Migrations
Git SHA: `759558e12722eb9732757194d5c58f9b79e25f41` (`feat(storage): establish versioned SQLite schema and migrations` tại nhánh `main`, nối tiếp `b5dad2da6ac9269d5a240ccd047fc7259efaa028`; giữ nguyên `core/*`, `engines/*`, `agents/*`)
Changes:
- Xây dựng gói `storage/db/` (`__init__.py`, `connection.py`, `migrations.py`, `migrations/0001_initial.sql`) sử dụng `sqlite3` chuẩn Python `3.13.13` (`SQLite 3.50.4`), tách hoàn toàn khỏi `core/`, không tạo tệp database khi import và bật `PRAGMA foreign_keys=ON` trên mọi kết nối.
- Thiết lập 10 bảng trong `0001_initial.sql` (`schema_migrations`, `projects`, `connections`, `tasks`, `runs`, `sessions`, `checklist_items`, `artifacts`, `events`, `notifications`), khóa ngoại phức hợp `(active_run_id, task_id) -> runs(run_id, task_id)` ngăn sở hữu chéo Task/Run, `CHECK` bảo toàn `NULL` telemetry và QA `VERIFIED_PASS`, `credential_ref` chặn chuỗi secret, `16` chỉ mục và trigger `trg_events_no_update`/`trg_events_no_delete` chặn sửa/xóa `events`.
- Triển khai `split_sql_statements` qua `sqlite3.complete_statement()` thay cho `executescript()` để bảo toàn giao dịch `BEGIN IMMEDIATE` khi rollback migration thất bại giữa chừng, cùng `verify_schema_compatibility()` chặn mismatch checksum, downgrade hoặc schema vượt phiên bản mã.
- Cập nhật `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py`, `tests/README.md`, bổ sung `tests/storage/test_p04_04_sqlite_migrations.py` và xuất báo cáo `docs/reviews/PHASE_04_P04_04_AUDIT.md`.
Tests / Evidence: `python -m pytest tests/storage/test_p04_04_sqlite_migrations.py -v` (`7 passed`); `python -m pytest tests -v -rs` (`127 passed, 24 skipped`, 0 failed); `git diff --check` (0 lỗi).
Blocking issue: Không có.
Next: Chuyển tiếp sang **`P04.05 — Persistent repositories and restart recovery`** theo kế hoạch batch đã duyệt (chưa đánh dấu `P04.05`–`P04.07`, `PHASE 04 DONE` hay `Gate C PASS`).

---

### [2026-11-25] PHASE 04 / P04.05: Persistent Repositories, Transactional Service & Restart Recovery
Git SHA: `57b9a44eef0e98e954c63ba58f7c1c957bae71f7` (`feat(storage): implement persistent repositories and recovery` tại nhánh `main`, nối tiếp `759558e12722eb9732757194d5c58f9b79e25f41`; giữ nguyên `core/contracts/*`, `core/tasks/*`, `core/events/*`, `core/runtime/*`, `engines/*`, `agents/*`)
Changes:
- Xây dựng gói `storage/repositories/` (`__init__.py`, `errors.py`, `interfaces.py`, `event_journal.py`, `sqlite_store.py`, `service.py`, `recovery.py`) cung cấp Protocol interfaces (`TaskRepository`, `RunRepository`, `SessionRepository`, `MetadataRepository`), `SQLiteEventJournal` tương thích `core.events.journal.EventJournal`, `SQLiteRepositoryStore` kiểm soát revision/ownership/secret/NULL telemetry, `PersistentWorkflowService` ghi nguyên tử State Machine + Task/Run + Event trong một giao dịch `BEGIN IMMEDIATE`, và `recover_task`/`recover_run` tái dựng lịch sử từ `baseline_json` + phát hiện `RUNNING` cần reconciliation.
- Cập nhật `tests/stage_a/test_stage_a_baseline.py` (mở phép `storage/repositories/`), `tests/standards/test_standards_consistency.py`, `tests/README.md`, bổ sung `tests/storage/test_p04_05_persistent_repositories.py`, `tests/storage/test_p04_05_persistence_acceptance.py` và xuất báo cáo `docs/reviews/PHASE_04_P04_05_AUDIT.md`.
Tests / Evidence: `python -m pytest tests/storage -v` (`20 passed`); `python -m pytest tests/core -v` (`67 passed`); `python -m pytest tests -v -rs` (`140 passed, 24 skipped`, 0 failed); kiểm chứng acceptance restart `recovery_status=VERIFIED_CLEAN`, `before_count=7`, `after_count=7`, `seq_first=1`, `seq_last=7`; `git diff --check` (0 lỗi).
Blocking issue: Không có.
Next: Chờ lệnh triển khai **`P04.06 — Workflow cancellation, timeout, fallback & idempotency`** (dừng sau `P04.05`, chưa tự đánh dấu `P04.06`–`P04.07`, `PHASE 04 DONE` hay `Gate C PASS`).

---

### [2026-11-25] PHASE 04 / P04.06: Workflow Lifecycle, Cancellation, Timeout, Fallback & Idempotency
Commit target: `feat(core): implement workflow lifecycle and idempotency` (tại nhánh `main`, nối tiếp `57b9a44eef0e98e954c63ba58f7c1c957bae71f7`; giữ nguyên `0001_initial.sql`, `CustomAgentRuntime.supports_workflow_cancellation=False` và `agents/`)
Changes:
- Bổ sung `workflow.cancel_requested`, `workflow.fallback_evaluated`, `workflow.reconciliation_recorded` vào `core/contracts/event.py`; thêm migration `storage/db/migrations/0002_workflow_lifecycle.sql` (`idempotency_keys`, `run_executions`) và `get_latest_migration_version()` trong `storage/db/migrations.py`.
- Xây dựng `core/tasks/fallback.py` và `core/tasks/lifecycle.py` (`WorkflowLifecycleController`, `OwnedExecutionHandle`, `LifecyclePersistencePort`) tách biệt yêu cầu cancel khỏi xác nhận dừng tiến trình, chống xung đột timeout/cancel/completion, đối chiếu sau restart (`NEEDS_RECONCILIATION`) và chặn xoay vòng API key.
- Kết nối `AntigravityOwnedExecutionHandle` và `OwnedSubprocessHandle` tại `engines/antigravity/lifecycle.py`, triển khai `SQLiteLifecycleRepository` và `SQLiteLifecyclePersistenceAdapter` tại `storage/repositories/lifecycle_repo.py`.
- Bổ sung `tests/core/test_p04_06_workflow_lifecycle_unit.py`, `tests/integration/test_p04_06_workflow_lifecycle.py` và xuất báo cáo `docs/reviews/PHASE_04_P04_06_AUDIT.md`.
Tests / Evidence: `python -m pytest tests/core/test_p04_06_workflow_lifecycle_unit.py tests/integration/test_p04_06_workflow_lifecycle.py tests/storage -v` (`29 passed`); `python -m pytest tests -v -rs` (`149 passed, 24 skipped`, 0 failed); `git diff --check` (0 lỗi). Commit `P04.06` thực tế: `984f1c963b119736a8f5981a1b582d9744ebcd74`.
Blocking issue: Không có.
Next: Chuyển tiếp sang **`P04.07 — Governance, permission manager & human approval gate`** (chưa đánh dấu `P04.07`, `PHASE 04 DONE` hay `Gate C PASS`).

### [2026-11-26] PHASE 04 / P04.07: Governance, Permission Manager & Human Approval Gate
Phase: PHASE 04 / P04.07
Actor: AI Village Agent
Commit target: `feat(governance): implement permission and approval gates`
Summary:
- Bổ sung migration SQLite v3 `storage/db/migrations/0003_governance_approvals.sql` và `SQLiteApprovalRepository` (`storage/repositories/approval_repo.py`) cùng `transaction_scope()` và `shared_conn_provider` trên `SQLiteRepositoryStore` và `SQLiteEventJournal`.
- Triển khai tầng Governance thuần túy tại `core/governance/`: `TrustedAuthContext`, `PolicyRule`, `RoutingContext`, `PolicyEvaluator` (ưu tiên `DENY > REQUIRE_APPROVAL > ALLOW`, chặn `AUDIT_ONLY` cấp quyền, fail-closed), `validate_workspace_path` (chặn traversal, cross-task, symlink/junction, tệp bí mật, đường dẫn hệ thống), `ApprovalService` (chống tự duyệt, quá hạn, giả mạo fingerprint, tái sử dụng một lần, rollback nguyên tử khi handler lỗi) và `PermissionManager` gắn kiểm toán bắt buộc với `WorkflowLifecycleController`.
- Bổ sung `tests/core/test_p04_07_governance_unit.py`, `tests/integration/test_p04_07_governance_persistence.py`, cập nhật `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py`, `tests/README.md` và xuất báo cáo `docs/reviews/PHASE_04_P04_07_AUDIT.md`.
Tests / Evidence: `python -m pytest tests/core/test_p04_07_governance_unit.py tests/integration/test_p04_07_governance_persistence.py tests/storage -v` (`32 passed in 4.56s`); `python -m pytest tests -v -rs` (`161 passed, 24 skipped in 14.95s`); `git diff --check` (0 lỗi).
Commit actual: `37a333941624ee576c763d7b74ba3c1a1ff2aca1` (`feat(governance): implement permission and approval gates`)
Blocking issue: Không có.
Next: Chuyển tiếp sang **Stage 3 — Conditional Gate C Audit**.

### [2026-11-26] PHASE 04 / GATE C: Phase 04 End-to-End Verification & Acceptance Audit
Phase: PHASE 04 / Gate C
Actor: AI Village Agent
Commit target: `docs(audit): verify phase 04 gate c`
Summary:
- Bổ sung bộ kiểm thử nghiệm thu `tests/integration/test_phase_04_gate_c_acceptance.py` (4 kịch bản end-to-end offline: Task -> SQLite -> Governance allow/deny -> Approval checkpoint `WAITING_APPROVAL` pause/restart/resume & tiêu thụ một lần -> tiến trình con sở hữu `OwnedSubprocessHandle` -> QA SHA-256 độc lập `verify_engine_artifact` -> `COMPLETED` -> tái dựng `recover_task`/`replay_task_history`/`project_activity_timeline`; cô lập tiến trình anh em khi cancel; timeout xác thực deadline trước `TIMED_OUT`; idempotent retry & đối soát `RUNNING` thành `NEEDS_RECONCILIATION`).
- Cập nhật `tests/README.md` và xuất báo cáo nghiệm thu `docs/reviews/PHASE_04_GATE_C_AUDIT.md` xác nhận 14/14 tiêu chí đạt chuẩn (tách bạch rõ `OFFLINE_VERIFIED_PASS` và không gắn `LIVE_VERIFIED` vì chưa chạy `AI_VILLAGE_RUN_LIVE=1`).
Tests / Evidence: `tests/integration/test_phase_04_gate_c_acceptance.py` (`4 passed in 1.99s`); `tests/core` (`79 passed in 4.71s`); `tests/storage` (`20 passed in 3.53s`); `tests/integration` (`13 passed, 23 skipped in 7.81s`); `tests/stage_a tests/standards` (`13 passed in 0.63s`); toàn kho `python -m pytest tests -v -rs` (`165 passed, 24 skipped in 16.62s`); `git diff --check` (0 lỗi).
Commit actual: `dd2de05da1158b59dcced3bf3ffe7edd2efc4faf` (`docs(audit): verify phase 04 gate c`)
Blocking issue: Không có.
Next: Hoàn tất `PHASE 04: DONE (Gate C: PASS)`; chuyển tiếp sang **PHASE 05 / Batch 01 (`P05.01` + `P05.02`)**.

### [2026-11-26] PHASE 05 / P05.01: Agent Manifest Schema & Safe YAML Loader
Phase: PHASE 05 / P05.01
Actor: AI Village Agent
Commit target: `feat(agents): establish validated agent manifests`
Summary:
- Triển khai tầng schema và bộ nạp YAML an toàn tại `core/agents/` (`department.py`, `manifest.py`, `loader.py`, `__init__.py`) dùng Pydantic v2 `extra="forbid"` và `_StrictNoDuplicateSafeLoader(yaml.SafeLoader)` phát hiện khóa trùng, thẻ YAML nguy hiểm, symlink/junction thoát ranh giới, file vượt ngưỡng và sai lệch thư mục với `id`.
- Khởi tạo manifest tĩnh chính thức tại `agents/master/agent.yaml` (`core.master`, `system_role: "orchestrator"`, `department: "orchestration"`, `fs_write: []`, `tools.allowed: []`) và `agents/roles/it_artifact_worker/agent.yaml` (`it.artifact_worker`), bảo toàn ánh xạ sang `AgentIdentity` và `SpikeAgentSpec` mà không tự cấp quyền hay gọi Engine.
- Bổ sung `tests/agents/test_p05_01_agent_manifest.py`, cập nhật allowlist Stage A và Standards tại `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py`, `tests/README.md`, và xuất báo cáo `docs/reviews/PHASE_05_P05_01_AUDIT.md`.
Tests / Evidence: `python -m pytest tests/agents/test_p05_01_agent_manifest.py tests/stage_a tests/standards -v` (`22 passed in 9.48s`); `python -m pytest tests -v -rs` (`174 passed, 24 skipped in 56.57s`); `git diff --check` (0 lỗi). Commit `P05.01` thực tế: `5895cea5e0bf84386fc59ff7c0e79ef72986c27f`.
Blocking issue: Không có.
Next: Chuyển tiếp sang **P05.02 — Agent Registry** (chưa đánh dấu `P05.02` hay `PHASE 05 DONE`).

### [2026-11-26] PHASE 05 / P05.02: Versioned Agent Registry & Governance Integration
Phase: PHASE 05 / P05.02
Actor: AI Village Agent
Commit target: `feat(agents): implement versioned agent registry`
Summary:
- Bổ sung SQLite migration `storage/db/migrations/0004_agent_registry.sql` (`agent_registry`, `agent_manifest_versions` với trigger bất biến `UPDATE`/`DELETE`) và `SQLiteAgentRegistryRepository` (`storage/repositories/agent_registry_repo.py`) gắn vào `SQLiteRepositoryStore.agents`.
- Triển khai `AgentRegistryService` (`core/agents/registry.py`) hỗ trợ đăng ký, cập nhật có khóa lạc quan `record_version`, phân tích leo thang thay đổi `analyze_manifest_diff`, vô hiệu hóa/kích hoạt lại không xóa lịch sử và không hủy `Run` đang chạy, tìm kiếm theo `department`/`capability`/I/O/trạng thái, đối soát sai lệch YAML `detect_manifest_drift`, và xuất `AgentExplorerSummary` tách biệt khỏi Runtime State (`NOT_OBSERVED_BY_REGISTRY`).
- Mở rộng `core/contracts/event.py` (`agent.registered`, `agent.updated`, `agent.disabled`, `agent.enabled`, `agent.drift_detected`) và `core/governance/evaluator.py` (chặn tự sửa đổi `SELF_MODIFICATION_FORBIDDEN`, chặn Worker sửa Registry, bảo vệ `core.master`, bắt buộc Approval Gate cho thay đổi quyền/phòng ban/kết nối/tăng limits).
- Bổ sung `tests/agents/test_p05_02_agent_registry.py` (gồm Acceptance Scenario 21 bước trên SQLite thật + restart), cập nhật `tests/standards/test_standards_consistency.py`, `tests/README.md`, và xuất báo cáo `docs/reviews/PHASE_05_P05_02_AUDIT.md`.
Tests / Evidence: `tests/agents` (`14 passed in 4.35s`); `tests/storage` (`20 passed in 9.18s`); `tests/core` (`79 passed in 7.52s`); `tests/stage_a tests/standards` (`13 passed in 0.85s`); toàn kho `python -m pytest tests -v -rs` (`179 passed, 24 skipped in 28.14s`); `git diff --check` (0 lỗi). Commit `P05.02` thực tế: `89045808519837f709e6a2a9442551cf7a28a978`.
Blocking issue: Không có.
Next: Hoàn tất `P05.01` + `P05.02`; dừng đúng phạm vi trước `P05.03 — Master Planning` và chưa đánh dấu `PHASE 05 DONE`.

---

### [2026-11-26] PHASE 05 / P05.03: Structured Master Planning & Revision History
Phase: PHASE 05 / P05.03
Actor: AI Village Agent
Commit target: `feat(orchestration): implement structured master planning`
Summary:
- Bổ sung `plan.created`, `plan.revised`, `plan.applied` vào `core/contracts/event.py` và chuẩn hóa `validate_tool_id_syntax` tại `core/contracts/identifiers.py`.
- Xây dựng `core/orchestration/planning_models.py` (`StructuredUserBrief`, `MasterWorkPlan`, `PlanStepSpec`, `PlanRoutingProposal`, `StoredMasterPlan`, `PlanRevisionRecord`, `PlanRepository`) và `core/orchestration/planning.py` (`MasterPlanningService`, `build_master_planning_prompt`, `parse_master_plan_json`, `analyze_brief_completeness`), sử dụng lazy export PEP 562 tại `core/orchestration/__init__.py` để giữ ranh giới tầng sạch và không vòng lặp import.
- Bổ sung SQLite migration `storage/db/migrations/0005_master_planning.sql` (`master_plans`, `master_plan_revisions` kèm trigger chống sửa/xóa lịch sử) và `SQLitePlanRepository` (`storage/repositories/planning_repo.py`) gắn vào `SQLiteRepositoryStore.plans`.
- Bổ sung bộ kiểm thử `tests/orchestration/test_p05_03_master_planning.py`, cập nhật `tests/standards/test_standards_consistency.py`, `tests/README.md`, và xuất báo cáo `docs/reviews/PHASE_05_P05_03_AUDIT.md`.
Tests / Evidence: `tests/orchestration/test_p05_03_master_planning.py` (`7 passed in 4.58s`); `tests/agents tests/storage tests/core tests/stage_a tests/standards` (`126 passed in 27.99s`); toàn kho `python -m pytest tests -v -rs` (`186 passed, 24 skipped in 44.50s`); `git diff --check` (0 lỗi). Commit `P05.03` thực tế: `11ae005c07d8cdc3a62c922e489f9a73d9d20792`.
Blocking issue: Không có.
Next: Chuyển tiếp sang `P05.04 — Dynamic Team Builder` trong Batch 02 (chưa đánh dấu `P05.04` hay `PHASE 05 DONE`).

---

### [2026-11-26] PHASE 05 / P05.04: Capability-Based Dynamic Team Builder & Acceptance
Phase: PHASE 05 / P05.04
Actor: AI Village Agent
Commit target: `feat(orchestration): implement capability-based dynamic team builder`
Summary:
- Bổ sung `team.proposal_created`, `team.proposal_revised`, `team.assignment_evaluated`, `team.assigned`, `team.stale_detected`, `team.missing_capability` vào `core/contracts/event.py`.
- Xây dựng `core/orchestration/team_models.py` (`PinnedAgentAssignment`, `StepAssignmentEntry`, `CandidateEvaluation`, `TeamProposal`, `StoredTeamProposal`, `TeamProposalRevisionRecord`, `TeamStalenessReport`, `TeamBuildRequest`, `TeamAssignmentResult`, `TeamProposalRepository`) và `core/orchestration/team_builder.py` (`DynamicTeamBuilderService` tối thiểu hóa đội hình, loại trừ `core.master`/không `ACTIVE`, đối chiếu `declared`/`validated`/`observed_in_execution`, kiểm soát I/O/tool/write/routing/residency, ghim `(agent_id, manifest_revision)`, phát hiện `STALE` và kiểm quyền `agent.assign` + Approval Gate).
- Bổ sung SQLite migration `storage/db/migrations/0006_team_proposals.sql` (`team_proposals`, `team_proposal_revisions` kèm trigger chống sửa/xóa lịch sử) và `SQLiteTeamProposalRepository` (`storage/repositories/team_repo.py`) gắn vào `SQLiteRepositoryStore.teams`.
- Bổ sung `tests/orchestration/test_p05_04_dynamic_team_builder.py` và 4 kịch bản nghiệm thu tích hợp tại `tests/orchestration/test_p05_03_04_integration_acceptance.py`, cập nhật `tests/standards/test_standards_consistency.py`, `tests/README.md`, và xuất báo cáo `docs/reviews/PHASE_05_P05_04_AUDIT.md`.
Tests / Evidence: `test_p05_03_master_planning.py` (`7 passed in 7.02s`); `test_p05_04_dynamic_team_builder.py` (`4 passed in 12.16s`); `test_p05_03_04_integration_acceptance.py` (`4 passed in 11.07s`); `tests/agents` (`14 passed in 8.79s`); `tests/storage` (`20 passed in 15.00s`); `tests/core` (`79 passed in 22.98s`); `tests/stage_a tests/standards` (`13 passed in 2.40s`); chạy toàn kho cuối cùng trước khi commit và push.
Blocking issue: Không có.
Next: Hoàn tất `P05.03` + `P05.04` (Batch 02); dừng đúng phạm vi trước `P05.05 — Worker Session Lifecycle` và chưa đánh dấu `PHASE 05 DONE` hay `Gate D PASS`.

---

### [2026-11-27] PHASE 05 Completion (`P05.05`–`P05.07`)
- `P05.05` (`593005f`): Vòng đời phiên Worker tách biệt UUID v4, preflight 18 điểm, cô lập `provider_conversation_id`, khôi phục `NEEDS_RECONCILIATION` (`docs/reviews/PHASE_05_P05_05_AUDIT.md`).
- `P05.06` (`9ec1eb2`): Bàn giao Worker có bằng chứng `hoff_*`, kiểm tra DAG + SHA-256 + `VERIFIED_PASS`, gói ngữ cảnh gắn `UNTRUSTED_UPSTREAM_DATA_NOTICE` (`docs/reviews/PHASE_05_P05_06_AUDIT.md`).
- `P05.07` (`706b645`): Quy trình đề xuất, đánh giá độc lập và kích hoạt Agent tuyển mới qua `AgentRegistryService` kèm `0009_agent_recruitment.sql` (`docs/reviews/PHASE_05_P05_07_AUDIT.md`).

### [2026-11-27] PHASE 06 & Gate D Audit (`P06.01`–`P06.06`)
Phase: PHASE 06 / Gate D
Actor: AI Village Agent
Summary:
- Xây dựng `core/orchestration/meeting_models.py`, `core/orchestration/meetings.py` (`MeetingCoordinatorService` cho `P06.01`–`P06.04`) và `core/orchestration/delivery.py` (`CollaborationDeliveryService` cho `P06.05`–`P06.06`).
- Bổ sung SQLite migration `storage/db/migrations/0010_meetings_collaboration_delivery.sql` (`meetings`, `meeting_decisions` bất biến, `worker_conflicts`, `master_deliveries`) cùng `SQLiteCollaborationRepository` gắn `store.collaboration`, mở rộng `EventType` và Governance (`meeting.convene`, `meeting.participate`, `meeting.decide`, `master.deliver`, `inv.master_delivery_no_qa_bypass`).
- Kiểm chứng qua `tests/orchestration/test_p06_01_04_meetings.py` (`10 passed`), `tests/orchestration/test_p06_05_06_delivery_and_gate_d.py` (`3 passed`), kịch bản E2E `Gate D` khép kín và báo cáo `docs/reviews/PHASE_06_GATE_D_AUDIT.md` ở mức `Offline End-to-End Verified` (`PASS`).
Next: Chuyển sang `PHASE 07 — Tools độc lập với phòng ban`.

### [2026-11-27] Pre-Stage E Hardening & Ponytail Optimization
Phase: CHẶNG D -> Tiền điều kiện CHẶNG E
Actor: AI Village Agent
Summary:
- Chuẩn hóa `resolve_trusted_auth_context` và `actor_kind_to_event_source` về `core/governance/models.py`, gắn trường `auth_context` vào các request tuyển dụng, handoff, phiên worker và hội họp/bàn giao để chặn tự đúc quyền `human_operator` khi thiếu chứng thư xác thực; khóa quyền kích hoạt tuyển mới về `human_operator` (`OPERATOR_ACTIVATION_REQUIRED`).
- Sửa đua khóa `StaleStateError` khi chạy hai worker song song qua `_task_locks`, cộng dồn `telemetry` đa bước trên `Run` bằng `_merge_run_telemetry` và cắt gọn an toàn `reason`/`evidence_summary` tối đa `500` ký tự trong `core/orchestration/worker_sessions.py`.
- Đồng bộ kiểm chứng `artifact_ids` khi `recover_task` chạy giữa chừng sau Handoff (`core/events/replay.py`, `storage/repositories/recovery.py`), siết đối chiếu `run_id` và cặp Agent trong `resolve_worker_conflict` (`core/orchestration/delivery.py`), và tái sử dụng kết nối SQLite theo thread trong `SQLiteRepositoryStore` (`storage/repositories/sqlite_store.py`).
- Dọn hàm thừa `_terminate_process`, hợp nhất `_row_to_session` và `_require_non_blank_prompt`, cập nhật `AGENTS.md`, `pyproject.toml`, `.gitattributes` (chuẩn hóa LF) và bổ sung bộ hồi quy `tests/orchestration/test_pre_stage_e_hardening.py` (`6 passed`; toàn bộ suite đạt `241 passed, 24 skipped`).
Next: Chốt quyết định phạm vi endpoint tải Artifact cho `Gate E` với người vận hành rồi khởi động `P07.01`.

### [2026-11-27] PHASE 07: Tools độc lập với phòng ban, Governed MCP Bridge & Ma trận 9 phòng ban (`P07.01`–`P07.06`)
Phase: PHASE 07 (`P07.01`–`P07.06`)
Actor: AI Village Agent
Summary:
- Cài đặt và nghiệm thu các gói được người vận hành phê duyệt (Gói A + Gói B): `jsonschema`, `httpx`, `pypdf`, `playwright` (+ Chromium), `mcp`, `ddgs`, `markitdown[pdf,docx,xlsx]`, `markitdown-mcp`, kèm làm ấm `@playwright/mcp`, `mcp-server-fetch`, `mcp-server-git`; cập nhật `pyproject.toml` và `.gitignore`.
- Triển khai tầng điều phối công cụ thuần tại `core/tools/` (`models.py`, `registry.py`, `runtime.py`, `__init__.py` gồm hủy hợp tác `ToolCancelledError`), migration SQLite `storage/db/migrations/0011_tool_registry_and_executions.sql` (`tool_registry`, bảng bất biến `tool_executions`), `SqliteToolRepository` tại `storage/repositories/tool_repo.py` gắn `store.tools`, mở rộng `core/contracts/event.py` và `core/governance/evaluator.py` (11 action mới, `git.write` & `browser.interact` qua Approval Gate).
- Triển khai `GovernedMcpBridge` duy nhất tại `tools/mcp_bridge/client.py` (lọc allowlist máy chủ, tước biến môi trường bí mật, timeout và redact đầu ra) cùng toàn bộ 17 công cụ chuẩn hóa trên 5 nhóm `tools/files/` (4), `tools/office/` (7), `tools/code/` (2 + `sandbox/Dockerfile`), `tools/research/` (2), `tools/browser/` (2) đăng ký qua `tools/registry_bootstrap.py`.
- Bổ sung 9 manifest phòng ban chính thức tại `agents/departments/{hr,resources,service,marketing,it,reception,process,qa,vault}/department.yaml` khai báo `default_tools` khuyến nghị (không tự cấp quyền), cập nhật `tools/README.md`, `agents/README.md`, `tests/README.md`, `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py` và báo cáo kiểm toán `docs/reviews/PHASE_07_AUDIT.md`.
- Viết mới 6 bộ kiểm thử fail-closed tại `tests/tools/` bao quát đủ 12 kịch bản `TOOL_SPEC.md`, kiểm tra trực tiếp cả 17 công cụ (gồm Playwright Chromium headless thật trên local HTTP server, Git CLI thật, DOCX/XLSX/PDF/MarkItDown thật) và xác minh live stdio với `mcp-server-git`, `markitdown_mcp`, `@playwright/mcp`, `mcp-server-fetch`.
Blocking issue: Chưa chạy kiểm thử container Docker sống (`test_docker_sandbox_live_execution`, `@pytest.mark.live`) vì Docker Desktop daemon trên host đang tắt (`fail-closed SANDBOX_UNAVAILABLE`).
Tests / Evidence: Commit triển khai chính `8c23d7f` và commit hoàn tất `2a7be16`; `python -m pytest tests/tools -v` (`17 passed, 1 skipped`); toàn bộ suite `python -m pytest tests -q` (`258 passed, 25 skipped`); kiểm tra live stdio MCP thật (`mcp-server-git`, `markitdown_mcp`, `@playwright/mcp`, `mcp-server-fetch`); `git diff --check` sạch lỗi.
Next: Chuyển sang **PHASE 08 — Storage, Vault & Knowledge** (`P08.01`–`P08.05`) và chốt phạm vi API tải Artifact cho `Gate E`.

### [2026-11-27] PHASE 08 & Gate E Audit: Storage, Vault, Knowledge, Backup/Trash & Artifact Download API (`P08.01`–`P08.05`)
Phase: PHASE 08 / Gate E (`P08.01`–`P08.05`)
Actor: AI Village Agent
Summary:
- Bổ sung SQLite migration `storage/db/migrations/0012_vault_artifacts_evidence_knowledge_trash.sql` (`vault_blobs`, `artifact_registry_entries`, `artifact_task_references`, `evidence_records` với trigger bất biến `UPDATE`/`DELETE`, `knowledge_entries`, `vault_backups`), mở rộng `EventType` tại `core/contracts/event.py` và 7 Action ID quản trị Kho/Tri thức tại `core/governance/evaluator.py`.
- Xây dựng `storage/artifacts/` (`models.py`, `vault.py`, `__init__.py`) với `ArtifactVaultService`: lưu blob khử trùng lặp theo SHA-256, lịch sử phiên bản SemVer, xem trước DOCX/XLSX/PDF/PNG/TEXT/BINARY, so sánh cấu trúc/văn bản xác định `llm_generated=False`, thùng rác bảo vệ tham chiếu chéo `safe_bulk_trash`, purge và restore qua Approval Gate dùng một lần, cùng backup SQLite + blob có kiểm băm và retention pruning.
- Xây dựng `storage/knowledge/` (`models.py`, `vault.py`, `__init__.py`) với `EvidenceAndKnowledgeService`: lưu bằng chứng bất biến, tổng hợp `QaInspectionBundle`, tìm kiếm `search_knowledge` lọc phân quyền trước khi chấm điểm từ khóa trên metadata (`semantic_search_enabled=False`).
- Mở khóa tối giản hai endpoint đọc-chỉ phục vụ `Gate E` tại `api/artifacts.py` (`GET /api/v1/artifacts/{artifact_id}` và `GET /api/v1/artifacts/{artifact_id}/download` kiểm SHA-256 và phạm vi quyền); cập nhật ranh giới tại `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py`, `storage/README.md`, `api/README.md`, `tests/README.md` và lập báo cáo `docs/reviews/PHASE_08_GATE_E_AUDIT.md`.
Blocking issue: Chưa chạy container Docker sandbox của Phase 07 trên host do daemon Docker Desktop đang tắt; tầng `api/` mới giới hạn ở endpoint tải Artifact cho Gate E, chưa mở endpoint điều phối Phase 12.
Next: Chuyển sang **CHẶNG F — PHASE 09 (`P09.01`–`P09.09`) — Department Behaviors**.

---

### [2026-11-27] Cross-Stage Synchronization Hardening (Chặng A–E)
Phase: Cross-Stage Sync Audit & Fix (`CHẶNG A–E`)
Actor: AI Village Agent
Summary:
- **Mục A (Sửa 4 lỗi đồng bộ xuyên chặng):** `ArtifactVaultService.register_artifact` (`storage/artifacts/vault.py`) cập nhật `tasks.artifact_ids_json` (kèm `version = version + 1`) để `recover_task` trên Task `COMPLETED` đạt `VERIFIED_CLEAN`; `core/events/replay.py` đọc thêm `tool_id` bên cạnh `tool_name` để Replay ghi nhận `observed_tool_names`; `purge_artifact` thực thi `_do_purge()` ở cả nhánh `ALLOW` và `restore_backup` khôi phục tại chỗ bảo toàn các bảng `vault_backups`, `events` liên kết và trạng thái `CONSUMED` của `approval_requests`; `CollaborationDeliveryService.compile_master_delivery` (`core/orchestration/delivery.py`) tích hợp kiểm tra Vault `ACTIVE`/SHA-256 blob, chặn `TRASHED` và dùng `download_ref` `/api/v1/artifacts/{id}/download`.
- **Mục B (Đồng bộ hợp đồng & nối dây A–D–E):** Đồng bộ `docs/standards/TOOL_SPEC.md` (Mục 2, 4.1–4.2, 12, 13, 14) và `tests/standards/test_standards_consistency.py` khớp 17 công cụ Phase 07 và `core/tools/models.py`; gắn `agent_registry` vào `ToolRuntime` (`core/tools/runtime.py`) để ép allowlist `tools.allowed` (giữ `agents/roles/it_artifact_worker/agent.yaml` ở mức tối thiểu `[]`, cấp quyền qua Approval Gate); nối `tool_runtime` + `artifact_vault` (`invoke_session_tool`, `register_session_artifact`) vào `WorkerSessionLifecycleService` (`core/orchestration/worker_sessions.py`); bổ sung `load_department_manifests` (`core/agents/loader.py`) và kiểm tra phòng ban `ACTIVE` trong `DynamicTeamBuilderService` (`core/orchestration/team_builder.py`).
- **Mục C (Vệ sinh tài liệu):** Sửa dòng trạng thái cũ `P04.04` trong `docs/PROGRESS.md` và cập nhật docstring 17 công cụ tại `tools/registry_bootstrap.py`.
- Bổ sung bộ kiểm thử tích hợp `tests/integration/test_stage_e_cross_stage_sync.py` (4 kịch bản bao phủ A1–A4 & B6) và cập nhật `tests/README.md`.
Blocking issue: Docker Desktop daemon trên host vẫn đang tắt (`test_docker_sandbox_live_execution` bị skip).
Tests / Evidence: `tests/integration/test_stage_e_cross_stage_sync.py` (`4 passed in 7.76s`); nhóm kiểm thử mục tiêu (`137 passed, 1 skipped in 43.54s`); toàn kho `python -m pytest tests -q` (`269 passed, 25 skipped`); `git diff --check` sạch lỗi.
Next: Bắt đầu **CHẶNG F — PHASE 09 (`P09.01`–`P09.09`) — Department Behaviors**.

### Hoàn thành `P09.01` — HR Department Service (`2026-11-27`)
Commit: `4d302c7` (code + tests), docs audit sync tại `04e3e73`.
- Triển khai `HrDepartmentService` tại `core/agents/hr.py` và `core/agents/hr_models.py` tái sử dụng trực tiếp `AgentRegistryService` và `AgentRecruitmentService`, bảo vệ `core.master`, cưỡng chế `human_operator` + Approval Gate khi chuyển phòng ban/quyền hạn và hợp nhất metadata Explorer từ `RuntimeStateReader`.
- Tests / Evidence: `tests/agents/test_p09_01_hr_department.py`, toàn kho sau chỉnh sửa `04e3e73` đạt `281 passed, 25 skipped in 72.94s`.

### Hoàn thành `P09.02`–`P09.09` và `Gate F` — 8 phòng ban còn lại & Nghiệm thu Chặng F (`2026-11-27`)
Commit: `9f31d92` (code + tests).
- Triển khai đồng bộ 8 dịch vụ phòng ban còn lại tại `core/departments/` (`resources.py`, `service_ux.py`, `marketing.py`, `it_rd.py`, `reception.py`, `process.py`, `qa.py`, `vault.py`, `_common.py`, `__init__.py`), giữ thuần AST tầng `core/` qua các `Protocol` cấu trúc (`ToolInvokerPort`, `ArtifactVaultPort`, `KnowledgeVaultPort`, `EvidenceVaultPort`, `ArtifactVaultQaPort`, `NotificationStorePort`).
- Bổ sung `ArtifactVaultService.update_verification_status` tại `storage/artifacts/vault.py` để đồng bộ trạng thái xác minh vào hai bảng `artifact_registry_entries` và `artifacts` trong cùng một transaction khi QA độc lập nghiệm thu.
- Cho phép `core/departments` trong `allowed_core_subdirs` tại `tests/stage_a/test_stage_a_baseline.py` và bổ sung bộ kiểm thử `tests/departments/` bao gồm 3 đề bài thật đầu-cuối cho `Gate F`.
- Lưu vết kiểm toán chi tiết tại `docs/reviews/PHASE_09_GATE_F_AUDIT.md`.
Blocking issue: Các ca live CLI, Docker sandbox live (`test_docker_sandbox_live_execution`) và benchmark CrewAI riêng vẫn bị bỏ qua trong môi trường offline hiện tại; nghiệp vụ `P09.04`, `P09.05` và `Gate F` chạy qua `ToolRuntime` thật với test double cho backend mạng/lệnh.
Tests / Evidence: `python -m pytest tests/departments tests/storage tests/stage_a -v` (`47 passed in 75.42s` trước bước đồng bộ docs/metadata); kiểm chứng toàn kho sau cập nhật cuối tại `tests/README.md` và báo cáo kiểm toán.
Next: Chuyển sang **CHẶNG G — PHASE 10 (`P10.01`–`P10.07`) — Skills & Dynamic Playbooks**.

### Hoàn thành `P10.01` — Data-Driven Task Retrospective & Execution History (`2026-11-28`)
Commit: `258ac10` cho mã nguồn và kiểm thử; đồng bộ tài liệu kiểm toán ngay sau lượt kiểm chứng cuối.
- Sửa lỗi quy chiếu công cụ trong `ActivityTimelineProjection` tại `core/events/projections.py` bằng cách đọc `tool_name` hoặc `tool_id` từ payload sự kiện, khôi phục hiển thị công cụ từ sự kiện `tool.call_completed` do `ToolRuntime._finalize` phát ra mà không phá vỡ tương thích ngược.
- Mở rộng hợp đồng sự kiện tại `core/contracts/event.py` với hai loại mới `process.retrospective_recorded` và `skill.usage_observed`.
- Thiết kế hợp đồng miền và cổng trừu tượng giữ thuần AST tại `core/departments/process_models.py`, triển khai tổng hợp hồi cứu dữ liệu thật `compile_task_retrospective` cùng kiểm tra quyền sở hữu Task, khử bí mật và bảo toàn ngữ nghĩa trung thực cho `cost_usd`, `duration_source`, `qa_verification_status` và `SkillUsageRecord` tại `core/departments/process.py`.
- Bổ sung migration SQLite `storage/db/migrations/0013_process_retrospectives.sql` tạo ba bảng `task_retrospectives`, `task_retrospective_revisions` có trigger chống sửa xóa và `task_retrospective_runs`, nối qua `SQLiteProcessRepository` tại `storage/repositories/process_repo.py` và `SQLiteRepositoryStore.process` tại `storage/repositories/sqlite_store.py`.
- Triển khai `tests/departments/test_p10_01_process_retrospectives.py` kiểm chứng toàn bộ 20 kịch bản nghiệm thu `P10.01` cùng khả năng đồng thời đa luồng, rollback transaction và phục hồi sau khởi động lại.
Blocking issue: Chưa có quy trình gọi Skill thực tế từ runtime của Phase 10 nên mục Skill mặc định giữ trung thực ở trạng thái chưa kích hoạt hoặc chưa có dữ liệu; các ca kiểm thử live CLI, Docker sandbox live và benchmark CrewAI riêng vẫn đang bỏ qua ở chế độ offline.
Tests / Evidence: Nhóm mục tiêu `36 passed in 14.35s`; toàn kho tại commit `258ac10` đạt `304 passed, 25 skipped in 84.38s` cùng `git diff --check` không phát hiện lỗi; báo cáo đầy đủ đặt tại `docs/reviews/PHASE_10_P10_01_AUDIT.md`.
Next: Triển khai **P10.02** phát hiện pattern lặp đa Task từ bảng hồi cứu bền vững.

### Hoàn thành `P10.02` đến `P10.05` và khóa `PHASE 10` (`2026-11-28`)
Commits: `3d5f5bb` cho `P10.02`, `f53ca1f` cho `P10.03`, `dd42ac9` cho `P10.04` và `df8ea49` cho `P10.05`.
- `P10.02`: Bổ sung migration `storage/db/migrations/0014_pattern_improvements.sql` và mở rộng `ProcessDepartmentService.analyze_patterns_and_suggest_improvements` tại `core/departments/process.py` cùng `SQLiteProcessRepository` để quét hồi cứu đa Task, phát hiện lỗi lặp, thao tác dư thừa và thiếu hụt kỹ năng với ngưỡng `min_occurrences` tối thiểu 2 và mặc định 3, khử trùng lặp qua `source_fingerprint` và khóa quyền sở hữu của Worker.
- `P10.03`: Tạo gói `core/skills/` giữ thuần AST với `models.py`, `parser.py` và `service.py`, chuẩn schema `skills/schemas/skill_manifest.schema.json`, migration `storage/db/migrations/0015_skills_lifecycle_and_benchmarks.sql` và `SQLiteSkillsRepository` tại `storage/repositories/skills_repo.py` gắn vào `SQLiteRepositoryStore.skills`. Hệ thống quản lý đủ 7 trạng thái vòng đời kỹ năng, ràng buộc điều kiện dùng, inputs/outputs, rủi ro, fixtures `happy_path` + `failure_case`, kiểm băm SHA-256 và chặn YAML tự khai `APPROVED`.
- `P10.04`: Tách module `core/skills/benchmarking.py` cùng `record_it_technical_review` và `run_qa_benchmark` để IT xác minh sandbox/tool rồi QA độc lập chạy benchmark A/B trên fixture thật qua `SkillBenchmarkRunnerPort` và lưu kết quả bất biến vào bảng `skill_benchmarks`, giữ `approved_for_production=False` và chặn tác giả hay nhân sự IT tự ký đạt QA.
- `P10.05`: Triển khai `propose_skill_activation`, `activate_skill_version`, `rollback_skill`, `disable_skill`, `reject_skill` và `record_improvement_outcome` nối với Governance `PermissionManager` + `ApprovalService` tại `core/governance/evaluator.py`. Kỹ năng có script, phụ thuộc ngoài, công cụ nhạy cảm, rủi ro trung bình/cao hoặc nâng quyền buộc qua phê duyệt con người trước khi chuyển vào vùng `approved/`; `SkillLifecycleService` triển khai `ApprovedSkillCatalogPort` phục vụ `HrDepartmentService`, lưu kết quả trước/sau bất biến và cho phép rollback tức thì về phiên bản ổn định trước đó.
Blocking issue: Chưa bật `AI_VILLAGE_RUN_LIVE=1` để thử nghiệm CLI `agy.exe` thật hoặc container Docker sandbox trên host, đồng thời thư mục `skills/candidates/` và `skills/approved/` trên Git vẫn giữ trống theo quy chuẩn baseline.
Tests / Evidence: Toàn bộ 19 ca kiểm thử Phase 10 tại `tests/skills/` và `tests/departments/test_p10_01*`, `test_p10_02*` đạt `19 passed in 19.58s` trên commit `df8ea49`; báo cáo tổng kết tại `docs/reviews/PHASE_10_AUDIT.md`, kèm lượt chạy toàn kho ngay sau khi đồng bộ tài liệu.
Next: Chuyển sang **PHASE 11 — Interrupts & Resources**, khởi đầu từ `P11.01`.

### Hoàn thành `P11.01` — Concurrent Task Intake & Conversation Context Preservation (`2026-11-28`)
Commit: `22accc0` cho mã nguồn, migration và kiểm thử; đồng bộ tài liệu kiểm toán ngay sau lượt kiểm chứng cuối.
- Sửa lỗi mất trạng thái trong bộ nhớ của `ReceptionDepartmentService` và lỗi hàm `_dedup_token_for_signal` băm trùng tín hiệu `QUEUED` hoặc `APPENDED` theo `summary` khi không truyền `dedup_key`, bảo đảm hai yêu cầu độc lập cùng nội dung không bị gộp nhầm.
- Bổ sung định danh `ConversationId`, `IntakeId`, `RefinementId`, `TurnId` kèm `scrub_secret_text` tại `core/contracts/identifiers.py` và các loại sự kiện `reception.request_received`, `reception.task_refined`, `reception.clarification_requested`, `reception.master_decision_recorded` tại `core/contracts/event.py`.
- Tạo hợp đồng thuần AST tại `core/departments/reception_models.py` cùng các phương thức `open_conversation`, `receive_user_request`, `acknowledge_intake_by_master`, `resolve_intake_clarification`, `list_task_refinements`, `recover_intake_state` trên `ReceptionDepartmentService` tại `core/departments/reception.py`. Yêu cầu mới tách độc lập sang Task trạng thái `QUEUED` giữ nguyên Task cũ đang chạy; bổ sung phạm vi chạy ghi thành `TaskRefinementRecord` nối đuôi bất biến; yêu cầu mơ hồ hoặc nhắm vào Task kết thúc giữ nguyên ở `CLARIFICATION_REQUIRED`.
- Bổ sung migration SQLite `storage/db/migrations/0016_reception_conversations_and_intake.sql` tạo các bảng `conversations`, `intake_requests` với chỉ mục duy nhất bán phần `idx_intake_idempotency`, `conversation_task_links` khóa mỗi Task vào một hội thoại, hai bảng bất biến `conversation_turns` và `task_refinements` có trigger chặn sửa xóa, cùng `action_inbox_items` và `reception_dedup_state`; triển khai `SQLiteReceptionRepository` tại `storage/repositories/reception_repo.py` gắn vào `SQLiteRepositoryStore.reception`.
- Triển khai `tests/departments/test_p11_01_concurrent_intake.py` bao phủ kiểm tra ranh giới AST, trigger SQLite, toàn bộ 19 yêu cầu nghiệm thu và kịch bản tích hợp offline cho Gate G.
Blocking issue: Các ca live CLI, provider contract live, benchmark CrewAI riêng và Docker sandbox live vẫn đang bỏ qua ở chế độ offline `AI_VILLAGE_RUN_LIVE` chưa bật; `ResourcesDepartmentService` và `ServiceUxDepartmentService` chờ nối bền vững trong các bước kế tiếp của Phase 11.
Tests / Evidence: Nhóm mục tiêu gồm `tests/departments/test_p11_01_concurrent_intake.py`, hồi quy phòng ban, kỹ năng, lưu trữ và lifecycle đạt `95 passed in 32.06s` tại commit `22accc0`; báo cáo kiểm toán đặt tại `docs/reviews/PHASE_11_P11_01_AUDIT.md`, kèm lượt kiểm chứng toàn kho sau khi đồng bộ tài liệu.
Next: Triển khai **P11.02** về phân loại mức khẩn, tác động, notification deduplication nâng cao và định tuyến báo Master hoặc Agent cần hỏi.

### Hoàn thành `P11.02` — Interrupt Classification, Targeted Routing & Persistent Deduplication (`2026-11-28`)
Commit: `33291b7` cho mã nguồn, migration và kiểm thử; đồng bộ tài liệu kiểm toán ngay sau lượt kiểm chứng cuối.
- Mở rộng `core/contracts/identifiers.py` và `core/contracts/__init__.py` với `InterruptId`, `IncidentId`, `EscalationId` và sửa ranh giới chữ cái cho `_EMBEDDED_SECRET_RE` để tránh khớp nhầm chuỗi kỹ thuật như `disk-io-stall` trong khi vẫn khóa chặt khóa bí mật. Mở rộng `core/contracts/event.py` với năm sự kiện vòng đời ngắt của Reception.
- Tạo hợp đồng thuần AST tại `core/departments/interrupt_models.py` tách biệt năm chiều `classification`, `severity`, `priority`, `urgency`, `impact`, và triển khai `InterruptRoutingService` tại `core/departments/interrupts.py`. Dịch vụ kiểm tra trạng thái online thực tế qua bảng `sessions` và `agent_registry`, chặn Worker tự nâng quyền `CRITICAL` hay gửi sự kiện giả mạo, chỉ định tuyến tới bộ phận liên quan hoặc báo Master khi khẩn cấp, khử trùng lặp đa tầng qua `event_dedup_key` cùng `incident_key` đang mở và tách biệt ACK với escalation và resolution.
- Bổ sung migration SQLite `storage/db/migrations/0017_interrupts_routing_and_dedup.sql` tạo `interrupt_incidents`, `interrupt_events` và `interrupt_escalations` có trigger bất biến, cùng `SQLiteInterruptRepository` tại `storage/repositories/interrupt_repo.py` gắn vào `SQLiteRepositoryStore.interrupts`.
Blocking issue: Các ca live CLI `agy.exe`, Docker sandbox live và benchmark CrewAI riêng vẫn đang bỏ qua ở chế độ kiểm thử offline.
Tests / Evidence: Bộ kiểm thử [test_p11_02_interrupt_routing.py](file:///C:/DoCho/AI-Village/tests/departments/test_p11_02_interrupt_routing.py) cùng hồi quy P11.01, phòng ban, Gate F, migration `0017`, hợp đồng lõi và Stage A đạt `50 passed in 19.65s` tại commit `33291b7`; báo cáo đầy đủ đặt tại `docs/reviews/PHASE_11_P11_02_AUDIT.md`.
Next: Triển khai **P11.03** về Scheduler giới hạn concurrency, rate limit, quota theo phạm vi kết nối, hàng đợi thực thi và lịch làm việc thật.

### Hoàn thành `P11.03` — Execution Scheduler, Quota Scope Isolation & Schedules (`2026-11-28`)
Commit: `9065d87` cho mã nguồn, migration và kiểm thử; đồng bộ tài liệu kiểm toán ngay sau lượt kiểm chứng cuối.
- Mở gói `core/optimization/` giữ thuần AST với `scheduler_models.py`, `scheduler.py` và `__init__.py`, đồng thời cập nhật `allowed_core_subdirs` trong `tests/stage_a/test_stage_a_baseline.py` và bổ sung `QueueEntryId`, `LeaseId`, `ScheduleId` tại `core/contracts/identifiers.py` cùng tám sự kiện `scheduler.*` tại `core/contracts/event.py`.
- Triển khai `ExecutionSchedulerService` với `compute_quota_bucket_key` gộp bucket dùng chung theo `project_ref` hay `account_ref` khi chưa chứng minh độc lập quota, tách `RESERVED` với `ACTIVE`, hỗ trợ backoff, fairness aging, lease TTL, `evaluate_connection_switch` chặn xoay key né giới hạn và `scheduled_tasks` đối soát múi giờ cùng phê duyệt thực tế trên `approval_requests`.
- Bổ sung migration SQLite `storage/db/migrations/0018_scheduler_queue_leases_and_schedules.sql` với hai trigger bất biến trên `scheduler_rate_limit_events`, nối qua `SQLiteSchedulerRepository` tại `storage/repositories/scheduler_repo.py` và `SQLiteRepositoryStore.scheduler`.
Blocking issue: Các ca live CLI `agy.exe`, Docker sandbox live và benchmark CrewAI riêng vẫn đang bỏ qua ở chế độ kiểm thử offline.
Tests / Evidence: Bộ kiểm thử [test_p11_03_scheduler.py](file:///C:/DoCho/AI-Village/tests/optimization/test_p11_03_scheduler.py) cùng hồi quy P11.01, P11.02, migration, hợp đồng lõi, lifecycle và Stage A đạt `49 passed in 16.20s` tại commit `9065d87`; báo cáo đầy đủ đặt tại `docs/reviews/PHASE_11_P11_03_AUDIT.md`.
Next: Triển khai **P11.04** về Resource ledger gắn provider, connection, model, cảnh báo ngân sách, ngưỡng quota và phân biệt số đo thực tế với ước lượng.

### Hoàn thành `P11.04` — Persistent Resource Ledger, Budget Warnings & Quota Alerts (`2026-11-28`)
Commit: `aba62d0` cho mã nguồn, migration và kiểm thử; đồng bộ tài liệu kiểm toán ngay sau lượt kiểm chứng cuối.
- Mở rộng `core/contracts/identifiers.py` và `core/contracts/__init__.py` với `ResourcePolicyId`, `ResourceLedgerId`, `ResourceAlertId`, cùng `core/contracts/event.py` với tám sự kiện dòng `resources.*`.
- Tạo hợp đồng thuần AST tại `core/departments/resources_models.py` và logic xử lý tại `core/departments/resources_ledger.py` nối tùy chọn qua `ledger_repository` vào `ResourcesDepartmentService` tại `core/departments/resources.py`, giữ tương thích ngược `P09.02`. Dữ liệu giữ nguyên `None` khi thiếu số đo từ Provider, tách `actual_cost_usd` với `estimated_cost_usd` có nhãn `pricing_table_ref`, gộp quota theo `quota_bucket_key` dùng chung, khử trùng lặp cảnh báo và đưa việc duyệt ngưỡng `CRITICAL` vào `action_inbox_items` cho `core.master` cùng `human_operator` mà không hủy ngang Task.
- Bổ sung migration SQLite `storage/db/migrations/0019_resource_ledger_and_alerts.sql` với hai trigger bất biến trên `resource_ledger_entries`, nối qua `SQLiteResourcesRepository` tại `storage/repositories/resources_repo.py` và `SQLiteRepositoryStore.resources`.
Blocking issue: Các ca live CLI `agy.exe`, Docker sandbox live và benchmark CrewAI riêng vẫn đang bỏ qua ở chế độ kiểm thử offline.
Tests / Evidence: Bộ kiểm thử [test_p11_04_resource_ledger.py](file:///C:/DoCho/AI-Village/tests/departments/test_p11_04_resource_ledger.py) cùng hồi quy P09.02, P11.01, P11.02, P11.03, migration, hợp đồng lõi và Stage A đạt `54 passed in 21.60s` tại commit `aba62d0`; báo cáo đầy đủ đặt tại `docs/reviews/PHASE_11_P11_04_AUDIT.md`.
Next: Triển khai **P11.05** về dọn dẹp an toàn sau Task, kiểm kê tài nguyên và gửi dữ liệu học hỏi cho Process.

### Hoàn thành `P11.05` — Safe Post-Task Cleanup, Inventory & Process Handoff (`2026-11-28`)
Commit: `30aec5e` cho mã nguồn, migration và kiểm thử; đồng bộ tài liệu kiểm toán ngay sau lượt kiểm chứng cuối.
- Mở rộng `core/contracts/identifiers.py` và `core/contracts/__init__.py` với `CleanupId` và `ProcessHandoffId`, cùng `core/contracts/event.py` với ba sự kiện `resources.cleanup_recorded`, `resources.cleanup_blocked` và `resources.process_handoff_recorded`.
- Tạo hợp đồng thuần AST tại `core/optimization/cleanup_models.py` cùng `PostTaskCleanupService` tại `core/optimization/cleanup.py`, xuất qua `core/optimization/__init__.py`. Dịch vụ chặn dọn dẹp Task đang chạy trừ trường hợp `force_partial_on_failed_run=True` khi Run kết thúc, thu hồi `scheduler_execution_leases` còn sót, tổng hợp kiểm kê giữ nguyên `None` cho số liệu thiếu và chuyển giao sang `ProcessDepartmentService.compile_task_retrospective`.
- Bổ sung migration SQLite `storage/db/migrations/0020_post_task_cleanup_and_handoffs.sql` kèm hai trigger bất biến trên `post_task_cleanup_items` và `process_learning_handoffs`, cùng `ManagedTempCleanupExecutor` khóa xóa nghiêm ngặt trong `managed_temp_root` và `SQLiteCleanupRepository` nối tại `SQLiteRepositoryStore.cleanup`.
Blocking issue: Các ca live CLI `agy.exe`, Docker sandbox live và benchmark CrewAI riêng vẫn đang bỏ qua ở chế độ kiểm thử offline.
Tests / Evidence: Bộ kiểm thử [test_p11_05_cleanup_and_handoff.py](file:///C:/DoCho/AI-Village/tests/optimization/test_p11_05_cleanup_and_handoff.py) cùng hồi quy P11.04, P11.03, P10.01, migration và Stage A đạt `33 passed in 17.95s` tại commit `30aec5e`; báo cáo đầy đủ đặt tại `docs/reviews/PHASE_11_P11_05_AUDIT.md`.
Next: Thực thi bộ kiểm chứng tích hợp đầu-cuối **Gate G** trên SQLite cho toàn bộ **PHASE 11**.

### Hoàn thành `PHASE 11` & Nghiệm thu `Gate G` (`2026-11-28`)
Commit nghiệm thu: `a2bcac6` cho bộ kiểm thử đầu-cuối `Gate G` cùng bản sửa phục hồi tái sử dụng artifact chéo Task.
- Hoàn tất toàn bộ `PHASE 11 — Interrupts & Resources` qua chuỗi tiểu phase `P11.01` SHA `22accc0`, `P11.02` SHA `33291b7`, `P11.03` SHA `9065d87`, `P11.04` SHA `aba62d0`, `P11.05` SHA `30aec5e` và `Gate G` SHA `a2bcac6`.
- Sửa lỗi phát hiện trong bước kiểm thử đầu-cuối tại `storage/repositories/recovery.py` qua hàm `_list_cross_task_referenced_artifact_ids` đọc liên kết `artifact_task_references` giữa các Task khác nhau để `recover_task` bảo toàn trạng thái `NEEDS_RECONCILIATION` chính xác cho Task đang chạy có tái sử dụng artifact từ Task trước.
- Bổ sung bộ kiểm thử tích hợp `tests/integration/test_phase_11_gate_g_acceptance.py` kiểm chứng luồng người dùng gửi Task B giữa lúc Task A đang chạy, tách hội thoại, điều phối bucket quota dùng chung ở Scheduler, gom ngắt lặp, leo thang ngưỡng ngân sách/quota giữ nguyên `None` khi thiếu số liệu Provider, dọn dẹp an toàn trong `managed_temp_root`, chuyển dữ liệu sang `ProcessDepartmentService` và kiểm chứng phục hồi Event Journal sau khởi động lại.
Blocking issue: Chưa bật `AI_VILLAGE_RUN_LIVE=1` để chạy `agy.exe`, Docker sandbox live hay CrewAI benchmark trong môi trường kiểm thử offline; 25 ca live/Docker/CrewAI bị skip có lý do.
Tests / Evidence: Nhóm Gate G + Stage E + persistence đạt `11 passed in 6.02s`; toàn kho tại commit `a2bcac6` đạt `341 passed, 25 skipped in 112.65s` kèm `git diff --check` sạch; báo cáo tổng kết đặt tại `docs/reviews/PHASE_11_GATE_G_AUDIT.md`, kèm lượt chạy lại toàn kho ngay sau khi đồng bộ tài liệu cuối.
Next: Bắt đầu **CHẶNG H — PHASE 12 (`P12.01`)** — HTTP endpoints và unified read models cho Mission Control.

### Đăng ký `PHASE 11.5` — Application Integration & Runtime Readiness (`2026-11-28`, Live Accepted `2026-12-01`)
ID: PHASE 11.5
Status: DONE (`LEVEL 3 — LIVE_ANTIGRAVITY_VERIFIED`)
Scope: Tài liệu đặc tả kiến trúc tích hợp runtime [docs/PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md](PHASE_11_5_APPLICATION_INTEGRATION_RUNTIME_READINESS.md) cùng toàn bộ `12` work packages `P11.5-A`–`P11.5-L` (`api/bootstrap.py`, migration `0021`, `core/runtime/*`, `engines/provider_manager.py`, mở rộng Scheduler/Resources/Preflight/Projections/Identifiers và tài liệu vận hành) cộng 4 bản vá kiểm soát từ đợt kiểm thử live.
Git SHAs: `741f14d`, `ec029b0` (spec), `837e073` (migration `0021` + repositories), `51e876b` (scheduler/budget/preflight/recovery/timeline/reconciler/providers), `6d13c89` (pipeline 20 bước + Unified Runtime + Composition Root + API DTO), `a5bd974` (`32` test E2E), `612e629` (audit & docs), kèm commit hoàn tất bản vá live runtime + 20 kịch bản nghiệm thu.
Acceptance: Hoàn tất toàn bộ `15` cổng `G1`–`G15`, `15` kịch bản E2E nền tảng và `20` kịch bản Live Runtime Acceptance (`Simple Task`, `JSON Artifact`, `3-step DAG`, `Lease/Fencing/Expiration`, `Budget`, `Usage Accounting`, `Live Pause/Resume`, `Live Cancel` diệt tiến trình `agy.exe`, `Approval`, `Permission`, `Restart Recovery`, `Process Learning`, `2-Worker Live Concurrency`, `Provider Failure Modes`, `Full E2E`).
Tests / Evidence: Toàn kho offline `python -m pytest tests -q -rs --tb=short` đạt `378 passed, 45 skipped in 230.17s` sau lần sửa mã cuối (`2` ca `crewai`, `42` ca `AI_VILLAGE_RUN_LIVE=1` gồm `22` ca cũ và `20` ca nghiệm thu mới, `1` ca Docker sandbox live); các kịch bản live trên `agy.exe 1.5.15` đều `PASS` tại [test_phase_11_5_live_runtime_acceptance.py](../tests/integration/test_phase_11_5_live_runtime_acceptance.py) với `telemetry_status=VERIFIED_MEASURED` và chi phí USD giữ nguyên `None`; báo cáo chi tiết tại [PHASE_11_5_LIVE_RUNTIME_ACCEPTANCE_REPORT.md](reviews/PHASE_11_5_LIVE_RUNTIME_ACCEPTANCE_REPORT.md).
Blocking issue: Chưa kiểm chứng multi-provider API ngoài Antigravity (`Gemini/OpenAI/Ollama` bị `BLOCKED` do thiếu credential/daemon cục bộ) và chưa chạy Docker sandbox live; mức công bố trung thực là `LEVEL 3 — LIVE_ANTIGRAVITY_VERIFIED` (chưa đạt `LEVEL 4`).
Next: Bắt đầu **CHẶNG H — PHASE 12 (`P12.01`)** cho HTTP endpoints, read models và SSE stream trên `ApplicationCommandService` / `ApplicationReadService`.

### Hoàn thành `PHASE 12` — API & Realtime (`P12.01`–`P12.03`, `2026-12-04`)
ID: P12.01–P12.03
Status: DONE (`OFFLINE_INTEGRATION_VERIFIED`)
Scope: Migration `0022_phase12_mission_control_state.sql`, mở rộng `ApplicationReadService` + `contracts_app.py`, bộ adapter HTTP/SSE/WebSocket và Local Policy tại `api/` (`auth.py`, `schemas.py`, `realtime.py`, `routes_mission.py`, `routes_resources.py`, `app.py`).
Git SHA: `763a3ea`
Acceptance: Đầy đủ HTTP read models và command endpoints cho 18 thành phần Mission Control, SSE/WebSocket đồng bộ snapshot + `Last-Event-ID` + khử trùng lặp, auth/local policy đi qua `PermissionManager` + `ApprovalService` không lộ `credential_ref` hay raw secrets.
Tests / Evidence: `python -m pytest tests/api -v` đạt `7 passed`; kiểm toán chi tiết tại [PHASE_12_AUDIT.md](reviews/PHASE_12_AUDIT.md).
Blocking issue: Chưa kiểm chứng qua trình duyệt thật (`PHASE 13` / `Gate H`) và chưa chạy với CLI `agy.exe` live (`AI_VILLAGE_RUN_LIVE=1`).
Next: Triển khai **PHASE 13 (`P13.01`–`P13.08`)** xây dựng giao diện 2D Mission Control trong `ui/src/` và nghiệm thu trình duyệt **Gate H**.

### Hoàn thành `PHASE 13` & `Gate H` — Giao diện 2D Mission Control (`P13.01`–`P13.08`, `2026-12-04`)
ID: P13.01–P13.08 + Gate H
Status: DONE (`OFFLINE_BROWSER_E2E_VERIFIED`)
Scope: Toàn bộ giao diện 2D React/Vite tại `ui/src/` (`lib/`, `components/`, `dashboard/`, `chat/`, `agents/`, `meetings/`, `approvals/`, `vault/`, `App.jsx`, `App.css`, `vite.config.js`, `index.html`) cùng bài kiểm thử trình duyệt Playwright Gate H tại `tests/integration/test_phase_13_gate_h_ui_e2e.py`.
Git SHA: `af55f81`
Acceptance: Hoàn thiện 8 phân khu + Skill Library và đủ 18 `mc.*` ID, responsive 390px/1280px, SSE + dedupe, Cancel/Interrupt giữa chừng từ UI, Checklist `x / y bước`, Kanban guard 409, reload giữ nguyên Timing, Vault preview (`preview_data`) + SHA-256 download + deterministic comparison + Trash/Restore, giữ nguyên `Không có dữ liệu từ Provider`, BYOK không ghi `localStorage`/`sessionStorage` và không cài dependency 3D.
Tests / Evidence: `npm run build` (`46 modules`, `1.44s`), `python -m pytest tests/integration/test_phase_13_gate_h_ui_e2e.py -v -rs` đạt `1 passed, 1 skipped in 24.38s`; toàn kho offline đạt `386 passed, 46 skipped in 160.89s`; kiểm toán chi tiết tại [PHASE_13_GATE_H_AUDIT.md](reviews/PHASE_13_GATE_H_AUDIT.md).
Blocking issue: Ca kiểm thử live với `agy.exe` (`test_phase_13_gate_h_live_antigravity_ui_e2e`) giữ chế độ opt-in `AI_VILLAGE_RUN_LIVE=1` nên ở trạng thái skipped trong đợt xác minh offline.
Next: Bắt đầu **PHASE 14 (`P14.01`)** — Thế giới văn phòng 3D ánh xạ lên 18 `mc.*` ID và event stream 2D.

### Hoàn thành `PHASE 14` & `Gate I` — Làng Văn phòng 3D AI Village (`P14.01`–`P14.06`, `2026-12-04`)
ID: P14.01–P14.06 + Gate I
Status: DONE (`OFFLINE_BROWSER_E2E_VERIFIED`)
Scope: Đặc tả [VILLAGE_3D_OFFICE_SPEC.md](architecture/VILLAGE_3D_OFFICE_SPEC.md), 15 asset GLB CC0 từ Kenney Mini Characters tại `ui/public/assets/characters/`, 8 hồ sơ nhân sự mặc định phủ 9 phòng ban tại `agents/roles/*/agent.yaml`, sửa race hủy tác vụ + MIME `.glb` + đồng bộ store/deep-link/theme và tầng Làng 3D Three.js + Fallback 2D tại `ui/src/village3d/`.
Git SHA: `be03fb1` (sửa lỗi nền kho tại `1adffab`)
Acceptance: Bản đồ Làng pastel dựng phòng ban động theo `/api/v1/departments`, 10 nhân vật tải GLB và phát hoạt ảnh thật (`idle`/`interact-right`/`sit`/`emote-no`) không giả lập, Đình Họp phản ánh cuộc họp thật, đủ 18 đồ vật `mc.*` mở đúng Drawer 2D qua API/Store/Permission Manager chung, giữ nguyên dữ liệu sau reload và có chế độ Tiết kiệm GPU + Bản đồ 2D dự phòng.
Tests / Evidence: `npm run build` (`56 modules`, `3.98s`), `python -m pytest tests/integration/test_phase_14_gate_i_village3d_e2e.py tests/runtime/test_phase_11_5_runtime_fixes.py tests/stage_a/test_stage_a_baseline.py -v` đạt `12 passed in 64.39s`; toàn kho offline đạt `388 passed, 46 skipped in 213.69s`; kiểm toán chi tiết tại [PHASE_14_GATE_I_AUDIT.md](reviews/PHASE_14_GATE_I_AUDIT.md).
Blocking issue: Chưa chạy kiểm chứng live với `agy.exe` ở 3D (các ca `AI_VILLAGE_RUN_LIVE=1` giữ chế độ opt-in).
Next: Chuyển sang **CHẶNG I — PHASE 15 (`P15.01`)** kiểm định chất lượng, fault injection và bảo mật.

### Hoàn thành `PHASE 16` — Nghiệm thu nghiệp vụ live (`P16.01`–`P16.07`, `2026-12-04`)
ID: P16.01–P16.07
Status: DONE (`LIVE_BUSINESS_ACCEPTANCE_VERIFIED`)
Scope: Bộ kiểm thử nghiệm thu nghiệp vụ live đầu-cuối tại `tests/acceptance/` (`_live_env.py`, `test_p16_01_coding_live.py`..`test_p16_07_mission_control_e2e_live.py`), vá lỗi kết thúc sạch `PENDING` run khi preflight timeout tại `core/runtime/coordinator.py` kèm ca hồi quy tại `tests/runtime/test_phase_11_5_runtime_fixes.py`, và báo cáo nghiệm thu `docs/reviews/PHASE_16_LIVE_ACCEPTANCE_REPORT.md`.
Git SHA: `e61b327`
Acceptance: Kiểm chứng 7 kịch bản thật trên `agy.exe`, công cụ Phase 07, SQLite WAL, FastAPI SSE và Playwright Chromium 2D + 3D: Coding (`invoice_calc.py`, `pytest` exit 0, `36549` tokens), Office (300 dòng XLSX + DOCX + QA đối chiếu từng dòng, `grand_revenue=261250.0`), Research (HTTPS thật `sqlite.org` + `docs.python.org`, `10099` tokens), Meeting Debate (3 lượt phản biện + `OBJECTION` có `EvidenceRecord` + Master phân xử `can_substitute_qa=False`, `79079` tokens), Rapid Response (mid-run `REFINEMENT`, targeted `ANOMALOUS` không broadcast, `QUEUED` được Master `ACKNOWLEDGED_BY_MASTER`, `3492` tokens), Self-improvement (`csv_bom_cleanup@1.0.0` qua `python -B`, benchmark A/B `bmk_30e5df1f6b854b`, `APPROVED` bởi `operator.bob` và `REJECTED` bản `v1.0.1`), và Mission Control 11 điểm E2E (`3674` tokens, `actual_cost_usd=None`, `DETERMINISTIC_TEXT_DIFF`, tải SHA-256, 2D/3D giữ nguyên sau reload với `0` `page_errors`).
Tests / Evidence: Live `AI_VILLAGE_RUN_LIVE=1`: `P16.01` + `P16.02` (`2 passed in 120.85s`), `P16.03` + `P16.05` + `P16.04` (`PASSED`), `P16.06` (`PASSED`), `P16.07` (`1 passed in 41.63s`); ca hồi quy `tests/runtime/test_phase_11_5_runtime_fixes.py` đạt `6 passed in 17.26s`; toàn kho offline tại commit `e61b327` (`python -m pytest tests -q -rs`) đạt `404 passed, 53 skipped in 203.07s (0:03:23)` kèm `git diff --check` sạch; kiểm toán chi tiết tại [PHASE_16_LIVE_ACCEPTANCE_REPORT.md](reviews/PHASE_16_LIVE_ACCEPTANCE_REPORT.md).
Blocking issue: Các kết nối API mở rộng (`Gemini/OpenAI/Ollama`) và Docker sandbox live vẫn giữ chế độ opt-in do chưa cấu hình credential BYOK hoặc daemon Docker cục bộ; mức kiểm chứng live gắn trên `Antigravity CLI`.
Next: Bắt đầu **CHẶNG I / PHASE 17 (`P17.01`)** — Distribution & Documentation.

### Hoàn thành `PHASE 16.5` — Continuous Learning & General Capability Development (`P16.5-01`–`P16.5-05`, `2026-12-05`)
ID: P16.5-01–P16.5-05
Status: DONE (`LIVE_ANTIGRAVITY_LEARNING_VERIFIED`)
Scope: Nâng cấp hệ thống học tập liên tục dựa trên kiến trúc AI-Village hiện hữu: migration `0024_continuous_learning_engine.sql` + rollback SQL `docs/operations/sql/0024_continuous_learning_engine_rollback.sql`, tầng lõi AST-pure `core/learning/` (`models.py`, `capabilities.py`, `experience.py`, `campaigns.py`, `task_generator.py`, `skill_factory.py`), `storage/repositories/learning_repo.py`, `core/runtime/coordinator.py`, `engines/antigravity/skill_bridge.py`, `engines/providers/gemini.py`, `api/routes_learning.py`, `api/learning_cli.py`, `ui/src/system/LearningHubView.jsx`, `ui/src/dashboard/SkillLibraryView.jsx` và bộ kiểm thử `tests/learning/`.
Git SHAs: `252e15e`, `19c4e9c`, `425203b`, `54a96b2`, `9575a09`
Acceptance: Tái sử dụng nguyên vẹn Phase 10 Skill Factory, Phase 11.5 Runtime, Vault, QA và Approval Center (không tạo phòng ban thứ 10 hay hệ thống Skill thứ hai); nạp `18` tài liệu chuẩn & bài báo học thuật phủ `9/9` phòng ban (`knowledge_entries = 30`), hoàn tất train học thuật 1 lượt cho đủ `9/9` phòng ban qua `Wave 2A-v2` / `Wave 2B` / `Wave 2C` với `qa=VERIFIED_PASS`, chạy `3` kịch bản DAG phối hợp 3 bước liên phòng ban (`research_pipeline` `COMPLETED` 3/3 với `2` handoff `ACKNOWLEDGED` và `3` artifact `VERIFIED_PASS`; `engineering_delivery` `PARTIAL` qua bước 1–2; `governance_optimization` timeout bước 1). Đánh giá năng lực `asm_7f69ea2f90564b` nâng lên `2 MASTERED`, `8 VERIFIED` (gồm L6 `multi_domain_research_report`), `2 IN_PROGRESS`, `17 MISSING_SKILL`, `24` experiences, `1,375,379` tokens tổng ledger, `total_actual_cost_usd=None`, `11` Skill Candidate đã benchmark xếp hàng `PENDING` tại Approval Center; Playwright UI giữ `0` lỗi console/HTTP và `localStorage.length=0`, `sessionStorage.length=0`.
Tests / Evidence: `python -m pytest -q` sau chỉnh sửa mã nguồn cuối (`9575a09`) đạt `445 passed, 54 skipped in 1055.69s (0:17:35)` kèm `git diff --check` exit `0`; chi tiết kiểm toán tại [PHASE_16_5_AUDIT.md](reviews/PHASE_16_5_AUDIT.md), [PHASE_16_5_ACCEPTANCE_REPORT.md](reviews/PHASE_16_5_ACCEPTANCE_REPORT.md) và [PHASE_16_5_TRAINING_WAVE_2_REPORT.md](reviews/PHASE_16_5_TRAINING_WAVE_2_REPORT.md).
Blocking issue: Kiểm chứng live đa mô hình (`GoogleGeminiAdapter`) có trạng thái `BLOCKED_BY_ENVIRONMENT` vì `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` và `OLLAMA_HOST` chưa cấu hình; mới xác minh hợp đồng offline qua mock HTTP transport.
Next: Bắt đầu **CHẶNG I / PHASE 17 (`P17.01`)** — Distribution & Documentation.

### Đợt Train Wave 3 — Kích hoạt Skill, Thực hành L2–L7 và Phối hợp Đa phòng ban (`2026-12-05`)
ID: P16.5-WAVE-3
Status: DONE (`LIVE_ANTIGRAVITY_WAVE_3_VERIFIED`, `NO_CODE_CHANGES`)
Scope: Dữ liệu vận hành live trên `.runtime/ai_village.db` kèm báo cáo [PHASE_16_5_TRAINING_WAVE_3_REPORT.md](reviews/PHASE_16_5_TRAINING_WAVE_3_REPORT.md) và `docs/PROGRESS.md` (giữ nguyên toàn bộ mã nguồn và giữ nguyên `PHASE 17` ở trạng thái chưa triển khai).
Acceptance:
- Kích hoạt 2 skill đã được `operator.local` phê duyệt trước đó là `skill_reception_brief_triage@1.0.0` (`sap_1bdbeffae0e643`/`apr_0a5b34ae88a343a1`) và `skill_structured_data_cleaning@1.0.0` (`sap_34f9c1758d974c`/`apr_f97852e9b87c43ad`), tiêu thụ 2 `approval_requests` sang `CONSUMED`, ghi nhận tái sử dụng trong `13` experience Wave 3 (`9` và `11` lần gọi quan sát qua `/health`, `235` sự kiện `skill.usage_observed`).
- Nạp thêm `6` tài liệu chuẩn L2–L4 qua `search_web` (`OpenAPI 3.1`, `SQLite Optimizer & Pytest`, `Porter Five Forces`, `ISO/IEC 29500 OOXML`, `NIST SP 800-207`, `Google SRE Error Budgets`), nâng `knowledge_entries` lên `45`; chạy `Wave 3A` (`2/4`), `Wave 3B` (`3/4`), `Wave 3C` (`4/4`) đạt `9/12` `VERIFIED_PASS` với `334,672` tokens đo được và chạy `3` DAG phối hợp `engineering_delivery`, `governance_optimization`, `conflict_arbitration` đạt `2` bản ghi `worker_handoffs` `ACKNOWLEDGED` cùng `2` artifact trước khi chạm ngưỡng `120s` ở bước sau (không gặp lỗi rate limit).
- Đánh giá `asm_6eb4e0b9ef5d4e` và benchmark sau Wave 3 nâng năng lực xác minh từ `10/29` lên `17/29` (`5 MASTERED`, `12 VERIFIED`, `2 IN_PROGRESS`, `10 MISSING_SKILL`), `39` experiences, `49` tasks, `43` artifacts, tổng `1,788,473` tokens, `total_actual_cost_usd=None`; giữ nguyên `13` yêu cầu kích hoạt ở trạng thái `PENDING` tại Approval Center (kèm cảnh báo không duyệt `skill_complex_conflict_synthesis` và `skill_cross_dept_multi_step_delivery` do rút từ lượt stalled).
- Kiểm tra Playwright chỉ đọc trên 4 màn hình giữ `0` console error, `0` page error, `0` HTTP `>=400`, `localStorage.length = 0`, `sessionStorage.length = 0` và hiển thị `"Không có dữ liệu từ Provider"`.
Tests / Evidence: Sử dụng nền kiểm chứng toàn kho gần nhất tại commit `9575a09` (`python -m pytest -q` đạt `445 passed, 54 skipped in 1055.69s`) kết hợp kiểm tra trực tiếp SQLite/API/Playwright và `git diff --check`; chi tiết đầy đủ tại [PHASE_16_5_TRAINING_WAVE_3_REPORT.md](reviews/PHASE_16_5_TRAINING_WAVE_3_REPORT.md).
Blocking issue: Các biến `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` và `OLLAMA_HOST` chưa cấu hình nên kiểm chứng live đa mô hình giữ trạng thái `BLOCKED_BY_ENVIRONMENT`.
Next: Chờ người vận hành rà soát danh sách Approval Center (ưu tiên Từ chối 2 skill lỗi stalled), sau đó triển khai batch sửa 4 điểm rút ra ở Wave 3 hoặc mở **PHASE 17 (`P17.01`)**.

### Hoàn thành Vá 4 lỗi Vận hành sau Wave 3 (`2026-12-05`)
ID: P16.5-WAVE-3-FIXES
Status: DONE (`OFFLINE_FULL_SUITE_VERIFIED`)
Scope: `api/schemas.py`, `api/routes_mission.py`, `api/routes_learning.py`, `core/learning/skill_factory.py`, `core/learning/task_generator.py`, `core/learning/capabilities.py`, `tests/learning/test_p16_5_full_learning_e2e.py`, `tests/learning/test_wave3_operational_fixes.py`, `docs/PROGRESS.md` (giữ nguyên `core/skills/service.py`, `storage/knowledge/vault.py`, `ui/`, manifest tĩnh `agents/roles/*/agent.yaml` và giữ `PHASE 17` chưa triển khai).
Commit target: `fix(learning): resolve 4 wave 3 operational defects in approval, vault, extraction, and ordering`
Acceptance:
- Sửa quy trình 2 bước tại `POST /api/v1/approvals/{approval_id}/decide` (`DecideApprovalHttpRequest.auto_execute=True` mặc định, `_settle_skill_approval_if_applicable`): phê duyệt `skill.activate` tự động gọi `activate_skill_version` để chuyển `APPROVED`, gắn `skill_active_pointers` và tiêu thụ `CONSUMED`; từ chối `REJECTED` tự động đóng gói kỹ năng về `REJECTED`; lỗi tên miền/quyền trả về `skill_activation_error` đã che secret mà giữ nguyên trạng thái `APPROVED` chưa tiêu thụ.
- Sửa `_build_department_knowledge_context` và `_rank_knowledge_hit` tại `api/routes_learning.py` ưu tiên tài liệu chuẩn (`standard`, `research_finding`, `architecture`, `playbook`, không bắt đầu bằng `Exp:`) kèm khớp từ khóa theo `topic_hint` và nguồn kiểm chứng thay vì bị đẩy trôi bởi bản ghi `deliverable_summary` mới nhất.
- Siết điều kiện rút Skill Candidate trực tiếp từ `learning_experiences` chỉ nhận bản ghi `SUCCESSFUL + COMPLETED + VERIFIED_PASS` không chứa dấu hiệu timeout/stalled, đồng thời chặn `DeterministicContractBenchmarkRunner` chấm đạt `B_SKILL` nếu `execution_steps` còn chuỗi `stalled`/`timeout`, và chuẩn hóa `capability_id` của kịch bản `governance_optimization` sang `complex_conflict_resolution`.
- Cập nhật `CapabilityRegistryService.recommend_next_capabilities` ưu tiên nhóm năng lực chưa xác minh (`MISSING_SKILL`, `UNKNOWN`, `NEEDS_REFRESH`, `IN_PROGRESS`) trước nhóm đã `VERIFIED` ở mọi cấp độ và giữ nguyên loại trừ `MISSING_TOOL`/`MISSING_MODEL_CAPABILITY`.
Tests / Evidence: Kiểm chứng 12 ca mới tại `tests/learning/test_wave3_operational_fixes.py` (`12 passed`) cùng kiểm chứng toàn kho `python -m pytest -q` và `git diff --check` chạy ngay sau lần sửa cuối (giữ nguyên toàn bộ 13 bản ghi `PENDING` trên `.runtime/ai_village.db` để người vận hành tự xử lý).
Blocking issue: Kiểm chứng live đa mô hình ngoài Antigravity CLI vẫn giữ trạng thái `BLOCKED_BY_ENVIRONMENT` do các khóa API mở rộng chưa cấu hình.
Next: Người vận hành từ chối trực tiếp `skill_complex_conflict_synthesis` và `skill_cross_dept_multi_step_delivery` trong 1 bước tại Approval Center rồi chạy Wave 4 hoặc bắt đầu **PHASE 17 (`P17.01`)**.

### Chẩn đoán `Sự cố: 18` & Vá phân loại `TIMED_OUT` + Nâng trần Worker `240s` (`2026-12-06`)
ID: P16.5-TIMEOUT-CEILING-240
Status: DONE (`OFFLINE_FULL_SUITE_VERIFIED` + `LIVE_COLLAB_RETRY_VERIFIED`)
Scope: `engines/antigravity/adapter.py`, `agents/roles/*/agent.yaml` (`9` role), `engines/antigravity/specialist_roster_r1.json` (`13` chuyên gia R1), `api/routes_learning.py`, `api/learning_cli.py`, `tests/engines/test_antigravity_adapter_unit.py`, `tests/learning/test_wave3_operational_fixes.py`, `tests/runtime/test_phase_11_5_runtime_fixes.py`, `docs/PROGRESS.md` (giữ nguyên `tools.allowed: []`, dữ liệu lịch sử bất biến và `PHASE 17` chưa triển khai).
Commit target: `fix(runtime): raise worker timeout ceiling to 240s and classify cli print timeouts as TIMED_OUT`
Acceptance:
- Đối soát `ui/src/components/LiveOpsStrip.jsx` và `.runtime/ai_village.db`: chỉ số `Sự cố: 18` là tổng tích lũy lịch sử `failed_tasks=18` (`blocked_tasks=0`, `interrupt_incidents` mở `=0` / `5 RESOLVED`, `resource_threshold_alerts=0`). Toàn bộ `18/18` tác vụ `FAILED` đều do chạm ngưỡng `120s` của CLI (`10` ca Wave 1/Wave 2A đã vá nguyên nhân tool lặp ở `425203b`/`9575a09`, `8` ca Wave 2/3 chạm trần `120s` khi chạy đơn lượt hoặc DAG).
- Cập nhật `_classify_cli_error` và các nhánh exit khác `0` tại `engines/antigravity/adapter.py` để phân loại `"print timeout after"`, `"timed out"`, `"context deadline exceeded"` thành `TIMED_OUT` (`error_source='cli'` cho print timeout) thay vì `PROVIDER_ERROR`.
- Nâng giới hạn `timeout_seconds` từ `120` lên `240` trên toàn bộ `9` manifest vai trò (`agents/roles/*/agent.yaml`), `13` chuyên gia R1 (`engines/antigravity/specialist_roster_r1.json`), đường dẫn điều phối học tập (`api/routes_learning.py` bỏ kẹp `120.0`, mặc định `240.0`) và mặc định `--timeout 240.0` tại `api/learning_cli.py`.
- Bảo toàn lịch sử bất biến trên SQLite, đồng bộ `agent_registry` theo đúng quy trình `update_agent` có kiểm soát phê duyệt trên `.runtime/ai_village.db` (nâng `22/22` worker/specialist lên bản ghi revision `2` với `timeout_seconds=240`, giữ nguyên `core.master` revision `1` / `180s` và `13` yêu cầu `skill.activate` đang `PENDING`) và kiểm thử lại trực tiếp kịch bản `governance_optimization`.
Tests / Evidence:
- `tests/engines/test_antigravity_adapter_unit.py` + `tests/learning/test_wave3_operational_fixes.py`: `28 passed in 34.72s`; `tests/runtime/test_phase_11_5_runtime_fixes.py`: `6 passed in 12.04s`.
- Toàn bộ bộ test offline `python -m pytest -q`: `462 passed, 54 skipped in 462.55s` và `git diff --check` trả về mã `0` sau chỉnh sửa cuối cùng.
- Đồng bộ `agent_registry` trên `.runtime/ai_village.db`: `9/9` role YAML đạt `IN_SYNC`, `22/22` worker/specialist ở mức `timeout_seconds=240` với `tools.allowed=[]`, `PENDING` approvals giữ nguyên `13`.
- Chạy lại live `governance_optimization` (`task_64e29e6c6ac544d4`): `COMPLETED` (`3/3` bước, `3` artifact, `2` handoff `ACKNOWLEDGED`, `exp_cc2a547524f34b` đạt `SUCCESSFUL`/`VERIFIED_PASS`, `duration_ms=340332`, `total_tokens=122497`, `error_signatures=[]`).
Blocking issue: Các biến khóa API đa mô hình vẫn chưa cấu hình trên máy trạm (`BLOCKED_BY_ENVIRONMENT`).
Next: Người vận hành giữ nguyên hoặc xử lý `13` yêu cầu `skill.activate` đang `PENDING` và `4` tác vụ `QUEUED` Wave 2 nếu muốn, rồi tiếp tục Wave 4 hoặc **PHASE 17 (`P17.01`)**.

### Dọn hàng đợi `QUEUED` tồn đọng & Xử lý có kiểm soát `18` sự cố `FAILED` (`2026-12-06`)
ID: P16.5-INCIDENT-RESOLUTION-AND-QUEUE-CLEANUP
Status: DONE (`OFFLINE_FULL_SUITE_VERIFIED` + `LIVE_18_OF_18_INCIDENTS_RESOLVED`)
Scope: `core/runtime/contracts_app.py`, `core/runtime/coordinator.py`, `core/runtime/application_services.py`, `api/schemas.py`, `api/routes_mission.py`, `ui/src/village3d/villageConfig.js`, `ui/src/village3d/FloatingHud.jsx`, `ui/src/components/LiveOpsStrip.jsx`, `ui/src/components/AppShell.jsx`, `ui/src/dashboard/MissionControlHome.jsx`, `ui/src/lib/apiClient.js`, `ui/src/dashboard/TaskDashboardView.jsx`, `tests/runtime/test_task_incident_resolution.py`, `docs/PROGRESS.md` (giữ nguyên dữ liệu kiểm toán bất biến trên SQLite, không xóa `FAILED` rows).
Commit target: `fix(ui,runtime): handle stale queued tasks cleanly and add governed incident resolution`
Acceptance:
- Xử lý triệt để trạng thái Master đứng tại quầy Lễ tân (`Tiếp nhận & chia việc...`): hủy có kiểm soát `4` tác vụ `QUEUED` không có `active_run_id` sót từ Wave 2 (`task_4d39458764c84583`, `task_4e9b5893beca4837`, `task_fbb702b5e2244eb7`, `task_35b5175008a64d8a`), đưa `queued_tasks=0` và `action_inbox_count=0`, đồng thời bổ sung hàm `isActivelyQueuedTask` tại `ui/src/village3d/villageConfig.js` và `ui/src/village3d/FloatingHud.jsx` để hàng đợi cũ trên 5 phút không kéo Master kẹt trạng thái `RUNNING`.
- Bổ sung cơ chế xử lý sự cố có kiểm toán cho các tác vụ `FAILED` lịch sử: `ApplicationCoordinator.resolve_failed_task_incident`, `ResolveTaskIncidentCommand`/`Response`, trường `open_failed_tasks`/`resolved_failed_tasks` trên `MissionControlOverviewDTO`, `incident_resolved` trên `TaskSummaryDTO`, endpoint `POST /api/v1/tasks/{task_id}/resolve-incident`, lọc `vault.read` thừa trong `list_action_inbox`, và nút `Đánh dấu đã xử lý` trên `TaskDashboardView.jsx` cùng bộ đếm `incidentCount` chỉ tính sự cố đang mở.
- Giữ nguyên lịch sử bất biến `FAILED=18` trên SQLite, gắn `incident_resolved=True` có audit `workflow.reconciliation_recorded` cho toàn bộ `18/18` sự cố (`14` ca đã có bản `COMPLETED` trước đó và `4` ca còn lại sau khi chạy lại live thành công `3` tác vụ Wave 3 dưới trần `240s`), đưa `open_failed_tasks=0`, `resolved_failed_tasks=18`, `completed_tasks=30`, `pending_approvals_count=0`, `action_inbox_count=0`.
Tests / Evidence:
- `tests/runtime/test_task_incident_resolution.py`: `3 passed in 11.41s`; Node check `isActivelyQueuedTask`: `JS_STALE_QUEUE_HELPER_OK`; `npm --prefix ui run build`: `built in 4.08s` (exit `0`).
- Toàn bộ bộ test offline `python -m pytest -q`: `465 passed, 54 skipped in 384.95s` và `git diff --check` thoát mã `0` sau chỉnh sửa cuối cùng.
- Chạy lại live `3/3` tác vụ Wave 3 chưa từng pass trước đây đạt `COMPLETED` / `VERIFIED_PASS`: `service_docx_report_delivery` (`task_cc7f412e1e8c49a4`, `duration_ms=95003`, `35965` tokens), `engineering_delivery` (`task_83d18ad45cb84660`, `duration_ms=349222`, `126080` tokens), và `conflict_arbitration` (`task_3aee17c4c0e64976`, `duration_ms=327688`, `124572` tokens).
Blocking issue: Các biến khóa API đa mô hình vẫn chưa cấu hình trên máy trạm (`BLOCKED_BY_ENVIRONMENT`). Bản ghi interrupt pause lịch sử `inc_91b81a7c9cdf4e62` của `task_4d39458764c84583` (đã `CANCELLED`) còn giữ trạng thái `DELIVERED` trong bảng `interrupt_incidents`.
Next: Hệ thống sạch hàng đợi (`queued_tasks=0`, `open_failed_tasks=0`, `action_inbox_count=0`); người vận hành có thể cân nhắc giữ hoặc rollback `skill_complex_conflict_synthesis@1.0.0` và `skill_cross_dept_multi_step_delivery@1.0.0` nếu cần trước khi chạy Wave 4 hoặc **PHASE 17 (`P17.01`)**.

### Kiểm tra toàn bộ 27 route trình duyệt, dập bão SSE & Sổ tay bài học sửa lỗi (`2026-12-06`)
ID: P16.5-BROWSER-AUDIT-BUGFIX-PASS
Status: DONE (`OFFLINE_FULL_SUITE_VERIFIED` + `LIVE_27_ROUTES_PLAYWRIGHT_VERIFIED`)
Scope: `storage/repositories/event_journal.py`, `api/realtime.py`, `ui/src/lib/realtimeClient.js`, `ui/src/village3d/VillageSceneEngine.js`, `ui/src/App.css`, `ui/src/dashboard/TaskDashboardView.jsx`, `ui/src/dashboard/MissionControlHome.jsx`, `ui/src/workspace/WorkspaceView.jsx`, `ui/src/system/SystemHubView.jsx`, `ui/src/agents/AgentExplorerView.jsx`, `ui/src/approvals/ApprovalCenterView.jsx`, `tests/api/test_realtime_sse_tail.py`, `docs/operations/BUGFIX_LESSONS_LEARNED.md`, `docs/PROGRESS.md`.
Commit target: `fix(ui,realtime): eliminate SSE replay storm, fix Three.js/overflow/filter/badge bugs, and add bugfix notes`
Acceptance:
- Dập tắt bão replay `69,000+` event khi mở `#/home` bằng `SQLiteEventJournal.get_max_sequence()`, tham số `start_from_latest` trên `/api/v1/events/stream`, và `start_from_latest=true` khi `lastSequence === 0` tại `realtimeClient.js` (giữ nguyên hành vi `get_mission_control_overview` và test `latest_sequence_number`).
- Vá các lỗi UI và console qua audit Playwright: thay `THREE.Clock`/`PCFSoftShadowMap` bằng `performance.now()`/`THREE.PCFShadowMap` ở `VillageSceneEngine.js`; thêm `min-width: 0` và `overflow-wrap: anywhere` ở `App.css`; xóa selection khi filter rỗng và sort `Mới nhất` giảm dần ở `TaskDashboardView.jsx`, `MissionControlHome.jsx`, `WorkspaceView.jsx`; chuẩn hóa badge phiên cũ của agent đang rảnh sang `IDLE` kèm ghi chú `Phiên gần nhất: FAILED` tại `SystemHubView.jsx` và `AgentExplorerView.jsx`; thêm nút `Đánh dấu tất cả đã đọc` tại `ApprovalCenterView.jsx`.
- Chạy thao tác vận hành sạch trên live DB/API: thăm dò `default_antigravity` đạt `VERIFIED_AVAILABLE` (`healthy=True`), hủy `3` campaign cũ không còn chạy (`cmp_ac1d4dc565db48`, `cmp_1e965cc3fec848`, `cmp_f5ddb6fff31b43`), đánh dấu đã đọc `61/61` thông báo, đóng bản ghi `inc_91b81a7c9cdf4e62` sang `RESOLVED` / `DENIED_STOPPED` qua `InterruptRoutingService`, và biên soạn sổ tay `docs/operations/BUGFIX_LESSONS_LEARNED.md`.
Tests / Evidence:
- `tests/api/test_realtime_sse_tail.py` + `tests/api/test_p12_02_realtime_sse_stream.py`: `3 passed in 4.21s`; `npm --prefix ui run build`: `built in 4.04s` (exit `0`).
- Toàn bộ bộ test offline `python -m pytest -q`: `466 passed, 54 skipped in 335.06s` và `git diff --check` thoát mã `0` sau chỉnh sửa cuối cùng.
- Audit Playwright Chromium trên `27/27` route & tab live cổng `8000`: `PAGE_ERRORS=0`, `HTTP_ERRORS=0`, `REQ_FAILURES=0`, `OVERFLOW_ROUTES=[]`, `IDLE_SSE_GROWTH_4S=0` (`69409 -> 69409`), `OPEN_INTERRUPT_INCIDENTS=[]`, `ACTIVE_NON_TERMINAL_CAMPAIGNS=[]`, và `0` cảnh báo Three.js (`THREE.Clock` / `PCFSoftShadowMap`).
Blocking issue: Các biến khóa API đa mô hình vẫn chưa cấu hình trên máy trạm (`BLOCKED_BY_ENVIRONMENT`); headless ANGLE WebGL phát `4` dòng `GL Driver Message: GPU stall due to ReadPixels` khi đọc pixel chụp ảnh màn hình trên `#/village`.
Next: Hệ thống vận hành sạch cảnh báo giả và ổn định SSE idle (`delta=0`), sẵn sàng nhận tác vụ người dùng mới, chạy Wave 4 hoặc khởi động **PHASE 17 (`P17.01`)**.

### Huấn luyện Wave 4 trên trần `240s` (`2026-12-06`)
ID: P16.5-TRAINING-WAVE-4
Status: DONE (`LIVE_WAVE_4_VERIFIED_9_OF_9`)
Scope: `docs/reviews/PHASE_16_5_TRAINING_WAVE_4_REPORT.md`, `docs/PROGRESS.md` (không sửa mã nguồn ứng dụng kể từ `25cbf4e`).
Commit target: `docs(learning): record Wave 4 training execution, capability gains, and evidence report`
Acceptance:
- Nạp `6` tài liệu chuẩn mới vào Knowledge Vault (`knw_0ddf6b7bfc624e34`, `knw_3f638bd32e6041a7`, `knw_c65052b96f8e4383`, `knw_f8e43eec5272483d`, `knw_559e3d08ff724a85`, `knw_658a6bc13cea4f88`) phục vụ các năng lực L2–L7 còn thiếu.
- Hoàn tất `Wave 4A` (`cmp_a6cd5c4a055b44`, `4/4 COMPLETED`, `154338` tokens), `Wave 4B` (`cmp_9df5b975e1b044`, `4/4 COMPLETED`, `156238` tokens) và `Wave 4C` DAG 3 bước `IT -> Resources -> QA` (`task_23ab57f153184006`, `3/3` bước, `114322` tokens, `2` handoff `ACKNOWLEDGED`), đạt tỷ lệ `9/9 COMPLETED` / `VERIFIED_PASS` với `0` lỗi và `0` timeout.
- Chạy `extract-skills` và `assess` đưa ma trận `29` năng lực từ `MASTERED=6, VERIFIED=10, IN_PROGRESS=4, MISSING_SKILL=9` lên `MASTERED=6, VERIFIED=19, IN_PROGRESS=1, MISSING_SKILL=3` (`25/29` đạt chuẩn, `+9 VERIFIED`), tạo `2` ứng viên skill mới là `skill_complex_conflict_resolution@1.0.0` và `skill_service_docx_report_delivery@1.0.0` ở trạng thái `CANDIDATE` cùng `skill_it_python_pytest_authoring@1.0.0`, đồng thời giữ nguyên chi phí USD `null`.
Tests / Evidence:
- Nhật ký thực thi live Wave 4A/4B/4C, ma trận `capabilities`, bảng `learning_experiences`, `resource_ledger_entries` và `GET /api/v1/overview` ghi nhận `completed_tasks=39`, `total_tasks=64`, `open_failed_tasks=0`, `queued_tasks=0`, `pending_approvals_count=0`, `it.backend_architect` chuyển phiên sang `CLOSED`.
- Báo cáo chi tiết tại `docs/reviews/PHASE_16_5_TRAINING_WAVE_4_REPORT.md`; kiểm chứng `git diff --check` thoát mã `0`.
Blocking issue: Các biến khóa API đa mô hình vẫn chưa cấu hình trên máy trạm (`BLOCKED_BY_ENVIRONMENT`); còn `4` năng lực chưa đạt `VERIFIED` là `it_sqlite_schema_query`, `it_infra_diagnostics`, `it_reliability_recovery` và `skill_transfer_evaluation`.
Next: Chạy Wave 5 hoàn thiện `4` năng lực cuối cùng hoặc rà soát/benchmark `3` skill `CANDIDATE` trước khi sang **PHASE 17 (`P17.01`)**.

### Hoàn tất PHASE 17 — Distribution & Documentation (`2026-12-06`)
ID: P17.01–P17.04 (`Gate cuối: PASS`)
Status: DONE (`RELEASE_PACKAGE_VERIFIED`, `133/133`)
Scope: `api/launcher.py`, `start-ai-village.ps1`, `pyproject.toml`, `docs/config/examples/*`, `.env.example`, `docs/operations/MISSION_CONTROL_USER_GUIDE.md`, `README.md`, `api/release.py`, `tests/release/test_p17_distribution.py`, `tests/stage_a/test_stage_a_baseline.py`, `tests/standards/test_standards_consistency.py`, `docs/reviews/PHASE_17_RELEASE_ACCEPTANCE_REPORT.md`, `docs/PROGRESS.md`.
Commit target: `e01cdce4d042ed4a492c6b577845565e1756967c` (`feat(release): implement Phase 17 launcher, provider config examples, ops guide, and release packager`) + docs finalization commit.
Acceptance:
- `P17.01`: Cài đặt `api/launcher.py`, `start-ai-village.ps1`, entry point `ai-village` và `ai-village-release` trong `pyproject.toml`; chạy `python -m api.launcher --check-only --json` và `.\start-ai-village.ps1 --check-only` đạt `exit 0` (`9 PASS, 1 WARN, 0 FAIL`).
- `P17.02`: Tạo `docs/config/examples/connections.antigravity-default.yaml`, `connections.gemini-multi-key.yaml`, `connections.multi-provider-optional.yaml`, `README.md` và cập nhật `.env.example` không chứa secret thô.
- `P17.03`: Hoàn thiện `docs/operations/MISSION_CONTROL_USER_GUIDE.md` đủ 8 mảng vận hành và cập nhật `README.md`.
- `P17.04`: Cài đặt `api/release.py`, đóng gói và đối chiếu `ai-village-v0.17.0-e01cdce.zip` (`530` files, `12360466` bytes, `source_tree_sha256: e78f0460a029f649c2a81a9dd017d998ea8e901ae28b0972a72f360000eec5ac`, `archive_sha256: 09655d59667b4b8b28cbd5b8511ffeff391dd4017c0e276c6081261456387782`, `archive_bytes: 2801618`, `dirty: false`, `verified: true`).
Tests / Evidence:
- `python -m pytest tests/release/test_p17_distribution.py tests/stage_a/test_stage_a_baseline.py tests/standards/test_standards_consistency.py -v`: `17 passed in 7.68s`.
- Toàn bộ bộ test offline `python -m pytest -q`: `470 passed, 54 skipped in 343.23s` và `git diff --check` thoát mã `0`.
- Báo cáo nghiệm thu phát hành tại `docs/reviews/PHASE_17_RELEASE_ACCEPTANCE_REPORT.md` xác nhận `Gate cuối: PASS`.
Blocking issue: Khóa API ngoài (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) và Docker sandbox trên máy trạm vẫn `BLOCKED_BY_ENVIRONMENT`; `54` ca test liên quan môi trường ngoài ở trạng thái `skipped`.
Next: Lộ trình `133/133` hoàn tất. Khởi động Mission Control qua `python -m api.launcher` hoặc `.\start-ai-village.ps1`.

### Huấn luyện Wave 5: Tri thức Chuẩn, Kiểm chứng L4/L7 và Phối hợp Liên phòng ban (`2026-12-06`)
ID: P16.5-TRAINING-WAVE-5
Status: DONE (`LIVE_WAVE_5_VERIFIED_7_OF_7`)
Scope: `docs/reviews/PHASE_16_5_TRAINING_WAVE_5_REPORT.md`, `docs/PROGRESS.md` (không sửa mã nguồn ứng dụng; dữ liệu runtime lưu trong `.runtime/ai_village.db`).
Commit target: `docs(learning): record Wave 5 knowledge ingestion, training execution, and acceptance report`
Acceptance:
- Tìm kiếm nguồn chính thống (`sqlite.org`, `github.com/fastapi`, `dev.to`, `tailscale.com`, `arxiv.org`) và nạp `4` tài liệu chuẩn vào Knowledge Vault (`knw_9f8852e0be7b494c`, `knw_e0311e2980344a55`, `knw_f31a055013054071`, `knw_cfa76a86e36e40dc`), tăng `knowledge_entry_count` từ `66` lên `70` trước chiến dịch và đạt `77` sau Wave 5.
- Hoàn tất `Wave 5A` (`cmp_8c6176e70c5140`, `4/4 COMPLETED`, `159018` tokens), `Wave 5B` (`cmp_4458383e83fd4b`, `2/2 COMPLETED`, `78347` tokens) và `Wave 5C` DAG `engineering_delivery` (`task_f4e1ef94e2094844`, `3/3` bước, `132767` tokens, `3` artifact `VERIFIED_PASS`), tổng cộng `7/7 COMPLETED`, `370132` tokens, `938686 ms`, giữ nguyên chi phí USD `null`.
- Chạy `extract-skills` và `assess` (`asm_6e08a9ec3a704e`) nâng ma trận `29` năng lực từ `MASTERED=6, VERIFIED=19, IN_PROGRESS=1, MISSING_SKILL=3` (`25/29`) lên `MASTERED=6, VERIFIED=22, IN_PROGRESS=0, MISSING_SKILL=1` (`28/29`, `+3 VERIFIED` gồm `it_sqlite_schema_query`, `it_infra_diagnostics`, `skill_transfer_evaluation`) và bổ sung `2` ứng viên skill `skill_it_network_config_review@1.0.0`, `skill_it_sqlite_schema_query@1.0.0` (tổng `5` gói `CANDIDATE` chờ duyệt).
Tests / Evidence:
- `GET /api/v1/overview` và `GET /api/v1/learning/overview`: `total_tasks=71`, `completed_tasks=46`, `open_failed_tasks=0`, `pending_approvals_count=0`, `experience_count=65` (`SUCCESSFUL=43, PARTIAL=3, FAILED=19`), `total_measured_tokens=3051254`.
- Báo cáo chi tiết tại `docs/reviews/PHASE_16_5_TRAINING_WAVE_5_REPORT.md`; kiểm chứng `test_standards_consistency.py`, `test_stage_a_baseline.py` và `git diff --check`.
Blocking issue: Chỉ còn `1` năng lực chưa đạt `VERIFIED` là `it_reliability_recovery` (`MISSING_SKILL` L4, `practice=0`); các biến khóa API đa mô hình ngoài vẫn chưa cấu hình trên máy trạm (`BLOCKED_BY_ENVIRONMENT`).
Next: Rà soát duyệt `5` gói kỹ năng `CANDIDATE` và chạy Wave 6 cho năng lực cuối `it_reliability_recovery` (đã mở khóa điều kiện tiên quyết `it_sqlite_schema_query`) để đạt `29/29`.

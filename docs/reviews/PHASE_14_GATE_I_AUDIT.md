# Báo cáo Kiểm toán Phase 14 & Gate I: Làng Văn phòng 3D AI Village (`P14.01`–`P14.06`)

- **Phạm vi:** Chuẩn hóa thiết kế không gian 3D sang mô hình **Làng Pastel AI Village HQ** trong [VILLAGE_3D_OFFICE_SPEC.md](../architecture/VILLAGE_3D_OFFICE_SPEC.md), trích xuất 15 model CC0 [Kenney Mini Characters](../../ui/public/assets/characters/License.txt), bổ sung 8 hồ sơ nhân sự mặc định phủ đủ 9 phòng ban trong [agents/roles/hr_talent_specialist/agent.yaml](../../agents/roles/hr_talent_specialist/agent.yaml), xử lý triệt để các lỗi tồn đọng toàn kho và dựng toàn bộ tầng 3D tại `ui/src/village3d/`.
- **Mức kiểm chứng công bố:** `OFFLINE_BROWSER_E2E_VERIFIED` qua Playwright Chromium thật ghép FastAPI + SQLite + `_GateIControllableAdapter` tại [test_phase_14_gate_i_village3d_e2e.py](../../tests/integration/test_phase_14_gate_i_village3d_e2e.py). Các kịch bản chạy CLI `agy.exe` thật giữ cơ chế opt-in `AI_VILLAGE_RUN_LIVE=1`.

## 1. Vá lỗi tồn đọng toàn dự án trước khi đóng Phase 14

1. **Khử race condition khi hủy tác vụ (`core/runtime/`):**
   - Trong [pipeline.py](../../core/runtime/pipeline.py), `CoordinatorOwnedHandle.request_cancel` nay chờ thêm `_stopped_event` nếu callback trả về `confirmed_stopped=False` sát lúc luồng worker kết thúc.
   - Trong [coordinator.py](../../core/runtime/coordinator.py), `_handle_cancel_interrupt` đối chiếu trạng thái `CANCELLED` đã chốt của cả Task và Run trước khi dựng `cancel_confirmed` và `message`, giữ đồng nhất hoàn toàn giữa cờ boolean và thông điệp phản hồi.
2. **Hỗ trợ MIME `model/gltf-binary` & bảo vệ tệp tham khảo cục bộ:**
   - [app.py](../../api/app.py) đăng ký tường minh `.glb` và `.gltf` vào bảng MIME trước khi mount static asset `ui/dist`.
   - [.gitignore](../../.gitignore) loại trừ hai tệp tham khảo gốc ở thư mục root mà vẫn giữ nguyên vẹn trên máy người dùng.
3. **Đồng bộ store & deep-link ở UI 2D (`ui/src/`):**
   - [missionControlStore.jsx](../../ui/src/lib/missionControlStore.jsx) nạp tập trung thêm `departments`, `agents`, `meetings` và `settings` cùng luồng SSE journal, đồng thời áp dụng `data-theme` (`light` / `contrast`) lên tài liệu.
   - [AgentExplorerView.jsx](../../ui/src/agents/AgentExplorerView.jsx) tiếp nhận `routeParams` để liên kết sâu `#/agents?department=...` hoặc `#/agents?agent=...` mở đúng mục; [SkillLibraryView.jsx](../../ui/src/dashboard/SkillLibraryView.jsx) gắn `data-component-id="mc.skill_library"` và tự làm mới theo `lastSequence`.

## 2. Kiến trúc Làng Văn phòng 3D (`P14.01`–`P14.06`)

1. **Đặc tả chuẩn hóa & Nhân sự mặc định phủ 9 phòng ban:**
   - [VILLAGE_3D_OFFICE_SPEC.md](../architecture/VILLAGE_3D_OFFICE_SPEC.md) loại bỏ luồng marketing tuyến tính 5 phòng cũ và thay bằng Quảng trường Trung tâm kèm các cụm nhà phòng ban sinh động từ Agent Registry.
   - Bổ sung 8 hồ sơ mới (`hr.talent_specialist`, `resources.ledger_analyst`, `service.delivery_coordinator`, `marketing.research_writer`, `reception.intake_clerk`, `process.workflow_auditor`, `qa.verification_auditor`, `vault.archive_curator`) giữ `tools.allowed: []`, `skills.allowed: []`, `connection_id: "default_antigravity"` và nâng danh sách kiểm soát tại [test_stage_a_baseline.py](../../tests/stage_a/test_stage_a_baseline.py).
2. **Mã nguồn Three.js thuần & Bản đồ 2D dự phòng (`ui/src/village3d/`):**
   - [villageConfig.js](../../ui/src/village3d/villageConfig.js): định nghĩa 18 đồ vật `mc.*` giữ đúng ID của [MISSION_CONTROL_UX.md](../architecture/MISSION_CONTROL_UX.md), hàm `computeDepartmentLayout` bố trí phòng ban động, ánh xạ 15 `.glb` qua `resolveCharacterVisual` và hàm thuần `deriveVillageWorldState` suy ra trạng thái `IDLE`/`RUNNING`/`IN_MEETING`/`BLOCKED` chỉ từ dữ liệu thật.
   - [VillageSceneEngine.js](../../ui/src/village3d/VillageSceneEngine.js): cảnh Three.js isometric góc ~42°, `GLTFLoader` + `SkeletonUtils` + `AnimationMixer` chạy clip xương thật (`idle`, `interact-right`, `sit`, `emote-no`), ánh sáng pastel ấm, tự ngắt khung hình khi ẩn tab, hỗ trợ chế độ `high` / `eco` và chuyển fallback ngay khi thiếu WebGL.
   - [Village2DFallbackMap.jsx](../../ui/src/village3d/Village2DFallbackMap.jsx) và [Village3DView.jsx](../../ui/src/village3d/Village3DView.jsx): kết nối Drawer 2D trực tiếp với các màn hình [MasterChatView.jsx](../../ui/src/chat/MasterChatView.jsx), [TaskDashboardView.jsx](../../ui/src/dashboard/TaskDashboardView.jsx), [MeetingRoomView.jsx](../../ui/src/meetings/MeetingRoomView.jsx), [ApprovalCenterView.jsx](../../ui/src/approvals/ApprovalCenterView.jsx), [VaultView.jsx](../../ui/src/vault/VaultView.jsx), [ResourceAndSettingsView.jsx](../../ui/src/dashboard/ResourceAndSettingsView.jsx) và [MissionControlHome.jsx](../../ui/src/dashboard/MissionControlHome.jsx).
   - [routes.js](../../ui/src/lib/routes.js), [AppShell.jsx](../../ui/src/components/AppShell.jsx), [App.jsx](../../ui/src/App.jsx) và [App.css](../../ui/src/App.css): bổ sung route `#/village`, nút chuyển nhanh 2D/3D trên topbar và giao diện `[data-theme="contrast"]`.

## 3. Kết quả kiểm chứng

- **Build production (`ui/`):** `npm run build` đóng gói thành công `56 modules` thành `dist/index.html`, `dist/assets/index-Be7tTU86.css` và `dist/assets/index-DkHefaT0.js` trong `3.98s`.
- **Bộ kiểm thử Gate I + Sửa lỗi Runtime + Stage A:** `python -m pytest tests/integration/test_phase_14_gate_i_village3d_e2e.py tests/runtime/test_phase_11_5_runtime_fixes.py tests/stage_a/test_stage_a_baseline.py -v` đạt **12 passed in 64.39s**, xác minh HTTP `.glb` trả `model/gltf-binary`, 9 cụm phòng ban và 10 nhân sự `IDLE` khi chưa có việc, deep-link tới Agent Explorer, giao việc qua Bàn Master trong Drawer 3D đồng bộ Meeting Room 2D, Artifact Cabinet, `Không có dữ liệu từ Provider`, giữ nguyên dữ liệu sau reload, chế độ Eco + Bản đồ 2D dự phòng và zero secret trên trình duyệt.
- **Kiểm chứng toàn kho sau bản build cuối (commit `1adffab`, `be03fb1`):** `python -m pytest tests -q -rs` đạt **388 passed, 46 skipped in 213.69s (0:03:33)** kèm `git diff --check` sạch; 46 ca skip thuộc các nhóm opt-in `AI_VILLAGE_RUN_LIVE=1`, `crewai` và Docker sandbox live.
- **Tổng kết mở khóa:** Đủ điều kiện đóng **PHASE 14 (`Gate I: PASS — OFFLINE_BROWSER_E2E_VERIFIED`)** và mở khóa **CHẶNG I — PHASE 15 (`P15.01`)**.

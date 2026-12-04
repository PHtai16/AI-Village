# Đặc tả Kiến trúc Thế giới Văn phòng 3D — AI Village (`PHASE 14`)

Tài liệu này chuẩn hóa thiết kế không gian 3D **AI Village HQ** trên nền tảng [SYSTEM_BLUEPRINT.md](SYSTEM_BLUEPRINT.md), [MISSION_CONTROL_UX.md](MISSION_CONTROL_UX.md) và [AGENT_SPEC.md](../standards/AGENT_SPEC.md), chuyển thể phong cách diorama low-poly pastel ấm áp từ bản phác thảo ban đầu thành mô hình **Bản đồ Làng (Pastel Miniature Village)** đồng bộ trực tiếp với Agent Registry và Event Journal.

## 1. Phong cách Mỹ thuật và Bảng màu Tổng thể

- **Thẩm mỹ chủ đạo:** Low-Poly Pastel Isometric Village (Kenney Mini Characters CC0 2.0 + kiến trúc nhà thấp tầng cắt lớp mái/tường trước + sân vườn gỗ sáng ấm áp), góc nhìn camera mặc định isometric ~35–45°.
- **Bảng màu chuẩn:**
  - Nền không gian & tường chính: Trắng kem (`#FFF9F0`)
  - Nền sân cỏ làng: Xanh lá dịu (`#DFF2E1`)
  - Lối đi & nội thất gỗ: Gỗ sáng (`#E9D3B3`)
  - Màu pastel nhận diện các cụm phòng ban: Hồng pastel (`#F8C8DC`), Xanh mint (`#C8E6D0`), Tím lavender (`#DCD0F5`), Xanh baby (`#CDE7F7`), Vàng bơ (`#FFF0B5`), Hồng đào (`#FADAC1`), Xanh sage (`#D2E5D3`), Xanh trời (`#CBE4F9`), Tím hoa cà (`#E5D4F7`).
  - Màu chữ & viền tối giản: Xám nâu (`#625C62`), kết hợp tương phản cao khi người vận hành bật chế độ `contrast`.
- **Nguyên tắc chống nặng và chống nhiễu:** Không dùng phong cách tối, neon gắt hay tóc/da siêu thực; ở góc nhìn toàn cảnh chỉ hiện biển cụm nhà ngắn gọn và tối đa chỉ báo cảnh báo khi có sự cố/approval thật.

## 2. Cấu trúc Không gian Làng AI Village (Không Hardcode Phòng ban)

1. **Quảng trường Trung tâm (Central Plaza):**
   - **Master Pavilion (`core.master`):** Đặt Bàn Master (`mc.master_desk`), Màn hình Điều hành Trung tâm (`mc.operations_monitor`) và Bảng Tra cứu (`mc.global_search`).
   - **Đình Họp Kính (Meeting Gazebo — `mc.meeting_room`):** Bàn họp tròn và ghế xung quanh ở phía trước quảng trường; nhân vật chỉ di chuyển tới ngồi quanh bàn khi sự kiện họp thật (`meetings`) ghi nhận họ tham gia.
   - **Khu Điều hành, Kiểm định & Lưu trữ quanh Quảng trường:** Bảng trắng Checklist (`mc.task_checklist`), Bảng ghim Kanban (`mc.kanban`), Đồng hồ SLA (`mc.task_timing`), Lịch làm việc (`mc.scheduler`), Sổ nhật ký (`mc.activity_journal`), Chuông/Đèn cảnh báo (`mc.notifications`), Khay Action Inbox (`mc.action_inbox`), Bàn kiểm định QA (`mc.qa_station`), Tủ hồ sơ Vault (`mc.artifact_cabinet`), Bảng đối chiếu (`mc.comparison_board`), Thùng rác (`mc.trash_restore`), Tủ máy chủ (`mc.engine_status`), Màn hình Usage (`mc.usage_cost`) và Bảng cấu hình BYOK/Settings (`mc.provider_manager` / `mc.settings_governance`).
2. **Vòng Nhà Phòng ban Động (`computeDepartmentLayout`):**
   - Các cụm nhà thấp tầng được sinh tự động theo danh sách trả về từ `/api/v1/departments` (hiện gồm 9 phòng ban: `hr`, `resources`, `service`, `marketing`, `it`, `reception`, `process`, `qa`, `vault`), nối về Quảng trường Trung tâm bằng lối đi gỗ/đá sáng có đèn lồng nhỏ và cây xanh bo tròn.
   - Tuyệt đối không cố định quy trình 1 chiều kiểu Marketing qua tất cả phòng; mỗi nhiệm vụ điều động đúng các Agent được Master tuyển chọn.

## 3. Nhân vật 3D (Kenney Mini Characters `.glb`) và Hoạt ảnh Thật

- **Asset chuẩn hóa tại [ui/public/assets/characters/](../../ui/public/assets/characters/License.txt):** Gồm `15` mô hình GLB tự chứa texture `colormap` và đầy đủ clip xương chuẩn (`idle`, `walk`, `sit`, `interact-right`, `emote-yes`, `emote-no`).
- **Không nhân bản giống hệt nhau:** Mỗi Agent từ `/api/v1/agents` được ánh xạ xác định sang một file `.glb` riêng biệt kết hợp màu bục/phụ kiện riêng theo hồ sơ vai trò trong [agents/roles/](../../agents/master/agent.yaml).
- **Ràng buộc trạng thái thực tế (`deriveVillageWorldState`):**
  - `IN_MEETING`: Chỉ kích hoạt khi tồn tại phiên họp chưa đóng có Agent tham gia -> di chuyển tới Đình Họp Kính, phát clip `sit`.
  - `RUNNING`: Chỉ kích hoạt khi `runtime_session_status` đang hoạt động hoặc Task gắn với Agent ở trạng thái `RUNNING` -> đứng tại trạm làm việc phát clip `interact-right` + đèn trạng thái xanh dịu.
  - `BLOCKED`: Khi Task gắn với Agent ở `BLOCKED`, `FAILED` hoặc `WAITING_APPROVAL` -> phát clip `emote-no` + biểu tượng `!` cam phía trên.
  - `IDLE`: Mặc định khi không có tác vụ chạy -> phát clip `idle`, tuyệt đối không chạy hoạt ảnh "đang làm việc" giả.

## 4. Ánh xạ 18 Đồ vật `mc.*` & Chu trình Tương tác 5 Bước

Mọi đồ vật 3D giữ nguyên bảng ánh xạ 18 ID trong [MISSION_CONTROL_UX.md](MISSION_CONTROL_UX.md#L275-L296) (`mc.task_checklist` đến `mc.settings_governance` cộng `mc.master_desk`). Khi người dùng click hoặc chọn qua thanh điều khiển nhanh, `Village3DView` mở Drawer 2D gắn thẳng component tương ứng (`MasterChatView`, `TaskDashboardView`, `ApprovalCenterView`, `MeetingRoomView`, `VaultView`, `ResourceAndSettingsView`, `MissionControlHome`), dùng chung `MissionControlProvider`, `apiClient` và `PermissionManager`.

## 5. Hiệu năng GPU, Giảm tải & Fallback 2D (`P14.06`)

- **Chế độ `3D Chuẩn` (`high`):** Bật soft shadow, DPR tối đa 2, giữ đầy đủ chi tiết cây cảnh và đèn lồng.
- **Chế độ `3D Tiết kiệm GPU` (`eco`):** Tắt shadow map, hạ DPR = 1, giảm tần suất vẽ xuống ~30fps và ẩn chi tiết trang trí phụ khi quan sát xa.
- **Tạm dừng thông minh:** Tự ngắt vòng lặp `requestAnimationFrame` khi `document.hidden === true`.
- **Fallback sang 2D an toàn:** Nếu trình duyệt thiếu ngữ cảnh WebGL, xảy ra `webglcontextlost` hoặc người dùng bấm `Bản đồ 2D dự phòng`, hệ thống tự chuyển sang [Village2DFallbackMap.jsx](../../ui/src/village3d/Village2DFallbackMap.jsx) giữ nguyên toàn bộ 18 điểm chạm và dữ liệu thời gian thực; toàn bộ nghiệp vụ vẫn hoàn thành 100% trên UI 2D ngay cả khi chưa từng mở 3D (`Gate I`).

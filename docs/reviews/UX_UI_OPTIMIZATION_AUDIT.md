# Báo cáo Kiểm toán UX/UI và Trải nghiệm Điều khiển Nhân sự AI Village

Tài liệu này ghi nhận kết quả đánh giá thực trạng giao diện AI Village trước tối ưu tại mốc commit nền `82c4f8d` so với phiên bản sau hoàn thiện qua hai vòng kiểm thử trình duyệt thật và kiểm tra trực quan ảnh chụp màn hình. Toàn bộ phát hiện được xác minh trên mã nguồn thật trong `ui/src/`, máy chủ FastAPI thật và trình duyệt Chromium qua Playwright.

## 1. Phạm vi và Phương pháp Kiểm toán

Quá trình kiểm toán chia thành bốn trục nghiệp vụ chính tương ứng với mục tiêu biến AI Village thành trung tâm điều hành Multi-Agent tin cậy:

1. **Khả năng quan sát toàn cục và chẩn đoán sự cố:** Đo số bước thao tác để người vận hành nhìn thấy tác vụ lỗi, đọc mã lỗi thật từ Run và truy cập màn hình xử lý.
2. **An toàn thao tác và ngăn ngừa lỗi con người:** Kiểm tra khóa nút theo vòng đời Task trong State Machine, xác thực lý do từ chối phê duyệt và hộp thoại xác nhận hành động không thể hoàn tác.
3. **Khả năng tiếp cận WCAG 2.2, đa chủ đề màu và đáp ứng kích thước màn hình:** Kiểm tra điều hướng bàn phím, nhãn ARIA, tương phản nền Sáng/Tối/Tương phản cao và hiện tượng tràn ngang từ `1920px` xuống `360px`.
4. **Hiệu năng tải trang, đồng bộ SSE thời gian thực và độ ổn định trình duyệt:** Đo kích thước chunk JavaScript, tần suất gọi API nền khi chạy EventSource SSE và các xung đột bất đồng bộ giữa màn hình 2D và 3D.

## 2. Đối chiếu Hiện trạng Nền và Kết quả Tối ưu hóa

| Hạng mục kiểm toán | Hiện trạng nền trước tối ưu | Giải pháp đã triển khai và kiểm chứng |
| :--- | :--- | :--- |
| **Đóng gói mã nguồn (`Bundle`)** | Một gói `index.js` đơn khối dung lượng `1,046.78 kB` tải cả Three.js ngay khi mở màn hình 2D | Tách `react-vendor` (`12.35 kB`), bundle 2D chính `index-Dfhv2yy0.js` (`330.46 kB`), lazy-load `Village3DView` (`105.45 kB`) và `three-vendor` (`604.18 kB`) |
| **Chủ đề giao diện (`Themes`)** | Chỉ hỗ trợ Light và Contrast, chưa có Dark Mode hoàn chỉnh cho phòng điều hành kéo dài | Bổ sung bộ biến `[data-theme='dark']` đạt chuẩn tương phản trên toàn bộ panel, cảnh báo mềm, mã nguồn và Làng 3D kèm bộ chuyển ở topbar |
| **Thao tác nhanh & Phím tắt** | Chat Master chỉ gửi bằng chuột; lọc danh sách trong Task Dashboard và Artifact Vault còn rời rạc | Thêm gửi nhanh `Ctrl+Enter` / `Cmd+Enter` ở Master Chat; bổ sung ô tìm kiếm và sắp xếp trên Task Dashboard và bộ lọc QA + tìm kiếm ở Vault |
| **Ngăn ngừa lỗi thao tác** | Nút Từ chối cho phép gửi không lý do; xóa vĩnh viễn Purge chỉ dùng một checkbox đơn lẻ | Chặn `REJECTED` khi thiếu lý do tại `ApprovalCenterView.jsx`; bổ sung hộp thoại xác nhận `ConfirmationDialog.jsx` đóng được bằng `Escape` trước khi gọi API Purge |
| **Nhận diện nhân sự AI** | Danh sách Agent và biên bản phòng họp chỉ hiển thị chữ thuần | Bổ sung `AgentAvatar.jsx` hiển thị monogram và chấm trạng thái vận hành thật tại Agent Explorer và Meeting Room |

## 3. Các Lỗi Nghiêm trọng Được Phát hiện và Xử lý Triệt để

Quá trình chụp ảnh màn hình 9 kịch bản và chạy kiểm thử tự động đa luồng đã bóc tách năm lỗi thật ẩn sâu trước đây:

### 3.1. Vòng lặp tự làm mới SSE từ sự kiện kiểm toán đọc (SSE Read-Audit Refresh Storm)

- **Triệu chứng quan sát:** Khi mở trang chỉ đọc như Vault hoặc Làng 3D, số thứ tự nhật ký trên giao diện tăng vọt từ `#25` lên hơn `#365` chỉ trong vài giây và đẩy thời gian chạy kiểm thử `test_phase_14_gate_i_village3d_e2e.py` lên `93.38s` kèm lỗi timeout cục bộ.
- **Nguyên nhân gốc:** Mọi endpoint GET trong `ApplicationReadService` đều ghi nhận bản ghi kiểm toán `governance.decision_recorded` dạng `action=*.read decision=ALLOW` qua `_authorize_read`. Thành phần [ui/src/lib/missionControlStore.jsx](file:///C:/DoCho/AI-Village/ui/src/lib/missionControlStore.jsx) lắng nghe mọi `journal_event` từ SSE và gọi lại `refreshAll()` (10 HTTP GET đồng thời) cùng `setLastSequence(...)`, tạo vòng lặp tự kích hoạt liên hoàn. Khi mới lọc `scheduleRefresh()` mà vẫn giữ `setLastSequence(...)`, `MasterChatView` lại rơi vào vòng lặp tự hủy yêu cầu bất đồng bộ ở ca `terminal-control-lock-hint`.
- **Cách xử lý triệt để:** Bổ sung bộ lọc `isReadOnlyAuditEvent(entry)` để bỏ qua sự kiện `*.read` đạt `ALLOW` trước cả `setLastSequence` và `scheduleRefresh`; thêm ngưỡng `snapshotFloorSeqRef` để không kích hoạt lại `refreshAll()` cho các sự kiện lịch sử được phát lại ngay sau `snapshot`; gộp yêu cầu trùng bằng `inFlightPromiseRef` và cập nhật `overview` ngay khi `getOverview()` hoàn tất thay vì chờ 9 endpoint còn lại. Kết quả thực tế giúp toàn bộ 4 bộ kiểm thử Playwright chạy gộp vượt qua hoàn toàn với 0 lỗi.

### 3.2. Xung đột ghi đè bất đồng bộ trên màn hình Chat Master

- **Triệu chứng quan sát:** Khi gửi Task mới chế độ `sync` sau một Task đã hủy trước đó trong kiểm thử Gate H, hộp `.task-live-box` đôi lúc chưa hiển thị tiêu đề Task mới ngay sau khi nhãn `(COMPLETED)` xuất hiện.
- **Nguyên nhân gốc:** `loadConversationAndTask` kích hoạt theo `lastSequence` trong [ui/src/chat/MasterChatView.jsx](file:///C:/DoCho/AI-Village/ui/src/chat/MasterChatView.jsx) không có bộ đếm thế hệ yêu cầu, khiến phản hồi chậm của Task cũ có thể hoàn thành sau và ghi đè trạng thái do `handleSend` vừa thiết lập.
- **Cách xử lý triệt để:** Gắn bộ đếm `loadSeqRef` tăng tuần tự trước mỗi lần nạp bất đồng bộ và kiểm tra `seq === loadSeqRef.current` trước khi cập nhật state React.

### 3.3. Lỗi CSS Specificity khiến nút điều hướng Mobile hiện trên Desktop

- **Triệu chứng quan sát:** Qua kiểm tra trực quan 5 ảnh chụp đầu tiên ở độ phân giải `1440x900`, nút `Menu` trên topbar và nút đóng `×` bên trong sidebar bị hiển thị ngoài ý muốn dù đang ở màn hình rộng.
- **Nguyên nhân gốc:** Trong [ui/src/App.css](file:///C:/DoCho/AI-Village/ui/src/App.css), quy tắc `.btn { display: inline-flex; }` đặt phía dưới đã ghi đè `.mobile-close-btn { display: none; }` và `.mobile-menu-btn { display: none; }` viết phía trên.
- **Cách xử lý triệt để:** Tăng độ đặc hiệu thành `.btn.mobile-close-btn` và `.btn.mobile-menu-btn` cho mặc định desktop (`display: none`), chỉ bật lại `display: inline-flex` bên trong `@media (max-width: 960px)`. Ảnh chụp lại sau bản build mới xác nhận cả hai nút đã biến mất hoàn toàn ở `1440px`.

### 3.4. Bố cục thanh tìm kiếm Topbar ở màn hình Mobile 360px

- **Triệu chứng quan sát:** Trên ảnh chụp `360x780`, ô nhập từ khóa tìm kiếm toàn hệ thống bị ép cùng hàng với nút `Menu`, làm cắt ngắn phần chữ gợi ý.
- **Nguyên nhân gốc:** Khối `.search-form input` giữ thuộc tính co giãn cùng dòng thiếu `flex: 1 1 100%` trong vùng `@media (max-width: 640px)`.
- **Cách xử lý triệt để:** Cho phép `.search-form input` chiếm trọn một hàng riêng ở độ rộng nhỏ và cập nhật kiểm tra lại ảnh chụp `360px` không còn cắt chữ hay tràn ngang.

### 3.5. Đứt gãy tải đồng bộ khi Reload trực tiếp vào Làng 3D và Phòng họp

- **Triệu chứng quan sát:** Reload trực tiếp trang `#/village` làm pill nhân sự hiển thị thoáng qua `0 / 0` trước khi `listAgents()` xong; `MeetingRoomView` có thừa biến phụ thuộc `selectedMeetingId` gây chớp loading lặp lại khi tự chọn cuộc họp đầu tiên.
- **Cách xử lý triệt để:** Bổ sung fallback `agents.length || overview?.registered_agents_count || 0` tại [ui/src/village3d/Village3DView.jsx](file:///C:/DoCho/AI-Village/ui/src/village3d/Village3DView.jsx), kích hoạt `loadVillage3D()` ngay đầu [ui/src/App.jsx](file:///C:/DoCho/AI-Village/ui/src/App.jsx) khi hash mở sẵn ở `#/village` và rút gọn mảng phụ thuộc `useEffect` trong [ui/src/meetings/MeetingRoomView.jsx](file:///C:/DoCho/AI-Village/ui/src/meetings/MeetingRoomView.jsx) về `[taskFilter]`.

## 4. Kết luận Tuân thủ Kiến trúc và Ranh giới Dữ liệu

Toàn bộ chỉnh sửa đều nằm gọn trong `ui/` và tập kiểm thử chất lượng `tests/quality/test_ux_human_control_e2e.py`. Không có logic điều phối nào bị chuyển lên frontend, không có dữ liệu giả mạo về token hay chi phí Provider, không có khóa bí mật hoặc `credential_ref` rò rỉ ra DOM và cả `localStorage` lẫn `sessionStorage` đều giữ độ dài bằng `0` trên mọi luồng kiểm thử.

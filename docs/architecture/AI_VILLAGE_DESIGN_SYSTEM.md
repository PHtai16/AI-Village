# Hệ thống Thiết kế Giao diện AI Village (Design System)

Tài liệu này quy chuẩn hóa hệ thống Design Tokens, bảng màu đa chủ đề, phân cấp chữ, bố cục đáp ứng đa thiết bị, thư viện component dùng chung và ranh giới phân mảnh mã nguồn cho tầng trình bày `ui/` của dự án AI Village. Mọi quy chuẩn được neo trực tiếp vào [ui/src/styles/tokens.css](file:///C:/DoCho/AI-Village/ui/src/styles/tokens.css), [ui/src/App.css](file:///C:/DoCho/AI-Village/ui/src/App.css) và [docs/architecture/MISSION_CONTROL_UX.md](file:///C:/DoCho/AI-Village/docs/architecture/MISSION_CONTROL_UX.md).

## 1. Nguyên lý Thiết kế Cốt lõi

AI Village đóng vai trò trung tâm điều hành Multi-Agent, ưu tiên khả năng quan sát trạng thái thực, truy vết nguyên nhân dừng và can thiệp an toàn hơn hiệu ứng trang trí. Toàn bộ hệ thống component tuân thủ năm nhóm nguyên lý sau:

1. **Nielsen Norman Group 10 Usability Heuristics:** Hiển thị trạng thái kết nối SSE, số lượng sự cố, hàng chờ phê duyệt và trạng thái thật của từng Agent liên tục trên `LiveOpsStrip`. Người vận hành nhận diện trực tiếp thông qua nhãn trạng thái, màu sắc ngữ nghĩa và hình dạng chỉ báo thay vì phải ghi nhớ mã ID thô. Các nút thao tác nguy hiểm hoặc vô nghĩa theo ngữ cảnh bị khóa trước khi lỗi xảy ra.
2. **WCAG 2.2 AA & AAA Contrast:** Đảm bảo tỷ lệ tương phản chữ trên nền đạt chuẩn AA trở lên ở cả chế độ Sáng lẫn Tối, bổ sung liên kết nhảy `.skip-link`, vòng focus `:focus-visible` dày 2px rõ nét, thuộc tính `aria-current="page"`, hộp thoại cảnh báo `role="alertdialog"` và tắt chuyển động khi bật `prefers-reduced-motion: reduce`.
3. **Material Design 3 Tokenization:** Toàn bộ màu nền, màu chữ, khoảng cách, bo góc, độ nổi và phân lớp `z-index` đi qua biến CSS ngữ nghĩa trong `:root`, không dùng mã màu cứng rải rác trong component.
4. **Linear & Notion Information Architecture:** Nhóm điều hướng `AppShell` chia theo 4 vùng nghiệp vụ (`ĐIỀU HÀNH`, `KIỂM SOÁT & SỰ CỐ`, `NHÂN SỰ & TRI THỨC`, `HỆ THỐNG`), hỗ trợ mở nhanh bằng `Ctrl+K` hoặc `Cmd+K` qua `CommandPalette` và hiển thị dữ liệu theo ngữ cảnh từng Task mà không nhồi nhét vào cùng một bảng.
5. **Vercel Operations Observability:** Khu vực chẩn đoán sự cố `mc.task_diagnostics` bóc tách trực tiếp `error_code`, `error_message` và `error_retryable` từ bản ghi Run mới nhất; nhật ký `Activity Journal` phân tầng mức độ cảnh báo và cho phép lọc tức thì theo từ khóa.

## 2. Hệ thống Design Tokens và 3 Chủ đề Giao diện

Tệp [ui/src/styles/tokens.css](file:///C:/DoCho/AI-Village/ui/src/styles/tokens.css) định nghĩa toàn bộ biến CSS ngữ nghĩa và chuyển đổi động qua thuộc tính `document.documentElement.dataset.theme` được quản lý trong bộ nhớ bởi `MissionControlProvider` ở [ui/src/lib/missionControlStore.jsx](file:///C:/DoCho/AI-Village/ui/src/lib/missionControlStore.jsx). Trình duyệt không ghi bất kỳ khóa nào xuống `localStorage` hoặc `sessionStorage`.

| Nhóm Token | Biến tiêu biểu trong `tokens.css` | Vai trò & Chủ đề áp dụng |
| :--- | :--- | :--- |
| **Chủ đề (`dataset.theme`)** | `:root` (`light`), `[data-theme='dark']`, `[data-theme='contrast']` | 3 chế độ Sáng mặc định, Tối điều hành và Tương phản cao |
| **Bề mặt nền (`Surface`)** | `--surface-canvas`, `--surface-panel`, `--surface-subtle`, `--surface-elevated`, `--surface-muted`, `--surface-sidebar` | Phân tách nền canvas, thẻ bảng, vùng phụ và sidebar điều hướng |
| **Nền cảnh báo nhẹ** | `--surface-warn-soft`, `--surface-danger-soft`, `--surface-success-soft`, `--surface-info-soft` | Tôn nổi khối chẩn đoán, lượt phản biện họp và cảnh báo tức thời ở cả nền Sáng và Tối |
| **Màu chữ (`Ink`)** | `--ink-primary`, `--ink-secondary`, `--ink-muted`, `--ink-accent`, `--ink-on-accent` | Phân cấp đọc rõ ràng giữa tiêu đề, nội dung chính và siêu dữ liệu phụ |
| **Ngữ nghĩa trạng thái** | `--status-success-*`, `--status-info-*`, `--status-warn-*`, `--status-danger-*`, `--status-neutral-*` | Áp dụng đồng bộ `bg`, `fg`, `border`, `dot` cho badge, pill và chip |
| **Alias tác vụ vận hành** | `--status-running-*`, `--status-waiting-*`, `--status-blocked-*`, `--status-offline-*`, `--status-disabled-*` | Chuẩn hóa ngữ nghĩa vận hành tách khỏi tên màu vật lý |
| **Chữ viết & Số liệu** | `--font-sans`, `--font-mono`, `--text-display`, `--text-page`, `--text-section`, `--text-card`, `--text-body`, `--text-secondary`, `--text-caption`, `--text-mono` | Giữ đồng nhất thang chữ và kết hợp `.tabular-nums` cho số đếm |
| **Hình học & Phân lớp** | `--space-1`..`--space-8`, `--radius-sm/md/lg/pill`, `--shadow-sm/md/lg`, `--z-sticky` (`20`)..`--z-skip` (`200`) | Chống đè lớp giữa thanh topbar, popover tìm kiếm, drawer di động và modal xác nhận |
| **Làng 3D Pastel Chrome** | `--village-cream`, `--village-border`, `--village-ink`, `--village-fallback-bg`, `--village-cottage-card-bg` | Đồng bộ thanh trạng thái, dock 18 vật thể và bản đồ 2D dự phòng ở cả Sáng và Tối |

## 3. Thư viện Component và Hợp đồng Trình bày

Các thành phần tái sử dụng nằm trong `ui/src/components/` chỉ đảm nhiệm trình bày và phát sự kiện tới Store hoặc API backend, không chứa thuật toán điều phối nghiệp vụ lõi:

1. **`AppShell.jsx`:** Khung bố cục 2 cột trên desktop và ngăn kéo trượt trên thiết bị nhỏ, tích hợp `.skip-link`, nút chọn chủ đề màu `light`, `dark`, `contrast`, thanh `GlobalSearchBar`, `CommandPalette`, `NotificationBell` và trạng thái SSE thời gian thực.
2. **`LiveOpsStrip.jsx`:** Dải trạng thái cố định hiển thị breadcrumb vị trí hiện tại kèm 5 chỉ số sống gồm tác vụ đang chạy, chờ duyệt, sự cố, nhân sự hoạt động và số thứ tự Event Journal.
3. **`CommandPalette.jsx`:** Hộp lệnh nhanh mở bằng `Ctrl+K` hoặc `Cmd+K`, đóng bằng `Escape`, hỗ trợ nhảy trực tiếp sang màn hình, Task, Agent hoặc giao việc mới không cần nhớ đường dẫn hash.
4. **`AgentAvatar.jsx`:** Sinh monogram 2 ký tự xác định theo tên hoặc `agent_id` kết hợp chấm trạng thái vận hành gắn trên danh sách Agent, thẻ phòng ban và biên bản phòng họp.
5. **`ConfirmationDialog.jsx`:** Hộp thoại `role="alertdialog"` khóa thao tác phá hủy như `Purge` trong Vault, đóng an toàn bằng phím `Escape` hoặc nút Hủy bỏ trước khi phát yêu cầu qua Approval Gate.
6. **`StateBanner.jsx`:** Bộ khung thống nhất cho `LoadingState`, `EmptyState`, `ErrorState`, `StatusBadge` đa hình dạng chỉ báo và hàm `formatDateTime`.
7. **`GlobalSearchBar.jsx` & `NotificationBell.jsx`:** Thanh tra cứu toàn hệ thống tôn trọng phân quyền backend và ngăn thông báo tức thời kèm liên kết sâu tới từng Task hoặc Approval.

## 4. Quy chuẩn Đáp ứng Đa thiết bị (Responsive Grid & Breakpoints)

Quy tắc bố cục trong [ui/src/App.css](file:///C:/DoCho/AI-Village/ui/src/App.css) được kiểm chứng không phát sinh tràn ngang trên 7 khung hình thực tế gồm `1920x1080`, `1440x900`, `1366x768`, `1280x840`, `768x1024`, `390x844` và `360x780`:

- **Desktop (`>= 961px`):** Lưới 2 cột với sidebar cố định chiều rộng 248px bên trái và vùng nội dung linh hoạt `minmax(0, 1fr)` bên phải. Hai nút di động `.btn.mobile-menu-btn` và `.btn.mobile-close-btn` bị ẩn hoàn toàn bằng selector độ ưu tiên cao để tránh ghi đè bởi lớp `.btn`.
- **Tablet (`<= 960px`):** Lưới chuyển về 1 cột `minmax(0, 1fr)`, sidebar biến thành ngăn kéo cố định bên trái có lớp phủ tối `.mobile-drawer-backdrop` và đóng khi nhấn `Escape`. Các lưới 2 cột trang chủ, phòng chat, form 2 ô và sân khấu Làng 3D thu gọn thành 1 cột dọc.
- **Mobile (`<= 640px`):** Khoảng đệm lề thu gọn về `--space-3`, ô nhập tìm kiếm trên topbar `.search-form input` tự động giãn đủ dòng để không cắt chữ gợi ý, các dòng danh sách `.list-row` và `.metric-dl` xếp dọc kèm `overflow-wrap: anywhere` để mã hash SHA-256 hay ID dài không làm vỡ khung nhìn 360px.

## 5. Kiến trúc Đóng gói và Ranh giới Hiệu năng (Code-Splitting)

Cấu hình [ui/vite.config.js](file:///C:/DoCho/AI-Village/ui/vite.config.js) kết hợp [ui/src/App.jsx](file:///C:/DoCho/AI-Village/ui/src/App.jsx) tách biệt runtime Three.js nặng khỏi đường tải Mission Control 2D ban đầu:

- **Main 2D Bundle (`index-Dfhv2yy0.js`, `330.46 kB` / `96.43 kB` gzip) và `react-vendor-BpaniaUk.js` (`12.35 kB` / `4.34 kB` gzip):** Tải tức thì cho toàn bộ màn hình 2D mà không kéo mã Three.js.
- **Lazy 3D Chunks (`Village3DView-CerMYeg7.js` `105.45 kB` / `30.74 kB` gzip và `three-vendor-Bx9LrdOX.js` `604.18 kB` / `152.13 kB` gzip):** Chỉ nạp động khi người dùng mở `#/village`. Khi truy cập thẳng `#/village`, lệnh `loadVillage3D()` chạy ngay song song lúc khởi tạo React để loại bỏ độ trễ nối tầng.
- **Đồng bộ Trạng thái Dữ liệu:** Không sử dụng số liệu ước đoán giả tạo; giữ nguyên chuỗi `Không có dữ liệu từ Provider` khi Provider chưa cấp telemetry và tuyệt đối không hiển thị ký tự `%` ước tính trong `[data-component-id='mc.task_checklist']`.

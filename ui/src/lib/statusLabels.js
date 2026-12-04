/**
 * Centralized semantic status vocabulary, WCAG non-color cues,
 * and plain-Vietnamese Recognition-over-Recall explanations.
 */

export const TERMINAL_TASK_STATUSES = new Set([
  'COMPLETED',
  'FAILED',
  'CANCELLED',
  'TIMED_OUT',
]);

export function isTerminalTaskStatus(status) {
  return TERMINAL_TASK_STATUSES.has(String(status || '').toUpperCase());
}

const STATUS_META = {
  COMPLETED: { tone: 'success', glyph: '✓', labelVi: 'Hoàn thành', descVi: 'Tác vụ đã kết thúc và bàn giao đạt yêu cầu.' },
  SUCCEEDED: { tone: 'success', glyph: '✓', labelVi: 'Thành công', descVi: 'Phiên xử lý hoặc công cụ chạy thành công.' },
  VERIFIED_PASS: { tone: 'success', glyph: '✓', labelVi: 'QA Đạt', descVi: 'Kiểm định độc lập đã đối chiếu bằng chứng đạt chuẩn.' },
  VERIFIED_AVAILABLE: { tone: 'success', glyph: '●', labelVi: 'Sẵn sàng', descVi: 'Engine thật phản hồi và sẵn sàng nhận việc.' },
  APPROVED: { tone: 'success', glyph: '✓', labelVi: 'Đã duyệt', descVi: 'Người vận hành đã phê duyệt yêu cầu này.' },
  ACTIVE: { tone: 'success', glyph: '●', labelVi: 'Đang bật', descVi: 'Tài nguyên hoặc kỹ năng đang ở trạng thái kích hoạt.' },
  LIVE: { tone: 'success', glyph: '●', labelVi: 'Trực tuyến', descVi: 'Luồng sự kiện realtime SSE đang kết nối ổn định.' },
  DECIDED: { tone: 'success', glyph: '✓', labelVi: 'Đã quyết định', descVi: 'Master đã chốt quyết định xử lý xung đột.' },
  CLOSED: { tone: 'success', glyph: '✓', labelVi: 'Đã đóng', descVi: 'Phiên hoặc đầu việc đã được đóng sạch.' },
  VERIFIED_MEASURED: { tone: 'success', glyph: '●', labelVi: 'Đo thật từ Provider', descVi: 'Số liệu token được đo trực tiếp từ Engine chạy thật.' },

  RUNNING: { tone: 'info', glyph: '▶', labelVi: 'Đang chạy', descVi: 'Agent đang thực thi tác vụ hoặc bước kế hoạch.' },
  ASSIGNED: { tone: 'info', glyph: '→', labelVi: 'Đã giao việc', descVi: 'Master đã phân công bước cho nhân sự phụ trách.' },
  IN_PROGRESS: { tone: 'info', glyph: '▶', labelVi: 'Đang xử lý', descVi: 'Công việc đang được tiến hành.' },
  OPEN: { tone: 'info', glyph: '◎', labelVi: 'Đang mở', descVi: 'Cuộc họp hoặc cảnh báo đang mở cần theo dõi.' },
  IN_MEETING: { tone: 'info', glyph: '◎', labelVi: 'Đang họp', descVi: 'Nhân sự đang tham gia phiên họp đa Agent tại Gazebo.' },
  QUEUED: { tone: 'info', glyph: '◷', labelVi: 'Trong hàng đợi', descVi: 'Tác vụ đang xếp hàng chờ tới lượt thực thi.' },
  RECONNECTING: { tone: 'info', glyph: '↻', labelVi: 'Đang kết nối lại', descVi: 'Đang đồng bộ lại luồng sự kiện SSE từ snapshot.' },
  DETERMINISTIC_TEXT_DIFF: { tone: 'info', glyph: '≠', labelVi: 'So sánh văn bản', descVi: 'Đối chiếu khác biệt từng dòng có thể tái lập.' },

  WAITING_APPROVAL: { tone: 'warn', glyph: '!', labelVi: 'Chờ phê duyệt', descVi: 'Tác vụ tạm dừng để đợi người vận hành duyệt tại Approval Center.' },
  WAITING_INPUT: { tone: 'warn', glyph: '?', labelVi: 'Chờ bổ sung', descVi: 'Cần người dùng hoặc Master cung cấp thêm thông tin.' },
  PAUSED: { tone: 'warn', glyph: '❚❚', labelVi: 'Đang tạm dừng', descVi: 'Tác vụ đã tạm dừng theo lệnh can thiệp, có thể Tiếp tục.' },
  PENDING: { tone: 'warn', glyph: '◷', labelVi: 'Chờ xử lý', descVi: 'Đang chờ xử lý hoặc xác nhận.' },
  CONFIGURED_NOT_CHECKED: { tone: 'warn', glyph: '◌', labelVi: 'Chưa kiểm tra', descVi: 'Kết nối đã khai báo nhưng chưa kiểm tra sức khỏe live.' },
  DEGRADED: { tone: 'warn', glyph: '▲', labelVi: 'Suy giảm', descVi: 'Một phần dịch vụ đang suy giảm hiệu năng hoặc mất ổn định.' },
  UNVERIFIED: { tone: 'warn', glyph: '◌', labelVi: 'Chưa kiểm chứng QA', descVi: 'Sản phẩm đã tạo nhưng chưa qua bước xác minh QA.' },
  NEEDS_MASTER_DECISION: { tone: 'warn', glyph: '!', labelVi: 'Chờ Master phân xử', descVi: 'Có bất đồng chuyên môn cần Master ra quyết định cuối.' },
  OBJECTION: { tone: 'warn', glyph: '▲', labelVi: 'Phản biện QA', descVi: 'Nhân sự nêu phản đối có kèm bằng chứng kiểm chứng.' },
  SHARED_PROTECTED: { tone: 'warn', glyph: '⛨', labelVi: 'Tài sản dùng chung', descVi: 'Đang được Task khác tham chiếu nên khóa xóa vĩnh viễn.' },
  WARNING: { tone: 'warn', glyph: '▲', labelVi: 'Cảnh báo', descVi: 'Sự kiện cảnh báo cần kiểm tra sớm.' },

  FAILED: { tone: 'danger', glyph: '✕', labelVi: 'Thất bại', descVi: 'Thực thi gặp lỗi. Kiểm tra mã lỗi trong QA & Run Logs.' },
  BLOCKED: { tone: 'danger', glyph: '⛔', labelVi: 'Bị chặn', descVi: 'Tác vụ không thể chạy tiếp do thiếu điều kiện hoặc gặp lỗi.' },
  CANCELLED: { tone: 'danger', glyph: '■', labelVi: 'Đã hủy', descVi: 'Tác vụ đã bị dừng hủy bởi người vận hành hoặc chính sách.' },
  TIMED_OUT: { tone: 'danger', glyph: '⏱', labelVi: 'Quá hạn', descVi: 'Phiên chạy vượt quá thời gian cho phép.' },
  VERIFIED_FAIL: { tone: 'danger', glyph: '✕', labelVi: 'QA Không đạt', descVi: 'Bằng chứng kiểm chứng không thỏa tiêu chí nghiệm thu.' },
  REJECTED: { tone: 'danger', glyph: '✕', labelVi: 'Đã từ chối', descVi: 'Yêu cầu đã bị từ chối.' },
  DISCONNECTED: { tone: 'danger', glyph: '○', labelVi: 'Mất kết nối', descVi: 'Không thể kết nối tới Provider hoặc dịch vụ.' },
  UNAVAILABLE: { tone: 'danger', glyph: '○', labelVi: 'Không khả dụng', descVi: 'Thành phần hiện không khả dụng.' },
  OFFLINE: { tone: 'danger', glyph: '○', labelVi: 'Ngoại tuyến', descVi: 'Mất kết nối tới máy chủ Mission Control.' },
  TRASHED: { tone: 'danger', glyph: '🗑', labelVi: 'Trong thùng rác', descVi: 'Artifact đang nằm trong thùng rác tạm trước khi khôi phục hoặc xóa.' },
  DISABLED: { tone: 'danger', glyph: '○', labelVi: 'Đã tắt', descVi: 'Kết nối hiện đang bị vô hiệu hóa.' },
  ERROR: { tone: 'danger', glyph: '✕', labelVi: 'Lỗi', descVi: 'Sự cố nghiêm trọng cần truy vết nguyên nhân gốc.' },
  CRITICAL: { tone: 'danger', glyph: '✕', labelVi: 'Khẩn cấp', descVi: 'Sự cố mức khẩn cấp cần xử lý ngay.' },

  IDLE_NO_SESSION: { tone: 'neutral', glyph: '○', labelVi: 'Nhàn rỗi', descVi: 'Nhân sự sẵn sàng, hiện chưa mở phiên chạy.' },
  NO_ACTIVE_SESSION: { tone: 'neutral', glyph: '○', labelVi: 'Chưa mở phiên', descVi: 'Chưa có phiên runtime nào gắn với nhân sự này.' },
  UNAVAILABLE_FROM_PROVIDER: { tone: 'neutral', glyph: '◌', labelVi: 'Thiếu số đo từ Provider', descVi: 'Provider chưa cung cấp dữ liệu token hoặc chi phí.' },
};

export function getStatusMeta(status) {
  const key = String(status || 'UNKNOWN').toUpperCase();
  return (
    STATUS_META[key] || {
      tone: 'neutral',
      glyph: '•',
      labelVi: key,
      descVi: `Trạng thái hệ thống: ${key}`,
    }
  );
}

export function getStatusExplanation(status) {
  const meta = getStatusMeta(status);
  return `${meta.labelVi}: ${meta.descVi}`;
}

export function classifyTimelineSeverity(ev) {
  const evt = String(ev?.event_type || '').toLowerCase();
  const nextStatus = String(ev?.new_status || '').toUpperCase();
  if (
    /fail|error|crash|denied|timeout|timed_out|violation|conflict/.test(evt) ||
    ['FAILED', 'BLOCKED', 'TIMED_OUT', 'VERIFIED_FAIL'].includes(nextStatus)
  ) {
    return 'ERROR';
  }
  if (
    /warn|block|anomal|cancel|reject|pause|objection|approval|quota|interrupt/.test(evt) ||
    ['WAITING_APPROVAL', 'WAITING_INPUT', 'PAUSED', 'CANCELLED'].includes(nextStatus)
  ) {
    return 'WARNING';
  }
  return 'INFO';
}

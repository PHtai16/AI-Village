export function LoadingState({ label = 'Đang tải dữ liệu...' }) {
  return (
    <div className="state-box state-loading" role="status">
      {label}
    </div>
  );
}

export function EmptyState({ title = 'Chưa có dữ liệu', description = '' }) {
  return (
    <div className="state-box state-empty">
      <strong>{title}</strong>
      {description ? <p>{description}</p> : null}
    </div>
  );
}

export function ErrorState({ message = 'Đã xảy ra lỗi khi tải dữ liệu.', onRetry }) {
  return (
    <div className="state-box state-error" role="alert">
      <div>
        <strong>Lỗi hệ thống:</strong> {message}
      </div>
      {onRetry ? (
        <button type="button" className="btn btn-secondary btn-sm" onClick={onRetry}>
          Thử lại
        </button>
      ) : null}
    </div>
  );
}

export function UnavailableState({ message = 'Dịch vụ hiện không khả dụng.' }) {
  return <div className="state-box state-unavailable">{message}</div>;
}

export function StatusBadge({ status }) {
  const normalized = String(status || 'UNKNOWN').toUpperCase();
  let tone = 'neutral';
  if (['COMPLETED', 'SUCCEEDED', 'VERIFIED_PASS', 'VERIFIED_AVAILABLE', 'APPROVED', 'ACTIVE', 'LIVE', 'DECIDED', 'CLOSED'].includes(normalized)) {
    tone = 'success';
  } else if (['RUNNING', 'ASSIGNED', 'IN_PROGRESS', 'OPEN', 'RECONNECTING'].includes(normalized)) {
    tone = 'info';
  } else if (['WAITING_APPROVAL', 'WAITING_INPUT', 'PENDING', 'CONFIGURED_NOT_CHECKED', 'DEGRADED', 'UNVERIFIED'].includes(normalized)) {
    tone = 'warn';
  } else if (['FAILED', 'BLOCKED', 'CANCELLED', 'TIMED_OUT', 'VERIFIED_FAIL', 'REJECTED', 'DISCONNECTED', 'UNAVAILABLE', 'OFFLINE', 'TRASHED', 'DISABLED'].includes(normalized)) {
    tone = 'danger';
  }
  return <span className={`badge badge-${tone}`}>{normalized}</span>;
}

export function formatMetricOrUnavailable(value, suffix = '') {
  if (value === null || value === undefined) {
    return 'Không có dữ liệu từ Provider';
  }
  return `${value}${suffix}`;
}

export function formatCostUsdOrUnavailable(value) {
  if (value === null || value === undefined) {
    return 'Không có dữ liệu từ Provider';
  }
  return `$${Number(value).toFixed(6)}`;
}

export function formatDurationMs(ms) {
  if (ms === null || ms === undefined) return 'Chưa bắt đầu';
  if (ms < 1000) return `${ms} ms`;
  const sec = Math.floor(ms / 1000);
  const min = Math.floor(sec / 60);
  const remSec = sec % 60;
  if (min === 0) return `${sec}s`;
  return `${min}m ${remSec}s`;
}

export function formatDateTime(value) {
  if (!value) return '—';
  try {
    return new Date(value).toLocaleString('vi-VN');
  } catch {
    return String(value);
  }
}

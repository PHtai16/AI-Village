import { getStatusMeta } from '../lib/statusLabels.js';

export function LoadingState({ label = 'Đang tải dữ liệu...' }) {
  return (
    <div className="state-box state-loading" role="status" aria-live="polite">
      <div className="state-loading-inner">
        <div className="state-content">
          <span className="spinner-dot" aria-hidden="true" />
          <span>{label}</span>
        </div>
        <div className="skeleton-bars" aria-hidden="true">
          <span className="skeleton-bar" style={{ width: '78%' }} />
          <span className="skeleton-bar" style={{ width: '54%' }} />
        </div>
      </div>
    </div>
  );
}

export function EmptyState({ title = 'Chưa có dữ liệu', description = '', action = null }) {
  return (
    <div className="state-box state-empty">
      <div className="state-content">
        <strong>{title}</strong>
        {description ? <p className="muted-text" style={{ margin: '0.25rem 0 0' }}>{description}</p> : null}
      </div>
      {action ? <div className="state-action">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ message = 'Đã xảy ra lỗi khi tải dữ liệu.', onRetry }) {
  return (
    <div className="state-box state-error" role="alert">
      <div className="state-content">
        <span className="status-dot dot-danger" aria-hidden="true" />
        <div>
          <strong>Lỗi hệ thống:</strong> {message}
        </div>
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
  const meta = getStatusMeta(normalized);
  return (
    <span
      className={`badge badge-${meta.tone}`}
      title={`${meta.labelVi}: ${meta.descVi}`}
    >
      <span className={`badge-indicator indicator-${meta.tone}`} aria-hidden="true" />
      <span>{normalized}</span>
    </span>
  );
}

export function formatMetricOrUnavailable(value, suffix = '') {
  if (value === null || value === undefined) {
    return <span className="null-metric-badge">Không có dữ liệu từ Provider</span>;
  }
  return `${value}${suffix}`;
}

export function formatCostUsdOrUnavailable(value) {
  if (value === null || value === undefined) {
    return <span className="null-metric-badge">Không có dữ liệu từ Provider</span>;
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

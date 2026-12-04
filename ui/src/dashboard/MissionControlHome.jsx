import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import {
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
  formatCostUsdOrUnavailable,
  formatDateTime,
  formatMetricOrUnavailable,
} from '../components/StateBanner.jsx';

export function MissionControlHome() {
  const { overview, tasks, loading, error, refreshAll } = useMissionControl();

  if (loading && !overview) {
    return <LoadingState label="Đang tải tổng quan Mission Control..." />;
  }
  if (error && !overview) {
    return <ErrorState message={error} onRetry={refreshAll} />;
  }
  if (!overview) {
    return <EmptyState title="Chưa có dữ liệu tổng quan" />;
  }

  const resSnap = overview.resource_snapshot;

  return (
    <div className="mc-home" data-component-id="mc.operations_monitor">
      <div className="page-header">
        <div>
          <h1>Mission Control Home</h1>
          <p className="muted-text">
            Tổng hợp dữ liệu trực tiếp từ Master, Task Runtime, Event Journal, Resource Ledger và Vault.
          </p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-primary" onClick={() => navigateTo('#/chat')}>
            Giao việc mới cho Master
          </button>
          <button type="button" className="btn btn-secondary" onClick={refreshAll}>
            Làm mới
          </button>
        </div>
      </div>

      {/* Khu vực A: Overview KPIs */}
      <section className="kpi-grid" aria-label="Tổng quan vận hành">
        <button type="button" className="kpi-card" onClick={() => navigateTo('#/tasks')}>
          <span className="kpi-label">Đang chạy / Được giao</span>
          <strong className="kpi-value">{overview.active_tasks}</strong>
        </button>
        <button type="button" className="kpi-card" onClick={() => navigateTo('#/tasks')}>
          <span className="kpi-label">Đang chờ (Queued)</span>
          <strong className="kpi-value">{overview.queued_tasks}</strong>
        </button>
        <button type="button" className="kpi-card warn" onClick={() => navigateTo('#/approvals?tab=inbox')}>
          <span className="kpi-label">Cần xử lý (Inbox / Duyệt)</span>
          <strong className="kpi-value">{overview.action_inbox_count}</strong>
        </button>
        <button type="button" className="kpi-card danger" onClick={() => navigateTo('#/tasks')}>
          <span className="kpi-label">Bị chặn / Thất bại</span>
          <strong className="kpi-value">{overview.blocked_tasks + overview.failed_tasks}</strong>
        </button>
        <button type="button" className="kpi-card success" onClick={() => navigateTo('#/tasks')}>
          <span className="kpi-label">Hoàn thành</span>
          <strong className="kpi-value">{overview.completed_tasks}</strong>
        </button>
        <button type="button" className="kpi-card" onClick={() => navigateTo('#/agents')}>
          <span className="kpi-label">Agent đang chạy / Đăng ký</span>
          <strong className="kpi-value">
            {overview.active_agents_count} / {overview.registered_agents_count}
          </strong>
        </button>
      </section>

      <div className="home-two-col">
        {/* Khu vực D: Action Required */}
        <section className="panel" aria-label="Việc cần xử lý">
          <div className="panel-header">
            <h2>Action Required ({overview.action_inbox_count})</h2>
            <button type="button" className="btn-link" onClick={() => navigateTo('#/approvals?tab=inbox')}>
              Mở Action Inbox
            </button>
          </div>
          {overview.action_required_preview.length === 0 ? (
            <EmptyState title="Không có đầu việc chờ xử lý" />
          ) : (
            <ul className="compact-list">
              {overview.action_required_preview.map((item) => (
                <li key={item.item_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <StatusBadge status={item.severity} /> <strong>{item.title}</strong>
                    </div>
                    <div className="muted-text">{item.summary}</div>
                  </div>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => navigateTo(item.target_path)}>
                    Xử lý
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Khu vực C: Resource Snapshot */}
        <section className="panel" aria-label="Tóm tắt tài nguyên và chi phí">
          <div className="panel-header">
            <h2>Resource Snapshot</h2>
            <button type="button" className="btn-link" onClick={() => navigateTo('#/resources')}>
              Chi tiết Usage &amp; Kết nối
            </button>
          </div>
          <dl className="metric-dl">
            <div>
              <dt>Trạng thái đo lường</dt>
              <dd>
                <StatusBadge status={resSnap.telemetry_status} />
              </dd>
            </div>
            <div>
              <dt>Total Tokens</dt>
              <dd>{formatMetricOrUnavailable(resSnap.total_tokens)}</dd>
            </div>
            <div>
              <dt>Actual Cost (USD)</dt>
              <dd>{formatCostUsdOrUnavailable(resSnap.actual_cost_usd)}</dd>
            </div>
            <div>
              <dt>Estimated Cost (USD)</dt>
              <dd>{formatCostUsdOrUnavailable(resSnap.estimated_cost_usd)}</dd>
            </div>
            <div>
              <dt>Bản ghi sổ cái / Cảnh báo</dt>
              <dd>
                {resSnap.ledger_entry_count} bản ghi · {resSnap.alerts.length} cảnh báo mở
              </dd>
            </div>
          </dl>
        </section>
      </div>

      <div className="home-two-col">
        {/* Khu vực B: My Tasks */}
        <section className="panel" aria-label="Danh sách nhiệm vụ gần đây">
          <div className="panel-header">
            <h2>My Tasks ({overview.total_tasks})</h2>
            <button type="button" className="btn-link" onClick={() => navigateTo('#/tasks')}>
              Mở Task Dashboard
            </button>
          </div>
          {tasks.length === 0 ? (
            <EmptyState title="Chưa có nhiệm vụ nào" description="Hãy giao nhiệm vụ đầu tiên qua Chat với Master." />
          ) : (
            <ul className="compact-list">
              {tasks.slice(0, 8).map((t) => (
                <li key={t.task_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <StatusBadge status={t.status} /> <strong>{t.title}</strong>
                    </div>
                    <div className="muted-text">
                      {t.task_id} · Ưu tiên {t.priority}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => navigateTo(`#/tasks?task=${encodeURIComponent(t.task_id)}`)}
                  >
                    Chi tiết
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Khu vực E: Recent Deliveries */}
        <section className="panel" aria-label="Sản phẩm bàn giao gần đây">
          <div className="panel-header">
            <h2>Recent Deliveries ({overview.recent_deliveries.length})</h2>
            <button type="button" className="btn-link" onClick={() => navigateTo('#/vault')}>
              Mở Artifact Vault
            </button>
          </div>
          {overview.recent_deliveries.length === 0 ? (
            <EmptyState title="Chưa có artifact bàn giao" />
          ) : (
            <ul className="compact-list">
              {overview.recent_deliveries.map((art) => (
                <li key={art.artifact_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <StatusBadge status={art.verification_status} />{' '}
                      <strong>
                        {art.logical_key} (v{art.version})
                      </strong>
                    </div>
                    <div className="muted-text">
                      {art.relative_path} · Task {art.task_id}
                    </div>
                  </div>
                  <div className="row-actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => navigateTo(`#/vault?artifact=${encodeURIComponent(art.artifact_id)}`)}
                    >
                      Xem
                    </button>
                    <a
                      className="btn btn-secondary btn-sm"
                      href={`/api/v1/artifacts/${encodeURIComponent(art.artifact_id)}/download`}
                    >
                      Tải
                    </a>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Khu vực F: Activity Timeline */}
      <section className="panel" aria-label="Nhật ký hoạt động gần đây">
        <div className="panel-header">
          <h2>Activity Timeline</h2>
          <button type="button" className="btn-link" onClick={() => navigateTo('#/tasks?tab=journal')}>
            Xem toàn bộ nhật ký
          </button>
        </div>
        {overview.recent_timeline.length === 0 ? (
          <EmptyState title="Chưa có sự kiện nào trong nhật ký" />
        ) : (
          <ul className="timeline-list">
            {overview.recent_timeline.slice().reverse().map((ev) => (
              <li key={ev.event_id} className="timeline-item">
                <span className="seq-tag">#{ev.sequence_number}</span>
                <span className="mono">{ev.event_type}</span>
                <span className="timeline-summary">{ev.summary}</span>
                <span className="muted-text">{formatDateTime(ev.timestamp)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

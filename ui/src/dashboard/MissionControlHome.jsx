import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { classifyTimelineSeverity, getStatusExplanation } from '../lib/statusLabels.js';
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
  const { overview, tasks, actionInbox, loading, error, refreshAll } = useMissionControl();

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
  const incidentCount =
    (overview.blocked_tasks ?? 0) + (overview.open_failed_tasks ?? overview.failed_tasks ?? 0);
  const resolvedFailedCount = overview.resolved_failed_tasks ?? 0;
  const pendingCount = overview.action_inbox_count ?? actionInbox.length;
  const activeCount = overview.active_tasks ?? 0;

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

      {/* Vercel/Linear Attention Banner: Visibility of System Status + Immediate Triage */}
      {incidentCount > 0 || pendingCount > 0 || activeCount > 0 ? (
        <section
          className={
            incidentCount > 0
              ? 'attention-banner tone-danger'
              : pendingCount > 0
              ? 'attention-banner tone-warn'
              : 'attention-banner tone-info'
          }
          data-component-id="mc.attention_banner"
          aria-label="Tóm tắt tình trạng cần chú ý"
        >
          <div className="attention-copy">
            <strong>
              {incidentCount > 0
                ? `Phát hiện ${incidentCount} tác vụ đang bị chặn hoặc thất bại`
                : pendingCount > 0
                ? `Có ${pendingCount} đầu việc đang chờ người vận hành quyết định`
                : `Hệ thống đang thực thi ${activeCount} tác vụ`}
            </strong>
            <span className="muted-text">
              Đang chạy: {activeCount} · Chờ duyệt/Inbox: {pendingCount} · Sự cố: {incidentCount}
            </span>
          </div>
          <div className="row-actions">
            {incidentCount > 0 ? (
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => navigateTo('#/tasks?status=ISSUE')}
              >
                Truy vết sự cố ngay
              </button>
            ) : null}
            {pendingCount > 0 ? (
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => navigateTo('#/approvals?tab=inbox')}
              >
                Xử lý Action Inbox ({pendingCount})
              </button>
            ) : null}
            {activeCount > 0 ? (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => navigateTo('#/tasks?status=RUNNING')}
              >
                Theo dõi đang chạy
              </button>
            ) : null}
          </div>
        </section>
      ) : null}

      {/* Khu vực A: Overview KPIs */}
      <section className="kpi-grid" aria-label="Tổng quan vận hành">
        <button type="button" className="kpi-card" onClick={() => navigateTo('#/tasks?status=RUNNING')}>
          <span className="kpi-label">Đang chạy / Được giao</span>
          <strong className="kpi-value tabular-nums">{overview.active_tasks}</strong>
        </button>
        <button type="button" className="kpi-card" onClick={() => navigateTo('#/tasks')}>
          <span className="kpi-label">Đang chờ (Queued)</span>
          <strong className="kpi-value tabular-nums">{overview.queued_tasks}</strong>
        </button>
        <button type="button" className="kpi-card warn" onClick={() => navigateTo('#/approvals?tab=inbox')}>
          <span className="kpi-label">Cần xử lý (Inbox / Duyệt)</span>
          <strong className="kpi-value tabular-nums">{overview.action_inbox_count}</strong>
        </button>
        <button type="button" className="kpi-card danger" onClick={() => navigateTo('#/tasks?status=ISSUE')}>
          <span className="kpi-label">Bị chặn / Thất bại</span>
          <strong className="kpi-value tabular-nums">{incidentCount}</strong>
          {resolvedFailedCount > 0 ? (
            <span className="muted-text" style={{ fontSize: '0.72rem' }}>
              {resolvedFailedCount} lịch sử đã xử lý
            </span>
          ) : null}
        </button>
        <button type="button" className="kpi-card success" onClick={() => navigateTo('#/tasks?status=COMPLETED')}>
          <span className="kpi-label">Hoàn thành</span>
          <strong className="kpi-value tabular-nums">{overview.completed_tasks}</strong>
        </button>
        <button type="button" className="kpi-card" onClick={() => navigateTo('#/agents')}>
          <span className="kpi-label">Agent đang chạy / Đăng ký</span>
          <strong className="kpi-value tabular-nums">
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
              <dd className="tabular-nums">{formatMetricOrUnavailable(resSnap.total_tokens)}</dd>
            </div>
            <div>
              <dt>Actual Cost (USD)</dt>
              <dd className="tabular-nums">{formatCostUsdOrUnavailable(resSnap.actual_cost_usd)}</dd>
            </div>
            <div>
              <dt>Estimated Cost (USD)</dt>
              <dd className="tabular-nums">{formatCostUsdOrUnavailable(resSnap.estimated_cost_usd)}</dd>
            </div>
            <div>
              <dt>Bản ghi sổ cái / Cảnh báo</dt>
              <dd className="tabular-nums">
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
            <EmptyState
              title="Chưa có nhiệm vụ nào"
              description="Hãy giao nhiệm vụ đầu tiên qua Chat với Master."
              action={
                <button type="button" className="btn btn-primary btn-sm" onClick={() => navigateTo('#/chat')}>
                  Giao việc ngay
                </button>
              }
            />
          ) : (
            <ul className="compact-list">
              {[...tasks]
                .sort(
                  (a, b) =>
                    (Date.parse(b.updated_at || b.created_at || '') || 0) -
                    (Date.parse(a.updated_at || a.created_at || '') || 0)
                )
                .slice(0, 8)
                .map((t) => (
                  <li key={t.task_id} className="list-row">
                    <div>
                      <div className="row-title">
                        <StatusBadge status={t.status} />
                        {t.status === 'FAILED' && t.incident_resolved ? (
                          <span className="muted-text" style={{ fontSize: '0.78rem' }}>
                            Đã xử lý
                          </span>
                        ) : null}{' '}
                        <strong>{t.title}</strong>
                      </div>
                      <div className="muted-text" title={getStatusExplanation(t.status)}>
                        <span className="mono">{t.task_id}</span> · Ưu tiên {t.priority} · {getStatusExplanation(t.status)}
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
                      {art.relative_path} · Task <span className="mono">{art.task_id}</span>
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
            {overview.recent_timeline.slice().reverse().map((ev) => {
              const sev = classifyTimelineSeverity(ev);
              const sevClass =
                sev === 'ERROR' || sev === 'CRITICAL'
                  ? 'timeline-severity-danger'
                  : sev === 'WARNING'
                  ? 'timeline-severity-warn'
                  : '';
              return (
                <li key={ev.event_id} className={`timeline-item ${sevClass}`}>
                  <span className="seq-tag tabular-nums">#{ev.sequence_number}</span>
                  <span className="mono">{ev.event_type}</span>
                  <span className="timeline-summary">{ev.summary}</span>
                  <span className="muted-text tabular-nums">{formatDateTime(ev.timestamp)}</span>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}

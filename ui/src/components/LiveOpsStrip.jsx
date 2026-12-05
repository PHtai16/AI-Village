import { useMissionControl } from '../lib/missionControlStore.jsx';
import { getRouteMeta, navigateTo } from '../lib/routes.js';

/**
 * Vercel-inspired persistent status & telemetry strip for immediate
 * Visibility of System Status across every Mission Control route.
 */
export function LiveOpsStrip({ activeRoute }) {
  const { overview, agents, actionInbox, connectionState, lastSequence } = useMissionControl();
  const routeMeta = getRouteMeta(activeRoute);

  const runningCount = overview?.active_tasks ?? 0;
  const incidentCount =
    (overview?.blocked_tasks ?? 0) + (overview?.open_failed_tasks ?? overview?.failed_tasks ?? 0);
  const approvalCount = overview?.action_inbox_count ?? actionInbox.length;
  const activeAgents = overview?.active_agents_count ?? 0;
  const totalAgents = overview?.registered_agents_count ?? agents.length;

  const streamTone =
    connectionState === 'LIVE' ? 'success' : connectionState === 'OFFLINE' ? 'danger' : 'warn';

  return (
    <div className="live-ops-strip" role="region" aria-label="Thanh giám sát trạng thái thời gian thực">
      <div className="ops-strip-left">
        <span className="ops-breadcrumb" title={routeMeta.description}>
          <span className="ops-bc-root">Mission Control</span>
          <span aria-hidden="true">/</span>
          <strong>{routeMeta.label}</strong>
        </span>
      </div>

      <div className="ops-strip-pills">
        <button
          type="button"
          className={runningCount > 0 ? 'ops-pill tone-info' : 'ops-pill tone-neutral'}
          onClick={() => navigateTo('#/tasks?status=RUNNING')}
          title="Xem các nhiệm vụ đang chạy"
        >
          <span className={`status-dot dot-${runningCount > 0 ? 'info' : 'neutral'}`} aria-hidden="true" />
          <span>Đang chạy:</span>
          <strong className="tabular-nums">{runningCount}</strong>
        </button>

        <button
          type="button"
          className={approvalCount > 0 ? 'ops-pill tone-warn' : 'ops-pill tone-neutral'}
          onClick={() => navigateTo('#/approvals?tab=inbox')}
          title="Xem đầu việc cần người vận hành quyết định"
        >
          <span className={`status-dot dot-${approvalCount > 0 ? 'warn' : 'neutral'}`} aria-hidden="true" />
          <span>Cần duyệt:</span>
          <strong className="tabular-nums">{approvalCount}</strong>
        </button>

        <button
          type="button"
          className={incidentCount > 0 ? 'ops-pill tone-danger' : 'ops-pill tone-neutral'}
          onClick={() => navigateTo('#/tasks?status=ISSUE')}
          title="Lọc nhanh các nhiệm vụ bị chặn hoặc thất bại"
        >
          <span className={`status-dot dot-${incidentCount > 0 ? 'danger' : 'neutral'}`} aria-hidden="true" />
          <span>Sự cố:</span>
          <strong className="tabular-nums">{incidentCount}</strong>
        </button>

        <button
          type="button"
          className="ops-pill tone-neutral"
          onClick={() => navigateTo('#/agents')}
          title="Mở danh sách nhân sự và phiên Runtime"
        >
          <span className={`status-dot dot-${activeAgents > 0 ? 'success' : 'neutral'}`} aria-hidden="true" />
          <span>Agent:</span>
          <strong className="tabular-nums">
            {activeAgents}/{totalAgents}
          </strong>
        </button>

        <span
          className={`ops-stream-chip tone-${streamTone}`}
          title={`Kết nối SSE: ${connectionState}, Journal #${lastSequence}`}
        >
          <span className={`status-dot dot-${streamTone}`} aria-hidden="true" />
          <span>{connectionState}</span>
          <span className="mono tabular-nums">#{lastSequence}</span>
        </span>
      </div>
    </div>
  );
}

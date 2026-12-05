import { useEffect, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { EmptyState, ErrorState, StatusBadge, formatDateTime } from '../components/StateBanner.jsx';

const QUICK_RATIONALES = [
  'Đã rà soát phạm vi và bằng chứng hợp lệ',
  'Từ chối do cần bổ sung xác minh an toàn trước khi chạy',
];

export function ApprovalCenterView({ routeParams }) {
  const { actionInbox, approvals, notifications, decideApproval, ackNotification, refreshAll } = useMissionControl();
  const [activeTab, setActiveTab] = useState(routeParams.get('tab') || 'inbox');
  const [reasonByApproval, setReasonByApproval] = useState({});
  const [feedback, setFeedback] = useState(null);
  const [error, setError] = useState(null);
  const [ackAllBusy, setAckAllBusy] = useState(false);

  const unreadNotifications = notifications.filter((n) => !n.read);

  async function handleAckAllNotifications() {
    if (unreadNotifications.length === 0 || ackAllBusy) return;
    setError(null);
    setFeedback(null);
    setAckAllBusy(true);
    try {
      await Promise.all(unreadNotifications.map((n) => apiClient.ackNotification(n.notification_id)));
      await refreshAll();
      setFeedback(`Đã đánh dấu đã đọc ${unreadNotifications.length} thông báo.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setAckAllBusy(false);
    }
  }

  useEffect(() => {
    const tab = routeParams.get('tab');
    if (tab) setActiveTab(tab);
  }, [routeParams]);

  async function handleDecision(approvalId, decision) {
    setError(null);
    setFeedback(null);
    const entered = (reasonByApproval[approvalId] || '').trim();
    if (decision === 'REJECTED' && !entered) {
      setError('Vui lòng nhập hoặc chọn lý do từ chối trước khi xác nhận.');
      return;
    }
    const reason = entered || 'Đã rà soát và quyết định bởi người vận hành';
    try {
      await decideApproval(approvalId, decision, reason);
      setFeedback(`Đã ghi nhận quyết định ${decision} cho ${approvalId}.`);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="approvals-view">
      <div className="page-header">
        <div>
          <h1>Approval Center &amp; Action Inbox</h1>
          <p className="muted-text">
            Tách biệt hoàn toàn hộp thư đầu việc bắt buộc quyết định (Action Inbox / Approvals) khỏi thông báo chỉ đọc.
          </p>
        </div>
        <button type="button" className="btn btn-secondary btn-sm" onClick={refreshAll}>
          Làm mới
        </button>
      </div>

      {error ? <ErrorState message={error} /> : null}
      {feedback ? <div className="state-box state-info">{feedback}</div> : null}

      <div className="tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'inbox'}
          className={activeTab === 'inbox' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('inbox')}
        >
          Action Inbox ({actionInbox.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'approvals'}
          className={activeTab === 'approvals' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('approvals')}
        >
          Approval Center ({approvals.filter((a) => a.status === 'PENDING').length} chờ)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'notifications'}
          className={activeTab === 'notifications' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('notifications')}
        >
          Notifications ({notifications.length})
        </button>
      </div>

      {activeTab === 'inbox' ? (
        <section className="panel" data-component-id="mc.action_inbox">
          <h2>Action Inbox — Đầu việc bắt buộc phản hồi</h2>
          {actionInbox.length === 0 ? (
            <EmptyState title="Không có yêu cầu nào đang chờ quyết định" />
          ) : (
            <ul className="compact-list">
              {actionInbox.map((item) => {
                const sev = String(item.severity || '').toUpperCase();
                const riskClass =
                  sev === 'HIGH' || sev === 'CRITICAL'
                    ? 'list-row inbox-row-high'
                    : sev === 'MEDIUM'
                    ? 'list-row inbox-row-medium'
                    : 'list-row inbox-row-low';
                const matchedApproval =
                  item.kind === 'APPROVAL'
                    ? approvals.find(
                        (a) =>
                          a.status === 'PENDING' &&
                          (String(item.item_id || '').includes(a.approval_id) ||
                            a.approval_id === item.reference_id ||
                            a.target_resource === item.target_resource)
                      ) || approvals.find((a) => a.status === 'PENDING')
                    : null;
                return (
                  <li key={item.item_id} className={riskClass}>
                    <div>
                      <div className="row-title">
                        <StatusBadge status={item.severity} />
                        <StatusBadge status={item.kind} />
                        <strong>{item.title}</strong>
                      </div>
                      <div className="muted-text">{item.summary}</div>
                      <div className="muted-text tabular-nums">
                        Hành động yêu cầu: <code>{item.required_action}</code> · {formatDateTime(item.created_at)}
                      </div>
                    </div>
                    <div className="row-actions">
                      {matchedApproval ? (
                        <>
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => handleDecision(matchedApproval.approval_id, 'APPROVED')}
                          >
                            Phê duyệt nhanh
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            onClick={() => {
                              setReasonByApproval((prev) => ({
                                ...prev,
                                [matchedApproval.approval_id]:
                                  prev[matchedApproval.approval_id] || QUICK_RATIONALES[1],
                              }));
                              handleDecision(matchedApproval.approval_id, 'REJECTED');
                            }}
                          >
                            Từ chối
                          </button>
                        </>
                      ) : null}
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() =>
                          item.kind === 'APPROVAL' ? setActiveTab('approvals') : navigateTo(item.target_path)
                        }
                      >
                        Xử lý ngay
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      ) : null}

      {activeTab === 'approvals' ? (
        <section className="panel" data-component-id="mc.action_inbox">
          <h2>Hàng đợi &amp; Lịch sử Phê duyệt</h2>
          {approvals.length === 0 ? (
            <EmptyState title="Chưa có yêu cầu phê duyệt nào" />
          ) : (
            <div className="stack-gap">
              {approvals.map((apr) => (
                <div
                  key={apr.approval_id}
                  className={apr.status === 'PENDING' ? 'approval-card approval-pending' : 'approval-card'}
                >
                  <div className="panel-header">
                    <div className="row-title">
                      <StatusBadge status={apr.status} />
                      <strong>{apr.action}</strong>
                      <code>{apr.approval_id}</code>
                    </div>
                    <span className="muted-text tabular-nums">{formatDateTime(apr.requested_at)}</span>
                  </div>
                  <div className="approval-meta-grid">
                    <div>
                      <span className="muted-text">Tài nguyên mục tiêu: </span>
                      <code>{apr.target_resource}</code>
                    </div>
                    <div>
                      <span className="muted-text">Người yêu cầu: </span>
                      <strong>{apr.requester_id}</strong>
                    </div>
                  </div>
                  <div className="risk-box">
                    <strong>Đánh giá rủi ro:</strong> {apr.risk_summary}
                  </div>
                  {apr.status === 'PENDING' ? (
                    <div className="stack-gap" style={{ marginTop: '0.5rem' }}>
                      <div className="filter-chips" aria-label="Mẫu lý do nhanh">
                        {QUICK_RATIONALES.map((tpl) => (
                          <button
                            key={tpl}
                            type="button"
                            className="filter-chip"
                            onClick={() =>
                              setReasonByApproval((prev) => ({ ...prev, [apr.approval_id]: tpl }))
                            }
                          >
                            + {tpl}
                          </button>
                        ))}
                      </div>
                      <div className="approval-actions">
                        <input
                          type="text"
                          aria-label={`Lý do quyết định ${apr.approval_id}`}
                          placeholder="Nhập lý do phê duyệt hoặc từ chối..."
                          value={reasonByApproval[apr.approval_id] || ''}
                          onChange={(e) =>
                            setReasonByApproval((prev) => ({ ...prev, [apr.approval_id]: e.target.value }))
                          }
                        />
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => handleDecision(apr.approval_id, 'APPROVED')}
                        >
                          Phê duyệt
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          onClick={() => handleDecision(apr.approval_id, 'REJECTED')}
                        >
                          Từ chối
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="muted-text tabular-nums" style={{ marginTop: '0.45rem' }}>
                      Quyết định bởi <strong>{apr.decided_by || 'hệ thống'}</strong> lúc {formatDateTime(apr.decided_at)}:{' '}
                      {apr.decision_reason || '—'}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      ) : null}

      {activeTab === 'notifications' ? (
        <section className="panel" data-component-id="mc.notifications">
          <div className="panel-header">
            <h2>Thông báo hệ thống (Read-only Events)</h2>
            {unreadNotifications.length > 0 ? (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={ackAllBusy}
                onClick={handleAckAllNotifications}
              >
                {ackAllBusy ? 'Đang xử lý...' : `Đánh dấu tất cả đã đọc (${unreadNotifications.length})`}
              </button>
            ) : null}
          </div>
          {notifications.length === 0 ? (
            <EmptyState title="Không có thông báo" />
          ) : (
            <ul className="compact-list">
              {notifications.map((n) => (
                <li key={n.notification_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <StatusBadge status={n.severity} /> <strong>{n.notification_type}</strong>
                      {n.read ? <span className="muted-text">(Đã đọc)</span> : <span className="badge badge-info">Chưa đọc</span>}
                    </div>
                    <div className="muted-text tabular-nums">
                      Task: {n.task_id || '—'} · {formatDateTime(n.created_at)}
                    </div>
                  </div>
                  <div className="row-actions">
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => navigateTo(n.target_path)}>
                      Mở đối tượng
                    </button>
                    {!n.read ? (
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => ackNotification(n.notification_id)}>
                        Đã đọc
                      </button>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}
    </div>
  );
}

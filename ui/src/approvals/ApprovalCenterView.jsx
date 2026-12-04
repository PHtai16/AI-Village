import { useEffect, useState } from 'react';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { EmptyState, ErrorState, StatusBadge, formatDateTime } from '../components/StateBanner.jsx';

export function ApprovalCenterView({ routeParams }) {
  const { actionInbox, approvals, notifications, decideApproval, ackNotification, refreshAll } = useMissionControl();
  const [activeTab, setActiveTab] = useState(routeParams.get('tab') || 'inbox');
  const [reasonByApproval, setReasonByApproval] = useState({});
  const [feedback, setFeedback] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const tab = routeParams.get('tab');
    if (tab) setActiveTab(tab);
  }, [routeParams]);

  async function handleDecision(approvalId, decision) {
    setError(null);
    setFeedback(null);
    const reason = (reasonByApproval[approvalId] || 'Đã rà soát và quyết định bởi người vận hành').trim();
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
          Approval Center ({approvals.length})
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
          <h2>Đầu việc cần người vận hành quyết định</h2>
          {actionInbox.length === 0 ? (
            <EmptyState title="Không có đầu việc chờ xử lý" />
          ) : (
            <ul className="compact-list">
              {actionInbox.map((item) => (
                <li key={item.item_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <StatusBadge status={item.kind} /> <StatusBadge status={item.severity} />{' '}
                      <strong>{item.title}</strong>
                    </div>
                    <div className="muted-text">{item.summary}</div>
                    <div className="muted-text">
                      Hành động yêu cầu: <code>{item.required_action}</code> · {formatDateTime(item.created_at)}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() =>
                      item.kind === 'APPROVAL' ? setActiveTab('approvals') : navigateTo(item.target_path)
                    }
                  >
                    Xử lý ngay
                  </button>
                </li>
              ))}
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
                <div key={apr.approval_id} className="approval-card">
                  <div className="panel-header">
                    <div className="row-title">
                      <StatusBadge status={apr.status} />
                      <strong>{apr.action}</strong>
                      <code>{apr.approval_id}</code>
                    </div>
                    <span className="muted-text">{formatDateTime(apr.requested_at)}</span>
                  </div>
                  <div>Tài nguyên mục tiêu: <code>{apr.target_resource}</code> · Người yêu cầu: {apr.requester_id}</div>
                  <div className="risk-box">Tóm tắt rủi ro: {apr.risk_summary}</div>
                  {apr.status === 'PENDING' ? (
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
                  ) : (
                    <div className="muted-text">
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
          <h2>Trung tâm Thông báo (Chỉ đọc)</h2>
          {notifications.length === 0 ? (
            <EmptyState title="Chưa có thông báo nào" />
          ) : (
            <ul className="compact-list">
              {notifications.map((n) => (
                <li key={n.notification_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <StatusBadge status={n.severity} /> <strong>{n.notification_type}</strong>{' '}
                      <StatusBadge status={n.read ? 'READ' : 'UNREAD'} />
                    </div>
                    <div className="muted-text">
                      {n.notification_id} · {formatDateTime(n.created_at)}
                    </div>
                  </div>
                  <div className="row-actions">
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => navigateTo(n.target_path)}>
                      Mở đối tượng
                    </button>
                    {!n.read ? (
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => ackNotification(n.notification_id)}
                      >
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

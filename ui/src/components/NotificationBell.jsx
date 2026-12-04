import { useState } from 'react';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { formatDateTime, StatusBadge } from './StateBanner.jsx';

export function NotificationBell() {
  const { notifications, ackNotification } = useMissionControl();
  const [open, setOpen] = useState(false);

  const unreadCount = notifications.filter((n) => !n.read).length;

  return (
    <div className="notif-wrapper" data-component-id="mc.notifications">
      <button
        type="button"
        className="btn btn-secondary btn-sm notif-trigger"
        aria-label="Thông báo hệ thống"
        onClick={() => setOpen((prev) => !prev)}
      >
        Thông báo {unreadCount > 0 ? <span className="count-pill">{unreadCount}</span> : null}
      </button>
      {open ? (
        <div className="notif-drawer" role="region" aria-label="Danh sách thông báo">
          <div className="notif-header">
            <strong>Thông báo ({notifications.length})</strong>
            <button
              type="button"
              className="btn-link"
              onClick={() => {
                setOpen(false);
                navigateTo('#/approvals?tab=notifications');
              }}
            >
              Xem tất cả
            </button>
          </div>
          {notifications.length === 0 ? (
            <p className="muted-text">Không có thông báo mới.</p>
          ) : (
            <ul className="notif-list">
              {notifications.slice(0, 8).map((n) => (
                <li key={n.notification_id} className={n.read ? 'notif-item read' : 'notif-item unread'}>
                  <div className="notif-meta">
                    <StatusBadge status={n.severity} />
                    <span className="muted-text">{formatDateTime(n.created_at)}</span>
                  </div>
                  <div className="notif-title">{n.notification_type}</div>
                  <div className="notif-actions">
                    <button
                      type="button"
                      className="btn-link"
                      onClick={() => {
                        setOpen(false);
                        navigateTo(n.target_path);
                      }}
                    >
                      Mở đối tượng
                    </button>
                    {!n.read ? (
                      <button type="button" className="btn-link" onClick={() => ackNotification(n.notification_id)}>
                        Đánh dấu đã đọc
                      </button>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}

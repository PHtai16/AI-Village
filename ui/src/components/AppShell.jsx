import { useState } from 'react';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { NAV_ROUTES, navigateTo } from '../lib/routes.js';
import { GlobalSearchBar } from './GlobalSearchBar.jsx';
import { NotificationBell } from './NotificationBell.jsx';
import { StatusBadge } from './StateBanner.jsx';

export function AppShell({ activeRoute, children }) {
  const { connectionState, lastSequence, actionInbox, overview } = useMissionControl();
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="mc-layout">
      <aside className={menuOpen ? 'mc-sidebar open' : 'mc-sidebar'} aria-label="Điều hướng chính">
        <div className="mc-brand">
          <div className="brand-title">AI Village</div>
          <div className="brand-sub">Mission Control 2D</div>
        </div>

        <nav className="mc-nav">
          {NAV_ROUTES.map((item) => {
            const isActive = activeRoute === item.id;
            const badgeCount =
              item.id === 'approvals'
                ? actionInbox.length
                : item.id === 'tasks'
                ? overview?.active_tasks || 0
                : 0;
            return (
              <button
                key={item.id}
                type="button"
                className={isActive ? 'nav-item active' : 'nav-item'}
                onClick={() => {
                  setMenuOpen(false);
                  navigateTo(item.path);
                }}
              >
                <span>{item.label}</span>
                {badgeCount > 0 ? <span className="count-pill">{badgeCount}</span> : null}
              </button>
            );
          })}
        </nav>

        <div className="mc-sidebar-footer">
          <div className="stream-status">
            <span>Realtime SSE:</span>
            <StatusBadge status={connectionState} />
          </div>
          <div className="muted-text">Journal seq #{lastSequence}</div>
        </div>
      </aside>

      <div className="mc-main-wrap">
        <header className="mc-topbar">
          <button
            type="button"
            className="btn btn-secondary btn-sm mobile-menu-btn"
            aria-label="Mở menu điều hướng"
            onClick={() => setMenuOpen((prev) => !prev)}
          >
            Menu
          </button>
          <GlobalSearchBar />
          <div className="topbar-actions">
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => navigateTo(activeRoute === 'village' ? '#/home' : '#/village')}
            >
              {activeRoute === 'village' ? 'Về 2D Mission Control' : 'Mở Làng 3D'}
            </button>
            <NotificationBell />
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => navigateTo('#/resources?tab=settings')}
            >
              Cài đặt
            </button>
          </div>
        </header>

        {connectionState === 'OFFLINE' ? (
          <div className="offline-banner" role="alert">
            Mất kết nối luồng sự kiện realtime SSE. Dữ liệu sẽ tự đồng bộ lại từ snapshot khi kết nối phục hồi.
          </div>
        ) : null}

        <main className="mc-content">{children}</main>
      </div>
    </div>
  );
}

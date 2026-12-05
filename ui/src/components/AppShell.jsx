import { useEffect, useRef, useState } from 'react';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { NAV_GROUPS, NAV_ROUTES, navigateTo } from '../lib/routes.js';
import { CommandPalette } from './CommandPalette.jsx';
import { GlobalSearchBar } from './GlobalSearchBar.jsx';
import { LiveOpsStrip } from './LiveOpsStrip.jsx';
import { NotificationBell } from './NotificationBell.jsx';
import { StatusBadge } from './StateBanner.jsx';
import { VillagePipMinimap } from './VillagePipMinimap.jsx';

export function AppShell({ activeRoute, children }) {
  const { connectionState, lastSequence, actionInbox, overview, uiTheme, setUiTheme } = useMissionControl();
  const [menuOpen, setMenuOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [toastInfo, setToastInfo] = useState(null);
  const prevCountsRef = useRef(null);
  const isFullBleed = activeRoute === 'village';

  const incidentCount = (overview?.blocked_tasks ?? 0) + (overview?.failed_tasks ?? 0);

  useEffect(() => {
    if (!overview) return;
    const completed = overview.completed_tasks ?? 0;
    const pendingApr = overview.pending_approvals_count ?? 0;
    const prev = prevCountsRef.current;
    prevCountsRef.current = { completed, pendingApr };
    if (!prev) return;
    if (pendingApr > prev.pendingApr) {
      setToastInfo({
        text: `🔔 Có ${pendingApr} yêu cầu cần phê duyệt mới`,
        targetPath: '#/approvals?tab=approvals',
      });
    } else if (completed > prev.completed) {
      setToastInfo({
        text: '✨ Nhiệm vụ vừa hoàn thành trong AI Village',
        targetPath: '#/tasks?tab=checklist',
      });
    }
  }, [overview?.completed_tasks, overview?.pending_approvals_count]);

  useEffect(() => {
    if (!toastInfo) return undefined;
    const timer = setTimeout(() => setToastInfo(null), 5500);
    return () => clearTimeout(timer);
  }, [toastInfo]);

  useEffect(() => {
    function onGlobalKeyDown(e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      } else if (e.key === 'Escape' && menuOpen) {
        setMenuOpen(false);
      }
    }
    window.addEventListener('keydown', onGlobalKeyDown);
    return () => window.removeEventListener('keydown', onGlobalKeyDown);
  }, [menuOpen]);

  if (isFullBleed) {
    return (
      <div className="mc-layout mc-layout-fullbleed">
        <a href="#main-content" className="skip-link">
          Bỏ qua đến nội dung chính
        </a>

        {connectionState === 'OFFLINE' ? (
          <div className="offline-banner offline-banner-floating" role="alert">
            Mất kết nối luồng sự kiện realtime SSE. Dữ liệu sẽ tự đồng bộ lại từ snapshot khi kết nối phục hồi.
          </div>
        ) : null}

        <main id="main-content" className="mc-content mc-content-fullbleed" tabIndex={-1}>
          {children}
        </main>

        <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
      </div>
    );
  }

  return (
    <div className="mc-layout">
      <a href="#main-content" className="skip-link">
        Bỏ qua đến nội dung chính
      </a>

      {menuOpen ? (
        <div
          className="mobile-drawer-backdrop"
          aria-hidden="true"
          onClick={() => setMenuOpen(false)}
        />
      ) : null}

      <aside
        className={menuOpen ? 'mc-sidebar open' : 'mc-sidebar'}
        aria-label="Điều hướng chính"
      >
        <div className="mc-brand">
          <div className="mc-brand-head">
            <div>
              <div className="brand-title">AI Village</div>
              <div className="brand-sub">Trung tâm Điều hành Multi-Agent</div>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm mobile-close-btn"
              aria-label="Đóng menu điều hướng"
              onClick={() => setMenuOpen(false)}
            >
              ×
            </button>
          </div>
        </div>

        <nav className="mc-nav">
          {NAV_GROUPS.map((group) => {
            const groupItems = NAV_ROUTES.filter((r) => r.group === group.id);
            if (!groupItems.length) return null;
            return (
              <div key={group.id} className="nav-group">
                <div className="nav-group-label">{group.label}</div>
                {groupItems.map((item) => {
                  const isActive = activeRoute === item.id;
                  const badgeCount =
                    item.id === 'approvals'
                      ? actionInbox.length
                      : item.id === 'tasks'
                      ? (overview?.active_tasks || 0) + incidentCount
                      : 0;
                  const pillTone =
                    item.id === 'approvals' && actionInbox.length > 0
                      ? 'pill-warn'
                      : item.id === 'tasks' && incidentCount > 0
                      ? 'pill-danger'
                      : '';
                  return (
                    <button
                      key={item.id}
                      type="button"
                      aria-current={isActive ? 'page' : undefined}
                      title={item.description}
                      className={isActive ? 'nav-item active' : 'nav-item'}
                      onClick={() => {
                        setMenuOpen(false);
                        navigateTo(item.path);
                      }}
                    >
                      <span>{item.label}</span>
                      {badgeCount > 0 ? (
                        <span className={`count-pill tabular-nums ${pillTone}`}>{badgeCount}</span>
                      ) : null}
                    </button>
                  );
                })}
              </div>
            );
          })}
        </nav>

        <div className="mc-sidebar-footer">
          <div className="stream-status">
            <span>Realtime SSE:</span>
            <StatusBadge status={connectionState} />
          </div>
          <div className="muted-text-dark mono tabular-nums">Journal seq #{lastSequence}</div>
        </div>
      </aside>

      <div className="mc-main-wrap">
        <header className="mc-topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="btn btn-secondary btn-sm mobile-menu-btn"
              aria-label="Mở menu điều hướng"
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen((prev) => !prev)}
            >
              Menu
            </button>
            <GlobalSearchBar />
          </div>
          <div className="topbar-actions">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setPaletteOpen(true)}
              title="Mở bảng lệnh nhanh bằng Ctrl+K"
            >
              Lệnh nhanh (Ctrl+K)
            </button>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => navigateTo(activeRoute === 'village' ? '#/home' : '#/village')}
            >
              {activeRoute === 'village' ? 'Về 2D Mission Control' : 'Mở Làng 3D'}
            </button>
            <NotificationBell />
            <select
              aria-label="Chọn giao diện màu"
              className="theme-select"
              value={uiTheme}
              onChange={(e) => setUiTheme(e.target.value)}
              title="Đổi nhanh chế độ Sáng / Tối / Tương phản cao"
            >
              <option value="light">Sáng</option>
              <option value="dark">Tối</option>
              <option value="contrast">Tương phản cao</option>
            </select>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => navigateTo('#/resources?tab=settings')}
            >
              Cài đặt
            </button>
          </div>
        </header>

        <LiveOpsStrip activeRoute={activeRoute} />

        {connectionState === 'OFFLINE' ? (
          <div className="offline-banner" role="alert">
            Mất kết nối luồng sự kiện realtime SSE. Dữ liệu sẽ tự đồng bộ lại từ snapshot khi kết nối phục hồi.
          </div>
        ) : null}

        <main id="main-content" className="mc-content" tabIndex={-1}>
          {children}
        </main>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
      <VillagePipMinimap />

      {toastInfo ? (
        <div className="global-toast-banner" role="status" aria-live="polite">
          <span>{toastInfo.text}</span>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => {
              const target = toastInfo.targetPath;
              setToastInfo(null);
              navigateTo(target);
            }}
          >
            Xem ngay
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            aria-label="Đóng thông báo"
            onClick={() => setToastInfo(null)}
          >
            ×
          </button>
        </div>
      ) : null}
    </div>
  );
}

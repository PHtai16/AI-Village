import { useEffect, useMemo, useRef, useState } from 'react';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { NAV_ROUTES, navigateTo } from '../lib/routes.js';
import { VILLAGE_MC_OBJECTS } from '../village3d/villageConfig.js';
import { StatusBadge } from './StateBanner.jsx';

function normalizeSearchText(str) {
  return String(str || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .toLowerCase()
    .trim();
}

/**
 * Linear-style Ctrl+K / Cmd+K Quick Command Palette operating strictly in memory.
 */
export function CommandPalette({ open, onClose }) {
  const { tasks, agents, actionInbox, refreshAll } = useMissionControl();
  const [query, setQuery] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      setActiveIndex(0);
      setTimeout(() => inputRef.current?.focus(), 0);
    }
  }, [open]);

  const items = useMemo(() => {
    const rawQ = query.trim();
    const qNorm = normalizeSearchText(rawQ);
    let prefixKind = null;
    let searchNorm = qNorm;
    if (rawQ.startsWith('@')) {
      prefixKind = 'agent';
      searchNorm = normalizeSearchText(rawQ.slice(1));
    } else if (rawQ.startsWith('#')) {
      prefixKind = 'task';
      searchNorm = normalizeSearchText(rawQ.slice(1));
    } else if (rawQ.startsWith('/')) {
      prefixKind = 'object';
      searchNorm = normalizeSearchText(rawQ.slice(1));
    }

    const list = [
      {
        id: 'act-new-task',
        kind: 'action',
        group: 'Hành động nhanh',
        title: 'Giao việc mới cho Master',
        subtitle: 'Mở khung Chat Master & Điều khiển tác vụ',
        status: 'ACTIVE',
        run: () => navigateTo('#/chat'),
      },
      {
        id: 'act-inbox',
        kind: 'action',
        group: 'Hành động nhanh',
        title: `Xử lý Action Inbox & Phê duyệt (${actionInbox.length})`,
        subtitle: 'Kiểm tra các yêu cầu cần người vận hành quyết định',
        status: actionInbox.length > 0 ? 'WAITING_APPROVAL' : 'COMPLETED',
        run: () => navigateTo('#/approvals?tab=inbox'),
      },
      {
        id: 'act-issues',
        kind: 'action',
        group: 'Hành động nhanh',
        title: 'Xem tác vụ sự cố (Bị chặn / Thất bại)',
        subtitle: 'Truy vết nguyên nhân lỗi trong Task Dashboard',
        status: 'FAILED',
        run: () => navigateTo('#/tasks?status=ISSUE'),
      },
      {
        id: 'act-refresh',
        kind: 'action',
        group: 'Hành động nhanh',
        title: 'Làm mới dữ liệu Mission Control ngay',
        subtitle: 'Đồng bộ lại snapshot mới nhất từ backend',
        status: 'LIVE',
        run: () => refreshAll(),
      },
      ...VILLAGE_MC_OBJECTS.map((obj) => ({
        id: `obj-${obj.componentId}`,
        kind: 'object',
        group: 'Đồ vật Làng 2.5D (/object)',
        title: `${obj.label} · ${obj.shortLabel}`,
        subtitle: `Bay camera 3D & mở Drawer · ${obj.componentId}`,
        keywords: `${obj.label} ${obj.shortLabel} ${obj.componentId} ${obj.zone}`,
        status: 'OPEN',
        run: () =>
          navigateTo(
            `#/village?object=${encodeURIComponent(obj.componentId)}&focus=${encodeURIComponent(obj.componentId)}`
          ),
      })),
      ...NAV_ROUTES.map((r) => ({
        id: `nav-${r.id}`,
        kind: 'nav',
        group: 'Điều hướng phân khu',
        title: r.label,
        subtitle: r.description,
        status: 'OPEN',
        run: () => navigateTo(r.path),
      })),
      ...tasks.slice(0, 15).map((t) => ({
        id: `task-${t.task_id}`,
        kind: 'task',
        group: 'Nhiệm vụ gần đây (#task)',
        title: t.title,
        subtitle: `${t.task_id} · Ưu tiên ${t.priority}`,
        status: t.status,
        run: () => navigateTo(`#/tasks?task=${encodeURIComponent(t.task_id)}`),
      })),
      ...agents.slice(0, 23).map((ag) => ({
        id: `agent-${ag.agent_id}`,
        kind: 'agent',
        group: 'Nhân sự AI (@agent)',
        title: `${ag.name} (${ag.agent_id})`,
        subtitle: `${ag.department} · ${ag.role} · Định vị trên Làng 2.5D`,
        status: ag.runtime_session_status || 'IDLE_NO_SESSION',
        run: () => navigateTo(`#/village?agent=${encodeURIComponent(ag.agent_id)}`),
      })),
    ];

    const filteredByKind = prefixKind
      ? list.filter((it) => it.kind === prefixKind || (prefixKind === 'object' && it.kind === 'nav'))
      : list;

    if (!searchNorm) return filteredByKind.slice(0, 18);
    return filteredByKind
      .filter((it) => {
        const hay = normalizeSearchText(`${it.title} ${it.subtitle} ${it.group} ${it.keywords || ''} ${it.status}`);
        return hay.includes(searchNorm);
      })
      .slice(0, 18);
  }, [query, tasks, agents, actionInbox.length, refreshAll]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  if (!open) return null;

  function executeItem(item) {
    if (!item) return;
    onClose();
    item.run();
  }

  function handleKeyDown(e) {
    if (e.key === 'Escape') {
      e.preventDefault();
      onClose();
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActiveIndex((prev) => (items.length ? (prev + 1) % items.length : 0));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActiveIndex((prev) => (items.length ? (prev - 1 + items.length) % items.length : 0));
    } else if (e.key === 'Enter' && items[activeIndex]) {
      e.preventDefault();
      executeItem(items[activeIndex]);
    }
  }

  return (
    <div
      className="cmd-palette-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="cmd-palette-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="Bảng lệnh nhanh"
        onKeyDown={handleKeyDown}
      >
        <div className="cmd-palette-header">
          <input
            ref={inputRef}
            type="search"
            aria-label="Tìm nhanh lệnh, màn hình, tác vụ hoặc nhân sự"
            placeholder="Gõ @agent, #task, /object hoặc không dấu (vd: tu ho so, khay thu)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="button" className="btn btn-secondary btn-sm" onClick={onClose}>
            Đóng (Esc)
          </button>
        </div>
        <div className="cmd-palette-hints">
          <button type="button" className="filter-chip" onClick={() => setQuery('@')}>@agent</button>
          <button type="button" className="filter-chip" onClick={() => setQuery('#')}>#task</button>
          <button type="button" className="filter-chip" onClick={() => setQuery('/')}>/object</button>
          <span className="muted-text" style={{ fontSize: '0.76rem' }}>Hỗ trợ gõ không dấu</span>
        </div>

        <ul className="cmd-palette-list" role="listbox" aria-label="Danh sách lệnh phù hợp">
          {items.length === 0 ? (
            <li className="muted-text" style={{ padding: '0.75rem' }}>
              Không tìm thấy mục phù hợp. Thử từ khóa khác như Chat, Task, QA hoặc Làng 3D.
            </li>
          ) : (
            items.map((item, idx) => (
              <li key={item.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={idx === activeIndex}
                  className={idx === activeIndex ? 'cmd-palette-item active' : 'cmd-palette-item'}
                  onMouseEnter={() => setActiveIndex(idx)}
                  onClick={() => executeItem(item)}
                >
                  <div className="cmd-item-main">
                    <span className="cmd-item-group">{item.group}</span>
                    <strong>{item.title}</strong>
                    <span className="muted-text">{item.subtitle}</span>
                  </div>
                  <StatusBadge status={item.status} />
                </button>
              </li>
            ))
          )}
        </ul>
      </div>
    </div>
  );
}

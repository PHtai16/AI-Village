import { useEffect, useMemo, useRef, useState } from 'react';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { NAV_ROUTES, navigateTo } from '../lib/routes.js';
import { StatusBadge } from './StateBanner.jsx';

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
    const q = query.trim().toLowerCase();
    const list = [
      {
        id: 'act-new-task',
        group: 'Hành động nhanh',
        title: 'Giao việc mới cho Master',
        subtitle: 'Mở khung Chat Master & Điều khiển tác vụ',
        status: 'ACTIVE',
        run: () => navigateTo('#/chat'),
      },
      {
        id: 'act-inbox',
        group: 'Hành động nhanh',
        title: `Xử lý Action Inbox & Phê duyệt (${actionInbox.length})`,
        subtitle: 'Kiểm tra các yêu cầu cần người vận hành quyết định',
        status: actionInbox.length > 0 ? 'WAITING_APPROVAL' : 'COMPLETED',
        run: () => navigateTo('#/approvals?tab=inbox'),
      },
      {
        id: 'act-issues',
        group: 'Hành động nhanh',
        title: 'Xem tác vụ sự cố (Bị chặn / Thất bại)',
        subtitle: 'Truy vết nguyên nhân lỗi trong Task Dashboard',
        status: 'FAILED',
        run: () => navigateTo('#/tasks?status=ISSUE'),
      },
      {
        id: 'act-refresh',
        group: 'Hành động nhanh',
        title: 'Làm mới dữ liệu Mission Control ngay',
        subtitle: 'Đồng bộ lại snapshot mới nhất từ backend',
        status: 'LIVE',
        run: () => refreshAll(),
      },
      ...NAV_ROUTES.map((r) => ({
        id: `nav-${r.id}`,
        group: 'Điều hướng phân khu',
        title: r.label,
        subtitle: r.description,
        status: 'OPEN',
        run: () => navigateTo(r.path),
      })),
      ...tasks.slice(0, 15).map((t) => ({
        id: `task-${t.task_id}`,
        group: 'Nhiệm vụ gần đây',
        title: t.title,
        subtitle: `${t.task_id} · Ưu tiên ${t.priority}`,
        status: t.status,
        run: () => navigateTo(`#/tasks?task=${encodeURIComponent(t.task_id)}`),
      })),
      ...agents.slice(0, 15).map((ag) => ({
        id: `agent-${ag.agent_id}`,
        group: 'Nhân sự AI',
        title: `${ag.name} (${ag.agent_id})`,
        subtitle: `${ag.department} · ${ag.role}`,
        status: ag.runtime_session_status || 'IDLE_NO_SESSION',
        run: () => navigateTo(`#/agents?agent=${encodeURIComponent(ag.agent_id)}`),
      })),
    ];

    if (!q) return list.slice(0, 16);
    return list
      .filter(
        (it) =>
          it.title.toLowerCase().includes(q) ||
          it.subtitle.toLowerCase().includes(q) ||
          it.group.toLowerCase().includes(q) ||
          String(it.status).toLowerCase().includes(q)
      )
      .slice(0, 16);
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
            placeholder="Gõ tên màn hình, Task, Agent hoặc hành động (Enter để mở)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="button" className="btn btn-secondary btn-sm" onClick={onClose}>
            Đóng (Esc)
          </button>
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

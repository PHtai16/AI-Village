import { useMemo, useState } from 'react';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { deriveVillageWorldState } from '../village3d/villageConfig.js';

export function VillagePipMinimap() {
  const {
    overview,
    tasks,
    departments,
    agents,
    meetings,
    actionInbox,
    notifications,
  } = useMissionControl();
  const [collapsed, setCollapsed] = useState(true);

  const worldState = useMemo(
    () =>
      deriveVillageWorldState({
        overview,
        tasks,
        departments,
        agents,
        meetings,
        actionInbox,
        notifications,
      }),
    [overview, tasks, departments, agents, meetings, actionInbox, notifications]
  );

  const agentEntries = Object.values(worldState.agentStates || {});
  const meetingActive = (worldState.activeMeetings || []).length > 0;

  if (collapsed) {
    return (
      <div className="pip-minimap-pill" data-testid="village-pip-minimap">
        <button
          type="button"
          className="pip-pill-toggle"
          onClick={() => setCollapsed(false)}
          title="Mở bản đồ thu nhỏ Làng 2.5D trực tiếp"
        >
          <span className="pip-live-dot" aria-hidden="true" />
          <span>
            Làng 2.5D Live ({overview?.active_agents_count ?? 0}/{agents.length})
          </span>
        </button>
        <button
          type="button"
          className="pip-icon-btn"
          onClick={() => navigateTo('#/village')}
          title="Mở toàn màn hình Làng 2.5D"
        >
          ↗
        </button>
      </div>
    );
  }

  return (
    <aside className="pip-minimap-card" data-testid="village-pip-minimap" aria-label="Bản đồ thu nhỏ Làng 2.5D">
      <div className="pip-minimap-head">
        <div className="pip-minimap-title">
          <span className="pip-live-dot" aria-hidden="true" />
          <strong>Làng 2.5D Live</strong>
          <span className="muted-text tabular-nums">
            ⚡{overview?.active_tasks ?? 0} · 🤝{worldState.activeMeetings.length}
          </span>
        </div>
        <div className="pip-minimap-actions">
          <button
            type="button"
            className="pip-icon-btn"
            onClick={() => setCollapsed(true)}
            title="Thu gọn minimap"
          >
            –
          </button>
          <button
            type="button"
            className="btn btn-primary btn-sm pip-expand-btn"
            onClick={() => navigateTo('#/village')}
          >
            Mở rộng ↗
          </button>
        </div>
      </div>

      <svg
        className="pip-minimap-svg"
        viewBox="-19 -15 38 30"
        role="img"
        aria-label="Sơ đồ vị trí trực tiếp các phòng ban và nhân sự AI"
      >
        {/* Courtyard & HQ slab */}
        <rect x="-18.5" y="-14" width="37" height="28" rx="1.6" fill="#DCEBD9" stroke="#C9AD86" strokeWidth="0.35" />
        <rect x="-17" y="-12.8" width="34" height="25.6" rx="1.1" fill="#FAF0E1" />

        {/* Corridors */}
        <rect x="-15.6" y="-5.3" width="31.2" height="1.6" fill="#E9D3B3" />
        <rect x="-15.6" y="3.7" width="31.2" height="1.6" fill="#E9D3B3" />
        <rect x="-0.85" y="-5" width="1.7" height="10" fill="#E9D3B3" />

        {/* Department Rooms */}
        {worldState.departmentLayouts.map((d) => {
          const [cx, , cz] = d.position;
          const [rw, rd] = d.size || [7.2, 6.0];
          return (
            <g
              key={d.department_id}
              style={{ cursor: 'pointer' }}
              onClick={() => navigateTo(`#/village?focus=mc.operations_monitor`)}
            >
              <rect
                x={cx - rw / 2 + 0.25}
                y={cz - rd / 2 + 0.25}
                width={rw - 0.5}
                height={rd - 0.5}
                rx="0.55"
                fill={d.color}
                stroke="#8D7A6B"
                strokeWidth="0.25"
                fillOpacity="0.72"
              />
            </g>
          );
        })}

        {/* Central Master Plinth & Meeting Pavilion */}
        <rect
          x="-7.2"
          y="-3"
          width="6.4"
          height="6"
          rx="0.6"
          fill="#FFFDF9"
          stroke="#F8C8DC"
          strokeWidth="0.38"
          style={{ cursor: 'pointer' }}
          onClick={() => navigateTo('#/village?focus=mc.master_desk')}
        />
        <rect
          x="0.8"
          y="-3"
          width="6.4"
          height="6"
          rx="0.6"
          fill="#EFE8FB"
          stroke={meetingActive ? '#8B5CF6' : '#DCD0F5'}
          strokeWidth={meetingActive ? '0.55' : '0.32'}
          style={{ cursor: 'pointer' }}
          onClick={() => navigateTo('#/village?focus=mc.meeting_room')}
        />
        <circle cx="4" cy="0.2" r="1.45" fill="none" stroke={meetingActive ? '#8B5CF6' : '#C4B5FD'} strokeWidth="0.3" />

        {/* Live Agent Dots */}
        {agentEntries.map((st) => {
          const dotColor =
            st.villageState === 'RUNNING'
              ? '#10B981'
              : st.villageState === 'IN_MEETING'
              ? '#8B5CF6'
              : st.villageState === 'BLOCKED'
              ? '#F59E0B'
              : st.visual.isMaster
              ? '#F59E0B'
              : '#64748B';
          const radius = st.villageState !== 'IDLE' || st.visual.isMaster ? 0.65 : 0.42;
          return (
            <circle
              key={st.agent.agent_id}
              cx={st.anchor[0]}
              cy={st.anchor[2]}
              r={radius}
              fill={dotColor}
              stroke="#FFFFFF"
              strokeWidth="0.18"
              style={{ cursor: 'pointer' }}
              onClick={() => navigateTo(`#/village?agent=${encodeURIComponent(st.agent.agent_id)}`)}
            >
              <title>{`${st.agent.name} (${st.stateLabel})`}</title>
            </circle>
          );
        })}
      </svg>
    </aside>
  );
}

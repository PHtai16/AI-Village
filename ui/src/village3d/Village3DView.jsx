import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ApprovalCenterView } from '../approvals/ApprovalCenterView.jsx';
import { MasterChatView } from '../chat/MasterChatView.jsx';
import { GlobalSearchBar } from '../components/GlobalSearchBar.jsx';
import { StatusBadge } from '../components/StateBanner.jsx';
import { MissionControlHome } from '../dashboard/MissionControlHome.jsx';
import { ResourceAndSettingsView } from '../dashboard/ResourceAndSettingsView.jsx';
import { TaskDashboardView } from '../dashboard/TaskDashboardView.jsx';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { MeetingRoomView } from '../meetings/MeetingRoomView.jsx';
import { VaultView } from '../vault/VaultView.jsx';
import { Village2DFallbackMap } from './Village2DFallbackMap.jsx';
import { VillageSceneEngine } from './VillageSceneEngine.js';
import { VILLAGE_MC_OBJECTS, deriveVillageWorldState } from './villageConfig.js';

function DrawerPanel({ spec }) {
  const params = useMemo(
    () => new URLSearchParams(spec.drawerTab ? `tab=${encodeURIComponent(spec.drawerTab)}` : ''),
    [spec.drawerTab]
  );

  switch (spec.drawerKind) {
    case 'chat':
      return <MasterChatView routeParams={params} />;
    case 'tasks':
      return <TaskDashboardView routeParams={params} />;
    case 'meetings':
      return <MeetingRoomView routeParams={params} />;
    case 'approvals':
      return <ApprovalCenterView routeParams={params} />;
    case 'vault':
      return <VaultView routeParams={params} />;
    case 'resources':
      return <ResourceAndSettingsView routeParams={params} />;
    case 'search':
      return (
        <div className="panel" data-component-id="mc.global_search">
          <h2>Tra cứu toàn hệ thống</h2>
          <p className="muted-text">Tìm nhanh Project, Task, Agent, Phòng ban, Artifact hoặc Run theo phân quyền.</p>
          <GlobalSearchBar />
        </div>
      );
    case 'home':
    default:
      return <MissionControlHome />;
  }
}

export function Village3DView({ routeParams }) {
  const { overview, tasks, departments, agents, meetings, actionInbox, notifications, lastSequence } =
    useMissionControl();

  const canvasWrapRef = useRef(null);
  const engineRef = useRef(null);

  const [gpuMode, setGpuMode] = useState('high');
  const [fallback2D, setFallback2D] = useState(false);
  const [webglNotice, setWebglNotice] = useState(null);
  const [hoverLabel, setHoverLabel] = useState('');
  const [drawerObject, setDrawerObject] = useState(null);
  const [selectedDept, setSelectedDept] = useState(null);
  const [selectedAgentState, setSelectedAgentState] = useState(null);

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

  const handleSelectObject = useCallback((spec) => {
    setSelectedDept(null);
    setSelectedAgentState(null);
    setDrawerObject(spec);
  }, []);

  const handleSelectDepartment = useCallback((deptLayout) => {
    setDrawerObject(null);
    setSelectedAgentState(null);
    setSelectedDept(deptLayout);
    const engine = engineRef.current;
    if (engine) {
      const [dx, , dz] = deptLayout.position;
      engine.focusCamera(null, [dx * 0.42, 8.5, dz * 0.42 + 6.5], [dx, 1.0, dz]);
    }
  }, []);

  const handleSelectAgent = useCallback((agentState) => {
    setDrawerObject(null);
    setSelectedDept(null);
    setSelectedAgentState(agentState);
    const engine = engineRef.current;
    if (engine && agentState?.anchor) {
      const [ax, , az] = agentState.anchor;
      engine.focusCamera(null, [ax + 3.8, 5.5, az + 5.2], [ax, 1.0, az]);
    }
  }, []);

  useEffect(() => {
    const objId = routeParams?.get('object');
    if (objId) {
      const found = VILLAGE_MC_OBJECTS.find((o) => o.componentId === objId);
      if (found) setDrawerObject(found);
    }
  }, [routeParams]);

  useEffect(() => {
    if (fallback2D || !canvasWrapRef.current) return undefined;

    const engine = new VillageSceneEngine({
      containerEl: canvasWrapRef.current,
      gpuMode,
      onSelectObject: handleSelectObject,
      onSelectDepartment: handleSelectDepartment,
      onSelectAgent: handleSelectAgent,
      onHoverInfo: (hit) => {
        if (!hit) {
          setHoverLabel('');
        } else if (hit.pickType === 'mc_object') {
          setHoverLabel(`${hit.spec.label} (${hit.componentId})`);
        } else if (hit.pickType === 'department') {
          setHoverLabel(`Phòng ban: ${hit.deptLayout.name}`);
        } else if (hit.pickType === 'agent') {
          setHoverLabel(`Nhân sự: ${hit.agentId}`);
        }
      },
      onWebGLUnavailable: () => {
        setWebglNotice('Trình duyệt hoặc GPU hiện tại không khả dụng WebGL; đã tự động chuyển sang Bản đồ 2D dự phòng.');
        setFallback2D(true);
      },
    });

    engineRef.current = engine;
    engine.syncWorldState(worldState);

    return () => {
      engine.dispose();
      engineRef.current = null;
    };
  }, [fallback2D]); // Engine lifecycle mounts once per 3D toggle

  useEffect(() => {
    if (engineRef.current && !fallback2D) {
      engineRef.current.syncWorldState(worldState);
    }
  }, [worldState, fallback2D]);

  useEffect(() => {
    if (engineRef.current && !fallback2D) {
      engineRef.current.setGpuMode(gpuMode);
    }
  }, [gpuMode, fallback2D]);

  useEffect(() => {
    if (engineRef.current && !fallback2D) {
      engineRef.current.setPaused(Boolean(drawerObject));
    }
  }, [drawerObject, fallback2D]);

  useEffect(() => {
    if (!drawerObject) return undefined;
    function onKeyDown(e) {
      if (e.key === 'Escape') {
        setDrawerObject(null);
      }
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [drawerObject]);

  const agentsList = Object.values(worldState.agentStates);

  return (
    <div className="village-shell" data-component-id="mc.village_3d">
      {/* Thanh trạng thái Pastel đồng bộ dữ liệu thật */}
      <section className="village-topbar" aria-label="Thanh trạng thái Làng 3D">
        <div className="village-kpi-strip">
          <span className="village-pill pill-mint">Đang chạy: {overview?.active_tasks ?? 0}</span>
          <span className="village-pill pill-baby">Đang chờ: {overview?.queued_tasks ?? 0}</span>
          <span className="village-pill pill-pink">Cần duyệt / Inbox: {overview?.action_inbox_count ?? 0}</span>
          <span className="village-pill pill-butter">Hoàn thành: {overview?.completed_tasks ?? 0}</span>
          <span className="village-pill pill-lavender">
            Nhân sự: {overview?.active_agents_count ?? 0} / {agents.length || overview?.registered_agents_count || 0}
          </span>
          <span className="muted-text mono">seq #{lastSequence}</span>
        </div>

        <div className="village-cam-controls">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => engineRef.current?.focusCamera('overview')}
          >
            Toàn cảnh
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => engineRef.current?.focusCamera('master')}
          >
            Bàn Master
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => engineRef.current?.focusCamera('meeting')}
          >
            Phòng họp
          </button>
          <select
            aria-label="Chế độ đồ họa 3D"
            value={fallback2D ? 'fallback2d' : gpuMode}
            onChange={(e) => {
              const v = e.target.value;
              if (v === 'fallback2d') {
                setFallback2D(true);
              } else {
                setFallback2D(false);
                setGpuMode(v);
              }
            }}
          >
            <option value="high">3D Chuẩn</option>
            <option value="eco">3D Tiết kiệm GPU</option>
            <option value="fallback2d">Bản đồ 2D dự phòng</option>
          </select>
        </div>
      </section>

      {webglNotice ? <div className="state-box state-info">{webglNotice}</div> : null}

      <div className="village-stage-layout">
        {/* Khu vực hiển thị 3D Canvas hoặc Bản đồ 2D dự phòng */}
        <div className="village-canvas-box">
          {fallback2D ? (
            <Village2DFallbackMap
              worldState={worldState}
              onSelectObject={handleSelectObject}
              onSelectDepartment={handleSelectDepartment}
              onSelectAgent={handleSelectAgent}
              selectedObjectId={drawerObject?.componentId || ''}
            />
          ) : (
            <>
              <div ref={canvasWrapRef} className="village-canvas-mount" aria-label="Không gian Làng AI Village 3D" />
              {hoverLabel ? <div className="village-hover-badge">{hoverLabel}</div> : null}
            </>
          )}
        </div>

        {/* Thanh Dock truy cập nhanh 18 đồ vật, phòng ban & nhân sự thật */}
        <aside className="village-dock panel" aria-label="Danh mục tương tác trong Làng 3D">
          <h3>Đồ vật Mission Control (18)</h3>
          <div className="village-dock-list">
            {VILLAGE_MC_OBJECTS.map((obj) => (
              <button
                key={obj.componentId}
                type="button"
                data-village-object={obj.componentId}
                className={drawerObject?.componentId === obj.componentId ? 'village-chip active' : 'village-chip'}
                style={{ borderLeft: `4px solid ${obj.color}` }}
                onClick={() => handleSelectObject(obj)}
              >
                <span>{obj.label}</span>
              </button>
            ))}
          </div>

          <h3 style={{ marginTop: '0.85rem' }}>Cụm Phòng ban ({worldState.departmentLayouts.length})</h3>
          <div className="village-dock-list">
            {worldState.departmentLayouts.map((d) => (
              <button
                key={d.department_id}
                type="button"
                data-village-dept={d.department_id}
                className={selectedDept?.department_id === d.department_id ? 'village-chip active' : 'village-chip'}
                style={{ borderLeft: `4px solid ${d.color}` }}
                onClick={() => handleSelectDepartment(d)}
              >
                <span>{d.name}</span>
              </button>
            ))}
          </div>

          <h3 style={{ marginTop: '0.85rem' }}>Nhân sự AI ({agentsList.length})</h3>
          <div className="village-dock-list">
            {agentsList.map((st) => (
              <button
                key={st.agent.agent_id}
                type="button"
                data-village-agent={st.agent.agent_id}
                className={selectedAgentState?.agent.agent_id === st.agent.agent_id ? 'village-chip active' : 'village-chip'}
                onClick={() => handleSelectAgent(st)}
              >
                <span>{st.agent.name}</span>
                <StatusBadge status={st.villageState} />
              </button>
            ))}
          </div>
        </aside>
      </div>

      {/* Thẻ thông tin Phòng ban khi click phòng ban */}
      {selectedDept ? (
        <section className="panel village-info-card" data-component-id="mc.department_card">
          <div className="panel-header">
            <div>
              <h2>Phòng ban: {selectedDept.name}</h2>
              <p className="muted-text">{selectedDept.description}</p>
            </div>
            <div className="row-actions">
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => navigateTo(`#/agents?department=${encodeURIComponent(selectedDept.department_id)}`)}
              >
                Mở trong Agent Explorer
              </button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setSelectedDept(null)}>
                Đóng
              </button>
            </div>
          </div>
        </section>
      ) : null}

      {/* Character Card khi click nhân vật Kenney */}
      {selectedAgentState ? (
        <section className="panel village-info-card" data-component-id="mc.character_card">
          <div className="panel-header">
            <div>
              <h2>
                {selectedAgentState.agent.name} <StatusBadge status={selectedAgentState.villageState} />
              </h2>
              <p className="muted-text">
                ID: <code>{selectedAgentState.agent.agent_id}</code> · Phòng ban:{' '}
                <strong>{selectedAgentState.agent.department}</strong> · Vai trò: {selectedAgentState.agent.role} ·
                Model Kenney: <code>{selectedAgentState.visual.modelUrl.split('/').pop()}</code>
              </p>
            </div>
            <div className="row-actions">
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() =>
                  navigateTo(`#/agents?agent=${encodeURIComponent(selectedAgentState.agent.agent_id)}`)
                }
              >
                Xem hồ sơ đầy đủ
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setSelectedAgentState(null)}
              >
                Đóng
              </button>
            </div>
          </div>
        </section>
      ) : null}

      {/* Drawer 2D mở đúng component Mission Control dùng chung API/Store */}
      {drawerObject ? (
        <div className="village-drawer-backdrop" role="dialog" aria-label={drawerObject.label}>
          <div className="village-drawer panel">
            <div className="village-drawer-head">
              <div>
                <strong>{drawerObject.label}</strong>{' '}
                <code className="mono">{drawerObject.componentId}</code>
              </div>
              <div className="row-actions">
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => navigateTo(drawerObject.targetRoute)}
                >
                  Mở toàn trang 2D
                </button>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => setDrawerObject(null)}
                >
                  Đóng về Làng 3D
                </button>
              </div>
            </div>
            <div className="village-drawer-body">
              <DrawerPanel spec={drawerObject} />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

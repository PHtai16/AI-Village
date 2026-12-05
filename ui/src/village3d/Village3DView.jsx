import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ApprovalCenterView } from '../approvals/ApprovalCenterView.jsx';
import { MasterChatView } from '../chat/MasterChatView.jsx';
import { GlobalSearchBar } from '../components/GlobalSearchBar.jsx';
import { StatusBadge } from '../components/StateBanner.jsx';
import { MissionControlHome } from '../dashboard/MissionControlHome.jsx';
import { ResourceAndSettingsView } from '../dashboard/ResourceAndSettingsView.jsx';
import { TaskDashboardView } from '../dashboard/TaskDashboardView.jsx';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { MeetingRoomView } from '../meetings/MeetingRoomView.jsx';
import { VaultView } from '../vault/VaultView.jsx';
import { FloatingHud } from './FloatingHud.jsx';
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

export function Village3DView({ routeParams, embedded = false }) {
  const {
    overview,
    tasks,
    departments,
    agents,
    meetings,
    actionInbox,
    notifications,
    connectionState,
    lastSequence,
    refreshAll,
    subscribeVillageEvents,
  } = useMissionControl();

  const canvasWrapRef = useRef(null);
  const engineRef = useRef(null);

  const [gpuMode, setGpuMode] = useState('high');
  const [fallback2D, setFallback2D] = useState(false);
  const [webglNotice, setWebglNotice] = useState(null);
  const [hoverLabel, setHoverLabel] = useState('');
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [drawerObject, setDrawerObject] = useState(null);
  const [selectedDept, setSelectedDept] = useState(null);
  const [selectedAgentState, setSelectedAgentState] = useState(null);
  const [engines, setEngines] = useState([]);
  const [latestQaVerdict, setLatestQaVerdict] = useState(null);
  const [manualPatrolActive, setManualPatrolActive] = useState(false);
  const [patrolStepIndex, setPatrolStepIndex] = useState(0);
  const [playbackTick, setPlaybackTick] = useState(0);
  const [sseMeetingExpiries, setSseMeetingExpiries] = useState(() => ({}));
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    let cancelled = false;
    apiClient
      .listEngineStatuses(false)
      .then((list) => {
        if (!cancelled) setEngines(list || []);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const latestQaTask = tasks.find((t) => ['COMPLETED', 'FAILED'].includes(t.status)) || null;
  useEffect(() => {
    let cancelled = false;
    if (!latestQaTask?.task_id) {
      setLatestQaVerdict(null);
      return undefined;
    }
    apiClient
      .getTaskQa(latestQaTask.task_id)
      .then((res) => {
        if (!cancelled) setLatestQaVerdict(res?.overall_verdict || null);
      })
      .catch(() => {
        if (!cancelled) setLatestQaVerdict(null);
      });
    return () => {
      cancelled = true;
    };
  }, [latestQaTask?.task_id, latestQaTask?.status]);

  const recentMeetingIds = useMemo(() => {
    const ids = new Set();
    for (const [mid, exp] of Object.entries(sseMeetingExpiries)) {
      if (exp > nowMs) ids.add(mid);
    }
    for (const m of meetings || []) {
      const stamp = Date.parse(m.closed_at || m.updated_at || m.created_at || '');
      if (Number.isFinite(stamp) && nowMs - stamp < 15000 && nowMs - stamp >= -2000) {
        ids.add(m.meeting_id);
      }
    }
    return ids;
  }, [meetings, sseMeetingExpiries, nowMs]);

  const activeInspectionTask = useMemo(
    () =>
      (tasks || []).find((t) => {
        if (!['QUEUED', 'ASSIGNED', 'RUNNING'].includes(String(t.status || '').toUpperCase())) {
          return false;
        }
        return /test giao diện|kiểm tra giao diện|đi tới các phòng|đi qua các phòng|tuần tra|kiểm tra các phòng|kiểm tra văn phòng/i.test(
          `${t.title || ''} ${t.description || ''}`
        );
      }) || null,
    [tasks]
  );

  const patrolActive = manualPatrolActive || Boolean(activeInspectionTask);

  const baseWorldDeps = useMemo(
    () => deriveVillageWorldState({ overview, tasks, departments, agents: [], meetings: [] }).departmentLayouts,
    [overview, tasks, departments]
  );

  const patrolStops = useMemo(() => {
    const roomStops = (baseWorldDeps || []).map((d) => {
      const dzOff = d.doorFace === 'south' ? 1.55 : d.doorFace === 'north' ? -1.55 : 0;
      return {
        department_id: d.department_id,
        label: d.shortName || d.name,
        targetPos: [d.position[0], 0, d.position[2] + dzOff],
        facingYaw: d.facingYaw ?? 0,
        speechText: `🔍 Kiểm tra: ${d.shortName || d.name}`,
      };
    });
    return [
      ...roomStops,
      {
        department_id: null,
        label: 'Phòng Họp Kính',
        targetPos: [4.0, 0, 1.5],
        facingYaw: Math.PI,
        speechText: '🔍 Kiểm tra: Phòng Họp Kính',
      },
      {
        department_id: null,
        label: 'Trạm Hạ Tầng & Vault',
        targetPos: [4.0, 0, 7.2],
        facingYaw: 0,
        speechText: '🔍 Kiểm tra: Hạ Tầng & Kho Vault',
      },
    ];
  }, [baseWorldDeps]);

  useEffect(() => {
    if (!patrolActive || patrolStops.length === 0) {
      setPatrolStepIndex(0);
      return undefined;
    }
    const timer = setInterval(() => {
      setPatrolStepIndex((prev) => {
        const next = prev + 1;
        if (manualPatrolActive && !activeInspectionTask && next >= patrolStops.length) {
          setManualPatrolActive(false);
          return 0;
        }
        return next % patrolStops.length;
      });
    }, 2600);
    return () => clearInterval(timer);
  }, [patrolActive, manualPatrolActive, activeInspectionTask, patrolStops.length]);

  useEffect(() => {
    const hasRunning = (overview?.active_tasks || 0) > 0 || recentMeetingIds.size > 0;
    if (!hasRunning) return undefined;
    const timer = setInterval(() => {
      setNowMs(Date.now());
      setPlaybackTick((t) => (t + 1) % 100000);
    }, 2400);
    return () => clearInterval(timer);
  }, [overview?.active_tasks, recentMeetingIds.size]);

  const currentPatrolStop = patrolActive && patrolStops.length > 0 ? patrolStops[patrolStepIndex % patrolStops.length] : null;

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
        engines,
        latestQaVerdict,
        recentMeetingIds,
        patrolStop: currentPatrolStop,
        meetingPlaybackTick: playbackTick,
      }),
    [
      overview,
      tasks,
      departments,
      agents,
      meetings,
      actionInbox,
      notifications,
      engines,
      latestQaVerdict,
      recentMeetingIds,
      currentPatrolStop,
      playbackTick,
    ]
  );

  const handleSelectObject = useCallback((spec) => {
    setSelectedDept(null);
    setSelectedAgentState(null);
    setDrawerObject(spec);
    if (spec?.position) {
      engineRef.current?.focusPosition?.(spec.position);
    }
  }, []);

  const handleSelectDepartment = useCallback((deptLayout) => {
    setDrawerObject(null);
    setSelectedAgentState(null);
    setSelectedDept(deptLayout);
    engineRef.current?.focusPosition?.(deptLayout.position);
  }, []);

  const handleSelectAgent = useCallback((agentState) => {
    setDrawerObject(null);
    setSelectedDept(null);
    setSelectedAgentState(agentState);
    if (agentState?.anchor) {
      engineRef.current?.focusPosition?.(agentState.anchor);
    }
  }, []);

  useEffect(() => {
    const objId = routeParams?.get('object');
    const focusId = routeParams?.get('focus');
    const agentId = routeParams?.get('agent');
    if (objId) {
      const found = VILLAGE_MC_OBJECTS.find((o) => o.componentId === objId);
      if (found) {
        setDrawerObject(found);
        engineRef.current?.focusPosition?.(found.position);
      }
    } else if (focusId) {
      const found = VILLAGE_MC_OBJECTS.find((o) => o.componentId === focusId);
      if (found) {
        engineRef.current?.focusPosition?.(found.position);
      }
    } else if (agentId && worldState.agentStates[agentId]) {
      const st = worldState.agentStates[agentId];
      setSelectedAgentState(st);
      engineRef.current?.focusPosition?.(st.anchor);
    }
  }, [routeParams, agents.length]);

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
          setHoverLabel(`${hit.spec.label} · ${hit.spec.shortLabel}`);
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
  }, [fallback2D]); // Engine lifecycle mounts once per 2.5D/2D toggle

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
      engineRef.current.setPaused(false);
    }
  }, [fallback2D]);

  useEffect(() => {
    if (!subscribeVillageEvents) return undefined;
    return subscribeVillageEvents((entry) => {
      engineRef.current?.enqueueFxEvent?.(entry);
      const evType = String(entry?.event_type || '').toLowerCase();
      if (evType.startsWith('meeting.')) {
        const mid = entry?.redacted_payload?.meeting_id || entry?.entity_id;
        if (mid) {
          const ts = Date.now();
          setNowMs(ts);
          setSseMeetingExpiries((prev) => ({ ...prev, [mid]: ts + 15000 }));
        }
      }
    });
  }, [subscribeVillageEvents]);

  useEffect(() => {
    function onKeyDown(e) {
      if (e.key === 'Escape') {
        if (drawerObject) {
          setDrawerObject(null);
        } else if (selectedAgentState || selectedDept) {
          setSelectedAgentState(null);
          setSelectedDept(null);
        } else if (catalogOpen) {
          setCatalogOpen(false);
        }
      }
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [drawerObject, selectedAgentState, selectedDept, catalogOpen]);

  const agentsList = Object.values(worldState.agentStates);
  const totalAgents = agents.length || overview?.registered_agents_count || agentsList.length;

  const handleGpuChange = (val) => {
    if (val === 'fallback2d') {
      setFallback2D(true);
    } else {
      setFallback2D(false);
      setGpuMode(val);
    }
  };

  const handleOpenInboxDrawer = () => {
    const inboxSpec = VILLAGE_MC_OBJECTS.find((o) => o.componentId === 'mc.action_inbox');
    if (inboxSpec) handleSelectObject(inboxSpec);
  };

  return (
    <div
      className={embedded ? 'village-shell village-shell-embedded' : 'village-shell village-shell-fullbleed'}
      data-component-id="mc.village_3d"
    >
      {/* Full-bleed 2.5D Architectural Dollhouse Stage or 2D Fallback */}
      <div
        className={
          fallback2D
            ? 'village-canvas-box village-canvas-fallback-wrap'
            : embedded
              ? 'village-canvas-box village-canvas-embedded'
              : 'village-canvas-box village-canvas-fullbleed'
        }
      >
        {fallback2D ? (
          <Village2DFallbackMap
            worldState={worldState}
            onSelectObject={handleSelectObject}
            onSelectDepartment={handleSelectDepartment}
            onSelectAgent={handleSelectAgent}
            selectedObjectId={drawerObject?.componentId || ''}
          />
        ) : (
          <div ref={canvasWrapRef} className="village-canvas-mount village-canvas-mount-fullbleed" aria-label="Không gian Văn phòng 2.5D AI Village" />
        )}
      </div>

      {/* Floating Glass HUD Overlays (only in standalone fullbleed #/village) */}
      {!embedded ? (
        <FloatingHud
          overview={overview}
          tasks={tasks}
          agentsCount={totalAgents}
          activeMeetingsCount={(worldState.activeMeetings || []).length}
          connectionState={connectionState}
          lastSequence={lastSequence}
          gpuMode={gpuMode}
          fallback2D={fallback2D}
          onGpuChange={handleGpuChange}
          catalogOpen={catalogOpen}
          drawerOpen={Boolean(drawerObject)}
          onToggleCatalog={() => setCatalogOpen((prev) => !prev)}
          onFocusPreset={(preset) => engineRef.current?.focusCamera?.(preset)}
          onOpenInboxDrawer={handleOpenInboxDrawer}
          patrolActive={patrolActive}
          onTogglePatrol={() => {
            setPatrolStepIndex(0);
            setManualPatrolActive((prev) => !prev);
          }}
          refreshAll={refreshAll}
        />
      ) : null}

      {webglNotice ? <div className="state-box state-info v25-webgl-notice">{webglNotice}</div> : null}
      {hoverLabel ? <div className="village-hover-badge v25-hover-floating">{hoverLabel}</div> : null}

      {/* Collapsible Right ContextDrawer (contains 18 mc.* objects, 9 Departments, 23 AI Agents) */}
      {catalogOpen ? (
        <aside className="v25-glass v25-context-drawer" aria-label="Danh mục tương tác trong Làng 3D">
          <div className="v25-context-drawer-head">
            <strong>Danh mục Trụ sở</strong>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setCatalogOpen(false)}
            >
              Đóng
            </button>
          </div>

          <div className="v25-context-drawer-body">
            <h3>Đồ vật Mission Control ({VILLAGE_MC_OBJECTS.length})</h3>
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
          </div>
        </aside>
      ) : null}

      {/* Floating Department Card */}
      {selectedDept ? (
        <section className="panel v25-glass v25-floating-info-card" data-component-id="mc.department_card">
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

      {/* Floating Character Card */}
      {selectedAgentState ? (
        <section className="panel v25-glass v25-floating-info-card" data-component-id="mc.character_card">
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

      {/* Embedded 2D Drawer opening exact Mission Control components */}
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
                  onClick={() => engineRef.current?.focusPosition?.(drawerObject.position)}
                >
                  🎯 Focus vật thể
                </button>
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

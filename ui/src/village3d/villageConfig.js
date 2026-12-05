export const VILLAGE_PALETTE = {
  creamBg: '#FFF9F0',
  studioBg: '#F6EFE4',
  floorSlab: '#EFE3D0',
  plazaTile: '#FAF0E1',
  woodPath: '#E9D3B3',
  woodDark: '#C9AD86',
  textBrown: '#5B4E47',
  pastelPink: '#F8C8DC',
  pastelMint: '#C8E6D0',
  pastelLavender: '#DCD0F5',
  pastelBaby: '#CDE7F7',
  pastelButter: '#FFF0B5',
  pastelPeach: '#FADAC1',
  pastelSage: '#D2E5D3',
  pastelSky: '#CBE4F9',
  pastelLilac: '#E5D4F7',
  alertOrange: '#F59E0B',
  runningGreen: '#10B981',
  errorRed: '#EF4444',
};

export const STALE_QUEUED_THRESHOLD_MS = 5 * 60 * 1000;

export function isActivelyQueuedTask(task, nowMs = Date.now()) {
  if (!task || String(task.status || '').toUpperCase() !== 'QUEUED') {
    return false;
  }
  if (task.active_run_id) {
    return true;
  }
  const rawTs = task.updated_at || task.created_at;
  if (!rawTs) {
    return true;
  }
  const parsed = Date.parse(rawTs);
  if (Number.isNaN(parsed)) {
    return true;
  }
  return nowMs - parsed <= STALE_QUEUED_THRESHOLD_MS;
}

const DEPT_PASTEL_CYCLE = [
  '#F8C8DC',
  '#C8E6D0',
  '#DCD0F5',
  '#CDE7F7',
  '#FFF0B5',
  '#FADAC1',
  '#D2E5D3',
  '#CBE4F9',
  '#E5D4F7',
];

const DEPT_COLOR_MAP = {
  reception: '#C8E6D0',
  hr: '#F8C8DC',
  marketing: '#FADAC1',
  it: '#CDE7F7',
  vault: '#DCD0F5',
  qa: '#D2E5D3',
  service: '#CBE4F9',
  process: '#E5D4F7',
  resources: '#FFF0B5',
  orchestration: '#F8C8DC',
};

export const DEPT_VIETNAMESE_TITLES = {
  reception: 'Lễ tân & Tiếp nhận',
  hr: 'Nhân sự & Đội ngũ',
  marketing: 'Nghiên cứu & Nội dung',
  it: 'Kỹ thuật & Lập trình',
  vault: 'Kho Tri thức Vault',
  qa: 'Kiểm định Chất lượng',
  service: 'Thiết kế & Tài liệu',
  process: 'Quy trình & Tiến độ',
  resources: 'Tài nguyên & Chi phí',
};

/**
 * Fixed 34m x 26m Architectural Dollhouse Cutaway Floorplan.
 * Row North (z=-8.8): reception (-12), hr (-4), marketing (+4), it (+12)
 * Row Center (z=0):   vault (-12), Master Hub (-4), Glass Meeting Room (+4), qa (+12)
 * Row South (z=+8.8): service (-12), process (-4), resources (+4), Server & Ops (+12)
 */
export const DOLLHOUSE_ROOM_SLOTS = {
  reception: {
    center: [-12, 0, -8.8],
    size: [7.2, 6.0],
    doorFace: 'south',
    facingYaw: 0,
    propKind: 'reception_counter',
  },
  hr: {
    center: [-4, 0, -8.8],
    size: [7.2, 6.0],
    doorFace: 'south',
    facingYaw: 0,
    propKind: 'talent_board',
  },
  marketing: {
    center: [4, 0, -8.8],
    size: [7.2, 6.0],
    doorFace: 'south',
    facingYaw: 0,
    propKind: 'studio_desk',
  },
  it: {
    center: [12, 0, -8.8],
    size: [7.2, 6.0],
    doorFace: 'south',
    facingYaw: 0,
    propKind: 'dev_rack',
  },
  vault: {
    center: [-12, 0, 0],
    size: [7.2, 6.6],
    doorFace: 'ns',
    facingYaw: Math.PI / 2,
    propKind: 'vault_archive',
  },
  qa: {
    center: [12, 0, 0],
    size: [7.2, 6.6],
    doorFace: 'ns',
    facingYaw: -Math.PI / 2,
    propKind: 'qa_bench',
  },
  service: {
    center: [-12, 0, 8.8],
    size: [7.2, 6.0],
    doorFace: 'north',
    facingYaw: Math.PI,
    propKind: 'design_easel',
  },
  process: {
    center: [-4, 0, 8.8],
    size: [7.2, 6.0],
    doorFace: 'north',
    facingYaw: Math.PI,
    propKind: 'kanban_wall',
  },
  resources: {
    center: [4, 0, 8.8],
    size: [7.2, 6.0],
    doorFace: 'north',
    facingYaw: Math.PI,
    propKind: 'quota_console',
  },
};

const AGENT_VISUAL_PROFILES = {
  'core.master': { model: '/assets/characters/character-knight.glb', scale: 1.06, roleTag: 'Master' },
  'reception.intake_clerk': { model: '/assets/characters/character-female-b.glb', scale: 0.98, roleTag: 'Intake' },
  'reception.intake_analyst': { model: '/assets/characters/character-male-a.glb', scale: 1.0, roleTag: 'Triage' },
  'hr.talent_specialist': { model: '/assets/characters/character-female-a.glb', scale: 0.99, roleTag: 'Talent' },
  'hr.role_architect': { model: '/assets/characters/character-male-c.glb', scale: 1.02, roleTag: 'Risk/HR' },
  'marketing.research_writer': { model: '/assets/characters/character-female-d.glb', scale: 1.0, roleTag: 'Research' },
  'marketing.data_analyst': { model: '/assets/characters/character-male-f.glb', scale: 0.97, roleTag: 'Data' },
  'marketing.copywriter': { model: '/assets/characters/character-female-f.glb', scale: 0.96, roleTag: 'Copy' },
  'it.artifact_worker': { model: '/assets/characters/character-worker.glb', scale: 1.0, roleTag: 'Artifact' },
  'it.frontend_engineer': { model: '/assets/characters/character-female-c.glb', scale: 0.98, roleTag: 'Frontend' },
  'it.backend_architect': { model: '/assets/characters/character-robot.glb', scale: 1.04, roleTag: 'Backend' },
  'service.delivery_coordinator': { model: '/assets/characters/character-female-e.glb', scale: 0.99, roleTag: 'Delivery' },
  'service.ui_designer': { model: '/assets/characters/character-female-a.glb', scale: 0.97, roleTag: 'UI/UX' },
  'service.doc_intelligence': { model: '/assets/characters/character-male-d.glb', scale: 1.0, roleTag: 'Doc AI' },
  'qa.verification_auditor': { model: '/assets/characters/character-male-e.glb', scale: 1.01, roleTag: 'QA Lead' },
  'qa.security_auditor': { model: '/assets/characters/character-knight.glb', scale: 0.98, roleTag: 'SecOps' },
  'qa.e2e_verifier': { model: '/assets/characters/character-robot.glb', scale: 0.97, roleTag: 'E2E QA' },
  'vault.archive_curator': { model: '/assets/characters/character-female-e.glb', scale: 1.0, roleTag: 'Archive' },
  'vault.knowledge_curator': { model: '/assets/characters/character-male-b.glb', scale: 0.98, roleTag: 'KB AI' },
  'process.workflow_auditor': { model: '/assets/characters/character-male-d.glb', scale: 1.0, roleTag: 'SOP' },
  'process.retrospective_coach': { model: '/assets/characters/character-female-b.glb', scale: 0.97, roleTag: 'Retro' },
  'resources.ledger_analyst': { model: '/assets/characters/character-male-b.glb', scale: 1.0, roleTag: 'Ledger' },
  'resources.quota_controller': { model: '/assets/characters/character-female-d.glb', scale: 0.97, roleTag: 'Quota' },
};

const KENNEY_POOL = [
  '/assets/characters/character-male-a.glb',
  '/assets/characters/character-female-a.glb',
  '/assets/characters/character-male-b.glb',
  '/assets/characters/character-female-b.glb',
  '/assets/characters/character-male-c.glb',
  '/assets/characters/character-female-c.glb',
  '/assets/characters/character-male-d.glb',
  '/assets/characters/character-female-d.glb',
  '/assets/characters/character-male-e.glb',
  '/assets/characters/character-female-e.glb',
  '/assets/characters/character-male-f.glb',
  '/assets/characters/character-female-f.glb',
  '/assets/characters/character-worker.glb',
  '/assets/characters/character-knight.glb',
  '/assets/characters/character-robot.glb',
];

// Up to 3 distinct desk slots inside each 7.2m x 6.0m room so teammates never overlap
export const ROOM_DESK_OFFSETS = [
  [-1.75, 0, -0.45],
  [1.75, 0, -0.45],
  [0, 0, 1.45],
];

export const VILLAGE_MC_OBJECTS = [
  // Central Master Command Hub (x=-4, z=0)
  {
    componentId: 'mc.master_desk',
    label: 'Bàn Master',
    shortLabel: 'Master',
    zone: 'master_hub',
    position: [-4.0, 0, -0.8],
    color: '#F8C8DC',
    propKind: 'desk',
    targetRoute: '#/chat',
    drawerKind: 'chat',
    drawerTab: '',
  },
  {
    componentId: 'mc.operations_monitor',
    label: 'Màn hình trung tâm',
    shortLabel: 'Monitor',
    zone: 'master_hub',
    position: [-4.0, 0, -2.5],
    color: '#CDE7F7',
    propKind: 'screen',
    targetRoute: '#/home',
    drawerKind: 'home',
    drawerTab: '',
  },
  {
    componentId: 'mc.global_search',
    label: 'Bảng tra cứu',
    shortLabel: 'Tra cứu',
    zone: 'master_hub',
    position: [-6.1, 0, -2.0],
    color: '#FFF0B5',
    propKind: 'kiosk',
    targetRoute: '#/home',
    drawerKind: 'search',
    drawerTab: '',
  },
  {
    componentId: 'mc.notifications',
    label: 'Chuông/đèn cảnh báo',
    shortLabel: 'Thông báo',
    zone: 'master_hub',
    position: [-6.1, 0, 1.8],
    color: '#FFF0B5',
    propKind: 'bell_post',
    targetRoute: '#/approvals?tab=notifications',
    drawerKind: 'approvals',
    drawerTab: 'notifications',
  },
  {
    componentId: 'mc.action_inbox',
    label: 'Khay thư',
    shortLabel: 'Action Inbox',
    zone: 'master_hub',
    position: [-1.9, 0, 1.8],
    color: '#F8C8DC',
    propKind: 'mailbox',
    targetRoute: '#/approvals?tab=inbox',
    drawerKind: 'approvals',
    drawerTab: 'inbox',
  },

  // Frosted Glass Meeting Room & Command Wall (x=+4, z=0)
  {
    componentId: 'mc.meeting_room',
    label: 'Bàn họp',
    shortLabel: 'Phòng họp',
    zone: 'meeting_glass',
    position: [4.0, 0, 0.2],
    color: '#DCD0F5',
    propKind: 'table_round',
    targetRoute: '#/meetings',
    drawerKind: 'meetings',
    drawerTab: '',
  },
  {
    componentId: 'mc.task_checklist',
    label: 'Bảng trắng',
    shortLabel: 'Checklist',
    zone: 'meeting_glass',
    position: [2.2, 0, -2.2],
    color: '#CDE7F7',
    propKind: 'board',
    targetRoute: '#/tasks?tab=checklist',
    drawerKind: 'tasks',
    drawerTab: 'checklist',
  },
  {
    componentId: 'mc.kanban',
    label: 'Bảng ghim công việc',
    shortLabel: 'Kanban',
    zone: 'meeting_glass',
    position: [5.8, 0, -2.2],
    color: '#FFF0B5',
    propKind: 'board',
    targetRoute: '#/tasks?tab=kanban',
    drawerKind: 'tasks',
    drawerTab: 'kanban',
  },

  // Process & Timing Wing (x=-4, z=+8.8)
  {
    componentId: 'mc.task_timing',
    label: 'Đồng hồ treo tường',
    shortLabel: 'Timing',
    zone: 'resources_bay',
    position: [2.1, 0, 6.8],
    color: '#FADAC1',
    propKind: 'clock',
    targetRoute: '#/tasks?tab=timing',
    drawerKind: 'tasks',
    drawerTab: 'timing',
  },
  {
    componentId: 'mc.scheduler',
    label: 'Lịch treo tường',
    shortLabel: 'Scheduler',
    zone: 'process_bay',
    position: [-5.9, 0, 6.8],
    color: '#C8E6D0',
    propKind: 'board_small',
    targetRoute: '#/tasks?tab=scheduler',
    drawerKind: 'tasks',
    drawerTab: 'scheduler',
  },
  {
    componentId: 'mc.activity_journal',
    label: 'Sổ nhật ký',
    shortLabel: 'Journal',
    zone: 'process_bay',
    position: [-2.1, 0, 6.8],
    color: '#E5D4F7',
    propKind: 'podium',
    targetRoute: '#/tasks?tab=journal',
    drawerKind: 'tasks',
    drawerTab: 'journal',
  },

  // QA & Vault West Wing (x=+12, z=0 and x=-12, z=0)
  {
    componentId: 'mc.qa_station',
    label: 'Bàn kiểm định',
    shortLabel: 'QA Station',
    zone: 'qa_room',
    position: [12.0, 0, -2.0],
    color: '#D2E5D3',
    propKind: 'desk_qa',
    targetRoute: '#/vault?tab=qa',
    drawerKind: 'vault',
    drawerTab: 'qa',
  },
  {
    componentId: 'mc.artifact_cabinet',
    label: 'Tủ hồ sơ',
    shortLabel: 'Vault',
    zone: 'vault_room',
    position: [-14.0, 0, -1.8],
    color: '#DCD0F5',
    propKind: 'cabinet',
    targetRoute: '#/vault?tab=cabinet',
    drawerKind: 'vault',
    drawerTab: 'cabinet',
  },
  {
    componentId: 'mc.comparison_board',
    label: 'Bảng đối chiếu',
    shortLabel: 'Đối chiếu',
    zone: 'vault_room',
    position: [-10.0, 0, -1.8],
    color: '#CDE7F7',
    propKind: 'board',
    targetRoute: '#/vault?tab=compare',
    drawerKind: 'vault',
    drawerTab: 'compare',
  },
  {
    componentId: 'mc.trash_restore',
    label: 'Thùng rác',
    shortLabel: 'Thùng rác',
    zone: 'vault_room',
    position: [-14.0, 0, 1.9],
    color: '#FADAC1',
    propKind: 'bin',
    targetRoute: '#/vault?tab=trash',
    drawerKind: 'vault',
    drawerTab: 'trash',
  },

  // Resources & South-East Server/Ops Wing (x=+4/+12, z=+8.8)
  {
    componentId: 'mc.usage_cost',
    label: 'Màn hình thống kê',
    shortLabel: 'Usage & Cost',
    zone: 'resources_bay',
    position: [5.9, 0, 6.8],
    color: '#FFF0B5',
    propKind: 'screen',
    targetRoute: '#/resources?tab=usage',
    drawerKind: 'resources',
    drawerTab: 'usage',
  },
  {
    componentId: 'mc.engine_status',
    label: 'Tủ máy chủ',
    shortLabel: 'Engine',
    zone: 'ops_station',
    position: [10.3, 0, 8.8],
    color: '#CBE4F9',
    propKind: 'server_rack',
    targetRoute: '#/resources?tab=engines',
    drawerKind: 'resources',
    drawerTab: 'engines',
  },
  {
    componentId: 'mc.provider_manager',
    label: 'Bảng cấu hình',
    shortLabel: 'BYOK & Cài đặt',
    zone: 'ops_station',
    position: [13.7, 0, 8.8],
    color: '#E5D4F7',
    propKind: 'kiosk',
    targetRoute: '#/resources?tab=providers',
    drawerKind: 'resources',
    drawerTab: 'providers',
  },
];

export function computeDepartmentLayout(departments = []) {
  const list = Array.isArray(departments) ? departments : [];
  if (list.length === 0) return [];

  return list.map((dept, index) => {
    const slot = DOLLHOUSE_ROOM_SLOTS[dept.department_id] || {
      center: [-12 + (index % 4) * 8, 0, 8.8],
      size: [7.2, 6.0],
      doorFace: 'north',
      facingYaw: 0,
      propKind: 'studio_desk',
    };
    const color = DEPT_COLOR_MAP[dept.department_id] || DEPT_PASTEL_CYCLE[index % DEPT_PASTEL_CYCLE.length];
    return {
      department_id: dept.department_id,
      name: dept.name || dept.department_id,
      displayTitle: DEPT_VIETNAMESE_TITLES[dept.department_id] || dept.name || dept.department_id,
      description: dept.description || '',
      status: dept.status || 'ACTIVE',
      agent_ids: dept.agent_ids || [],
      index,
      position: [...slot.center],
      size: [...slot.size],
      doorFace: slot.doorFace,
      facingYaw: slot.facingYaw,
      propKind: slot.propKind,
      color,
    };
  });
}

export function resolveCharacterVisual(agent, index = 0) {
  const id = agent?.agent_id || `agent_${index}`;
  const profile = AGENT_VISUAL_PROFILES[id];
  const modelUrl = profile?.model || KENNEY_POOL[index % KENNEY_POOL.length];
  const deptColor = DEPT_COLOR_MAP[agent?.department] || DEPT_PASTEL_CYCLE[index % DEPT_PASTEL_CYCLE.length];
  const isMaster = id === 'core.master' || agent?.system_role === 'orchestrator';
  return {
    agentId: id,
    modelUrl,
    scale: profile?.scale || 1.0,
    roleTag: profile?.roleTag || agent?.department || 'Worker',
    accentColor: deptColor,
    isMaster,
    badgeColor: isMaster ? '#F59E0B' : deptColor,
  };
}

export function deriveVillageWorldState({
  overview = null,
  tasks = [],
  departments = [],
  agents = [],
  meetings = [],
  actionInbox = [],
  notifications = [],
  engines = [],
  latestQaVerdict = null,
  recentMeetingIds = null,
  patrolStop = null,
  meetingPlaybackTick = 0,
}) {
  const taskById = new Map();
  (tasks || []).forEach((t) => {
    taskById.set(t.task_id, t);
  });

  const recentSet = recentMeetingIds instanceof Set ? recentMeetingIds : new Set(recentMeetingIds || []);
  const activeMeetings = (meetings || []).filter((m) => {
    if (recentSet.has(m.meeting_id)) return true;
    const st = String(m.status || '').toUpperCase();
    const isOpen = st && !['CLOSED', 'COMPLETED', 'DECIDED', 'CANCELLED'].includes(st);
    if (!isOpen) return false;
    const parentTask = m.task_id ? taskById.get(m.task_id) : null;
    const parentStatus = String(parentTask?.status || '').toUpperCase();
    if (parentTask && ['COMPLETED', 'FAILED', 'CANCELLED'].includes(parentStatus)) {
      return false;
    }
    return true;
  });
  const meetingParticipantIds = new Set();
  const meetingQuoteByAgent = new Map();
  let highlightedSpeakerId = null;
  activeMeetings.forEach((m) => {
    meetingParticipantIds.add('core.master');
    const plist = m.participant_ids || m.participant_agent_ids || [];
    plist.forEach((aid) => meetingParticipantIds.add(aid));
    const turns = Array.isArray(m.turns) ? m.turns : [];
    if (turns.length > 0) {
      const highlightedTurn = turns[meetingPlaybackTick % turns.length];
      const speakerId = highlightedTurn?.speaker_id || highlightedTurn?.speaker_agent_id;
      const turnText = highlightedTurn?.statement || highlightedTurn?.content || '';
      if (speakerId && turnText) {
        highlightedSpeakerId = speakerId;
        meetingQuoteByAgent.set(speakerId, `💬 ${String(turnText).slice(0, 34)}`);
      }
    } else {
      const nonMaster = plist.filter((aid) => aid !== 'core.master');
      if (nonMaster.length > 0 && !highlightedSpeakerId) {
        highlightedSpeakerId = nonMaster[meetingPlaybackTick % nonMaster.length];
      }
    }
  });

  const deptLayouts = computeDepartmentLayout(departments);
  const deptLayoutMap = new Map(deptLayouts.map((d) => [d.department_id, d]));

  // Detect active specialist departments first so Master physically walks to active rooms
  const runningDepts = [];
  (agents || []).forEach((ag) => {
    if (ag.agent_id === 'core.master') return;
    const assignedTask = ag.assigned_task_id ? taskById.get(ag.assigned_task_id) : null;
    const rt = String(ag.runtime_session_status || '').toUpperCase();
    const ts = String(assignedTask?.status || '').toUpperCase();
    if (['RUNNING', 'ACTIVE', 'BUSY', 'EXECUTING'].includes(rt) || ts === 'RUNNING') {
      const dLayout = deptLayoutMap.get(ag.department);
      if (dLayout) runningDepts.push(dLayout);
    }
  });
  const hasFreshQueuedTasks =
    Array.isArray(tasks) && tasks.length > 0
      ? tasks.some((t) => isActivelyQueuedTask(t))
      : (overview?.queued_tasks || 0) > 0;
  const hasActiveTasks = (overview?.active_tasks || 0) > 0;

  const agentStates = {};
  const agentsByDept = new Map();
  (agents || []).forEach((ag, idx) => {
    const visual = resolveCharacterVisual(ag, idx);
    const assignedTask = ag.assigned_task_id ? taskById.get(ag.assigned_task_id) : null;
    const runtimeStatus = String(ag.runtime_session_status || '').toUpperCase();
    const taskStatus = String(assignedTask?.status || '').toUpperCase();

    let villageState = 'IDLE';
    let animationClip = 'idle';
    let stateLabel = 'Rảnh (Idle)';

    if (visual.isMaster && patrolStop) {
      villageState = 'RUNNING';
      animationClip = 'interact-right';
      stateLabel = 'Đang tuần tra';
    } else if (meetingParticipantIds.has(ag.agent_id)) {
      villageState = 'IN_MEETING';
      animationClip = 'sit';
      stateLabel = 'Đang họp';
    } else if (['BLOCKED', 'FAILED', 'WAITING_APPROVAL', 'WAITING_INPUT'].includes(taskStatus)) {
      villageState = 'BLOCKED';
      animationClip = 'emote-no';
      stateLabel = taskStatus === 'FAILED' ? 'Gặp lỗi' : 'Chờ xử lý / Bị chặn';
    } else if (
      ['RUNNING', 'ACTIVE', 'BUSY', 'EXECUTING'].includes(runtimeStatus) ||
      taskStatus === 'RUNNING'
    ) {
      villageState = 'RUNNING';
      animationClip = 'interact-right';
      stateLabel = 'Đang thực thi';
    } else if (visual.isMaster && (hasActiveTasks || hasFreshQueuedTasks)) {
      villageState = 'RUNNING';
      animationClip = 'interact-right';
      stateLabel = hasActiveTasks ? 'Đang điều phối' : 'Đang lập kế hoạch';
    } else if (patrolStop && patrolStop.department_id && ag.department === patrolStop.department_id) {
      animationClip = 'interact-right';
      stateLabel = 'Đón Master kiểm tra';
    }

    // Assign exact Dollhouse coordinates inside Master Hub, Meeting Table, Patrol Doorway, or Room Desk slot
    let anchor = [-4.0, 0, 0.75];
    let yaw = 0;
    let masterCorridorDept = null;
    if (villageState === 'IN_MEETING') {
      const seatIndex = Array.from(meetingParticipantIds).indexOf(ag.agent_id);
      const seatAngle = (seatIndex / Math.max(1, meetingParticipantIds.size)) * Math.PI * 2;
      const seatRadius = 1.55 + Math.max(0, meetingParticipantIds.size - 10) * 0.08;
      anchor = [4.0 + Math.cos(seatAngle) * seatRadius, 0, 0.2 + Math.sin(seatAngle) * seatRadius];
      yaw = Math.atan2(4.0 - anchor[0], 0.2 - anchor[2]);
    } else if (visual.isMaster) {
      if (patrolStop?.targetPos) {
        anchor = patrolStop.targetPos;
        yaw = patrolStop.facingYaw ?? 0;
      } else if (hasActiveTasks && runningDepts.length > 0) {
        masterCorridorDept = runningDepts[meetingPlaybackTick % runningDepts.length];
        const dzOff =
          masterCorridorDept.doorFace === 'south'
            ? 2.15
            : masterCorridorDept.doorFace === 'north'
            ? -2.15
            : 0;
        anchor = [masterCorridorDept.position[0], 0, masterCorridorDept.position[2] + dzOff];
        yaw = masterCorridorDept.facingYaw ?? 0;
      } else if (hasFreshQueuedTasks) {
        anchor = [-12.0, 0, -5.8];
        yaw = Math.PI;
      } else {
        anchor = [-4.0, 0, 0.65];
        yaw = Math.PI;
      }
    } else {
      const dLayout = deptLayoutMap.get(ag.department);
      if (dLayout) {
        const siblings = agentsByDept.get(ag.department) || [];
        const localIdx = siblings.length;
        const slotOff = ROOM_DESK_OFFSETS[localIdx % ROOM_DESK_OFFSETS.length];
        const ringExtra = Math.floor(localIdx / ROOM_DESK_OFFSETS.length) * 0.55;
        anchor = [
          dLayout.position[0] + slotOff[0] + ringExtra,
          0,
          dLayout.position[2] + slotOff[2],
        ];
        yaw = dLayout.facingYaw;
      }
    }

    const bucket = agentsByDept.get(ag.department) || [];
    bucket.push(ag.agent_id);
    agentsByDept.set(ag.department, bucket);

    let speechText = '';
    if (villageState === 'IN_MEETING') {
      if (meetingQuoteByAgent.has(ag.agent_id)) {
        speechText = meetingQuoteByAgent.get(ag.agent_id);
      } else if (visual.isMaster) {
        speechText = '🤝 Chủ trì họp chốt phương án...';
      } else if (ag.agent_id === highlightedSpeakerId) {
        speechText = '💬 Báo cáo kết quả phòng ban...';
      }
    } else if (visual.isMaster && patrolStop) {
      speechText = patrolStop.speechText || `🔍 Kiểm tra: ${patrolStop.label}`;
    } else if (villageState === 'RUNNING') {
      if (visual.isMaster) {
        if (masterCorridorDept) {
          speechText = `🧭 Phối hợp: ${masterCorridorDept.shortName || masterCorridorDept.name}`;
        } else if (hasFreshQueuedTasks && !hasActiveTasks) {
          speechText = '🧠 Tiếp nhận & chia việc...';
        } else {
          speechText = '🧠 Đang điều phối...';
        }
      } else {
        speechText = `⚡ ${String(assignedTask?.title || 'Đang xử lý').slice(0, 26)}`;
      }
    } else if (patrolStop && patrolStop.department_id && ag.department === patrolStop.department_id) {
      speechText = '👋 Sẵn sàng báo cáo Master!';
    } else if (villageState === 'BLOCKED') {
      speechText = '⚠️ Cần kiểm tra';
    }

    agentStates[ag.agent_id] = {
      agent: ag,
      visual,
      villageState,
      animationClip,
      stateLabel,
      speechText,
      assignedTask,
      anchor,
      yaw,
    };
  });

  const pendingInboxCount = (actionInbox || []).length;
  const unreadNotificationCount = (notifications || []).filter((n) => !n.read).length;
  const pendingApprovals = overview?.pending_approvals_count || 0;

  let engineLedState = 'idle';
  let enginePill = '';
  if (Array.isArray(engines) && engines.length > 0) {
    const statuses = engines.map((e) => String(e.status || '').toUpperCase());
    if (statuses.some((s) => ['DEGRADED', 'UNAVAILABLE'].includes(s))) {
      engineLedState = 'warn';
      enginePill = '▲ Engine sự cố';
    } else if (statuses.some((s) => ['VERIFIED_AVAILABLE', 'ONLINE', 'HEALTHY'].includes(s))) {
      engineLedState = 'online';
      enginePill = '● Engine Online';
    }
  }

  const diegeticPills = {
    'mc.action_inbox': pendingApprovals > 0 ? `🔔 ${pendingApprovals} chờ duyệt` : '',
    'mc.meeting_room': activeMeetings.length > 0 ? `🤝 Đang họp (${activeMeetings.length})` : '',
    'mc.qa_station':
      latestQaVerdict === 'VERIFIED_PASS'
        ? '✓ QA PASS'
        : latestQaVerdict === 'VERIFIED_FAIL'
        ? '✕ QA FAIL'
        : '',
    'mc.engine_status': enginePill,
    'mc.operations_monitor': (overview?.active_tasks || 0) > 0 ? `⚡ ${overview.active_tasks} task chạy` : '',
  };

  return {
    departmentLayouts: deptLayouts,
    agentStates,
    activeMeetings,
    latestMeeting: (meetings || [])[0] || null,
    meetingParticipantIds: Array.from(meetingParticipantIds),
    hasAttentionRequired:
      pendingInboxCount > 0 ||
      (overview?.blocked_tasks || 0) > 0 ||
      (overview?.open_failed_tasks ?? overview?.failed_tasks ?? 0) > 0,
    pendingInboxCount,
    unreadNotificationCount,
    activeTasksCount: overview?.active_tasks || 0,
    diegeticPills,
    engineLedState,
  };
}

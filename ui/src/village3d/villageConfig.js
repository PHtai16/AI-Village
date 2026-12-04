export const VILLAGE_PALETTE = {
  creamBg: '#FFF9F0',
  meadow: '#DFF2E1',
  plazaTile: '#FAF0E1',
  woodPath: '#E9D3B3',
  woodDark: '#C9AD86',
  textBrown: '#625C62',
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
  hr: '#F8C8DC',
  resources: '#FFF0B5',
  service: '#CBE4F9',
  marketing: '#FADAC1',
  it: '#CDE7F7',
  reception: '#C8E6D0',
  process: '#E5D4F7',
  qa: '#D2E5D3',
  vault: '#DCD0F5',
  orchestration: '#F8C8DC',
};

const KENNEY_ROLE_MODELS = {
  'core.master': '/assets/characters/character-knight.glb',
  'hr.talent_specialist': '/assets/characters/character-female-a.glb',
  'resources.ledger_analyst': '/assets/characters/character-male-b.glb',
  'service.delivery_coordinator': '/assets/characters/character-female-c.glb',
  'marketing.research_writer': '/assets/characters/character-female-d.glb',
  'it.artifact_worker': '/assets/characters/character-worker.glb',
  'reception.intake_clerk': '/assets/characters/character-female-b.glb',
  'process.workflow_auditor': '/assets/characters/character-male-d.glb',
  'qa.verification_auditor': '/assets/characters/character-male-e.glb',
  'vault.archive_curator': '/assets/characters/character-female-e.glb',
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

export const VILLAGE_MC_OBJECTS = [
  {
    componentId: 'mc.master_desk',
    label: 'Bàn Master',
    shortLabel: 'Master',
    zone: 'plaza_center',
    position: [0, 0, -1.6],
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
    zone: 'plaza_center',
    position: [0, 0, -4.4],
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
    zone: 'plaza_center',
    position: [-2.8, 0, -3.5],
    color: '#FFF0B5',
    propKind: 'kiosk',
    targetRoute: '#/home',
    drawerKind: 'search',
    drawerTab: '',
  },
  {
    componentId: 'mc.meeting_room',
    label: 'Bàn họp',
    shortLabel: 'Phòng họp',
    zone: 'meeting_gazebo',
    position: [-4.5, 0, 3.8],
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
    zone: 'command_east',
    position: [5.4, 0, -2.5],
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
    zone: 'command_east',
    position: [6.8, 0, -0.3],
    color: '#FFF0B5',
    propKind: 'board',
    targetRoute: '#/tasks?tab=kanban',
    drawerKind: 'tasks',
    drawerTab: 'kanban',
  },
  {
    componentId: 'mc.task_timing',
    label: 'Đồng hồ treo tường',
    shortLabel: 'Timing',
    zone: 'command_east',
    position: [7.1, 0, 2.2],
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
    zone: 'command_east',
    position: [5.4, 0, 4.4],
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
    zone: 'command_east',
    position: [3.2, 0, 5.4],
    color: '#E5D4F7',
    propKind: 'podium',
    targetRoute: '#/tasks?tab=journal',
    drawerKind: 'tasks',
    drawerTab: 'journal',
  },
  {
    componentId: 'mc.notifications',
    label: 'Chuông/đèn cảnh báo',
    shortLabel: 'Thông báo',
    zone: 'plaza_south',
    position: [-1.4, 0, 5.4],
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
    zone: 'plaza_south',
    position: [1.0, 0, 5.4],
    color: '#F8C8DC',
    propKind: 'mailbox',
    targetRoute: '#/approvals?tab=inbox',
    drawerKind: 'approvals',
    drawerTab: 'inbox',
  },
  {
    componentId: 'mc.qa_station',
    label: 'Bàn kiểm định',
    shortLabel: 'QA Station',
    zone: 'vault_west',
    position: [-7.2, 0, 1.5],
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
    zone: 'vault_west',
    position: [-7.4, 0, -1.2],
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
    zone: 'vault_west',
    position: [-6.1, 0, -3.7],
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
    zone: 'vault_west',
    position: [-8.9, 0, -0.1],
    color: '#FADAC1',
    propKind: 'bin',
    targetRoute: '#/vault?tab=trash',
    drawerKind: 'vault',
    drawerTab: 'trash',
  },
  {
    componentId: 'mc.usage_cost',
    label: 'Màn hình thống kê',
    shortLabel: 'Usage & Cost',
    zone: 'server_north',
    position: [3.2, 0, -5.2],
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
    zone: 'server_north',
    position: [5.4, 0, -5.2],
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
    zone: 'server_north',
    position: [-4.2, 0, -5.3],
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
  const count = list.length;
  const radius = count > 8 ? 19.5 : 17.5;
  // Distribute in a welcoming 290-degree village ring leaving front vista open (+Z)
  const startAngle = Math.PI * 0.72;
  const arcSpan = Math.PI * 1.56;

  return list.map((dept, index) => {
    const t = count === 1 ? 0.5 : index / (count - 1);
    const angle = startAngle + t * arcSpan;
    const x = Math.cos(angle) * radius;
    const z = Math.sin(angle) * radius;
    const facingYaw = Math.atan2(-x, -z);
    const color = DEPT_COLOR_MAP[dept.department_id] || DEPT_PASTEL_CYCLE[index % DEPT_PASTEL_CYCLE.length];
    return {
      department_id: dept.department_id,
      name: dept.name || dept.department_id,
      description: dept.description || '',
      status: dept.status || 'ACTIVE',
      agent_ids: dept.agent_ids || [],
      index,
      angle,
      position: [x, 0, z],
      facingYaw,
      color,
      walkwayMidpoint: [x * 0.54, 0.03, z * 0.54],
      walkwayLength: Math.max(2, radius - 10.2),
    };
  });
}

export function resolveCharacterVisual(agent, index = 0) {
  const id = agent?.agent_id || `agent_${index}`;
  const modelUrl = KENNEY_ROLE_MODELS[id] || KENNEY_POOL[index % KENNEY_POOL.length];
  const deptColor = DEPT_COLOR_MAP[agent?.department] || DEPT_PASTEL_CYCLE[index % DEPT_PASTEL_CYCLE.length];
  const isMaster = id === 'core.master' || agent?.system_role === 'orchestrator';
  return {
    agentId: id,
    modelUrl,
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
}) {
  const taskById = new Map();
  (tasks || []).forEach((t) => {
    taskById.set(t.task_id, t);
  });

  const activeMeetings = (meetings || []).filter((m) => {
    const st = String(m.status || '').toUpperCase();
    return st && !['CLOSED', 'COMPLETED', 'DECIDED', 'CANCELLED'].includes(st);
  });
  const meetingParticipantIds = new Set();
  activeMeetings.forEach((m) => {
    (m.participant_ids || m.participant_agent_ids || []).forEach((aid) => meetingParticipantIds.add(aid));
  });

  const deptLayouts = computeDepartmentLayout(departments);
  const deptLayoutMap = new Map(deptLayouts.map((d) => [d.department_id, d]));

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

    if (meetingParticipantIds.has(ag.agent_id)) {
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
    } else if (visual.isMaster && (overview?.active_tasks || 0) > 0) {
      villageState = 'RUNNING';
      animationClip = 'interact-right';
      stateLabel = 'Đang điều phối';
    }

    // Compute real world anchor based on department cottage or Plaza/Meeting Gazebo
    let anchor = [1.4, 0, -1.6];
    let yaw = 0;
    if (villageState === 'IN_MEETING') {
      const seatIndex = Array.from(meetingParticipantIds).indexOf(ag.agent_id);
      const seatAngle = (seatIndex / Math.max(1, meetingParticipantIds.size)) * Math.PI * 2;
      anchor = [-4.5 + Math.cos(seatAngle) * 1.45, 0, 3.8 + Math.sin(seatAngle) * 1.45];
      yaw = Math.atan2(-4.5 - anchor[0], 3.8 - anchor[2]);
    } else if (visual.isMaster) {
      anchor = [0.1, 0, -0.5];
      yaw = 0;
    } else {
      const dLayout = deptLayoutMap.get(ag.department);
      if (dLayout) {
        const siblings = agentsByDept.get(ag.department) || [];
        const localIdx = siblings.length;
        const offsetX = (localIdx % 2 === 0 ? -1.1 : 1.1) * (Math.floor(localIdx / 2) + 1) * 0.85;
        anchor = [
          dLayout.position[0] + Math.cos(dLayout.facingYaw) * offsetX,
          0,
          dLayout.position[2] - Math.sin(dLayout.facingYaw) * offsetX,
        ];
        yaw = dLayout.facingYaw;
      }
    }

    const bucket = agentsByDept.get(ag.department) || [];
    bucket.push(ag.agent_id);
    agentsByDept.set(ag.department, bucket);

    agentStates[ag.agent_id] = {
      agent: ag,
      visual,
      villageState,
      animationClip,
      stateLabel,
      assignedTask,
      anchor,
      yaw,
    };
  });

  const pendingInboxCount = (actionInbox || []).length;
  const unreadNotificationCount = (notifications || []).filter((n) => !n.read).length;

  return {
    departmentLayouts: deptLayouts,
    agentStates,
    activeMeetings,
    latestMeeting: (meetings || [])[0] || null,
    meetingParticipantIds: Array.from(meetingParticipantIds),
    hasAttentionRequired:
      pendingInboxCount > 0 || (overview?.blocked_tasks || 0) > 0 || (overview?.failed_tasks || 0) > 0,
    pendingInboxCount,
    unreadNotificationCount,
    activeTasksCount: overview?.active_tasks || 0,
  };
}

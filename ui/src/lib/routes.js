export const NAV_ROUTES = [
  { id: 'home', path: '#/home', label: 'Tổng quan', icon: 'home' },
  { id: 'village', path: '#/village', label: 'Làng Văn phòng 3D', icon: 'village' },
  { id: 'chat', path: '#/chat', label: 'Chat Master', icon: 'chat' },
  { id: 'tasks', path: '#/tasks', label: 'Công việc & Kanban', icon: 'tasks' },
  { id: 'agents', path: '#/agents', label: 'Nhân sự & Phòng ban', icon: 'agents' },
  { id: 'meetings', path: '#/meetings', label: 'Phòng họp', icon: 'meetings' },
  { id: 'approvals', path: '#/approvals', label: 'Action Inbox & Duyệt', icon: 'approvals' },
  { id: 'vault', path: '#/vault', label: 'Kho Vault & QA', icon: 'vault' },
  { id: 'resources', path: '#/resources', label: 'Tài nguyên & Kết nối', icon: 'resources' },
  { id: 'skills', path: '#/skills', label: 'Kỹ năng', icon: 'skills' },
];

export const MISSION_CONTROL_COMPONENT_MAP = {
  'mc.task_checklist': '#/tasks?tab=checklist',
  'mc.kanban': '#/tasks?tab=kanban',
  'mc.operations_monitor': '#/home',
  'mc.usage_cost': '#/resources?tab=usage',
  'mc.task_timing': '#/tasks?tab=timing',
  'mc.notifications': '#/approvals?tab=notifications',
  'mc.action_inbox': '#/approvals?tab=inbox',
  'mc.scheduler': '#/tasks?tab=scheduler',
  'mc.meeting_room': '#/meetings',
  'mc.qa_station': '#/vault?tab=qa',
  'mc.artifact_cabinet': '#/vault?tab=cabinet',
  'mc.comparison_board': '#/vault?tab=compare',
  'mc.activity_journal': '#/tasks?tab=journal',
  'mc.engine_status': '#/resources?tab=engines',
  'mc.provider_manager': '#/resources?tab=providers',
  'mc.trash_restore': '#/vault?tab=trash',
  'mc.global_search': '#/home',
  'mc.settings_governance': '#/resources?tab=settings',
  'mc.master_desk': '#/chat',
};

export function parseHashRoute(hashValue) {
  const raw = (hashValue || '#/home').replace(/^#/, '');
  const [pathPart, queryPart] = raw.split('?');
  const cleaned = pathPart.replace(/^\/+/, '') || 'home';
  const params = new URLSearchParams(queryPart || '');
  return {
    route: cleaned,
    params,
  };
}

export function navigateTo(targetPath) {
  const normalized = targetPath.startsWith('#') ? targetPath : `#${targetPath.startsWith('/') ? '' : '/'}${targetPath}`;
  window.location.hash = normalized;
}

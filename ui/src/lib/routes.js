export const PRIMARY_NAV_ITEMS = [
  {
    id: 'workspace',
    path: '#/workspace',
    label: 'Workspace',
    description: 'Giao việc cho Master và theo dõi toàn bộ quá trình Role -> Subagent -> Skill realtime',
    matchRoutes: ['workspace', 'home', 'chat', 'tasks', 'village'],
  },
  {
    id: 'flows',
    path: '#/flows',
    label: 'Flow Library',
    description: 'Lưu, tìm kiếm, chạy lại, cải tiến có phiên bản và rollback quy trình',
    matchRoutes: ['flows', 'skills'],
  },
  {
    id: 'system',
    path: '#/system',
    label: 'System',
    description: 'Role -> Subagent -> Skill, Bộ não dự án, Phê duyệt, Vault QA, Tài nguyên và Cài đặt',
    matchRoutes: ['system', 'agents', 'approvals', 'vault', 'meetings', 'resources'],
  },
];

export const NAV_GROUPS = [
  { id: 'main', label: 'Không gian làm việc' },
];

export const NAV_ROUTES = [
  { id: 'workspace', path: '#/workspace', label: 'Workspace', icon: 'home', group: 'main', description: 'Không gian điều phối Multi-Agent trực tiếp và 2.5D' },
  { id: 'flows', path: '#/flows', label: 'Flow Library', icon: 'skills', group: 'main', description: 'Thư viện quy trình tái sử dụng có phiên bản và sổ kinh nghiệm' },
  { id: 'system', path: '#/system', label: 'System', icon: 'resources', group: 'main', description: 'Nhân sự 3 tầng, Bộ não dự án, Phê duyệt, Vault QA và Tài nguyên' },
];

const EXTRA_ROUTE_META = {
  home: { id: 'home', path: '#/home', label: 'Tổng quan', description: 'Bảng điều phối nhanh, việc cần duyệt và dòng sự kiện' },
  chat: { id: 'chat', path: '#/chat', label: 'Chat Master', description: 'Giao việc cho Master, theo dõi checklist và can thiệp tức thời' },
  tasks: { id: 'tasks', path: '#/tasks', label: 'Công việc & Kanban', description: 'Chẩn đoán lỗi Run, Checklist bước thật, Timing và Nhật ký sự kiện' },
  village: { id: 'village', path: '#/village', label: 'Làng Văn phòng 3D', description: 'Không gian trực quan 2.5D phản chiếu trạng thái thật' },
  approvals: { id: 'approvals', path: '#/approvals', label: 'Action Inbox & Duyệt', description: 'Phê duyệt hành động nhạy cảm và phân loại thông báo' },
  vault: { id: 'vault', path: '#/vault', label: 'Kho Vault & QA', description: 'Kiểm định SHA-256, đối chiếu phiên bản và khôi phục tệp' },
  agents: { id: 'agents', path: '#/agents', label: 'Nhân sự & Phòng ban', description: 'Hồ sơ Agent tĩnh và trạng thái phiên Runtime thực tế' },
  meetings: { id: 'meetings', path: '#/meetings', label: 'Phòng họp', description: 'Biên bản họp đa Agent, phản biện và quyết định Master' },
  skills: { id: 'skills', path: '#/skills', label: 'Kỹ năng', description: 'Thư viện kỹ năng tự học và benchmark QA' },
  resources: { id: 'resources', path: '#/resources', label: 'Tài nguyên & Kết nối', description: 'Đo lường token, chi phí Provider, BYOK và Governance' },
};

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

export function getRouteMeta(routeId) {
  return NAV_ROUTES.find((r) => r.id === routeId) || EXTRA_ROUTE_META[routeId] || NAV_ROUTES[0];
}

export function parseHashRoute(hashValue) {
  const raw = (hashValue || '#/workspace').replace(/^#/, '');
  const [pathPart, queryPart] = raw.split('?');
  const cleaned = pathPart.replace(/^\/+/, '') || 'workspace';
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

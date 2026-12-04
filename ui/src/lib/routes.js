export const NAV_GROUPS = [
  { id: 'operations', label: 'Điều hành' },
  { id: 'control', label: 'Kiểm soát & Sự cố' },
  { id: 'team', label: 'Nhân sự & Tri thức' },
  { id: 'system', label: 'Hệ thống' },
];

export const NAV_ROUTES = [
  { id: 'home', path: '#/home', label: 'Tổng quan', icon: 'home', group: 'operations', description: 'Bảng điều phối nhanh, việc cần duyệt và dòng sự kiện' },
  { id: 'chat', path: '#/chat', label: 'Chat Master', icon: 'chat', group: 'operations', description: 'Giao việc cho Master, theo dõi checklist và can thiệp tức thời' },
  { id: 'tasks', path: '#/tasks', label: 'Công việc & Kanban', icon: 'tasks', group: 'operations', description: 'Chẩn đoán lỗi Run, Checklist bước thật, Timing và Nhật ký sự kiện' },
  { id: 'village', path: '#/village', label: 'Làng Văn phòng 3D', icon: 'village', group: 'operations', description: 'Không gian trực quan 3D phản chiếu trạng thái thật' },
  { id: 'approvals', path: '#/approvals', label: 'Action Inbox & Duyệt', icon: 'approvals', group: 'control', description: 'Phê duyệt hành động nhạy cảm và phân loại thông báo' },
  { id: 'vault', path: '#/vault', label: 'Kho Vault & QA', icon: 'vault', group: 'control', description: 'Kiểm định SHA-256, đối chiếu phiên bản và khôi phục tệp' },
  { id: 'agents', path: '#/agents', label: 'Nhân sự & Phòng ban', icon: 'agents', group: 'team', description: 'Hồ sơ Agent tĩnh và trạng thái phiên Runtime thực tế' },
  { id: 'meetings', path: '#/meetings', label: 'Phòng họp', icon: 'meetings', group: 'team', description: 'Biên bản họp đa Agent, phản biện và quyết định Master' },
  { id: 'skills', path: '#/skills', label: 'Kỹ năng', icon: 'skills', group: 'team', description: 'Thư viện kỹ năng tự học Phương án C và benchmark QA' },
  { id: 'resources', path: '#/resources', label: 'Tài nguyên & Kết nối', icon: 'resources', group: 'system', description: 'Đo lường token, chi phí Provider, BYOK và Governance' },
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

export function getRouteMeta(routeId) {
  return NAV_ROUTES.find((r) => r.id === routeId) || NAV_ROUTES[0];
}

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

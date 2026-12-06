const _API_TOKEN_STORAGE_KEY = 'aiv_api_token';

export function getApiToken() {
  try {
    return window.sessionStorage.getItem(_API_TOKEN_STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

export function setApiToken(token) {
  try {
    const cleaned = String(token || '').trim();
    if (cleaned) {
      window.sessionStorage.setItem(_API_TOKEN_STORAGE_KEY, cleaned);
    } else {
      window.sessionStorage.removeItem(_API_TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage unavailability safely
  }
}

export class ApiError extends Error {
  constructor(status, errorCode, message, detail = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.errorCode = errorCode;
    this.detail = detail;
  }
}

async function requestJson(url, options = {}) {
  const token = getApiToken();
  const headers = {
    Accept: 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...(options.headers || {}),
  };

  let response;
  try {
    response = await fetch(url, {
      ...options,
      headers,
    });
  } catch (err) {
    throw new ApiError(0, 'NETWORK_OFFLINE', err?.message || 'Không thể kết nối tới backend API.');
  }

  const contentType = response.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');
  const body = isJson ? await response.json().catch(() => null) : await response.text().catch(() => '');

  if (!response.ok) {
    const detail = body && typeof body === 'object' ? body.detail || body : null;
    const errorCode =
      (detail && typeof detail === 'object' && detail.error_code) || `HTTP_${response.status}`;
    const msg =
      (detail && typeof detail === 'object' && detail.message) ||
      (typeof detail === 'string' && detail) ||
      `Yêu cầu thất bại (${response.status}).`;
    throw new ApiError(response.status, errorCode, msg, detail);
  }

  return body;
}

export const apiClient = {
  getOverview: () => requestJson('/api/v1/overview'),
  search: (q, entityType = '') => {
    const params = new URLSearchParams({ q: q || '' });
    if (entityType) params.set('entity_type', entityType);
    return requestJson(`/api/v1/search?${params.toString()}`);
  },
  listProjects: () => requestJson('/api/v1/projects'),
  createProject: (payload) => requestJson('/api/v1/projects', { method: 'POST', body: JSON.stringify(payload) }),
  listConversations: () => requestJson('/api/v1/conversations'),
  getConversation: (id) => requestJson(`/api/v1/conversations/${encodeURIComponent(id)}`),
  sendChatMessage: (payload) => requestJson('/api/v1/chat/messages', { method: 'POST', body: JSON.stringify(payload) }),
  listTasks: (filters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '') params.set(k, String(v));
    });
    const qs = params.toString();
    return requestJson(`/api/v1/tasks${qs ? `?${qs}` : ''}`);
  },
  submitTask: (payload) => requestJson('/api/v1/tasks', { method: 'POST', body: JSON.stringify(payload) }),
  getTask: (id) => requestJson(`/api/v1/tasks/${encodeURIComponent(id)}`),
  getTaskChecklist: (id) => requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/checklist`),
  getTaskTiming: (id) => requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/timing`),
  getTaskTimeline: (id) => requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/timeline`),
  getTaskRuns: (id) => requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/runs`),
  getTaskQa: (id) => requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/qa`),
  getTaskDeliverables: (id) => requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/deliverables`),
  getTaskHandoffs: (id) => requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/handoffs`),
  getTaskResources: (id) => requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/resources`),
  transitionTask: (id, payload) =>
    requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/transition`, { method: 'POST', body: JSON.stringify(payload) }),
  resolveTaskIncident: (id, payload) =>
    requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/resolve-incident`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  interruptTask: (id, payload) =>
    requestJson(`/api/v1/tasks/${encodeURIComponent(id)}/interrupt`, { method: 'POST', body: JSON.stringify(payload) }),
  listTimeline: (filters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '') params.set(k, String(v));
    });
    return requestJson(`/api/v1/timeline?${params.toString()}`);
  },
  listNotifications: (unreadOnly = false) =>
    requestJson(`/api/v1/notifications?unread_only=${unreadOnly ? 'true' : 'false'}`),
  ackNotification: (id) => requestJson(`/api/v1/notifications/${encodeURIComponent(id)}/ack`, { method: 'POST' }),
  listActionInbox: () => requestJson('/api/v1/action-inbox'),
  listApprovals: (status = '') =>
    requestJson(`/api/v1/approvals${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  decideApproval: (id, payload) =>
    requestJson(`/api/v1/approvals/${encodeURIComponent(id)}/decide`, { method: 'POST', body: JSON.stringify(payload) }),
  listDepartments: () => requestJson('/api/v1/departments'),
  listAgents: () => requestJson('/api/v1/agents'),
  listMeetings: (taskId = '') =>
    requestJson(`/api/v1/meetings${taskId ? `?task_id=${encodeURIComponent(taskId)}` : ''}`),
  getMeetingDetail: (id) => requestJson(`/api/v1/meetings/${encodeURIComponent(id)}`),
  getScheduler: () => requestJson('/api/v1/scheduler'),
  listSkills: () => requestJson('/api/v1/skills'),
  listSkillCatalog: (q = '') =>
    requestJson(`/api/v1/skills/catalog${q ? `?q=${encodeURIComponent(q)}` : ''}`),
  uploadFile: async (file) => {
    const form = new FormData();
    form.append('file', file);
    let response;
    try {
      response = await fetch('/api/v1/uploads', {
        method: 'POST',
        headers: { Accept: 'application/json' },
        body: form,
      });
    } catch (err) {
      throw new ApiError(0, 'NETWORK_OFFLINE', err?.message || 'Không thể tải tệp lên server.');
    }
    const body = await response.json().catch(() => null);
    if (!response.ok) {
      const detail = body && typeof body === 'object' ? body.detail || body : null;
      const msg =
        (detail && typeof detail === 'object' && detail.message) ||
        (typeof detail === 'string' && detail) ||
        `Tải tệp thất bại (${response.status}).`;
      throw new ApiError(response.status, `HTTP_${response.status}`, msg, detail);
    }
    return body;
  },
  getSystemResources: (filters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => {
      if (v) params.set(k, String(v));
    });
    const qs = params.toString();
    return requestJson(`/api/v1/resources/usage${qs ? `?${qs}` : ''}`);
  },
  listEngineStatuses: (check = false) => requestJson(`/api/v1/engines/status?check=${check ? 'true' : 'false'}`),
  getProviderCatalog: () => requestJson('/api/v1/providers/catalog'),
  discoverProviderModels: (payload) =>
    requestJson('/api/v1/providers/models/discover', { method: 'POST', body: JSON.stringify(payload) }),
  listConnections: () => requestJson('/api/v1/providers/connections'),
  createConnection: (payload) =>
    requestJson('/api/v1/providers/connections', { method: 'POST', body: JSON.stringify(payload) }),
  updateConnection: (providerId, connectionId, payload) =>
    requestJson(`/api/v1/providers/connections/${encodeURIComponent(providerId)}/${encodeURIComponent(connectionId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  checkConnection: (connectionId) =>
    requestJson(`/api/v1/providers/connections/${encodeURIComponent(connectionId)}/check`, { method: 'POST' }),
  getSettings: () => requestJson('/api/v1/settings'),
  updateSettings: (payload) =>
    requestJson('/api/v1/settings', { method: 'PATCH', body: JSON.stringify(payload) }),
  listArtifacts: (taskId = '') =>
    requestJson(`/api/v1/artifacts${taskId ? `?task_id=${encodeURIComponent(taskId)}` : ''}`),
  previewArtifact: (id) => requestJson(`/api/v1/artifacts/${encodeURIComponent(id)}/preview`),
  compareArtifacts: (leftId, rightId) =>
    requestJson('/api/v1/artifacts/compare', {
      method: 'POST',
      body: JSON.stringify({ left_artifact_id: leftId, right_artifact_id: rightId }),
    }),
  trashArtifact: (id, reason = 'Move to trash') =>
    requestJson(`/api/v1/artifacts/${encodeURIComponent(id)}/trash`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  listTrash: () => requestJson('/api/v1/trash'),
  restoreArtifact: (id) => requestJson(`/api/v1/trash/${encodeURIComponent(id)}/restore`, { method: 'POST' }),
  purgeArtifact: (id, approvalId = null) =>
    requestJson(`/api/v1/trash/${encodeURIComponent(id)}/purge`, {
      method: 'POST',
      body: JSON.stringify({ reason: 'Operator permanent purge', approval_id: approvalId }),
    }),
  bulkTrashAction: (payload) =>
    requestJson('/api/v1/trash/bulk-trash', { method: 'POST', body: JSON.stringify(payload) }),
  listFlows: (q = '') =>
    requestJson(`/api/v1/flows${q ? `?q=${encodeURIComponent(q)}` : ''}`),
  getFlowDetail: (flowId) => requestJson(`/api/v1/flows/${encodeURIComponent(flowId)}`),
  createFlow: (payload) =>
    requestJson('/api/v1/flows', { method: 'POST', body: JSON.stringify(payload) }),
  saveTaskAsFlow: (taskId, payload = {}) =>
    requestJson(`/api/v1/tasks/${encodeURIComponent(taskId)}/save-flow`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createFlowDraftVersion: (flowId, payload) =>
    requestJson(`/api/v1/flows/${encodeURIComponent(flowId)}/versions`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  transitionFlowVersion: (flowId, versionId, payload) =>
    requestJson(
      `/api/v1/flows/${encodeURIComponent(flowId)}/versions/${encodeURIComponent(versionId)}/status`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),
  rollbackFlowVersion: (flowId, targetVersionId) =>
    requestJson(`/api/v1/flows/${encodeURIComponent(flowId)}/rollback`, {
      method: 'POST',
      body: JSON.stringify({ target_version_id: targetVersionId }),
    }),
  runFlow: (flowId, payload = {}) =>
    requestJson(`/api/v1/flows/${encodeURIComponent(flowId)}/run`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listLedgers: (kind = '') =>
    requestJson(`/api/v1/ledgers${kind ? `?kind=${encodeURIComponent(kind)}` : ''}`),
  recordTechnicalError: (payload) =>
    requestJson('/api/v1/ledgers/technical-error', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  recordQualityFeedback: (payload) =>
    requestJson('/api/v1/ledgers/quality-feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getProjectBrain: (projectId = 'default') =>
    requestJson(`/api/v1/brain/${encodeURIComponent(projectId)}`),
  saveProjectBrain: (projectId = 'default', markdown = '') =>
    requestJson(`/api/v1/brain/${encodeURIComponent(projectId)}`, {
      method: 'PUT',
      body: JSON.stringify({ markdown }),
    }),
  getLearningOverview: () => requestJson('/api/v1/learning/overview'),
  listLearningExperiences: (filters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '') params.set(k, String(v));
    });
    const qs = params.toString();
    return requestJson(`/api/v1/learning/experiences${qs ? `?${qs}` : ''}`);
  },
  listLearningCapabilities: (filters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '') params.set(k, String(v));
    });
    const qs = params.toString();
    return requestJson(`/api/v1/learning/capabilities${qs ? `?${qs}` : ''}`);
  },
  runCapabilityAssessment: (scope = 'full_village') =>
    requestJson('/api/v1/learning/assessments', {
      method: 'POST',
      body: JSON.stringify({ scope }),
    }),
  listLearningCampaigns: (status = '') =>
    requestJson(`/api/v1/learning/campaigns${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  getLearningCampaignDetail: (campaignId) =>
    requestJson(`/api/v1/learning/campaigns/${encodeURIComponent(campaignId)}`),
  createLearningCampaign: (payload) =>
    requestJson('/api/v1/learning/campaigns', { method: 'POST', body: JSON.stringify(payload) }),
  generateCampaignWave: (campaignId, payload = {}) =>
    requestJson(`/api/v1/learning/campaigns/${encodeURIComponent(campaignId)}/generate-wave`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  startLearningCampaign: (campaignId, payload = {}) =>
    requestJson(`/api/v1/learning/campaigns/${encodeURIComponent(campaignId)}/start`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  pauseLearningCampaign: (campaignId, reason = 'Tạm dừng từ giao diện.') =>
    requestJson(`/api/v1/learning/campaigns/${encodeURIComponent(campaignId)}/pause`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  resumeLearningCampaign: (campaignId, executeMode = 'background') =>
    requestJson(`/api/v1/learning/campaigns/${encodeURIComponent(campaignId)}/resume`, {
      method: 'POST',
      body: JSON.stringify({ execute_mode: executeMode }),
    }),
  cancelLearningCampaign: (campaignId, reason = 'Hủy từ giao diện.') =>
    requestJson(`/api/v1/learning/campaigns/${encodeURIComponent(campaignId)}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  analyzeLearningPatterns: (minOccurrences = 2) =>
    requestJson('/api/v1/learning/patterns/analyze', {
      method: 'POST',
      body: JSON.stringify({ min_occurrences: minOccurrences }),
    }),
  extractLearningSkills: (minOccurrences = 2, department = null) =>
    requestJson('/api/v1/learning/skills/extract', {
      method: 'POST',
      body: JSON.stringify({ min_occurrences: minOccurrences, department }),
    }),
  listLearningKnowledge: (q = '', department = '') => {
    const params = new URLSearchParams();
    if (q) params.set('q', q);
    if (department) params.set('department', department);
    const qs = params.toString();
    return requestJson(`/api/v1/learning/knowledge${qs ? `?${qs}` : ''}`);
  },
  listSkillCompatibility: (skillId = '') =>
    requestJson(`/api/v1/learning/compatibility${skillId ? `?skill_id=${encodeURIComponent(skillId)}` : ''}`),
  reviewAndBenchmarkSkill: (skillId, version, payload = {}) =>
    requestJson(`/api/v1/skills/${encodeURIComponent(skillId)}/${encodeURIComponent(version)}/review-and-benchmark`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  activateSkillVersion: (skillId, version, payload) =>
    requestJson(`/api/v1/skills/${encodeURIComponent(skillId)}/${encodeURIComponent(version)}/activate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  rollbackSkillVersion: (skillId, payload = {}) =>
    requestJson(`/api/v1/skills/${encodeURIComponent(skillId)}/rollback`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  disableSkillVersion: (skillId, payload) =>
    requestJson(`/api/v1/skills/${encodeURIComponent(skillId)}/disable`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getSkillHealth: (skillId) =>
    requestJson(`/api/v1/skills/${encodeURIComponent(skillId)}/health`),
};

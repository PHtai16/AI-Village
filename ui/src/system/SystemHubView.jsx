import { useEffect, useMemo, useState } from 'react';
import { ApprovalCenterView } from '../approvals/ApprovalCenterView.jsx';
import { LoadingState, StatusBadge } from '../components/StateBanner.jsx';
import { ResourceAndSettingsView } from '../dashboard/ResourceAndSettingsView.jsx';
import { SkillLibraryView } from '../dashboard/SkillLibraryView.jsx';
import { TaskDashboardView } from '../dashboard/TaskDashboardView.jsx';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { LearningHubView } from './LearningHubView.jsx';
import { MeetingRoomView } from '../meetings/MeetingRoomView.jsx';
import { VaultView } from '../vault/VaultView.jsx';

const SUBTABS = [
  { id: 'workforce', label: 'Đội ngũ & Kỹ năng' },
  { id: 'learning', label: 'Học tập & Năng lực' },
  { id: 'brain', label: 'Bộ nhớ dự án (Brain)' },
  { id: 'approvals', label: 'Duyệt & Hộp thư' },
  { id: 'vault', label: 'Kho Vault & QA' },
  { id: 'meetings', label: 'Phòng họp' },
  { id: 'tasks', label: 'Lịch sử Task' },
  { id: 'resources', label: 'Tài nguyên & Kết nối' },
];

export function SystemHubView({ routeParams }) {
  const { agents, departments, projects } = useMissionControl();
  const requestedTab = routeParams?.get?.('tab') || 'workforce';
  const [tab, setTab] = useState(
    SUBTABS.some((item) => item.id === requestedTab) ? requestedTab : 'workforce'
  );

  useEffect(() => {
    const next = routeParams?.get?.('tab');
    if (next && SUBTABS.some((item) => item.id === next)) {
      setTab(next);
    }
  }, [routeParams]);

  // Workforce 3-level tree state + Skills manifest toggle
  const [skillsCatalog, setSkillsCatalog] = useState(null);
  const [showRawSkills, setShowRawSkills] = useState(false);

  // Project Brain state
  const [projectId, setProjectId] = useState('default');
  const [brainMarkdown, setBrainMarkdown] = useState('');
  const [brainMeta, setBrainMeta] = useState(null);
  const [savingBrain, setSavingBrain] = useState(false);
  const [brainNotice, setBrainNotice] = useState(null);

  useEffect(() => {
    if (tab === 'workforce' && skillsCatalog === null) {
      apiClient
        .listSkills()
        .then((res) => setSkillsCatalog(res?.items || res || []))
        .catch(() => setSkillsCatalog([]));
    }
  }, [tab, skillsCatalog]);

  useEffect(() => {
    if (tab !== 'brain') return;
    setBrainNotice(null);
    apiClient
      .getProjectBrain(projectId)
      .then((res) => {
        setBrainMarkdown(res?.markdown || '');
        setBrainMeta(res);
      })
      .catch(() => {
        setBrainMarkdown('');
        setBrainMeta(null);
      });
  }, [tab, projectId]);

  const roleTree = useMemo(() => {
    const byDept = new Map();
    (departments || []).forEach((d) => {
      byDept.set(d.department_id, {
        department_id: d.department_id,
        name: d.name,
        purpose: d.purpose || '',
        subagents: [],
      });
    });
    (agents || []).forEach((ag) => {
      const deptId = ag.department || 'orchestration';
      if (!byDept.has(deptId)) {
        byDept.set(deptId, {
          department_id: deptId,
          name: deptId === 'orchestration' ? 'Master Điều phối' : deptId,
          purpose: 'Nhóm điều phối trung tâm',
          subagents: [],
        });
      }
      byDept.get(deptId).subagents.push(ag);
    });
    return Array.from(byDept.values()).filter((g) => g.subagents.length > 0);
  }, [departments, agents]);

  async function handleSaveBrain(e) {
    e.preventDefault();
    setSavingBrain(true);
    setBrainNotice(null);
    try {
      const saved = await apiClient.saveProjectBrain(projectId, brainMarkdown);
      setBrainMeta(saved);
      setBrainNotice({ ok: true, text: 'Đã lưu Bộ nhớ dự án (Markdown).' });
    } catch (err) {
      setBrainNotice({ ok: false, text: err.message || 'Không lưu được Brain.' });
    } finally {
      setSavingBrain(false);
    }
  }

  return (
    <div className="page-stack" data-component-id="mc.system_hub">
      <header className="panel ws-header">
        <div>
          <h1>Quản trị Hệ thống AI-Village</h1>
          <p className="muted-text">
            Cấu trúc phân cấp Role → Subagent → Skill, Bộ nhớ dự án Markdown, Duyệt rủi ro, Kho Vault và Tài nguyên kết nối.
          </p>
        </div>
        <div className="sys-subnav" role="tablist" aria-label="Phân khu Hệ thống">
          {SUBTABS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={tab === item.id}
              className={tab === item.id ? 'btn btn-primary btn-sm' : 'btn btn-secondary btn-sm'}
              onClick={() => setTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
      </header>

      {tab === 'workforce' && (
        <section className="page-stack">
          <div className="panel fl-pane-head">
            <div>
              <h2>Sơ đồ năng lực 3 tầng: Role (Phòng ban) → Subagent → Skill</h2>
              <p className="muted-text">
                Provider/Model chỉ là trí thông minh gắn để chạy Agent tại thời điểm thực thi, tách biệt hoàn toàn khỏi danh tính Role và Skill.
              </p>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setShowRawSkills((v) => !v)}
            >
              {showRawSkills ? 'Ẩn kho Skill chi tiết' : `Xem kho Skill (${skillsCatalog?.length || 0})`}
            </button>
          </div>

          {!roleTree.length ? (
            <LoadingState label="Đang tải sơ đồ Role & Subagent..." />
          ) : (
            <div className="sys-role-grid">
              {roleTree.map((role) => (
                <article key={role.department_id} className="panel sys-role-card">
                  <div className="ws-card-top">
                    <h3>{role.name}</h3>
                    <span className="pill-meta mono">{role.subagents.length} Subagent</span>
                  </div>
                  {role.purpose && <p className="muted-text">{role.purpose}</p>}

                  <div className="sys-subagent-list">
                    {role.subagents.map((ag) => {
                      const rawRt = String(ag.runtime_session_status || '').toUpperCase();
                      const isInactiveSession = !rawRt || ['CLOSED', 'FAILED', 'TERMINATED', 'CANCELLED'].includes(rawRt);
                      const liveBadgeStatus = isInactiveSession ? 'IDLE' : rawRt;
                      return (
                      <div key={ag.agent_id} className="sys-subagent-row">
                        <div className="ws-card-top">
                          <strong>{ag.name || ag.agent_id}</strong>
                          <StatusBadge status={liveBadgeStatus} />
                        </div>
                        <div className="muted-text mono">
                          {ag.agent_id}{ag.role ? ` · ${ag.role}` : ''}
                        </div>
                        {rawRt === 'FAILED' ? (
                          <div className="muted-text" style={{ fontSize: '0.75rem' }}>
                            Phiên gần nhất: FAILED
                          </div>
                        ) : null}
                        <div className="sys-model-badge">
                          Model tách rời: <span className="mono">{ag.model_id || ag.provider_id || 'Provider mặc định'}</span>
                        </div>
                        <div className="ws-skill-row">
                          {(ag.capabilities || [])
                            .slice(0, 6)
                            .map((sk) => (
                              <span key={sk} className="ws-skill-pill">
                                {sk}
                              </span>
                            ))}
                        </div>
                      </div>
                      );
                    })}
                  </div>
                </article>
              ))}
            </div>
          )}

          {showRawSkills && <SkillLibraryView />}
        </section>
      )}

      {tab === 'brain' && (
        <section className="panel page-stack">
          <div className="fl-pane-head">
            <div>
              <h2>Bộ nhớ dự án (Project Brain · Markdown)</h2>
              <p className="muted-text">
                Lưu mục tiêu dài hạn, ràng buộc thương hiệu và quyết định cốt lõi theo dạng Markdown thuần gọn.
              </p>
            </div>
            <label className="ws-toggle">
              Dự án:
              <select
                className="input-field"
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                aria-label="Chọn Project Brain"
              >
                <option value="default">Mặc định (default)</option>
                {(projects || []).map((p) => (
                  <option key={p.project_id} value={p.project_id}>
                    {p.name || p.project_id}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {brainNotice && (
            <div className={brainNotice.ok ? 'fl-notice fl-notice-ok' : 'fl-notice fl-notice-err'}>
              {brainNotice.text}
            </div>
          )}

          <form className="page-stack" onSubmit={handleSaveBrain}>
            <textarea
              className="input-field sys-brain-editor mono"
              rows={12}
              value={brainMarkdown}
              onChange={(e) => setBrainMarkdown(e.target.value)}
              placeholder="# Bối cảnh dự án&#10;- Đối tượng mục tiêu: ...&#10;- Ràng buộc kỹ thuật: ...&#10;- Quy chuẩn chất lượng: ..."
            />
            <div className="fl-pane-head">
              <span className="muted-text">
                {brainMeta?.updated_at ? `Cập nhật gần nhất: ${brainMeta.updated_at}` : 'Chưa có bản lưu'}
              </span>
              <button type="submit" className="btn btn-primary" disabled={savingBrain}>
                {savingBrain ? 'Đang lưu...' : 'Lưu Project Brain'}
              </button>
            </div>
          </form>
        </section>
      )}

      {tab === 'learning' && <LearningHubView onOpenSubtab={setTab} />}
      {tab === 'approvals' && <ApprovalCenterView routeParams={routeParams} />}
      {tab === 'vault' && <VaultView routeParams={routeParams} />}
      {tab === 'meetings' && <MeetingRoomView routeParams={routeParams} />}
      {tab === 'tasks' && <TaskDashboardView routeParams={routeParams} />}
      {tab === 'resources' && <ResourceAndSettingsView routeParams={routeParams} />}
    </div>
  );
}

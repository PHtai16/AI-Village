import { useEffect, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { navigateTo } from '../lib/routes.js';
import { EmptyState, ErrorState, LoadingState, StatusBadge } from '../components/StateBanner.jsx';

export function AgentExplorerView() {
  const [departments, setDepartments] = useState([]);
  const [agents, setAgents] = useState([]);
  const [selectedDept, setSelectedDept] = useState('');
  const [selectedAgentId, setSelectedAgentId] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [depts, ags] = await Promise.all([apiClient.listDepartments(), apiClient.listAgents()]);
        if (!cancelled) {
          setDepartments(depts || []);
          setAgents(ags || []);
          if (ags?.length) setSelectedAgentId(ags[0].agent_id);
        }
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) return <LoadingState label="Đang tải danh mục phòng ban và nhân sự..." />;
  if (error) return <ErrorState message={error} />;

  const visibleAgents = selectedDept ? agents.filter((a) => a.department === selectedDept) : agents;
  const selectedAgent = agents.find((a) => a.agent_id === selectedAgentId) || visibleAgents[0] || null;

  return (
    <div className="agents-view" data-component-id="mc.engine_status">
      <div className="page-header">
        <div>
          <h1>Agent &amp; Department Explorer</h1>
          <p className="muted-text">
            Tách biệt trạng thái đăng ký tĩnh (Registry) với trạng thái phiên thực thi sống (Runtime Session).
          </p>
        </div>
      </div>

      <section className="panel" aria-label="Chín phòng ban chức năng">
        <div className="panel-header">
          <h2>Phòng ban ({departments.length})</h2>
          {selectedDept ? (
            <button type="button" className="btn-link" onClick={() => setSelectedDept('')}>
              Hiện tất cả
            </button>
          ) : null}
        </div>
        <div className="dept-grid">
          {departments.map((d) => (
            <button
              key={d.department_id}
              type="button"
              className={selectedDept === d.department_id ? 'dept-card active' : 'dept-card'}
              onClick={() => setSelectedDept(selectedDept === d.department_id ? '' : d.department_id)}
            >
              <div className="row-title">
                <strong>{d.name}</strong>
                <StatusBadge status={d.status} />
              </div>
              <div className="muted-text">{d.description}</div>
              <div className="muted-text">Nhân sự: {d.agent_ids.length}</div>
            </button>
          ))}
        </div>
      </section>

      <div className="home-two-col" style={{ marginTop: '1rem' }}>
        <section className="panel" aria-label="Danh sách Agent">
          <h2>Nhân sự AI ({visibleAgents.length})</h2>
          {visibleAgents.length === 0 ? (
            <EmptyState title="Không có Agent trong phòng ban này" />
          ) : (
            <ul className="compact-list">
              {visibleAgents.map((ag) => (
                <li key={ag.agent_id}>
                  <button
                    type="button"
                    className={selectedAgent?.agent_id === ag.agent_id ? 'list-select active' : 'list-select'}
                    onClick={() => setSelectedAgentId(ag.agent_id)}
                  >
                    <div>
                      <strong>{ag.name}</strong> <span className="muted-text">({ag.agent_id})</span>
                      <div className="muted-text">
                        {ag.department} · {ag.role}
                      </div>
                    </div>
                    <div className="badge-stack">
                      <StatusBadge status={ag.registration_status} />
                      <StatusBadge status={ag.runtime_session_status || 'IDLE_NO_SESSION'} />
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="panel" aria-label="Chi tiết Agent">
          <h2>Chi tiết nhân sự &amp; Phiên Runtime</h2>
          {!selectedAgent ? (
            <EmptyState title="Chọn một Agent để xem chi tiết" />
          ) : (
            <dl className="metric-dl">
              <div>
                <dt>ID &amp; Vai trò</dt>
                <dd>
                  <code>{selectedAgent.agent_id}</code> ({selectedAgent.system_role})
                </dd>
              </div>
              <div>
                <dt>Registry Status (Tĩnh)</dt>
                <dd>
                  <StatusBadge status={selectedAgent.registration_status} /> (rev {selectedAgent.active_revision})
                </dd>
              </div>
              <div>
                <dt>Runtime Session Status (Thực tế)</dt>
                <dd>
                  <StatusBadge status={selectedAgent.runtime_session_status || 'NO_ACTIVE_SESSION'} />
                  {selectedAgent.runtime_session_id ? ` (${selectedAgent.runtime_session_id})` : ''}
                </dd>
              </div>
              <div>
                <dt>Provider / Model</dt>
                <dd>
                  {selectedAgent.provider_id} / {selectedAgent.model_id || 'Mặc định theo Connection'}
                </dd>
              </div>
              <div>
                <dt>Năng lực khai báo</dt>
                <dd>{selectedAgent.capabilities.join(', ') || '—'}</dd>
              </div>
              <div>
                <dt>Task đang gắn</dt>
                <dd>
                  {selectedAgent.assigned_task_id ? (
                    <button
                      type="button"
                      className="btn-link"
                      onClick={() => navigateTo(`#/tasks?task=${encodeURIComponent(selectedAgent.assigned_task_id)}`)}
                    >
                      {selectedAgent.assigned_task_id}
                    </button>
                  ) : (
                    'Không có'
                  )}
                </dd>
              </div>
            </dl>
          )}
        </section>
      </div>
    </div>
  );
}

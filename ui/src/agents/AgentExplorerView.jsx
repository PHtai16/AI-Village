import { useEffect, useMemo, useState } from 'react';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { getStatusExplanation } from '../lib/statusLabels.js';
import { AgentAvatar } from '../components/AgentAvatar.jsx';
import { EmptyState, ErrorState, LoadingState, StatusBadge } from '../components/StateBanner.jsx';

export function AgentExplorerView({ routeParams }) {
  const { departments, agents, loading, error } = useMissionControl();
  const [selectedDept, setSelectedDept] = useState(routeParams?.get('department') || '');
  const [selectedAgentId, setSelectedAgentId] = useState(routeParams?.get('agent') || '');
  const [runtimeFilter, setRuntimeFilter] = useState('ALL');
  const [agentQuery, setAgentQuery] = useState('');

  useEffect(() => {
    const paramDept = routeParams?.get('department');
    const paramAgent = routeParams?.get('agent');
    if (paramDept !== null && paramDept !== undefined) {
      setSelectedDept(paramDept);
    }
    if (paramAgent) {
      setSelectedAgentId(paramAgent);
    }
  }, [routeParams]);

  useEffect(() => {
    if (!selectedAgentId && agents.length > 0) {
      setSelectedAgentId(agents[0].agent_id);
    }
  }, [agents, selectedAgentId]);

  const visibleAgents = useMemo(() => {
    const q = agentQuery.trim().toLowerCase();
    return agents.filter((ag) => {
      if (selectedDept && ag.department !== selectedDept) return false;
      const rt = String(ag.runtime_session_status || 'IDLE_NO_SESSION').toUpperCase();
      if (runtimeFilter === 'ACTIVE' && (rt === 'IDLE_NO_SESSION' || rt === 'NO_ACTIVE_SESSION')) return false;
      if (runtimeFilter === 'IDLE' && rt !== 'IDLE_NO_SESSION' && rt !== 'NO_ACTIVE_SESSION') return false;
      if (q) {
        return (
          ag.name.toLowerCase().includes(q) ||
          ag.agent_id.toLowerCase().includes(q) ||
          ag.role.toLowerCase().includes(q) ||
          ag.department.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [agents, selectedDept, runtimeFilter, agentQuery]);

  if (loading && departments.length === 0) return <LoadingState label="Đang tải danh mục phòng ban và nhân sự..." />;
  if (error && departments.length === 0) return <ErrorState message={error} />;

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
              <div className="muted-text tabular-nums">Nhân sự: {d.agent_ids.length}</div>
            </button>
          ))}
        </div>
      </section>

      <div className="home-two-col" style={{ marginTop: '1rem' }}>
        <section className="panel" aria-label="Danh sách Agent">
          <div className="panel-header">
            <h2>Nhân sự AI ({visibleAgents.length})</h2>
            <div className="filter-bar">
              <div className="filter-chips" role="group" aria-label="Lọc trạng thái hoạt động Agent">
                {[
                  { id: 'ALL', label: 'Tất cả' },
                  { id: 'ACTIVE', label: 'Đang hoạt động' },
                  { id: 'IDLE', label: 'Nhàn rỗi' },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    className={runtimeFilter === opt.id ? 'filter-chip active' : 'filter-chip'}
                    onClick={() => setRuntimeFilter(opt.id)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
              <input
                type="search"
                aria-label="Lọc nhân sự AI"
                placeholder="Tìm tên, ID hoặc vai trò..."
                value={agentQuery}
                onChange={(e) => setAgentQuery(e.target.value)}
              />
            </div>
          </div>
          {visibleAgents.length === 0 ? (
            <EmptyState title="Không có Agent phù hợp bộ lọc" />
          ) : (
            <ul className="compact-list">
              {visibleAgents.map((ag) => (
                <li key={ag.agent_id}>
                  <button
                    type="button"
                    className={selectedAgent?.agent_id === ag.agent_id ? 'list-select active' : 'list-select'}
                    onClick={() => setSelectedAgentId(ag.agent_id)}
                  >
                    <div className="row-title">
                      <AgentAvatar
                        name={ag.name}
                        agentId={ag.agent_id}
                        runtimeStatus={ag.runtime_session_status}
                      />
                      <div>
                        <strong>{ag.name}</strong> <span className="muted-text mono">({ag.agent_id})</span>
                        <div className="muted-text">
                          {ag.department} · {ag.role}
                        </div>
                        {String(ag.runtime_session_status || '').toUpperCase() === 'FAILED' ? (
                          <div className="muted-text" style={{ fontSize: '0.75rem' }}>
                            Phiên gần nhất: FAILED
                          </div>
                        ) : null}
                      </div>
                    </div>
                    <div className="badge-stack">
                      <StatusBadge status={ag.registration_status} />
                      <StatusBadge
                        status={
                          !ag.runtime_session_status ||
                          ['CLOSED', 'FAILED', 'TERMINATED', 'CANCELLED'].includes(
                            String(ag.runtime_session_status).toUpperCase()
                          )
                            ? 'IDLE_NO_SESSION'
                            : ag.runtime_session_status
                        }
                      />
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
                  <div className="muted-text" style={{ marginTop: '0.2rem' }}>
                    {getStatusExplanation(selectedAgent.runtime_session_status || 'NO_ACTIVE_SESSION')}
                  </div>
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
                <dd>
                  {selectedAgent.capabilities.length ? (
                    <div className="chip-row" style={{ justifyContent: 'flex-end' }}>
                      {selectedAgent.capabilities.map((cap) => (
                        <span key={cap} className="chip">
                          {cap}
                        </span>
                      ))}
                    </div>
                  ) : (
                    '—'
                  )}
                </dd>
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

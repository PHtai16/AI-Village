import { VILLAGE_MC_OBJECTS } from './villageConfig.js';
import { StatusBadge } from '../components/StateBanner.jsx';

export function Village2DFallbackMap({
  worldState,
  onSelectObject,
  onSelectDepartment,
  onSelectAgent,
  selectedObjectId,
}) {
  const { departmentLayouts, agentStates, activeMeetings, pendingInboxCount, hasAttentionRequired } = worldState;
  const agentsList = Object.values(agentStates);

  return (
    <div className="village-fallback-map" data-component-id="mc.village_2d_fallback">
      <div className="fallback-banner">
        <strong>Chế độ Bản đồ Làng 2D (Fallback đồng bộ sự kiện thật)</strong>
        <span className="muted-text">
          Hiển thị cùng 18 đồ vật Mission Control, phòng ban động và trạng thái Agent thật mà không cần GPU 3D.
        </span>
      </div>

      <div className="fallback-grid">
        <section className="fallback-plaza panel">
          <h3>Quảng trường Trung tâm &amp; 18 Điểm tương tác Mission Control</h3>
          <div className="fallback-status-row">
            <span>Cuộc họp đang mở: {activeMeetings.length}</span>
            <span>Action Inbox: {pendingInboxCount}</span>
            <StatusBadge status={hasAttentionRequired ? 'WARNING' : 'ACTIVE'} />
          </div>
          <div className="mc-object-chips">
            {VILLAGE_MC_OBJECTS.map((obj) => (
              <button
                key={obj.componentId}
                type="button"
                className={selectedObjectId === obj.componentId ? 'village-chip active' : 'village-chip'}
                style={{ borderLeft: `5px solid ${obj.color}` }}
                onClick={() => onSelectObject(obj)}
              >
                <strong>{obj.label}</strong>
                <span className="mono">{obj.componentId}</span>
              </button>
            ))}
          </div>
        </section>

        <section className="fallback-depts panel">
          <h3>Cụm Phòng ban từ Agent Registry ({departmentLayouts.length})</h3>
          <div className="fallback-dept-cards">
            {departmentLayouts.map((dept) => {
              const deptAgents = agentsList.filter((st) => st.agent.department === dept.department_id);
              return (
                <div
                  key={dept.department_id}
                  className="fallback-cottage"
                  style={{ background: dept.color }}
                >
                  <button
                    type="button"
                    className="btn-link cottage-title-btn"
                    onClick={() => onSelectDepartment(dept)}
                  >
                    <strong>{dept.name}</strong>
                  </button>
                  <div className="muted-text">{dept.department_id}</div>
                  <div className="cottage-agents">
                    {deptAgents.length === 0 ? (
                      <span className="muted-text">Chưa có nhân sự chuyên trách</span>
                    ) : (
                      deptAgents.map((st) => (
                        <button
                          key={st.agent.agent_id}
                          type="button"
                          className="agent-pill-btn"
                          onClick={() => onSelectAgent(st)}
                        >
                          <span>{st.agent.name}</span>
                          <StatusBadge status={st.villageState} />
                        </button>
                      ))
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="cottage-master-bar">
            <strong>Master Điều phối Trung tâm:</strong>
            {agentsList
              .filter((st) => st.visual.isMaster)
              .map((st) => (
                <button
                  key={st.agent.agent_id}
                  type="button"
                  className="agent-pill-btn"
                  onClick={() => onSelectAgent(st)}
                >
                  <span>{st.agent.name}</span>
                  <StatusBadge status={st.villageState} />
                </button>
              ))}
          </div>
        </section>
      </div>
    </div>
  );
}

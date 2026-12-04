import { useEffect, useMemo, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { EmptyState, ErrorState, LoadingState, StatusBadge, formatDateTime } from '../components/StateBanner.jsx';

export function SkillLibraryView() {
  const { lastSequence } = useMissionControl();
  const [skills, setSkills] = useState([]);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    apiClient
      .listSkills()
      .then((res) => setSkills(res || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [lastSequence]);

  const visibleSkills = useMemo(() => {
    if (statusFilter === 'ALL') return skills;
    return skills.filter((s) => String(s.status).toUpperCase() === statusFilter);
  }, [skills, statusFilter]);

  if (loading) return <LoadingState label="Đang tải thư viện kỹ năng..." />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="skills-view" data-component-id="mc.skill_library">
      <div className="page-header">
        <div>
          <h1>Thư viện Kỹ năng (Skill Library)</h1>
          <p className="muted-text">
            Quản lý vòng đời kỹ năng tự học Phương án C, bản ứng viên và phiên bản đang kích hoạt.
          </p>
        </div>
        <div className="filter-chips" role="group" aria-label="Lọc trạng thái kỹ năng">
          {[
            { id: 'ALL', label: `Tất cả (${skills.length})` },
            { id: 'APPROVED', label: 'APPROVED' },
            { id: 'CANDIDATE', label: 'CANDIDATE' },
            { id: 'REJECTED', label: 'REJECTED' },
          ].map((opt) => (
            <button
              key={opt.id}
              type="button"
              className={statusFilter === opt.id ? 'filter-chip active' : 'filter-chip'}
              onClick={() => setStatusFilter(opt.id)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      <section className="panel">
        {visibleSkills.length === 0 ? (
          <EmptyState title="Chưa có kỹ năng nào phù hợp trong database" />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Skill ID</th>
                  <th>Tên</th>
                  <th>Phiên bản</th>
                  <th>Nhóm</th>
                  <th>Trạng thái</th>
                  <th>Cập nhật</th>
                </tr>
              </thead>
              <tbody>
                {visibleSkills.map((s) => (
                  <tr key={`${s.skill_id}-${s.version}`}>
                    <td className="mono">{s.skill_id}</td>
                    <td>
                      <strong>{s.name}</strong>
                      <div className="muted-text">{s.description}</div>
                    </td>
                    <td className="tabular-nums">
                      {s.version} {s.is_active_pointer ? <StatusBadge status="ACTIVE" /> : null}
                    </td>
                    <td>{s.category}</td>
                    <td>
                      <StatusBadge status={s.status} />
                    </td>
                    <td className="tabular-nums">{formatDateTime(s.updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

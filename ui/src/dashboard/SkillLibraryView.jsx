import { useEffect, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { EmptyState, ErrorState, LoadingState, StatusBadge, formatDateTime } from '../components/StateBanner.jsx';

export function SkillLibraryView() {
  const { lastSequence } = useMissionControl();
  const [skills, setSkills] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    apiClient
      .listSkills()
      .then((res) => setSkills(res || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [lastSequence]);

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
      </div>

      <section className="panel">
        {skills.length === 0 ? (
          <EmptyState title="Chưa có kỹ năng nào được đăng ký trong database" />
        ) : (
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
              {skills.map((s) => (
                <tr key={`${s.skill_id}-${s.version}`}>
                  <td className="mono">{s.skill_id}</td>
                  <td>
                    <strong>{s.name}</strong>
                    <div className="muted-text">{s.description}</div>
                  </td>
                  <td>
                    {s.version} {s.is_active_pointer ? <StatusBadge status="ACTIVE" /> : null}
                  </td>
                  <td>{s.category}</td>
                  <td>
                    <StatusBadge status={s.status} />
                  </td>
                  <td>{formatDateTime(s.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}

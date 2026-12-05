import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { EmptyState, ErrorState, LoadingState, StatusBadge, formatDateTime } from '../components/StateBanner.jsx';

export function SkillLibraryView() {
  const { lastSequence } = useMissionControl();
  const [skills, setSkills] = useState([]);
  const [compatRows, setCompatRows] = useState([]);
  const [healthBySkill, setHealthBySkill] = useState({});
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [actionNotice, setActionNotice] = useState(null);
  const [busyId, setBusyId] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadSkills = useCallback(async () => {
    try {
      const [listRes, compatRes] = await Promise.all([
        apiClient.listSkills(),
        apiClient.listSkillCompatibility().catch(() => []),
      ]);
      const skillRows = listRes || [];
      setSkills(skillRows);
      setCompatRows(compatRes || []);
      const uniqueIds = Array.from(new Set(skillRows.map((s) => s.skill_id)));
      const healthPairs = await Promise.all(
        uniqueIds.map(async (sid) => {
          try {
            const h = await apiClient.getSkillHealth(sid);
            return [sid, h];
          } catch {
            return [sid, null];
          }
        })
      );
      setHealthBySkill(Object.fromEntries(healthPairs));
      setError(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSkills();
  }, [loadSkills, lastSequence]);

  const visibleSkills = useMemo(() => {
    if (statusFilter === 'ALL') return skills;
    return skills.filter((s) => String(s.status).toUpperCase() === statusFilter);
  }, [skills, statusFilter]);

  async function handleRunBenchmark(s) {
    setBusyId(`${s.skill_id}@${s.version}`);
    try {
      const out = await apiClient.reviewAndBenchmarkSkill(s.skill_id, s.version, {});
      setActionNotice(
        `Đã kiểm định IT + QA cho ${s.skill_id}@${s.version}: benchmark=${out?.benchmark?.benchmark_status}, đề xuất=${out?.activation_proposal?.proposal_status}. Kiểm tra Approval Center để duyệt.`
      );
      await loadSkills();
    } catch (err) {
      setError(err?.message || 'Không chạy được benchmark.');
    } finally {
      setBusyId('');
    }
  }

  async function handleRollback(s) {
    setBusyId(`${s.skill_id}@${s.version}`);
    try {
      await apiClient.rollbackSkillVersion(s.skill_id, { reason: 'Operator rollback from Skill Library UI.' });
      setActionNotice(`Đã rollback ${s.skill_id} về phiên bản trước.`);
      await loadSkills();
    } catch (err) {
      setError(err?.message || 'Rollback không khả dụng (chưa có phiên bản trước).');
    } finally {
      setBusyId('');
    }
  }

  async function handleDisable(s) {
    setBusyId(`${s.skill_id}@${s.version}`);
    try {
      await apiClient.disableSkillVersion(s.skill_id, { version: s.version, reason: 'Disabled by operator.' });
      setActionNotice(`Đã tạm tắt ${s.skill_id}@${s.version}.`);
      await loadSkills();
    } catch (err) {
      setError(err?.message || 'Không tắt được skill.');
    } finally {
      setBusyId('');
    }
  }

  if (loading) return <LoadingState label="Đang tải thư viện kỹ năng..." />;
  if (error && skills.length === 0) return <ErrorState message={error} />;

  return (
    <div className="skills-view" data-component-id="mc.skill_library">
      <div className="page-header">
        <div>
          <h1>Thư viện Kỹ năng (Skill Library)</h1>
          <p className="muted-text">
            Quản lý vòng đời kỹ năng tự học Phương án C, benchmark A/B, tương thích model và rollback.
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

      {actionNotice ? <div className="panel muted-text" style={{ marginBottom: '12px' }}>{actionNotice}</div> : null}
      {error ? <ErrorState message={error} /> : null}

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
                  <th>Trạng thái</th>
                  <th>Sử dụng & Model</th>
                  <th>Cập nhật</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {visibleSkills.map((s) => {
                  const key = `${s.skill_id}@${s.version}`;
                  const health = healthBySkill[s.skill_id];
                  const compat = compatRows.filter((r) => r.skill_id === s.skill_id && r.skill_version === s.version);
                  const stUpper = String(s.status).toUpperCase();
                  return (
                    <tr key={`${s.skill_id}-${s.version}`}>
                      <td className="mono">{s.skill_id}</td>
                      <td>
                        <strong>{s.name}</strong>
                        <div className="muted-text">{s.description}</div>
                      </td>
                      <td className="tabular-nums">
                        {s.version} {s.is_active_pointer ? <StatusBadge status="ACTIVE" /> : null}
                      </td>
                      <td>
                        <StatusBadge status={s.status} />
                        {health?.degraded ? <div className="muted-text">Cảnh báo suy giảm</div> : null}
                      </td>
                      <td>
                        <div className="tabular-nums">
                          {health ? `${health.invocations_observed} lần gọi` : 'Chưa có lượt gọi'}
                        </div>
                        <div className="muted-text">
                          {compat.length > 0 ? compat.map((c) => `${c.provider_id}:${c.status}`).join(', ') : s.category}
                        </div>
                      </td>
                      <td className="tabular-nums">{formatDateTime(s.updated_at)}</td>
                      <td style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                        {stUpper === 'CANDIDATE' ? (
                          <button
                            type="button"
                            className="btn btn-secondary"
                            disabled={busyId === key}
                            onClick={() => handleRunBenchmark(s)}
                          >
                            Benchmark & Đề xuất
                          </button>
                        ) : null}
                        {stUpper === 'APPROVED' && s.is_active_pointer ? (
                          <>
                            <button
                              type="button"
                              className="btn btn-secondary"
                              disabled={busyId === key}
                              onClick={() => handleRollback(s)}
                            >
                              Rollback
                            </button>
                            <button
                              type="button"
                              className="btn btn-secondary"
                              disabled={busyId === key}
                              onClick={() => handleDisable(s)}
                            >
                              Tạm tắt
                            </button>
                          </>
                        ) : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

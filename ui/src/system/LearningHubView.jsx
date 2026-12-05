import { useCallback, useEffect, useMemo, useState } from 'react';
import { EmptyState, ErrorState, LoadingState, StatusBadge, formatDateTime } from '../components/StateBanner.jsx';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';

const LEVELS = ['ALL', 1, 2, 3, 4, 5, 6, 7];
const DEPTS = ['ALL', 'reception', 'marketing', 'service', 'it', 'qa', 'process', 'resources', 'hr', 'vault'];

function scoreLabel(val) {
  if (val === null || val === undefined) return 'Chưa đo';
  return `${Math.round(Number(val) * 100)}%`;
}

export function LearningHubView({ onOpenSubtab }) {
  const { lastSequence } = useMissionControl();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [busyMsg, setBusyMsg] = useState('');
  const [overview, setOverview] = useState(null);
  const [capabilities, setCapabilities] = useState([]);
  const [campaigns, setCampaigns] = useState([]);
  const [selectedCampId, setSelectedCampId] = useState('');
  const [campaignDetail, setCampaignDetail] = useState(null);
  const [experiences, setExperiences] = useState([]);
  const [knowledge, setKnowledge] = useState([]);
  const [compatRows, setCompatRows] = useState([]);

  const [levelFilter, setLevelFilter] = useState('ALL');
  const [deptFilter, setDeptFilter] = useState('ALL');
  const [newTitle, setNewTitle] = useState('Đợt train liên phòng ban');
  const [newDepts, setNewDepts] = useState('reception,marketing,service,it,qa,process');
  const [maxTasks, setMaxTasks] = useState(6);

  const loadAll = useCallback(async () => {
    try {
      const [ov, caps, cmps, exps, knw, cmpat] = await Promise.all([
        apiClient.getLearningOverview(),
        apiClient.listLearningCapabilities(),
        apiClient.listLearningCampaigns(),
        apiClient.listLearningExperiences({ limit: 30 }),
        apiClient.listLearningKnowledge('', ''),
        apiClient.listSkillCompatibility(),
      ]);
      setOverview(ov);
      setCapabilities(caps || []);
      setCampaigns(cmps || []);
      setExperiences(exps || []);
      setKnowledge(knw?.hits || []);
      setCompatRows(cmpat || []);
      if (!selectedCampId && cmps && cmps.length > 0) {
        setSelectedCampId(cmps[0].campaign_id);
      }
      setError(null);
    } catch (err) {
      setError(err?.message || 'Không tải được dữ liệu Continuous Learning.');
    } finally {
      setLoading(false);
    }
  }, [selectedCampId]);

  useEffect(() => {
    loadAll();
  }, [loadAll, lastSequence]);

  useEffect(() => {
    if (!selectedCampId) {
      setCampaignDetail(null);
      return;
    }
    apiClient
      .getLearningCampaignDetail(selectedCampId)
      .then((res) => setCampaignDetail(res))
      .catch(() => setCampaignDetail(null));
  }, [selectedCampId, lastSequence, campaigns.length]);

  const visibleCaps = useMemo(() => {
    return capabilities.filter((c) => {
      if (levelFilter !== 'ALL' && Number(c.level) !== Number(levelFilter)) return false;
      if (deptFilter !== 'ALL' && String(c.department).toLowerCase() !== deptFilter) return false;
      return true;
    });
  }, [capabilities, levelFilter, deptFilter]);

  async function runAction(label, fn) {
    setBusyMsg(label);
    try {
      await fn();
      await loadAll();
      if (selectedCampId) {
        const det = await apiClient.getLearningCampaignDetail(selectedCampId).catch(() => null);
        if (det) setCampaignDetail(det);
      }
    } catch (err) {
      setError(err?.message || 'Thao tác thất bại.');
    } finally {
      setBusyMsg('');
    }
  }

  async function handleCreateAndRun(e) {
    e.preventDefault();
    const depts = newDepts
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    await runAction('Đang tạo chiến dịch và khởi chạy nền...', async () => {
      const created = await apiClient.createLearningCampaign({
        title: newTitle.trim() || 'AI-Village Training Wave',
        goal: 'Tự sinh bài tập thực hành theo năng lực còn thiếu của các phòng ban.',
        target_departments: depts,
        max_tasks_per_wave: Number(maxTasks) || 6,
        auto_generate_wave: true,
      });
      const cid = created?.campaign?.campaign_id;
      if (cid) {
        setSelectedCampId(cid);
        await apiClient.startLearningCampaign(cid, { execute_mode: 'background' });
      }
    });
  }

  if (loading) return <LoadingState label="Đang tải dữ liệu học tập và năng lực..." />;
  if (error && !overview) return <ErrorState message={error} />;

  const costDisplay =
    overview?.total_actual_cost_usd === null || overview?.total_actual_cost_usd === undefined
      ? 'Không có dữ liệu từ Provider'
      : `$${Number(overview.total_actual_cost_usd).toFixed(4)}`;

  const tokensDisplay =
    overview?.total_measured_tokens === null || overview?.total_measured_tokens === undefined
      ? 'Không có dữ liệu từ Provider'
      : Number(overview.total_measured_tokens).toLocaleString('vi-VN');

  return (
    <div className="learning-hub-view" style={{ display: 'grid', gap: '16px' }}>
      <div className="page-header">
        <div>
          <h2>Trung tâm Học tập Liên tục & Năng lực</h2>
          <p className="muted-text">
            Theo dõi Experience thật, Ma trận năng lực 7 cấp, Chiến dịch train có checkpoint và Đề xuất Skill chờ duyệt.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={Boolean(busyMsg)}
            onClick={() => runAction('Đang đánh giá năng lực thực tế...', () => apiClient.runCapabilityAssessment())}
          >
            Đánh giá lại năng lực
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={Boolean(busyMsg)}
            onClick={() =>
              runAction('Đang trích xuất Skill Candidate...', () => apiClient.extractLearningSkills(2, null))
            }
          >
            Phân tích & Rút Skill
          </button>
          {typeof onOpenSubtab === 'function' ? (
            <button type="button" className="btn btn-secondary" onClick={() => onOpenSubtab('approvals')}>
              Mở Duyệt & Hộp thư
            </button>
          ) : null}
        </div>
      </div>

      {busyMsg ? <div className="panel muted-text">{busyMsg}</div> : null}
      {error ? <ErrorState message={error} /> : null}

      <section className="panel">
        <h3>Tổng quan Bộ nhớ Học tập</h3>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
            gap: '10px',
            marginTop: '10px',
          }}
        >
          <div className="panel" style={{ padding: '10px' }}>
            <div className="muted-text">Experiences</div>
            <strong className="tabular-nums">{overview?.experience_count ?? 0}</strong>
          </div>
          <div className="panel" style={{ padding: '10px' }}>
            <div className="muted-text">Capabilities đã xác minh</div>
            <strong className="tabular-nums">
              {((overview?.capabilities_by_status?.VERIFIED || 0) +
                (overview?.capabilities_by_status?.MASTERED || 0))}{' '}
              / {overview?.capability_count ?? 0}
            </strong>
          </div>
          <div className="panel" style={{ padding: '10px' }}>
            <div className="muted-text">Chiến dịch train</div>
            <strong className="tabular-nums">{overview?.campaign_count ?? 0}</strong>
          </div>
          <div className="panel" style={{ padding: '10px' }}>
            <div className="muted-text">Skill Approved / Candidate</div>
            <strong className="tabular-nums">
              {overview?.approved_skill_count ?? 0} / {overview?.candidate_skill_count ?? 0}
            </strong>
          </div>
          <div className="panel" style={{ padding: '10px' }}>
            <div className="muted-text">Tri thức (Knowledge)</div>
            <strong className="tabular-nums">{overview?.knowledge_entry_count ?? 0}</strong>
          </div>
          <div className="panel" style={{ padding: '10px' }}>
            <div className="muted-text">Tokens đo thực tế</div>
            <strong className="tabular-nums">{tokensDisplay}</strong>
          </div>
          <div className="panel" style={{ padding: '10px' }}>
            <div className="muted-text">Chi phí Provider</div>
            <strong>{costDisplay}</strong>
          </div>
        </div>
      </section>

      <section className="panel">
        <h3>Điều khiển Chiến dịch Train (Có giới hạn Quota & Checkpoint)</h3>
        <form
          onSubmit={handleCreateAndRun}
          style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'flex-end', marginTop: '8px' }}
        >
          <label style={{ display: 'grid', gap: '4px', minWidth: '220px', flex: '1 1 220px' }}>
            <span className="muted-text">Tên chiến dịch</span>
            <input value={newTitle} onChange={(e) => setNewTitle(e.target.value)} required />
          </label>
          <label style={{ display: 'grid', gap: '4px', minWidth: '240px', flex: '1 1 240px' }}>
            <span className="muted-text">Phòng ban mục tiêu</span>
            <input value={newDepts} onChange={(e) => setNewDepts(e.target.value)} />
          </label>
          <label style={{ display: 'grid', gap: '4px', width: '110px' }}>
            <span className="muted-text">Số task/đợt</span>
            <input
              type="number"
              min={1}
              max={20}
              value={maxTasks}
              onChange={(e) => setMaxTasks(Number(e.target.value))}
            />
          </label>
          <button type="submit" className="btn btn-primary" disabled={Boolean(busyMsg)}>
            Tạo & Chạy đợt mới
          </button>
        </form>

        {campaigns.length === 0 ? (
          <EmptyState title="Chưa có chiến dịch học tập nào." />
        ) : (
          <div className="table-scroll" style={{ marginTop: '12px' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Chiến dịch</th>
                  <th>Trạng thái</th>
                  <th>Tiến độ</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {campaigns.map((camp) => {
                  const prog = camp.progress || {};
                  const total = Number(prog.total || 0);
                  const completed = Number(prog.completed || 0);
                  const failed = Number(prog.failed || 0);
                  return (
                    <tr key={camp.campaign_id}>
                      <td>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => setSelectedCampId(camp.campaign_id)}
                        >
                          {camp.title}
                        </button>
                        <div className="muted-text mono">{camp.campaign_id}</div>
                        {camp.pause_reason ? <div className="muted-text">{camp.pause_reason}</div> : null}
                      </td>
                      <td>
                        <StatusBadge status={camp.status} />
                      </td>
                      <td className="tabular-nums">
                        {total > 0 ? `${completed} / ${total} hoàn thành (${failed} lỗi)` : 'Chưa sinh task'}
                      </td>
                      <td style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          disabled={Boolean(busyMsg)}
                          onClick={() =>
                            runAction('Đang sinh đợt task mới...', () =>
                              apiClient.generateCampaignWave(camp.campaign_id, {
                                max_tasks: camp.limits?.max_tasks_per_wave || 6,
                              })
                            )
                          }
                        >
                          Sinh thêm task
                        </button>
                        {camp.status === 'PAUSED' || camp.status === 'WAITING_FOR_RESOURCES' ? (
                          <button
                            type="button"
                            className="btn btn-primary"
                            disabled={Boolean(busyMsg)}
                            onClick={() =>
                              runAction('Đang tiếp tục từ checkpoint...', () =>
                                apiClient.resumeLearningCampaign(camp.campaign_id, 'background')
                              )
                            }
                          >
                            Tiếp tục
                          </button>
                        ) : camp.status === 'RUNNING' || camp.status === 'QUEUED' ? (
                          <button
                            type="button"
                            className="btn btn-secondary"
                            disabled={Boolean(busyMsg)}
                            onClick={() =>
                              runAction('Đang tạm dừng...', () => apiClient.pauseLearningCampaign(camp.campaign_id))
                            }
                          >
                            Tạm dừng
                          </button>
                        ) : (
                          <button
                            type="button"
                            className="btn btn-primary"
                            disabled={Boolean(busyMsg) || camp.status === 'CANCELLED'}
                            onClick={() =>
                              runAction('Đang chạy đợt...', () =>
                                apiClient.startLearningCampaign(camp.campaign_id, { execute_mode: 'background' })
                              )
                            }
                          >
                            Chạy đợt
                          </button>
                        )}
                        {camp.status !== 'CANCELLED' ? (
                          <button
                            type="button"
                            className="btn btn-secondary"
                            disabled={Boolean(busyMsg)}
                            onClick={() =>
                              runAction('Đang hủy chiến dịch...', () =>
                                apiClient.cancelLearningCampaign(camp.campaign_id)
                              )
                            }
                          >
                            Hủy
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {campaignDetail?.tasks?.length ? (
          <div style={{ marginTop: '12px' }}>
            <h4>Chi tiết task của {campaignDetail.campaign.title}</h4>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Đợt</th>
                    <th>Phòng ban</th>
                    <th>Năng lực / Stage</th>
                    <th>Trạng thái</th>
                    <th>Tóm tắt thực thi</th>
                  </tr>
                </thead>
                <tbody>
                  {campaignDetail.tasks.map((t) => (
                    <tr key={t.campaign_task_id}>
                      <td className="tabular-nums">W{t.wave_number}</td>
                      <td>{t.department}</td>
                      <td>
                        <div>{t.title}</div>
                        <div className="muted-text mono">
                          {t.capability_id} · {t.stage}
                        </div>
                      </td>
                      <td>
                        <StatusBadge status={t.status} />
                      </td>
                      <td>
                        <div>{t.outcome_summary || t.error_message || 'Đang chờ'}</div>
                        {t.runtime_task_id ? <div className="muted-text mono">{t.runtime_task_id}</div> : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}
      </section>

      <section className="panel">
        <div className="page-header">
          <div>
            <h3>Ma trận Năng lực 7 Cấp (Capability Center)</h3>
            <p className="muted-text">Tách bạch thiếu Skill, thiếu Tool hay thiếu năng lực Model.</p>
          </div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <select value={String(levelFilter)} onChange={(e) => setLevelFilter(e.target.value)}>
              {LEVELS.map((lv) => (
                <option key={String(lv)} value={String(lv)}>
                  {lv === 'ALL' ? 'Mọi Level' : `Level ${lv}`}
                </option>
              ))}
            </select>
            <select value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)}>
              {DEPTS.map((dp) => (
                <option key={dp} value={dp}>
                  {dp === 'ALL' ? 'Mọi phòng ban' : dp}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div className="table-scroll" style={{ marginTop: '8px' }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Lv</th>
                <th>Năng lực</th>
                <th>Phòng ban</th>
                <th>Trạng thái & Gap</th>
                <th>Điểm hiện tại / Transfer</th>
                <th>Thực hành</th>
              </tr>
            </thead>
            <tbody>
              {visibleCaps.map((cap) => (
                <tr key={cap.capability_id}>
                  <td className="tabular-nums">L{cap.level}</td>
                  <td>
                    <strong>{cap.name}</strong>
                    <div className="muted-text mono">{cap.capability_id}</div>
                  </td>
                  <td>{cap.department}</td>
                  <td>
                    <StatusBadge status={cap.status} />
                    <div className="muted-text">{cap.gap_reason}</div>
                  </td>
                  <td className="tabular-nums">
                    {scoreLabel(cap.current_score)} / {scoreLabel(cap.transfer_score)}
                  </td>
                  <td className="tabular-nums">
                    {cap.success_count}/{cap.practice_count}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <h3>Kinh nghiệm (Experiences), Tri thức (Knowledge) & Tương thích Model</h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(290px, 1fr))', gap: '12px', marginTop: '8px' }}>
          <div>
            <h4>Experience gần đây ({experiences.length})</h4>
            {experiences.length === 0 ? (
              <p className="muted-text">Chưa có bản ghi Experience.</p>
            ) : (
              <ul style={{ paddingLeft: '18px', margin: 0 }}>
                {experiences.slice(0, 8).map((exp) => (
                  <li key={exp.experience_id} style={{ marginBottom: '6px' }}>
                    <StatusBadge status={exp.classification} /> <strong>{exp.department}</strong>{' '}
                    <span className="muted-text">{exp.summary}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div>
            <h4>Tri thức tái sử dụng ({knowledge.length})</h4>
            {knowledge.length === 0 ? (
              <p className="muted-text">Chưa có Knowledge entry.</p>
            ) : (
              <ul style={{ paddingLeft: '18px', margin: 0 }}>
                {knowledge.slice(0, 8).map((hit) => (
                  <li key={hit.entry.knowledge_id} style={{ marginBottom: '6px' }}>
                    <strong>{hit.entry.title}</strong>{' '}
                    <span className="muted-text">({hit.entry.department || 'global'})</span>
                  </li>
                ))}
              </ul>
            )}
            <h4 style={{ marginTop: '12px' }}>Tương thích Model ({compatRows.length})</h4>
            {compatRows.length === 0 ? (
              <p className="muted-text">Chưa có dữ liệu đối chiếu Skill theo Model.</p>
            ) : (
              <ul style={{ paddingLeft: '18px', margin: 0 }}>
                {compatRows.slice(0, 8).map((row) => (
                  <li key={`${row.skill_id}-${row.provider_id}-${row.model_id}`}>
                    <span className="mono">{row.skill_id}</span> · {row.provider_id}{' '}
                    <StatusBadge status={row.status} />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
        {overview?.latest_assessment ? (
          <div className="muted-text" style={{ marginTop: '10px' }}>
            Đánh giá gần nhất: {formatDateTime(overview.latest_assessment.created_at)} bởi{' '}
            {overview.latest_assessment.assessed_by}
          </div>
        ) : null}
      </section>
    </div>
  );
}

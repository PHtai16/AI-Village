import { useCallback, useEffect, useMemo, useState } from 'react';
import { EmptyState, LoadingState, StatusBadge } from '../components/StateBanner.jsx';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';

export function FlowLibraryView({ routeParams }) {
  const { departments, refreshAll } = useMissionControl();
  const initialTab = routeParams?.get?.('tab') === 'ledgers' ? 'ledgers' : 'flows';
  const [tab, setTab] = useState(initialTab);

  // Flow Library state
  const [query, setQuery] = useState('');
  const [flows, setFlows] = useState(null);
  const [selectedFlowId, setSelectedFlowId] = useState(() => routeParams?.get?.('flow') || '');
  const [detail, setDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [runPrompt, setRunPrompt] = useState('');
  const [running, setRunning] = useState(false);
  const [notice, setNotice] = useState(null);

  // Draft upgrade state
  const [showDraftForm, setShowDraftForm] = useState(false);
  const [draftChangelog, setDraftChangelog] = useState('');
  const [draftRisk, setDraftRisk] = useState('LOW');
  const [highRiskApprove, setHighRiskApprove] = useState({});

  // Create new flow state
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newFlowName, setNewFlowName] = useState('');
  const [newFlowDesc, setNewFlowDesc] = useState('');
  const [newStepTitle, setNewStepTitle] = useState('Nghiên cứu & tổng hợp đầu ra');
  const [newStepDept, setNewStepDept] = useState('service');
  const [newStepSkills, setNewStepSkills] = useState('research, reporting');

  // 2-Ledger Learning state
  const [ledgerFilter, setLedgerFilter] = useState('');
  const [ledgers, setLedgers] = useState([]);
  const [techForm, setTechForm] = useState({
    error_tag: '',
    where_failed: '',
    root_cause: '',
    fix_applied: '',
    prevention_rule: '',
    role_or_skill: '',
  });
  const [feedbackForm, setFeedbackForm] = useState({
    error_tag: '',
    complaint: '',
    fix_applied: '',
    scope: 'skill',
    role_or_skill: '',
  });
  const [lastFeedbackOutcome, setLastFeedbackOutcome] = useState(null);

  const loadFlows = useCallback(async (q = '') => {
    const list = await apiClient.listFlows(q).catch(() => []);
    setFlows(list);
    if (list.length && !selectedFlowId) {
      setSelectedFlowId(list[0].flow.flow_id);
    }
  }, [selectedFlowId]);

  const loadLedgers = useCallback(async (kind = '') => {
    const list = await apiClient.listLedgers(kind).catch(() => []);
    setLedgers(list || []);
  }, []);

  useEffect(() => {
    loadFlows(query);
  }, [query, loadFlows]);

  useEffect(() => {
    if (tab === 'ledgers') {
      loadLedgers(ledgerFilter);
    }
  }, [tab, ledgerFilter, loadLedgers]);

  useEffect(() => {
    if (!selectedFlowId) {
      setDetail(null);
      return;
    }
    setLoadingDetail(true);
    apiClient
      .getFlowDetail(selectedFlowId)
      .then((res) => setDetail(res))
      .catch(() => setDetail(null))
      .finally(() => setLoadingDetail(false));
  }, [selectedFlowId]);

  const deptMap = useMemo(() => {
    const m = new Map();
    (departments || []).forEach((d) => m.set(d.department_id, d.name));
    return m;
  }, [departments]);

  async function handleRunFlow() {
    if (!detail || running) return;
    setRunning(true);
    setNotice(null);
    try {
      const created = await apiClient.runFlow(detail.flow.flow_id, {
        prompt: runPrompt.trim(),
        execute_mode: 'background',
      });
      setRunPrompt('');
      await refreshAll();
      navigateTo(`#/workspace?task=${encodeURIComponent(created.task_id)}`);
    } catch (err) {
      setNotice({ ok: false, text: err.message || 'Không chạy được Flow.' });
    } finally {
      setRunning(false);
    }
  }

  async function handleCreateFlow(e) {
    e.preventDefault();
    if (!newFlowName.trim()) return;
    setNotice(null);
    try {
      const created = await apiClient.createFlow({
        name: newFlowName.trim(),
        description: newFlowDesc.trim(),
        activate: true,
        steps: [
          {
            step_id: 'step_01_main',
            title: newStepTitle.trim() || 'Thực thi quy trình chính',
            role_department: newStepDept.trim() || 'orchestration',
            skills: newStepSkills
              .split(',')
              .map((s) => s.trim())
              .filter(Boolean),
            description: newFlowDesc.trim() || newFlowName.trim(),
            expected_outputs: ['workspace/{task_id}/outputs/result.md'],
          },
        ],
      });
      setNewFlowName('');
      setNewFlowDesc('');
      setShowCreateForm(false);
      setSelectedFlowId(created.flow.flow_id);
      await loadFlows(query);
      setDetail(created);
      setNotice({ ok: true, text: `Đã tạo Flow "${created.flow.name}".` });
    } catch (err) {
      setNotice({ ok: false, text: err.message || 'Không tạo được Flow mới.' });
    }
  }

  async function handleCreateDraft(e) {
    e.preventDefault();
    if (!detail) return;
    const baseSteps = detail.active_version?.steps || detail.versions?.[0]?.steps || [];
    if (!baseSteps.length) return;
    setNotice(null);
    try {
      await apiClient.createFlowDraftVersion(detail.flow.flow_id, {
        steps: baseSteps,
        changelog: draftChangelog.trim() || 'Cập nhật cải tiến quy trình',
        risk_level: draftRisk,
      });
      setDraftChangelog('');
      setShowDraftForm(false);
      const updated = await apiClient.getFlowDetail(detail.flow.flow_id);
      setDetail(updated);
      await loadFlows(query);
      setNotice({ ok: true, text: 'Đã tạo bản Draft mới. Kiểm tra rồi Promote khi sẵn sàng.' });
    } catch (err) {
      setNotice({ ok: false, text: err.message || 'Không tạo được bản Draft.' });
    }
  }

  async function handleTransitionVersion(ver, targetStatus) {
    if (!detail) return;
    setNotice(null);
    try {
      await apiClient.transitionFlowVersion(detail.flow.flow_id, ver.version_id, {
        status: targetStatus,
        human_approved: Boolean(highRiskApprove[ver.version_id]),
      });
      const updated = await apiClient.getFlowDetail(detail.flow.flow_id);
      setDetail(updated);
      await loadFlows(query);
      setNotice({ ok: true, text: `Đã chuyển v${ver.version} sang ${targetStatus}.` });
    } catch (err) {
      setNotice({ ok: false, text: err.message || 'Chuyển trạng thái thất bại.' });
    }
  }

  async function handleRollback(ver) {
    if (!detail) return;
    setNotice(null);
    try {
      await apiClient.rollbackFlowVersion(detail.flow.flow_id, ver.version_id);
      const updated = await apiClient.getFlowDetail(detail.flow.flow_id);
      setDetail(updated);
      await loadFlows(query);
      setNotice({ ok: true, text: `Đã rollback về phiên bản v${ver.version}.` });
    } catch (err) {
      setNotice({ ok: false, text: err.message || 'Rollback thất bại.' });
    }
  }

  async function handleRecordTech(e) {
    e.preventDefault();
    if (!techForm.error_tag.trim()) return;
    setNotice(null);
    try {
      await apiClient.recordTechnicalError(techForm);
      setTechForm({
        error_tag: '',
        where_failed: '',
        root_cause: '',
        fix_applied: '',
        prevention_rule: '',
        role_or_skill: '',
      });
      await loadLedgers(ledgerFilter);
      setNotice({ ok: true, text: 'Đã ghi nhận vào Technical Error Ledger.' });
    } catch (err) {
      setNotice({ ok: false, text: err.message || 'Không lưu được Technical Error.' });
    }
  }

  async function handleRecordFeedback(e) {
    e.preventDefault();
    if (!feedbackForm.error_tag.trim()) return;
    setNotice(null);
    try {
      const outcome = await apiClient.recordQualityFeedback(feedbackForm);
      setLastFeedbackOutcome(outcome);
      setFeedbackForm({
        error_tag: '',
        complaint: '',
        fix_applied: '',
        scope: 'skill',
        role_or_skill: '',
      });
      await loadLedgers(ledgerFilter);
    } catch (err) {
      setNotice({ ok: false, text: err.message || 'Không lưu được Quality Feedback.' });
    }
  }

  const activeVersion = detail?.active_version || detail?.versions?.[0] || null;

  return (
    <div className="page-stack" data-component-id="mc.flow_library">
      <header className="panel ws-header">
        <div>
          <h1>Thư viện Quy trình &amp; Sổ kinh nghiệm</h1>
          <p className="muted-text">
            Lưu lại quy trình tốt để tái sử dụng với 1 cú bấm. Mỗi chỉnh sửa tạo phiên bản mới bất biến, hỗ trợ rollback và tự rút kinh nghiệm.
          </p>
        </div>
        <div className="ws-mode-switch" role="tablist" aria-label="Phân mục Flow Library">
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'flows'}
            className={tab === 'flows' ? 'btn btn-primary btn-sm' : 'btn btn-secondary btn-sm'}
            onClick={() => setTab('flows')}
          >
            Quy trình (Flows)
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'ledgers'}
            className={tab === 'ledgers' ? 'btn btn-primary btn-sm' : 'btn btn-secondary btn-sm'}
            onClick={() => setTab('ledgers')}
          >
            Sổ kinh nghiệm ({ledgers.length || '2 sổ'})
          </button>
        </div>
      </header>

      {notice && (
        <div className={notice.ok ? 'panel fl-notice fl-notice-ok' : 'panel fl-notice fl-notice-err'}>
          <span>{notice.text}</span>
          <button type="button" className="btn btn-secondary btn-xs" onClick={() => setNotice(null)}>
            Đóng
          </button>
        </div>
      )}

      {tab === 'flows' ? (
        <div className="fl-grid">
          <section className="panel fl-list-pane">
            <div className="fl-pane-head">
              <input
                type="search"
                className="input-field"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Tìm Flow theo tên hoặc mô tả..."
                aria-label="Tìm quy trình"
              />
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => setShowCreateForm((v) => !v)}
              >
                {showCreateForm ? 'Đóng' : '+ Tạo Flow'}
              </button>
            </div>

            {showCreateForm && (
              <form className="fl-inline-form" onSubmit={handleCreateFlow}>
                <input
                  type="text"
                  className="input-field"
                  placeholder="Tên quy trình (vd: Phân tích đối thủ SaaS)"
                  value={newFlowName}
                  onChange={(e) => setNewFlowName(e.target.value)}
                  required
                />
                <textarea
                  className="input-field"
                  rows={2}
                  placeholder="Mô tả mục tiêu đầu ra..."
                  value={newFlowDesc}
                  onChange={(e) => setNewFlowDesc(e.target.value)}
                />
                <div className="fl-inline-row">
                  <input
                    type="text"
                    className="input-field"
                    placeholder="Tiêu đề bước đầu"
                    value={newStepTitle}
                    onChange={(e) => setNewStepTitle(e.target.value)}
                  />
                  <input
                    type="text"
                    className="input-field"
                    placeholder="Phòng ban (Role)"
                    value={newStepDept}
                    onChange={(e) => setNewStepDept(e.target.value)}
                  />
                </div>
                <input
                  type="text"
                  className="input-field"
                  placeholder="Skills cách nhau bởi dấu phẩy"
                  value={newStepSkills}
                  onChange={(e) => setNewStepSkills(e.target.value)}
                />
                <button type="submit" className="btn btn-primary btn-sm">
                  Lưu quy trình v1.0.0
                </button>
              </form>
            )}

            {flows === null ? (
              <LoadingState label="Đang tải danh sách Flow..." />
            ) : !flows.length ? (
              <EmptyState
                title="Chưa có quy trình nào được lưu"
                description="Khi một tác vụ chạy xong ở Workspace, bấm 'Lưu thành Flow' hoặc nhấn '+ Tạo Flow'."
              />
            ) : (
              <div className="fl-card-list">
                {flows.map((item) => {
                  const selected = item.flow.flow_id === selectedFlowId;
                  return (
                    <button
                      key={item.flow.flow_id}
                      type="button"
                      className={`fl-card${selected ? ' is-active' : ''}`}
                      onClick={() => setSelectedFlowId(item.flow.flow_id)}
                    >
                      <div className="fl-card-top">
                        <strong>{item.flow.name}</strong>
                        <span className="pill-meta mono">
                          v{item.active_version?.version || '—'} · {item.version_count} bản
                        </span>
                      </div>
                      <p className="muted-text">{item.flow.description || 'Chưa có mô tả.'}</p>
                      {item.active_version && (
                        <div className="fl-card-meta">
                          <StatusBadge status={item.active_version.status} />
                          <span className="muted-text">{item.active_version.steps.length} bước</span>
                        </div>
                      )}
                    </button>
                  );
                })}
              </div>
            )}
          </section>

          <section className="panel fl-detail-pane">
            {loadingDetail ? (
              <LoadingState label="Đang tải chi tiết phiên bản..." />
            ) : !detail ? (
              <EmptyState title="Chọn một Flow bên trái" description="Xem chuỗi Role → Subagent → Skill và lịch sử phiên bản." />
            ) : (
              <>
                <div className="fl-detail-head">
                  <div>
                    <h2>{detail.flow.name}</h2>
                    <p className="muted-text">{detail.flow.description || 'Quy trình tái sử dụng trong AI-Village'}</p>
                  </div>
                  <div className="fl-detail-actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => setShowDraftForm((v) => !v)}
                    >
                      Tạo bản cải tiến (Draft)
                    </button>
                  </div>
                </div>

                {/* Quick re-run bar */}
                <div className="fl-rerun-bar">
                  <input
                    type="text"
                    className="input-field"
                    value={runPrompt}
                    onChange={(e) => setRunPrompt(e.target.value)}
                    placeholder="Ghi chú / dữ liệu đầu vào bổ sung cho lần chạy này (tùy chọn)..."
                  />
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={running}
                    onClick={handleRunFlow}
                  >
                    {running ? 'Đang khởi chạy...' : 'Chạy lại Flow'}
                  </button>
                </div>

                {showDraftForm && (
                  <form className="fl-inline-form" onSubmit={handleCreateDraft}>
                    <strong>Tạo phiên bản Draft mới (giữ nguyên các bản cũ bất biến)</strong>
                    <input
                      type="text"
                      className="input-field"
                      value={draftChangelog}
                      onChange={(e) => setDraftChangelog(e.target.value)}
                      placeholder="Ghi chú thay đổi (changelog)..."
                    />
                    <div className="fl-inline-row">
                      <label className="ws-toggle">
                        Mức rủi ro:
                        <select
                          className="input-field"
                          value={draftRisk}
                          onChange={(e) => setDraftRisk(e.target.value)}
                        >
                          <option value="LOW">LOW (Tự chạy)</option>
                          <option value="MEDIUM">MEDIUM (Cần kiểm thử)</option>
                          <option value="HIGH">HIGH (Bắt buộc người duyệt)</option>
                        </select>
                      </label>
                      <button type="submit" className="btn btn-primary btn-sm">
                        Tạo Draft mới
                      </button>
                    </div>
                  </form>
                )}

                {/* Active steps */}
                <div className="fl-section">
                  <h3>Chuỗi thực thi hiện hành {activeVersion ? `(v${activeVersion.version})` : ''}</h3>
                  <div className="fl-steps">
                    {(activeVersion?.steps || []).map((st, idx) => (
                      <div key={st.step_id} className="fl-step-row">
                        <span className="pill-meta mono">B{idx + 1}</span>
                        <div>
                          <strong>{st.title}</strong>
                          <div className="muted-text">
                            Role: <strong>{deptMap.get(st.role_department) || st.role_department}</strong> · Subagent:{' '}
                            <span className="mono">{st.subagent_id || 'Master tự chọn'}</span>
                          </div>
                          {st.skills?.length > 0 && (
                            <div className="ws-skill-row">
                              {st.skills.map((sk) => (
                                <span key={sk} className="ws-skill-pill">
                                  {sk}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Version history + Rollback */}
                <div className="fl-section">
                  <h3>Lịch sử phiên bản ({detail.versions.length})</h3>
                  <div className="fl-versions">
                    {detail.versions.map((ver) => {
                      const isCurrent = detail.flow.active_version_id === ver.version_id;
                      return (
                        <div key={ver.version_id} className={`fl-ver-row${isCurrent ? ' is-current' : ''}`}>
                          <div className="fl-ver-info">
                            <div className="ws-card-top">
                              <strong className="mono">v{ver.version}</strong>
                              <StatusBadge status={ver.status} />
                              <span className="pill-meta">Risk: {ver.risk_level}</span>
                              {isCurrent && <span className="ws-skill-pill">ĐANG KÍCH HOẠT</span>}
                            </div>
                            <p className="muted-text">{ver.changelog || 'Không có ghi chú.'}</p>
                            {ver.risk_level === 'HIGH' && ver.status !== 'ACTIVE' && (
                              <label className="ws-toggle">
                                <input
                                  type="checkbox"
                                  checked={Boolean(highRiskApprove[ver.version_id])}
                                  onChange={(e) =>
                                    setHighRiskApprove((prev) => ({ ...prev, [ver.version_id]: e.target.checked }))
                                  }
                                />
                                <span>Xác nhận người vận hành phê duyệt rủi ro cao</span>
                              </label>
                            )}
                          </div>
                          <div className="fl-ver-actions">
                            {ver.status === 'DRAFT' && (
                              <button
                                type="button"
                                className="btn btn-secondary btn-xs"
                                onClick={() => handleTransitionVersion(ver, 'TESTING')}
                              >
                                Đưa vào Test
                              </button>
                            )}
                            {(ver.status === 'TESTING' || ver.status === 'DRAFT') && (
                              <button
                                type="button"
                                className="btn btn-secondary btn-xs"
                                onClick={() => handleTransitionVersion(ver, 'VERIFIED')}
                              >
                                Xác nhận đạt
                              </button>
                            )}
                            {['DRAFT', 'TESTING', 'VERIFIED'].includes(ver.status) && (
                              <button
                                type="button"
                                className="btn btn-primary btn-xs"
                                onClick={() => handleTransitionVersion(ver, 'ACTIVE')}
                              >
                                Kích hoạt (ACTIVE)
                              </button>
                            )}
                            {!isCurrent && ver.status !== 'ACTIVE' && (
                              <button
                                type="button"
                                className="btn btn-secondary btn-xs"
                                onClick={() => handleRollback(ver)}
                              >
                                Rollback về bản này
                              </button>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </>
            )}
          </section>
        </div>
      ) : (
        <div className="fl-ledgers-grid">
          <section className="panel">
            <h2>1. Technical Error Ledger (4 trường bắt buộc)</h2>
            <p className="muted-text">Ghi lại lỗi kỹ thuật để hệ thống tránh lặp lại lỗi ở lần chạy sau.</p>
            <form className="fl-inline-form" onSubmit={handleRecordTech}>
              <input
                type="text"
                className="input-field"
                placeholder="Nhãn lỗi (error_tag, vd: WORKSPACE_VIOLATION)"
                value={techForm.error_tag}
                onChange={(e) => setTechForm({ ...techForm, error_tag: e.target.value })}
                required
              />
              <input
                type="text"
                className="input-field"
                placeholder="Lỗi ở bước nào (where_failed)"
                value={techForm.where_failed}
                onChange={(e) => setTechForm({ ...techForm, where_failed: e.target.value })}
                required
              />
              <input
                type="text"
                className="input-field"
                placeholder="Nguyên nhân gốc (root_cause)"
                value={techForm.root_cause}
                onChange={(e) => setTechForm({ ...techForm, root_cause: e.target.value })}
                required
              />
              <input
                type="text"
                className="input-field"
                placeholder="Cách đã sửa (fix_applied)"
                value={techForm.fix_applied}
                onChange={(e) => setTechForm({ ...techForm, fix_applied: e.target.value })}
                required
              />
              <input
                type="text"
                className="input-field"
                placeholder="Quy tắc phòng tránh (prevention_rule)"
                value={techForm.prevention_rule}
                onChange={(e) => setTechForm({ ...techForm, prevention_rule: e.target.value })}
                required
              />
              <input
                type="text"
                className="input-field"
                placeholder="Role hoặc Skill liên quan"
                value={techForm.role_or_skill}
                onChange={(e) => setTechForm({ ...techForm, role_or_skill: e.target.value })}
              />
              <button type="submit" className="btn btn-primary btn-sm">
                Ghi Technical Error
              </button>
            </form>
          </section>

          <section className="panel">
            <h2>2. Quality Feedback Ledger (Tự rút rule khi lặp ≥ 2)</h2>
            <p className="muted-text">Ghi góp ý chất lượng. Khi cùng nhãn lỗi lặp lại từ 2 lần, hệ thống tự đề xuất rule.</p>
            <form className="fl-inline-form" onSubmit={handleRecordFeedback}>
              <input
                type="text"
                className="input-field"
                placeholder="Nhãn chất lượng (error_tag, vd: tone_too_formal)"
                value={feedbackForm.error_tag}
                onChange={(e) => setFeedbackForm({ ...feedbackForm, error_tag: e.target.value })}
                required
              />
              <input
                type="text"
                className="input-field"
                placeholder="Điều chưa hài lòng (complaint)"
                value={feedbackForm.complaint}
                onChange={(e) => setFeedbackForm({ ...feedbackForm, complaint: e.target.value })}
                required
              />
              <input
                type="text"
                className="input-field"
                placeholder="Hướng sửa mong muốn (fix_applied)"
                value={feedbackForm.fix_applied}
                onChange={(e) => setFeedbackForm({ ...feedbackForm, fix_applied: e.target.value })}
                required
              />
              <div className="fl-inline-row">
                <select
                  className="input-field"
                  value={feedbackForm.scope}
                  onChange={(e) => setFeedbackForm({ ...feedbackForm, scope: e.target.value })}
                >
                  <option value="skill">Phạm vi: Skill</option>
                  <option value="channel">Phạm vi: Channel</option>
                  <option value="flow">Phạm vi: Flow</option>
                </select>
                <input
                  type="text"
                  className="input-field"
                  placeholder="Role / Skill"
                  value={feedbackForm.role_or_skill}
                  onChange={(e) => setFeedbackForm({ ...feedbackForm, role_or_skill: e.target.value })}
                />
              </div>
              <button type="submit" className="btn btn-primary btn-sm">
                Ghi Quality Feedback
              </button>
            </form>

            {lastFeedbackOutcome?.auto_rule_suggestion && (
              <div className="fl-auto-rule-box">
                <strong>
                  Đã phát hiện lỗi lặp {lastFeedbackOutcome.repeat_count} lần — Đề xuất rút rule tự động
                </strong>
                <p>{lastFeedbackOutcome.auto_rule_suggestion.suggested_rule}</p>
                <code>{lastFeedbackOutcome.auto_rule_suggestion.self_check_line}</code>
              </div>
            )}
          </section>

          <section className="panel fl-ledger-list-panel">
            <div className="fl-pane-head">
              <h3>Nhật ký 2 sổ ({ledgers.length})</h3>
              <select
                className="input-field"
                value={ledgerFilter}
                onChange={(e) => setLedgerFilter(e.target.value)}
                aria-label="Lọc loại sổ kinh nghiệm"
              >
                <option value="">Tất cả</option>
                <option value="TECHNICAL_ERROR">Technical Error</option>
                <option value="QUALITY_FEEDBACK">Quality Feedback</option>
              </select>
            </div>
            {!ledgers.length ? (
              <EmptyState title="Chưa có bản ghi kinh nghiệm" description="Thêm lỗi kỹ thuật hoặc góp ý chất lượng ở trên." />
            ) : (
              <div className="fl-ledger-items">
                {ledgers.map((item) => (
                  <div key={item.entry_id} className="fl-ver-row">
                    <div>
                      <div className="ws-card-top">
                        <span className="pill-meta mono">{item.ledger_kind}</span>
                        <strong>{item.error_tag}</strong>
                        {item.role_or_skill && <span className="ws-skill-pill">{item.role_or_skill}</span>}
                      </div>
                      <p className="muted-text">
                        {item.ledger_kind === 'TECHNICAL_ERROR'
                          ? `${item.payload?.where_failed || ''} · Fix: ${item.payload?.fix_applied || ''} · Rule: ${item.payload?.prevention_rule || ''}`
                          : `${item.payload?.complaint || ''} → ${item.payload?.fix_applied || ''}`}
                      </p>
                      {item.promoted_rule_text && (
                        <div className="fl-promoted-rule">Rule đề xuất: {item.promoted_rule_text}</div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

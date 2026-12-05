import { lazy, Suspense, useEffect, useMemo, useState } from 'react';
import { RichPromptComposer } from '../components/RichPromptComposer.jsx';
import { EmptyState, LoadingState, StatusBadge } from '../components/StateBanner.jsx';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';

const LazyVillage25D = lazy(() =>
  import('../village3d/Village3DView.jsx').then((m) => ({ default: m.Village3DView }))
);

function resolveDeptLabel(deptId, departments) {
  const found = (departments || []).find((d) => d.department_id === deptId);
  return found?.name || deptId || 'Điều phối';
}

export function WorkspaceView({ routeParams }) {
  const { overview, tasks, agents, departments, actionInbox, connectionState, lastSequence, refreshAll } =
    useMissionControl();

  const [prompt, setPrompt] = useState('');
  const [selectedSkills, setSelectedSkills] = useState([]);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [orchestrationMode, setOrchestrationMode] = useState('auto');
  const [selectedFlowId, setSelectedFlowId] = useState('');
  const [clarifyFirst, setClarifyFirst] = useState(false);
  const [pilotFirst, setPilotFirst] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitNotice, setSubmitNotice] = useState(null);

  const [viewMode, setViewMode] = useState('flow');
  const [selectedTaskId, setSelectedTaskId] = useState(() => routeParams?.get?.('task') || '');
  const [checklist, setChecklist] = useState(null);
  const [deliverables, setDeliverables] = useState(null);
  const [qaResult, setQaResult] = useState(null);
  const [inspectorStep, setInspectorStep] = useState(null);
  const [intervening, setIntervening] = useState(false);

  const [flows, setFlows] = useState([]);
  const [flowNameInput, setFlowNameInput] = useState('');
  const [savingFlow, setSavingFlow] = useState(false);
  const [saveFlowNotice, setSaveFlowNotice] = useState(null);

  useEffect(() => {
    apiClient.listFlows().then((res) => setFlows(res || [])).catch(() => {});
  }, []);

  const currentTask = useMemo(() => {
    if (!tasks.length) return null;
    if (selectedTaskId) {
      const explicit = tasks.find((t) => t.task_id === selectedTaskId);
      if (explicit) return explicit;
    }
    return (
      tasks.find((t) => ['RUNNING', 'ASSIGNED', 'QUEUED', 'BLOCKED'].includes(t.status)) || tasks[0]
    );
  }, [tasks, selectedTaskId]);

  const activeTaskId = currentTask?.task_id || '';
  const isRunning = ['RUNNING', 'QUEUED', 'ASSIGNED'].includes(currentTask?.status);
  useEffect(() => {
    if (!activeTaskId) {
      setChecklist(null);
      setDeliverables(null);
      setQaResult(null);
      return undefined;
    }
    let cancelled = false;
    Promise.all([
      apiClient.getTaskChecklist(activeTaskId).catch(() => null),
      apiClient.getTaskDeliverables(activeTaskId).catch(() => null),
      apiClient.getTaskQa(activeTaskId).catch(() => null),
    ]).then(([chk, deliv, qa]) => {
      if (cancelled) return;
      setChecklist(chk);
      setDeliverables(deliv);
      setQaResult(qa);
    });
    return () => {
      cancelled = true;
    };
  }, [activeTaskId, currentTask?.status, currentTask?.updated_at, isRunning ? lastSequence : 0]);

  const agentById = useMemo(() => {
    const m = new Map();
    (agents || []).forEach((a) => m.set(a.agent_id, a));
    return m;
  }, [agents]);

  const deliverableByArtifactId = useMemo(() => {
    const m = new Map();
    (deliverables?.artifacts || []).forEach((it) => m.set(it.artifact_id, it));
    return m;
  }, [deliverables]);

  async function handleSubmitJob(e) {
    e.preventDefault();
    const raw = prompt.trim();
    if (!raw || submitting) return;
    setSubmitting(true);
    setSubmitNotice(null);
    const directives = [];
    if (clarifyFirst) {
      directives.push(
        '[Chỉ thị làm rõ]: Nếu yêu cầu còn thiếu thông số quan trọng, chỉ hỏi lại tối đa 1 câu ngắn trước khi bắt tay thực hiện.'
      );
    }
    if (pilotFirst) {
      directives.push(
        '[Chỉ thị thử mẫu]: Chạy gọn 1 bước mẫu kiểm chứng hướng đi trước khi mở rộng sang bước tiếp theo.'
      );
    }
    const finalPrompt = directives.length ? `${raw}\n\n${directives.join('\n')}` : raw;

    try {
      const inputRefs = uploadedFiles.map((f) => f.relative_path);
      const created = selectedFlowId
        ? await apiClient.runFlow(selectedFlowId, { prompt: finalPrompt, execute_mode: 'background' })
        : await apiClient.submitTask({
            prompt: finalPrompt,
            auto_plan: true,
            orchestration_mode: orchestrationMode,
            execute_mode: 'background',
            skills: selectedSkills,
            input_references: inputRefs,
          });
      setPrompt('');
      setSelectedSkills([]);
      setUploadedFiles([]);
      setSelectedTaskId(created.task_id);
      setSubmitNotice({ ok: true, text: `Đã gửi cho Master xử lý (${created.task_id}).` });
      await refreshAll();
    } catch (err) {
      setSubmitNotice({ ok: false, text: err.message || 'Không gửi được công việc.' });
    } finally {
      setSubmitting(false);
    }
  }

  async function handleInterrupt(action) {
    if (!currentTask || intervening) return;
    setIntervening(true);
    try {
      await apiClient.interruptTask(currentTask.task_id, {
        action,
        reason: `Workspace operator ${action}`,
      });
      await refreshAll();
    } catch (err) {
      setSubmitNotice({ ok: false, text: err.message || `Thao tác ${action} thất bại.` });
    } finally {
      setIntervening(false);
    }
  }

  async function handleSaveAsFlow() {
    if (!currentTask || savingFlow) return;
    setSavingFlow(true);
    setSaveFlowNotice(null);
    try {
      const saved = await apiClient.saveTaskAsFlow(currentTask.task_id, {
        name: flowNameInput.trim() || currentTask.title,
      });
      setFlowNameInput('');
      setSaveFlowNotice(`Đã lưu thành "${saved.flow.name}" (v${saved.active_version?.version || '1.0.0'}).`);
      const nextFlows = await apiClient.listFlows();
      setFlows(nextFlows || []);
    } catch (err) {
      setSaveFlowNotice(err.message || 'Không lưu được Flow.');
    } finally {
      setSavingFlow(false);
    }
  }

  const steps = checklist?.items || [];
  const totalAgents = overview?.registered_agents_count ?? agents.length;
  const activeAgents = overview?.active_agents_count ?? 0;

  return (
    <div className="page-stack ws-shell" data-component-id="mc.workspace_main">
      {/* Header strip */}
      <header className="ws-header panel">
        <div>
          <div className="ws-title-row">
            <h1>AI-Village Workspace</h1>
            <StatusBadge status={connectionState} />
            <span className="pill-meta mono">
              {activeAgents}/{totalAgents} Agent hoạt động
            </span>
          </div>
          <p className="muted-text">
            Giao việc một lần cho Master. Theo dõi Role, Subagent, Skill, kết quả trung gian và bàn giao ngay trên một màn hình.
          </p>
        </div>
        <div className="ws-mode-switch" role="group" aria-label="Chế độ quan sát Workspace">
          <button
            type="button"
            className={viewMode === 'flow' ? 'btn btn-primary btn-sm' : 'btn btn-secondary btn-sm'}
            onClick={() => setViewMode('flow')}
          >
            Luồng trực tiếp
          </button>
          <button
            type="button"
            className={viewMode === '25d' ? 'btn btn-primary btn-sm' : 'btn btn-secondary btn-sm'}
            onClick={() => setViewMode('25d')}
          >
            Văn phòng 2.5D
          </button>
          <button
            type="button"
            className={viewMode === 'split' ? 'btn btn-primary btn-sm' : 'btn btn-secondary btn-sm'}
            onClick={() => setViewMode('split')}
          >
            Chia đôi
          </button>
        </div>
      </header>

      {/* Genuine human action banner ONLY when operator intervention is genuinely required */}
      {actionInbox.length > 0 ? (
        <div className="attention-banner" role="alert">
          <div>
            <strong>Có {actionInbox.length} đầu việc cần người vận hành quyết định</strong>
          </div>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => navigateTo('#/system?tab=approvals')}
          >
            Mở Duyệt ngay ({actionInbox.length})
          </button>
        </div>
      ) : null}

      {/* Main Prompt Composer */}
      <section className="panel ws-composer" aria-label="Giao việc cho Master">
        <div className="ws-composer-label">GIAO VIỆC CHO MASTER</div>
        <form className="ws-composer-form" onSubmit={handleSubmitJob}>
          <RichPromptComposer
            value={prompt}
            onChange={setPrompt}
            selectedSkills={selectedSkills}
            onSkillsChange={setSelectedSkills}
            attachments={uploadedFiles}
            onAttachmentsChange={setUploadedFiles}
            onSubmit={handleSubmitJob}
            disabled={submitting}
            rows={2}
            maxHeight={220}
            submitOnCtrlEnter
            ariaLabel="Nhập công việc cho Master"
            placeholder='Ví dụ: "Hỏi nhanh...", gõ / để gọi Skill, kéo thả hoặc dán Ctrl+V ảnh/tài liệu...'
            footerRight={
              <button type="submit" className="btn btn-primary" disabled={submitting || !prompt.trim()}>
                {submitting ? 'Đang gửi...' : 'Gửi công việc'}
              </button>
            }
          />
          <div className="ws-composer-bar">
            <div className="ws-composer-options">
              <select
                aria-label="Mức điều phối"
                className="theme-select"
                value={orchestrationMode}
                onChange={(e) => setOrchestrationMode(e.target.value)}
              >
                <option value="auto">Tự động (1 Agent nếu đơn giản)</option>
                <option value="fast">Nhanh (Đúng 1 Agent)</option>
                <option value="team">Đội nhóm (Phối hợp phòng ban)</option>
              </select>
              <select
                aria-label="Chạy theo Flow đã lưu"
                className="theme-select"
                value={selectedFlowId}
                onChange={(e) => setSelectedFlowId(e.target.value)}
              >
                <option value="">Tự lập quy trình mới</option>
                {flows.map((f) => (
                  <option key={f.flow.flow_id} value={f.flow.flow_id}>
                    Flow: {f.flow.name} (v{f.active_version?.version || '1.0.0'})
                  </option>
                ))}
              </select>
              <label className="ws-check">
                <input
                  type="checkbox"
                  checked={clarifyFirst}
                  onChange={(e) => setClarifyFirst(e.target.checked)}
                />
                <span>Hỏi làm rõ ngắn</span>
              </label>
              <label className="ws-check">
                <input
                  type="checkbox"
                  checked={pilotFirst}
                  onChange={(e) => setPilotFirst(e.target.checked)}
                />
                <span>Thử 1 bước mẫu</span>
              </label>
            </div>
          </div>
          {submitNotice ? (
            <div className={submitNotice.ok ? 'state-box state-info' : 'state-box state-error'}>
              {submitNotice.text}
            </div>
          ) : null}
        </form>
      </section>

      {/* Run Switcher Pills */}
      {tasks.length > 0 ? (
        <div className="ws-task-pills" aria-label="Chọn Run đang quan sát">
          {[...tasks]
            .sort(
              (a, b) =>
                (Date.parse(b.updated_at || b.created_at || '') || 0) -
                (Date.parse(a.updated_at || a.created_at || '') || 0)
            )
            .slice(0, 8)
            .map((t) => (
            <button
              key={t.task_id}
              type="button"
              className={currentTask?.task_id === t.task_id ? 'ws-task-pill active' : 'ws-task-pill'}
              onClick={() => setSelectedTaskId(t.task_id)}
              title={t.title}
            >
              <StatusBadge status={t.status} />
              <span>{t.title.slice(0, 42)}{t.title.length > 42 ? '...' : ''}</span>
            </button>
          ))}
        </div>
      ) : null}

      {/* Main Observation Area */}
      <div className={viewMode === 'split' ? 'ws-split-grid' : 'ws-single-area'}>
        {viewMode !== '25d' ? (
          <section className="panel ws-flow-lane" aria-label="Luồng thực thi trực tiếp">
            {!currentTask ? (
              <EmptyState title="Chưa có công việc nào" description="Hãy nhập yêu cầu ở phía trên để Master phân tích và điều phối." />
            ) : (
              <>
                {/* Master Root Node */}
                <div className="ws-master-card">
                  <div className="ws-card-top">
                    <div>
                      <span className="pill-meta mono">
                        {currentTask.active_run_id || currentTask.task_id}
                      </span>
                      <strong className="ws-master-name">Master Agent đang điều phối</strong>
                    </div>
                    <div className="row-actions">
                      <StatusBadge status={currentTask.status} />
                      <span className="pill-meta">
                        {steps.length <= 1 ? '1 Agent xử lý' : `Multi-Agent (${steps.length} bước)`}
                      </span>
                      {['RUNNING', 'QUEUED'].includes(currentTask.status) ? (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          disabled={intervening}
                          onClick={() => handleInterrupt('PAUSE')}
                        >
                          Tạm dừng
                        </button>
                      ) : null}
                      {['BLOCKED', 'ASSIGNED'].includes(currentTask.status) ? (
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={intervening}
                          onClick={() => handleInterrupt('RESUME')}
                        >
                          Tiếp tục
                        </button>
                      ) : null}
                      {['RUNNING', 'BLOCKED', 'ASSIGNED', 'QUEUED'].includes(currentTask.status) ? (
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          disabled={intervening}
                          onClick={() => handleInterrupt('CANCEL')}
                        >
                          Hủy
                        </button>
                      ) : null}
                    </div>
                  </div>
                  <p className="ws-task-brief">{currentTask.title}</p>
                </div>

                {/* Live Step Flow Cards (Role -> Subagent -> Skill -> Intermediate Output -> Handoff) */}
                {steps.length === 0 ? (
                  <LoadingState label="Master đang phân tích yêu cầu và chọn nhân sự..." />
                ) : (
                  <div className="ws-steps-stream">
                    {steps.map((st, idx) => {
                      const ag = st.assigned_agent_id ? agentById.get(st.assigned_agent_id) : null;
                      const deptName = resolveDeptLabel(st.department || ag?.department, departments);
                      const skills =
                        (st.agent_skills && st.agent_skills.length ? st.agent_skills : ag?.capabilities) || [];
                      const linkedArt = st.evidence_reference
                        ? deliverableByArtifactId.get(st.evidence_reference)
                        : null;
                      return (
                        <div key={st.checklist_item_id || st.title} className="ws-step-wrap">
                          <div className="ws-handoff-arrow" aria-hidden="true">
                            ↓ Bàn giao bước {idx + 1}
                          </div>
                          <article
                            className={`ws-step-card tone-${String(st.status || '').toLowerCase()}`}
                            onClick={() => setInspectorStep({ step: st, agent: ag, deptName, skills, linkedArt })}
                          >
                            <div className="ws-card-top">
                              <div>
                                <span className="ws-role-label">{deptName}</span>
                                <h3>{ag?.name || st.assigned_agent_id || 'Chờ phân công'}</h3>
                              </div>
                              <StatusBadge status={st.status} />
                            </div>
                            <div className="ws-step-title">{st.title}</div>
                            {skills.length > 0 ? (
                              <div className="ws-skill-chips">
                                {skills.map((sk) => (
                                  <span key={sk} className="pill-meta">
                                    Skill: {sk}
                                  </span>
                                ))}
                              </div>
                            ) : null}
                            {linkedArt?.text_preview ? (
                              <pre className="ws-inline-preview">{linkedArt.text_preview.slice(0, 260)}</pre>
                            ) : st.description ? (
                              <p className="muted-text">{st.description.slice(0, 180)}</p>
                            ) : null}
                          </article>
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* Final Master Result & Save as Flow */}
                {deliverables && (deliverables.direct_answer || (deliverables.artifacts || []).length > 0 || qaResult) ? (
                  <div className="ws-final-card">
                    <div className="ws-card-top">
                      <strong>Kết quả cuối cùng từ Master</strong>
                      <div className="row-actions">
                        {qaResult?.overall_verdict ? <StatusBadge status={qaResult.overall_verdict} /> : null}
                        {currentTask.status === 'COMPLETED' && steps.length > 0 ? (
                          <div className="ws-save-flow-inline">
                            <input
                              type="text"
                              className="ws-mini-input"
                              value={flowNameInput}
                              onChange={(e) => setFlowNameInput(e.target.value)}
                              placeholder="Tên Flow tái sử dụng..."
                              aria-label="Tên Flow muốn lưu"
                            />
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              disabled={savingFlow}
                              onClick={handleSaveAsFlow}
                            >
                              {savingFlow ? 'Đang lưu...' : 'Lưu thành Flow'}
                            </button>
                          </div>
                        ) : null}
                      </div>
                    </div>
                    {saveFlowNotice ? <div className="state-box state-info">{saveFlowNotice}</div> : null}
                    {deliverables.direct_answer ? (
                      <pre className="ws-final-answer">{deliverables.direct_answer}</pre>
                    ) : null}
                    {(deliverables.artifacts || []).some((a) =>
                      /\.(png|jpe?g|webp|gif)$/i.test(a.relative_path || '')
                    ) ? (
                      <div className="ws-image-preview-grid">
                        {(deliverables.artifacts || [])
                          .filter((a) => /\.(png|jpe?g|webp|gif)$/i.test(a.relative_path || ''))
                          .map((art) => (
                            <a
                              key={`img-${art.artifact_id}`}
                              href={art.download_url}
                              target="_blank"
                              rel="noreferrer"
                              className="ws-image-preview-card"
                            >
                              <img
                                src={art.download_url}
                                alt={art.relative_path.split('/').pop()}
                                className="ws-image-preview"
                              />
                              <span className="muted-text">{art.relative_path.split('/').pop()}</span>
                            </a>
                          ))}
                      </div>
                    ) : null}
                    {(deliverables.artifacts || []).length > 0 ? (
                      <div className="ws-deliverable-links">
                        {deliverables.artifacts.map((art) => (
                          <a
                            key={art.artifact_id}
                            className="btn btn-secondary btn-sm"
                            href={art.download_url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            ⬇ {art.relative_path.split('/').pop()} (
                            {art.byte_size >= 1024 ? `${(art.byte_size / 1024).toFixed(1)} KB` : `${art.byte_size} B`})
                          </a>
                        ))}
                      </div>
                    ) : null}
                    {deliverables.direct_answer && currentTask.status === 'COMPLETED' ? (
                      <div className="ws-deliverable-links" aria-label="Xuất tệp nhanh">
                        <span className="muted-text">Xuất nhanh:</span>
                        {['docx', 'xlsx', 'pdf', 'pptx', 'csv', 'html'].map((fmt) => (
                          <a
                            key={fmt}
                            className="btn btn-secondary btn-xs"
                            href={`/api/v1/tasks/${encodeURIComponent(currentTask.task_id)}/export?fmt=${fmt}`}
                            download
                          >
                            {fmt.toUpperCase()}
                          </a>
                        ))}
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </>
            )}
          </section>
        ) : null}

        {viewMode !== 'flow' ? (
          <section className="panel ws-25d-embed" aria-label="Văn phòng 2.5D trực quan">
            <Suspense fallback={<LoadingState label="Đang mở Văn phòng 2.5D..." />}>
              <LazyVillage25D routeParams={routeParams} embedded />
            </Suspense>
          </section>
        ) : null}
      </div>

      {/* Optional Step Inspector Drawer (click any step card to inspect) */}
      {inspectorStep ? (
        <aside className="v25-glass v25-drawer-backdrop" role="dialog" aria-label="Chi tiết bước thực thi">
          <div className="panel ws-inspector-box">
            <div className="panel-header">
              <div>
                <span className="pill-meta">{inspectorStep.deptName}</span>
                <h2>{inspectorStep.agent?.name || inspectorStep.step.assigned_agent_id}</h2>
              </div>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setInspectorStep(null)}>
                Đóng
              </button>
            </div>
            <p><strong>Bước:</strong> {inspectorStep.step.title}</p>
            <p className="muted-text">{inspectorStep.step.description}</p>
            {inspectorStep.linkedArt?.text_preview ? (
              <pre className="ws-final-answer">{inspectorStep.linkedArt.text_preview}</pre>
            ) : null}
            <div className="row-actions">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => navigateTo(`#/system?tab=tasks&task=${encodeURIComponent(activeTaskId)}`)}
              >
                Xem Nhật ký & QA sâu
              </button>
            </div>
          </div>
        </aside>
      ) : null}
    </div>
  );
}

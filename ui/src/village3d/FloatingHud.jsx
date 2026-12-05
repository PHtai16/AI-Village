import { useEffect, useRef, useState } from 'react';
import { RichPromptComposer } from '../components/RichPromptComposer.jsx';
import { StatusBadge } from '../components/StateBanner.jsx';
import { apiClient } from '../lib/apiClient.js';
import { navigateTo } from '../lib/routes.js';
import { isActivelyQueuedTask, VILLAGE_MC_OBJECTS } from './villageConfig.js';

function getHumanProgressLabel(task, activeMeetingsCount) {
  if (!task) return '';
  const st = String(task.status || '').toUpperCase();
  if (st === 'QUEUED') {
    return isActivelyQueuedTask(task)
      ? '⏳ Master đang tiếp nhận yêu cầu...'
      : '⏸ Đang chờ trong hàng đợi (chưa có Run), bấm Hủy nếu không cần chạy';
  }
  if (st === 'ASSIGNED') return '🧭 Master đã phân công nhân sự phụ trách...';
  if (st === 'RUNNING') {
    return activeMeetingsCount > 0
      ? '🤝 Đội ngũ đang họp bàn chốt phương án tại Phòng Họp Kính...'
      : '⚡ Đội ngũ đang phân tích và soạn câu trả lời...';
  }
  if (st === 'COMPLETED') return '✅ Đã hoàn thành và có câu trả lời';
  if (st === 'FAILED') return '⚠️ Tác vụ gặp sự cố khi xử lý';
  if (st === 'BLOCKED' || st === 'WAITING_APPROVAL') return '🚧 Đang chờ xử lý bổ sung';
  return st;
}

export function FloatingHud({
  overview,
  tasks,
  agentsCount,
  activeMeetingsCount,
  connectionState,
  lastSequence,
  gpuMode,
  fallback2D,
  onGpuChange,
  catalogOpen,
  drawerOpen = false,
  onToggleCatalog,
  onFocusPreset,
  onOpenInboxDrawer,
  patrolActive = false,
  onTogglePatrol,
  refreshAll,
}) {
  const [prompt, setPrompt] = useState('');
  const [selectedSkills, setSelectedSkills] = useState([]);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [orchestrationMode, setOrchestrationMode] = useState('auto');
  const [submitting, setSubmitting] = useState(false);
  const [submitNotice, setSubmitNotice] = useState('');
  const [toastMessage, setToastMessage] = useState('');
  const [trackedTaskId, setTrackedTaskId] = useState('');
  const [deliverables, setDeliverables] = useState(null);
  const [interruptBusy, setInterruptBusy] = useState(false);
  const [cardHidden, setCardHidden] = useState(false);
  const [cardCollapsed, setCardCollapsed] = useState(false);
  const prevStatusRef = useRef('');

  const activeTask =
    tasks.find((t) => ['RUNNING', 'ASSIGNED', 'WAITING_APPROVAL'].includes(t.status)) ||
    tasks.find((t) => isActivelyQueuedTask(t)) ||
    tasks.find((t) => t.status === 'QUEUED') ||
    null;
  const latestCompleted = tasks.find((t) => t.status === 'COMPLETED') || null;
  const focusTask =
    (trackedTaskId && tasks.find((t) => t.task_id === trackedTaskId)) ||
    activeTask ||
    null;
  const displayTask = focusTask || (!cardHidden && trackedTaskId ? latestCompleted : null);

  useEffect(() => {
    if (!toastMessage) return undefined;
    const timer = setTimeout(() => setToastMessage(''), 4800);
    return () => clearTimeout(timer);
  }, [toastMessage]);

  useEffect(() => {
    if (!focusTask) {
      prevStatusRef.current = '';
      return;
    }
    const prev = prevStatusRef.current;
    prevStatusRef.current = focusTask.status;
    if (prev && prev !== focusTask.status) {
      if (focusTask.status === 'COMPLETED') {
        setToastMessage('✨ Đã có câu trả lời từ AI Village!');
        setCardHidden(false);
        setCardCollapsed(false);
      } else if (focusTask.status === 'FAILED') {
        setToastMessage('⚠️ Tác vụ gặp sự cố. Bấm Xem để kiểm tra chi tiết.');
      }
    }
  }, [focusTask?.task_id, focusTask?.status]);

  useEffect(() => {
    let cancelled = false;
    if (!displayTask || !['COMPLETED', 'FAILED'].includes(displayTask.status)) {
      setDeliverables(null);
      return undefined;
    }
    apiClient
      .getTaskDeliverables(displayTask.task_id)
      .then((bundle) => {
        if (!cancelled) setDeliverables(bundle);
      })
      .catch(() => {
        if (!cancelled) setDeliverables(null);
      });
    return () => {
      cancelled = true;
    };
  }, [displayTask?.task_id, displayTask?.status]);

  async function handleQuickSubmit(e) {
    e.preventDefault();
    const trimmed = prompt.trim();
    if (!trimmed || submitting) return;
    setSubmitting(true);
    setSubmitNotice('');
    try {
      const res = await apiClient.submitTask({
        prompt: trimmed,
        execute_mode: 'background',
        auto_plan: true,
        orchestration_mode: orchestrationMode,
        skills: selectedSkills,
        input_references: uploadedFiles.map((f) => f.relative_path),
      });
      setPrompt('');
      setSelectedSkills([]);
      setUploadedFiles([]);
      if (res?.task_id) {
        setTrackedTaskId(res.task_id);
        setCardHidden(false);
        setCardCollapsed(false);
        setSubmitNotice(`Đã gửi tới Master (${res.task_id.slice(0, 10)})`);
        setToastMessage('🧠 Master đã nhận yêu cầu và đang điều phối...');
      }
      await refreshAll?.();
    } catch (err) {
      setSubmitNotice(err?.message || 'Không thể giao tác vụ.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleQuickInterrupt(action) {
    if (!displayTask || interruptBusy) return;
    setInterruptBusy(true);
    try {
      await apiClient.interruptTask(displayTask.task_id, {
        action,
        reason: action === 'CANCEL' ? 'Operator cancelled from 2.5D HUD' : 'Operator requested hold from 2.5D HUD',
      });
      await refreshAll?.();
    } catch (err) {
      setSubmitNotice(err?.message || 'Thao tác can thiệp thất bại.');
    } finally {
      setInterruptBusy(false);
    }
  }

  const pendingApprovals = overview?.pending_approvals_count ?? 0;

  return (
    <div className={drawerOpen ? 'v25-hud-layer v25-hud-split' : 'v25-hud-layer'}>
      {toastMessage ? (
        <div className="v25-toast-banner" role="status" aria-live="polite">
          {toastMessage}
        </div>
      ) : null}

      <div className="v25-hud-top-bar">
        {/* Top-Left Cluster: Brand, Truthful KPIs & Render Mode */}
        <section className="v25-glass v25-hud-top-left" aria-label="Thanh trạng thái Làng 3D">
          <div className="v25-brand-badge">
            <span className="v25-brand-dot" aria-hidden="true" />
            <strong>AI Village 2.5D HQ</strong>
          </div>

          <div className="v25-kpi-row">
            <span className="village-pill pill-lavender">
              Nhân sự: {overview?.active_agents_count ?? 0} / {agentsCount}
            </span>
            <span className="village-pill pill-mint">Đang chạy: {overview?.active_tasks ?? 0}</span>
            <span className="village-pill pill-baby">Đang chờ: {overview?.queued_tasks ?? 0}</span>
            <span className="village-pill pill-butter">Hoàn thành: {overview?.completed_tasks ?? 0}</span>
            <span className="village-pill pill-lavender">Họp: {activeMeetingsCount}</span>
            <span className="village-pill pill-pink">Cần duyệt: {pendingApprovals}</span>
          </div>

          <div className="v25-meta-row">
            <StatusBadge status={connectionState} />
            <span className="muted-text mono v25-hide-mobile">seq #{lastSequence}</span>
            <select
              aria-label="Chế độ đồ họa 3D"
              className="v25-select-compact"
              value={fallback2D ? 'fallback2d' : gpuMode}
              onChange={(e) => onGpuChange(e.target.value)}
            >
              <option value="high">2.5D Chuẩn</option>
              <option value="eco">Tiết kiệm GPU</option>
              <option value="fallback2d">Bản đồ 2D</option>
            </select>
          </div>
        </section>

        {/* Top-Right Cluster: ContextDrawer Trigger, Urgent Approvals & Exit to 2D */}
        <section className="v25-glass v25-hud-top-right" aria-label="Điều hướng không gian 2.5D">
          {pendingApprovals > 0 ? (
            <button
              type="button"
              className="btn btn-warning btn-sm"
              onClick={onOpenInboxDrawer}
              title="Mở ngay hộp chờ duyệt"
            >
              Duyệt gấp ({pendingApprovals})
            </button>
          ) : null}

          <button
            type="button"
            className={catalogOpen ? 'btn btn-primary btn-sm' : 'btn btn-secondary btn-sm'}
            aria-expanded={catalogOpen}
            data-testid="toggle-catalog-drawer"
            onClick={onToggleCatalog}
          >
            Danh mục ({VILLAGE_MC_OBJECTS.length})
          </button>

          <button
            type="button"
            className="btn btn-secondary btn-sm v25-hide-mobile"
            onClick={() => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', ctrlKey: true }))}
            title="Mở bảng lệnh nhanh (Ctrl+K)"
          >
            Ctrl+K
          </button>

          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => navigateTo('#/home')}
          >
            Về 2D Mission Control
          </button>
        </section>
      </div>

      {/* Bottom-Center Cluster: Collapsible Antigravity Live Answer Card + 1-Prompt Command Dock */}
      <section className="v25-hud-bottom" aria-label="Điều khiển nhanh AI Village">
        {displayTask && !cardHidden ? (
          <div className="v25-glass v25-answer-card">
            <div className="v25-answer-head">
              <div className="v25-live-strip-info">
                <StatusBadge status={displayTask.status} />
                <strong className="v25-task-title" title={displayTask.title}>
                  {displayTask.title}
                </strong>
                <span className="muted-text" style={{ fontSize: '0.78rem' }}>
                  {getHumanProgressLabel(displayTask, activeMeetingsCount)}
                </span>
              </div>

              <div className="v25-live-strip-actions">
                {['RUNNING', 'ASSIGNED', 'QUEUED'].includes(displayTask.status) ? (
                  <>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={interruptBusy}
                      onClick={() => handleQuickInterrupt('PAUSE')}
                    >
                      Tạm dừng
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      disabled={interruptBusy}
                      onClick={() => handleQuickInterrupt('CANCEL')}
                    >
                      Hủy
                    </button>
                  </>
                ) : null}

                {deliverables?.direct_answer ? (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => setCardCollapsed((prev) => !prev)}
                  >
                    {cardCollapsed ? 'Mở rộng' : 'Thu gọn'}
                  </button>
                ) : null}

                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setCardHidden(true)}
                  aria-label="Đóng thẻ kết quả"
                >
                  ✕
                </button>
              </div>
            </div>

            {!cardCollapsed && deliverables?.direct_answer ? (
              <div className="v25-answer-body">{deliverables.direct_answer}</div>
            ) : null}

            {!cardCollapsed && (deliverables?.artifacts?.length || deliverables?.meeting_decision_summary) ? (
              <div className="v25-live-strip-actions">
                {deliverables?.artifacts
                  ?.filter((art) => /\.(png|jpe?g|webp|gif)$/i.test(art.relative_path || ''))
                  .slice(0, 3)
                  .map((art) => (
                    <a
                      key={`thumb-${art.artifact_id}`}
                      href={art.download_url}
                      target="_blank"
                      rel="noreferrer"
                      title={art.relative_path}
                    >
                      <img
                        src={art.download_url}
                        alt={art.relative_path.split('/').pop()}
                        className="rpc-thumb"
                      />
                    </a>
                  ))}
                {deliverables?.meeting_decision_summary ? (
                  <span className="v25-note-chip" title={deliverables.meeting_decision_summary}>
                    Họp chốt: {deliverables.meeting_decision_summary.slice(0, 64)}
                  </span>
                ) : null}
                {deliverables?.artifacts?.slice(0, 6).map((art) => (
                  <a
                    key={art.artifact_id}
                    href={art.download_url}
                    target="_blank"
                    rel="noreferrer"
                    className="v25-deliverable-chip"
                    title={`${art.relative_path} (${art.verification_status})`}
                  >
                    ⬇ {art.relative_path.split('/').pop()}
                  </a>
                ))}
                {deliverables?.direct_answer
                  ? ['docx', 'xlsx', 'pdf', 'pptx']
                      .filter(
                        (fmt) =>
                          !(deliverables?.artifacts || []).some((a) =>
                            a.relative_path.toLowerCase().endsWith(`.${fmt}`)
                          )
                      )
                      .map((fmt) => (
                        <a
                          key={fmt}
                          href={`/api/v1/tasks/${encodeURIComponent(displayTask.task_id)}/export?fmt=${fmt}`}
                          download
                          className="v25-deliverable-chip"
                          title={`Xuất nhanh kết quả sang .${fmt}`}
                        >
                          {fmt.toUpperCase()}
                        </a>
                      ))
                  : null}
              </div>
            ) : null}
          </div>
        ) : null}

        <div className="v25-glass v25-prompt-dock">
          <form onSubmit={handleQuickSubmit}>
            <RichPromptComposer
              compact
              rows={1}
              maxHeight={180}
              submitOnEnter
              value={prompt}
              onChange={setPrompt}
              selectedSkills={selectedSkills}
              onSkillsChange={setSelectedSkills}
              attachments={uploadedFiles}
              onAttachmentsChange={setUploadedFiles}
              onSubmit={handleQuickSubmit}
              disabled={submitting}
              ariaLabel="Giao việc nhanh cho AI Village"
              placeholder="Hỏi nhanh hoặc giao việc... (gõ / chọn Skill, Ctrl+V dán ảnh, Shift+Enter xuống dòng)"
              rightControls={
                <>
                  <select
                    aria-label="Chế độ thực thi nhanh"
                    className="v25-select-compact"
                    value={orchestrationMode}
                    onChange={(e) => setOrchestrationMode(e.target.value)}
                  >
                    <option value="auto">⚡ Tự động</option>
                    <option value="fast">💬 Hỏi nhanh</option>
                    <option value="team">🏢 Họp nhóm</option>
                  </select>
                  <button type="submit" className="btn btn-primary btn-sm" disabled={submitting || !prompt.trim()}>
                    {submitting ? 'Đang gửi...' : 'Giao việc'}
                  </button>
                </>
              }
            />
          </form>

          <div className="v25-preset-row">
            <button type="button" className="v25-preset-btn" onClick={() => onFocusPreset('overview')}>
              Toàn cảnh
            </button>
            <button type="button" className="v25-preset-btn" onClick={() => onFocusPreset('master')}>
              Bàn Master
            </button>
            <button type="button" className="v25-preset-btn" onClick={() => onFocusPreset('meeting')}>
              Phòng họp
            </button>
            <button type="button" className="v25-preset-btn" onClick={() => onFocusPreset('departments')}>
              Khu Phòng ban
            </button>
            <button type="button" className="v25-preset-btn" onClick={() => onFocusPreset('vault')}>
              Kho Vault
            </button>
            <button type="button" className="v25-preset-btn" onClick={() => onFocusPreset('servers')}>
              Hạ tầng
            </button>
            {onTogglePatrol ? (
              <button
                type="button"
                data-testid="village-patrol-btn"
                className={patrolActive ? 'v25-preset-btn v25-preset-btn-active' : 'v25-preset-btn'}
                onClick={onTogglePatrol}
              >
                {patrolActive ? '⏹ Dừng tuần tra' : '🚶 Tuần tra 9 Phòng'}
              </button>
            ) : null}
            {latestCompleted && (!displayTask || cardHidden) ? (
              <button
                type="button"
                className="v25-preset-btn"
                onClick={() => {
                  setTrackedTaskId(latestCompleted.task_id);
                  setCardHidden(false);
                  setCardCollapsed(false);
                }}
              >
                💬 Xem trả lời gần nhất
              </button>
            ) : null}
            {submitNotice ? <span className="v25-submit-notice">{submitNotice}</span> : null}
          </div>
        </div>
      </section>
    </div>
  );
}

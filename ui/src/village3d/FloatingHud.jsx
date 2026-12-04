import { useEffect, useState } from 'react';
import { StatusBadge } from '../components/StateBanner.jsx';
import { apiClient } from '../lib/apiClient.js';
import { navigateTo } from '../lib/routes.js';
import { VILLAGE_MC_OBJECTS } from './villageConfig.js';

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
  onToggleCatalog,
  onFocusPreset,
  onOpenInboxDrawer,
  refreshAll,
}) {
  const [prompt, setPrompt] = useState('');
  const [runMode, setRunMode] = useState('background');
  const [submitting, setSubmitting] = useState(false);
  const [submitNotice, setSubmitNotice] = useState('');
  const [trackedTaskId, setTrackedTaskId] = useState('');
  const [deliverables, setDeliverables] = useState(null);
  const [interruptBusy, setInterruptBusy] = useState(false);

  const activeTask =
    tasks.find((t) => ['RUNNING', 'ASSIGNED', 'QUEUED', 'WAITING_APPROVAL', 'BLOCKED'].includes(t.status)) ||
    null;
  const focusTask =
    (trackedTaskId && tasks.find((t) => t.task_id === trackedTaskId)) || activeTask || tasks[0] || null;

  useEffect(() => {
    let cancelled = false;
    if (!focusTask || !['COMPLETED', 'FAILED'].includes(focusTask.status)) {
      setDeliverables(null);
      return undefined;
    }
    apiClient
      .getTaskDeliverables(focusTask.task_id)
      .then((bundle) => {
        if (!cancelled) setDeliverables(bundle);
      })
      .catch(() => {
        if (!cancelled) setDeliverables(null);
      });
    return () => {
      cancelled = true;
    };
  }, [focusTask?.task_id, focusTask?.status]);

  async function handleQuickSubmit(e) {
    e.preventDefault();
    const trimmed = prompt.trim();
    if (!trimmed || submitting) return;
    setSubmitting(true);
    setSubmitNotice('');
    try {
      const res = await apiClient.submitTask({
        prompt: trimmed,
        execute_mode: runMode,
        auto_plan: true,
      });
      setPrompt('');
      if (res?.task_id) {
        setTrackedTaskId(res.task_id);
        setSubmitNotice(`Đã giao cho Master (${res.task_id.slice(0, 12)})`);
      }
      await refreshAll?.();
    } catch (err) {
      setSubmitNotice(err?.message || 'Không thể giao tác vụ.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleQuickInterrupt(action) {
    if (!focusTask || interruptBusy) return;
    setInterruptBusy(true);
    try {
      await apiClient.interruptTask(focusTask.task_id, {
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

  const inboxCount = overview?.action_inbox_count ?? 0;

  return (
    <div className="v25-hud-layer">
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
            <span className="village-pill pill-pink">Cần duyệt: {inboxCount}</span>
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
          {inboxCount > 0 ? (
            <button
              type="button"
              className="btn btn-warning btn-sm"
              onClick={onOpenInboxDrawer}
              title="Mở ngay hộp chờ duyệt"
            >
              Duyệt gấp ({inboxCount})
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

      {/* Bottom-Center Cluster: Live Task/Deliverable Strip + 1-Prompt Command Dock + Camera Presets */}
      <section className="v25-hud-bottom" aria-label="Điều khiển nhanh AI Village">
        {focusTask ? (
          <div className="v25-glass v25-live-strip">
            <div className="v25-live-strip-info">
              <StatusBadge status={focusTask.status} />
              <strong className="v25-task-title" title={focusTask.title}>
                {focusTask.title}
              </strong>
              {deliverables?.meeting_decision_summary ? (
                <span className="v25-note-chip" title={deliverables.meeting_decision_summary}>
                  Họp chốt: {deliverables.meeting_decision_summary.slice(0, 64)}
                </span>
              ) : null}
            </div>

            <div className="v25-live-strip-actions">
              {['RUNNING', 'ASSIGNED', 'QUEUED'].includes(focusTask.status) ? (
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

              {deliverables?.artifacts?.slice(0, 3).map((art) => (
                <a
                  key={art.artifact_id}
                  href={art.download_url}
                  target="_blank"
                  rel="noreferrer"
                  className="v25-deliverable-chip"
                  title={`${art.relative_path} (${art.verification_status})`}
                >
                  {art.relative_path.split('/').pop()}
                </a>
              ))}
            </div>
          </div>
        ) : null}

        <div className="v25-glass v25-prompt-dock">
          <form className="v25-prompt-form" onSubmit={handleQuickSubmit}>
            <input
              type="text"
              aria-label="Giao việc nhanh cho AI Village"
              className="v25-prompt-input"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Giao việc cho AI Village... Master tự chia nhóm, họp và xuất kết quả"
            />
            <select
              aria-label="Chế độ thực thi nhanh"
              className="v25-select-compact"
              value={runMode}
              onChange={(e) => setRunMode(e.target.value)}
            >
              <option value="background">Chạy nền</option>
              <option value="sync">Chờ kết quả</option>
            </select>
            <button type="submit" className="btn btn-primary btn-sm" disabled={submitting || !prompt.trim()}>
              {submitting ? 'Đang gửi...' : 'Giao việc'}
            </button>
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
            <button type="button" className="v25-preset-btn" onClick={() => onFocusPreset('vault')}>
              Kho Vault
            </button>
            <button type="button" className="v25-preset-btn" onClick={() => onFocusPreset('servers')}>
              Hạ tầng
            </button>
            {submitNotice ? <span className="v25-submit-notice">{submitNotice}</span> : null}
          </div>
        </div>
      </section>
    </div>
  );
}

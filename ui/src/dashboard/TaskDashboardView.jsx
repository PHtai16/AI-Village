import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { classifyTimelineSeverity, getStatusExplanation, isTerminalTaskStatus } from '../lib/statusLabels.js';
import {
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
  formatDateTime,
  formatDurationMs,
} from '../components/StateBanner.jsx';

const KANBAN_COLUMNS = [
  { id: 'QUEUED', title: 'Chờ', statuses: ['QUEUED', 'ASSIGNED'], defaultTarget: 'QUEUED' },
  { id: 'RUNNING', title: 'Đang thực hiện', statuses: ['RUNNING'], defaultTarget: 'RUNNING' },
  { id: 'WAITING_APPROVAL', title: 'Chờ phê duyệt / Input', statuses: ['WAITING_APPROVAL', 'WAITING_INPUT'], defaultTarget: 'WAITING_APPROVAL' },
  { id: 'BLOCKED', title: 'Bị chặn', statuses: ['BLOCKED'], defaultTarget: 'BLOCKED' },
  { id: 'FAILED', title: 'Thất bại', statuses: ['FAILED'], defaultTarget: 'FAILED' },
  { id: 'COMPLETED', title: 'Hoàn thành', statuses: ['COMPLETED', 'CANCELLED'], defaultTarget: 'COMPLETED' },
];

const STATUS_FILTER_OPTIONS = [
  { id: '', label: 'Tất cả' },
  { id: 'RUNNING', label: 'Đang chạy' },
  { id: 'ISSUE', label: 'Sự cố / Chờ' },
  { id: 'COMPLETED', label: 'Hoàn thành' },
];

const JOURNAL_FILTER_OPTIONS = [
  { id: 'ALL', label: 'Tất cả' },
  { id: 'WARN_ERROR', label: 'Lỗi & Cảnh báo' },
  { id: 'TASK', label: 'Trạng thái Task' },
  { id: 'GOVERNANCE', label: 'Phê duyệt & Quyền' },
  { id: 'QA_VAULT', label: 'QA & Artifact' },
];

function matchesTaskStatusFilter(task, filterId) {
  if (!filterId) return true;
  if (filterId === 'RUNNING') return task.status === 'RUNNING' || task.status === 'ASSIGNED';
  if (filterId === 'ISSUE') {
    if (task.status === 'FAILED') return !task.incident_resolved;
    return ['BLOCKED', 'TIMED_OUT', 'WAITING_APPROVAL', 'WAITING_INPUT'].includes(task.status);
  }
  if (filterId === 'COMPLETED') return task.status === 'COMPLETED';
  return task.status === filterId;
}

export function TaskDashboardView({ routeParams }) {
  const { tasks, projects, actionInbox, refreshAll, lastSequence } = useMissionControl();
  const [selectedTaskId, setSelectedTaskId] = useState(routeParams.get('task') || '');
  const [activeTab, setActiveTab] = useState(routeParams.get('tab') || 'checklist');
  const [projectFilter, setProjectFilter] = useState(routeParams.get('project') || '');
  const [statusFilter, setStatusFilter] = useState(routeParams.get('status') || '');
  const [taskQuery, setTaskQuery] = useState('');
  const [taskSort, setTaskSort] = useState('recent');
  const [journalCategory, setJournalCategory] = useState('ALL');
  const [journalQuery, setJournalQuery] = useState('');

  const [taskDetail, setTaskDetail] = useState(null);
  const [checklist, setChecklist] = useState(null);
  const [timing, setTiming] = useState(null);
  const [timeline, setTimeline] = useState([]);
  const [runs, setRuns] = useState([]);
  const [qaResult, setQaResult] = useState(null);
  const [scheduler, setScheduler] = useState(null);
  const [loading, setLoading] = useState(false);
  const [guardError, setGuardError] = useState(null);
  const [transitionMsg, setTransitionMsg] = useState(null);
  const [draggingTaskId, setDraggingTaskId] = useState(null);

  useEffect(() => {
    const paramTask = routeParams.get('task');
    const paramTab = routeParams.get('tab');
    const paramProj = routeParams.get('project');
    const paramStatus = routeParams.get('status');
    if (paramTask) setSelectedTaskId(paramTask);
    if (paramTab) setActiveTab(paramTab);
    if (paramProj !== null) setProjectFilter(paramProj);
    if (paramStatus !== null) setStatusFilter(paramStatus);
  }, [routeParams]);

  const filteredTasks = useMemo(() => {
    const q = taskQuery.trim().toLowerCase();
    const list = tasks.filter((t) => {
      if (projectFilter && t.project_id !== projectFilter) return false;
      if (!matchesTaskStatusFilter(t, statusFilter)) return false;
      if (q) {
        return (
          String(t.title || '').toLowerCase().includes(q) ||
          String(t.task_id || '').toLowerCase().includes(q) ||
          String(t.status || '').toLowerCase().includes(q)
        );
      }
      return true;
    });
    if (taskSort === 'title') {
      return [...list].sort((a, b) => String(a.title || '').localeCompare(String(b.title || '')));
    }
    if (taskSort === 'priority') {
      const rank = { URGENT: 4, CRITICAL: 4, HIGH: 3, NORMAL: 2, MEDIUM: 2, LOW: 1 };
      const score = (p) => (typeof p === 'number' ? p : rank[String(p || '').toUpperCase()] || 0);
      return [...list].sort((a, b) => score(b.priority) - score(a.priority));
    }
    return [...list].sort(
      (a, b) =>
        (Date.parse(b.updated_at || b.created_at || '') || 0) -
        (Date.parse(a.updated_at || a.created_at || '') || 0)
    );
  }, [tasks, projectFilter, statusFilter, taskQuery, taskSort]);

  useEffect(() => {
    if (filteredTasks.length === 0) {
      if ((statusFilter || projectFilter || taskQuery.trim()) && !routeParams.get('task')) {
        setSelectedTaskId('');
        setTaskDetail(null);
      }
      return;
    }
    if (!selectedTaskId) {
      setSelectedTaskId(filteredTasks[0].task_id);
    } else if (
      statusFilter &&
      !routeParams.get('task') &&
      !filteredTasks.some((t) => t.task_id === selectedTaskId)
    ) {
      setSelectedTaskId(filteredTasks[0].task_id);
    }
  }, [selectedTaskId, filteredTasks, statusFilter, projectFilter, taskQuery, routeParams]);

  const loadTaskDetails = useCallback(async () => {
    setLoading(true);
    try {
      const schedPromise = apiClient.getScheduler();
      if (selectedTaskId) {
        const [td, chk, tm, tl, rn, qa, sc] = await Promise.all([
          apiClient.getTask(selectedTaskId),
          apiClient.getTaskChecklist(selectedTaskId),
          apiClient.getTaskTiming(selectedTaskId),
          apiClient.getTaskTimeline(selectedTaskId),
          apiClient.getTaskRuns(selectedTaskId),
          apiClient.getTaskQa(selectedTaskId),
          schedPromise,
        ]);
        setTaskDetail(td);
        setChecklist(chk);
        setTiming(tm);
        setTimeline(tl?.entries || []);
        setRuns(rn || []);
        setQaResult(qa);
        setScheduler(sc);
      } else {
        const [tl, sc] = await Promise.all([apiClient.listTimeline({ limit: 100 }), schedPromise]);
        setTimeline(tl?.entries || []);
        setScheduler(sc);
      }
    } catch (err) {
      setGuardError(err.message);
    } finally {
      setLoading(false);
    }
  }, [selectedTaskId]);

  useEffect(() => {
    loadTaskDetails();
  }, [loadTaskDetails, lastSequence]);

  async function handleKanbanTransition(taskId, targetStatus) {
    setGuardError(null);
    setTransitionMsg(null);
    try {
      const updated = await apiClient.transitionTask(taskId, {
        target_status: targetStatus,
        reason: `Kanban operator transition to ${targetStatus}`,
      });
      setTransitionMsg(`Đã chuyển ${taskId} sang ${updated.status}.`);
      await refreshAll();
      await loadTaskDetails();
    } catch (err) {
      setGuardError(`Bị chặn bởi State Machine Guard (${err.errorCode}): ${err.message}`);
    }
  }

  async function handleQuickInterrupt(action) {
    if (!taskDetail) return;
    setGuardError(null);
    setTransitionMsg(null);
    try {
      const res = await apiClient.interruptTask(taskDetail.task_id, {
        action,
        run_id: taskDetail.active_run_id || null,
        reason: `Task Dashboard operator ${action}`,
      });
      setTransitionMsg(`Đã gửi lệnh ${action}: ${res.status} — ${res.message}`);
      await refreshAll();
      await loadTaskDetails();
    } catch (err) {
      setGuardError(err.message);
    }
  }

  async function handleResolveIncident() {
    if (!taskDetail) return;
    setGuardError(null);
    setTransitionMsg(null);
    try {
      const res = await apiClient.resolveTaskIncident(taskDetail.task_id, {
        reason: 'Người vận hành xác nhận đã xử lý sự cố từ Task Dashboard',
      });
      setTransitionMsg(
        res.already_resolved
          ? `Sự cố của ${taskDetail.task_id} đã được đánh dấu xử lý trước đó.`
          : `Đã đánh dấu xử lý sự cố cho ${taskDetail.task_id}.`
      );
      await refreshAll();
      await loadTaskDetails();
    } catch (err) {
      setGuardError(err.message);
    }
  }

  const latestFailedRun = useMemo(
    () => runs.find((r) => Boolean(r.error_code || r.error_message)) || null,
    [runs]
  );

  const pendingTaskInbox = useMemo(
    () => (taskDetail ? actionInbox.filter((i) => i.task_id === taskDetail.task_id) : []),
    [actionInbox, taskDetail]
  );

  const filteredTimeline = useMemo(() => {
    const q = journalQuery.trim().toLowerCase();
    return timeline.filter((ev) => {
      const evt = String(ev.event_type || '').toLowerCase();
      const sev = classifyTimelineSeverity(ev);
      if (journalCategory === 'WARN_ERROR' && !['WARNING', 'ERROR', 'CRITICAL'].includes(sev)) {
        return false;
      }
      if (journalCategory === 'TASK' && !evt.startsWith('task.') && !evt.startsWith('run.')) {
        return false;
      }
      if (journalCategory === 'GOVERNANCE' && !evt.includes('approval') && !evt.includes('permission') && !evt.includes('policy')) {
        return false;
      }
      if (journalCategory === 'QA_VAULT' && !evt.includes('qa') && !evt.includes('artifact') && !evt.includes('evidence')) {
        return false;
      }
      if (q) {
        return (
          evt.includes(q) ||
          String(ev.summary || '').toLowerCase().includes(q) ||
          String(ev.actor_id || '').toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [timeline, journalCategory, journalQuery]);

  const completedSteps = checklist?.completed_count ?? taskDetail?.checklist_completed_count ?? 0;
  const totalSteps = checklist?.total_count ?? taskDetail?.checklist_total_count ?? 0;
  const progressRatio = totalSteps > 0 ? Math.min(1, Math.max(0, completedSteps / totalSteps)) : 0;
  const isTerminal = taskDetail ? isTerminalTaskStatus(taskDetail.status) : true;

  return (
    <div className="tasks-view">
      <div className="page-header">
        <div>
          <h1>Task Dashboard</h1>
          <p className="muted-text">
            Checklist bước thật, chẩn đoán lỗi tức thời, Kanban đồng bộ State Machine, Timing, Event Journal và Scheduler.
          </p>
        </div>
        <div className="header-controls">
          <div className="filter-chips" role="group" aria-label="Lọc nhanh theo trạng thái tác vụ">
            {STATUS_FILTER_OPTIONS.map((opt) => (
              <button
                key={opt.id || 'all'}
                type="button"
                className={statusFilter === opt.id ? 'filter-chip active' : 'filter-chip'}
                onClick={() => setStatusFilter(opt.id)}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <input
            type="search"
            aria-label="Tìm kiếm tác vụ"
            placeholder="Tìm theo tên, ID..."
            value={taskQuery}
            onChange={(e) => setTaskQuery(e.target.value)}
          />
          <select aria-label="Sắp xếp tác vụ" value={taskSort} onChange={(e) => setTaskSort(e.target.value)}>
            <option value="recent">Mới nhất</option>
            <option value="priority">Ưu tiên cao</option>
            <option value="title">Tên A-Z</option>
          </select>
          <select aria-label="Lọc theo Project" value={projectFilter} onChange={(e) => setProjectFilter(e.target.value)}>
            <option value="">Tất cả Project</option>
            {projects.map((p) => (
              <option key={p.project_id} value={p.project_id}>
                {p.name || p.project_id}
              </option>
            ))}
          </select>
          <select
            aria-label="Chọn Task"
            value={selectedTaskId}
            onChange={(e) => setSelectedTaskId(e.target.value)}
          >
            <option value="">-- Chọn Task --</option>
            {filteredTasks.map((t) => (
              <option key={t.task_id} value={t.task_id}>
                {t.title} ({t.status}{t.incident_resolved ? ' · Đã xử lý' : ''})
              </option>
            ))}
          </select>
        </div>
      </div>

      {guardError ? <ErrorState message={guardError} /> : null}
      {transitionMsg ? <div className="state-box state-info">{transitionMsg}</div> : null}

      {!taskDetail &&
      filteredTasks.length === 0 &&
      (statusFilter || projectFilter || taskQuery.trim()) &&
      activeTab !== 'kanban' &&
      activeTab !== 'scheduler' ? (
        <EmptyState
          title="Không có tác vụ phù hợp bộ lọc"
          description="Hiện không có sự cố hay tác vụ nào khớp điều kiện lọc này."
        />
      ) : null}

      {/* Visibility of System Status + Root-Cause Diagnostics Strip */}
      {taskDetail ? (
        <section className="panel diag-banner" data-component-id="mc.task_diagnostics" aria-label="Chẩn đoán nhanh tác vụ">
          <div className="diag-header">
            <div>
              <div className="row-title">
                <StatusBadge status={taskDetail.status} />
                <strong>{taskDetail.title}</strong>
                <code className="mono">{taskDetail.task_id}</code>
              </div>
              <div className="muted-text" style={{ marginTop: '0.2rem' }}>
                {getStatusExplanation(taskDetail.status)}
              </div>
            </div>
            <div className="row-actions">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => navigateTo(`#/chat?task=${encodeURIComponent(taskDetail.task_id)}`)}
              >
                Mở trong Chat Master
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={isTerminal || taskDetail.status !== 'RUNNING'}
                onClick={() => handleQuickInterrupt('PAUSE')}
                title={taskDetail.status === 'RUNNING' ? 'Tạm dừng tác vụ đang chạy' : 'Chỉ tạm dừng được khi Task đang RUNNING'}
              >
                Tạm dừng
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={isTerminal || !['PAUSED', 'WAITING_INPUT', 'BLOCKED'].includes(taskDetail.status)}
                onClick={() => handleQuickInterrupt('RESUME')}
                title="Tiếp tục thực thi tác vụ đang tạm dừng hoặc bị chặn"
              >
                Tiếp tục
              </button>
              <button
                type="button"
                className="btn btn-danger btn-sm"
                disabled={isTerminal}
                onClick={() => handleQuickInterrupt('CANCEL')}
                title={isTerminal ? 'Không thể hủy tác vụ đã kết thúc' : 'Dừng hủy tác vụ đang mở'}
              >
                Hủy nhiệm vụ
              </button>
              {taskDetail.status === 'FAILED' && !taskDetail.metadata?.incident_resolved ? (
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={handleResolveIncident}
                  title="Đánh dấu sự cố này đã được xử lý trong bộ đếm vận hành nhưng vẫn giữ lịch sử audit"
                >
                  Đánh dấu đã xử lý
                </button>
              ) : null}
            </div>
          </div>

          {latestFailedRun ? (
            <div className="diag-error-callout" role="alert">
              <div>
                <strong>Nguyên nhân dừng từ Run mới nhất ({latestFailedRun.run_id}):</strong>{' '}
                <span className="mono">[{latestFailedRun.error_code || 'RUN_ERROR'}]</span>{' '}
                {latestFailedRun.error_message}
                {latestFailedRun.error_retryable !== null && latestFailedRun.error_retryable !== undefined
                  ? ` (Có thể thử lại: ${latestFailedRun.error_retryable ? 'Có' : 'Không'})`
                  : ''}
              </div>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setActiveTab('qa')}>
                Mở QA &amp; Run Logs
              </button>
            </div>
          ) : null}

          {taskDetail.status === 'FAILED' && taskDetail.metadata?.incident_resolved ? (
            <div className="state-box state-info" style={{ marginTop: '0.5rem' }}>
              <strong>Sự cố đã được xử lý:</strong>{' '}
              {String(taskDetail.metadata.incident_resolution_reason || 'Đã xác nhận xử lý')}
              {taskDetail.metadata.incident_resolved_by
                ? ` · Bởi: ${taskDetail.metadata.incident_resolved_by}`
                : ''}
              {taskDetail.metadata.incident_resolved_at
                ? ` · Lúc: ${formatDateTime(taskDetail.metadata.incident_resolved_at)}`
                : ''}
              {taskDetail.metadata.incident_superseded_by_task_id
                ? ` · Task thay thế: ${taskDetail.metadata.incident_superseded_by_task_id}`
                : ''}
            </div>
          ) : null}

          {pendingTaskInbox.length > 0 ? (
            <div className="diag-warn-callout">
              <span>
                Tác vụ này có <strong>{pendingTaskInbox.length}</strong> yêu cầu cần người vận hành xử lý tại Action Inbox.
              </span>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => navigateTo('#/approvals?tab=inbox')}
              >
                Xử lý ngay
              </button>
            </div>
          ) : null}
        </section>
      ) : null}

      <div className="tabs" role="tablist">
        {[
          { id: 'checklist', label: 'Checklist Board' },
          { id: 'kanban', label: 'Kanban' },
          { id: 'timing', label: 'Task Timing' },
          { id: 'journal', label: 'Activity Journal' },
          { id: 'scheduler', label: 'Scheduler' },
          { id: 'qa', label: 'QA & Run Logs' },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            className={activeTab === tab.id ? 'tab-btn active' : 'tab-btn'}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {loading && !taskDetail && activeTab !== 'kanban' && activeTab !== 'scheduler' ? <LoadingState /> : null}

      {activeTab === 'checklist' ? (
        <section className="panel" data-component-id="mc.task_checklist">
          {!taskDetail ? (
            <EmptyState title="Chưa chọn Task" />
          ) : (
            <>
              <div className="panel-header">
                <div style={{ flex: 1, minWidth: '240px' }}>
                  <h2>
                    {taskDetail.title} <StatusBadge status={taskDetail.status} />
                  </h2>
                  <div className="muted-text tabular-nums">
                    {taskDetail.task_id} · Tiến độ thực tế:{' '}
                    <strong>
                      {completedSteps} / {totalSteps} bước
                    </strong>
                  </div>
                  <div
                    className="step-progress-track"
                    role="progressbar"
                    aria-label="Tiến độ bước hoàn thành"
                    aria-valuemin={0}
                    aria-valuemax={Math.max(1, totalSteps)}
                    aria-valuenow={completedSteps}
                  >
                    <div
                      className="step-progress-fill"
                      style={{ transform: `scaleX(${progressRatio})` }}
                    />
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => navigateTo(`#/vault?task=${encodeURIComponent(taskDetail.task_id)}`)}
                >
                  Xem Artifact ({taskDetail.artifact_ids.length})
                </button>
              </div>
              {!checklist?.items?.length ? (
                <EmptyState title="Task chưa có checklist bước nào" />
              ) : (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>Bước công việc</th>
                        <th>Agent phụ trách</th>
                        <th>Trạng thái</th>
                        <th>Bằng chứng</th>
                      </tr>
                    </thead>
                    <tbody>
                      {checklist.items.map((item) => (
                        <tr key={item.checklist_item_id}>
                          <td className="tabular-nums">{item.order_index}</td>
                          <td>{item.title}</td>
                          <td>{item.assigned_agent_id || '—'}</td>
                          <td>
                            <StatusBadge status={item.status} />
                          </td>
                          <td className="mono">{item.evidence_reference || 'Chưa có'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </section>
      ) : null}

      {activeTab === 'kanban' ? (
        <div className="stack-gap">
          <div className="muted-text">
            Gợi ý điều khiển: Kéo thả hoặc chọn trạng thái đích. Mọi chuyển đổi không hợp lệ sẽ bị backend State Machine Guard từ chối an toàn.
          </div>
          <section className="kanban-board" data-component-id="mc.kanban" aria-label="Bảng Kanban">
            {KANBAN_COLUMNS.map((col) => {
              const colTasks = filteredTasks.filter((t) => col.statuses.includes(t.status));
              return (
                <div
                  key={col.id}
                  className="kanban-col"
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={() => {
                    if (draggingTaskId) {
                      handleKanbanTransition(draggingTaskId, col.defaultTarget);
                      setDraggingTaskId(null);
                    }
                  }}
                >
                  <div className="kanban-col-header">
                    <strong>{col.title}</strong>
                    <span className="count-pill tabular-nums">{colTasks.length}</span>
                  </div>
                  {colTasks.length === 0 ? (
                    <div className="muted-text kanban-empty">Trống</div>
                  ) : (
                    colTasks.map((t) => (
                      <div
                        key={t.task_id}
                        className="kanban-card"
                        draggable
                        onDragStart={() => setDraggingTaskId(t.task_id)}
                      >
                        <div className="row-title">
                          <StatusBadge status={t.status} />
                          <button
                            type="button"
                            className="btn-link"
                            onClick={() => {
                              setSelectedTaskId(t.task_id);
                              setActiveTab('checklist');
                            }}
                          >
                            {t.title}
                          </button>
                        </div>
                        <div className="muted-text mono">{t.task_id}</div>
                        <div className="kanban-move-row">
                          <select
                            aria-label={`Chuyển trạng thái ${t.task_id}`}
                            defaultValue=""
                            onChange={(e) => {
                              if (e.target.value) {
                                handleKanbanTransition(t.task_id, e.target.value);
                                e.target.value = '';
                              }
                            }}
                          >
                            <option value="">Chuyển trạng thái...</option>
                            <option value="QUEUED">QUEUED</option>
                            <option value="RUNNING">RUNNING</option>
                            <option value="BLOCKED">BLOCKED</option>
                            <option value="COMPLETED">COMPLETED</option>
                            <option value="CANCELLED">CANCELLED</option>
                          </select>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              );
            })}
          </section>
        </div>
      ) : null}

      {activeTab === 'timing' ? (
        <section className="panel" data-component-id="mc.task_timing">
          <h2>Đồng hồ &amp; Thời gian thực thi</h2>
          {!timing ? (
            <EmptyState title="Chưa chọn Task" />
          ) : (
            <dl className="metric-dl">
              <div>
                <dt>Trạng thái hiện tại</dt>
                <dd>
                  <StatusBadge status={timing.status} />
                </dd>
              </div>
              <div>
                <dt>Thời điểm tạo</dt>
                <dd className="tabular-nums">{formatDateTime(timing.created_at)}</dd>
              </div>
              <div>
                <dt>Bắt đầu thực thi</dt>
                <dd className="tabular-nums">{timing.started_at ? formatDateTime(timing.started_at) : 'Chưa bắt đầu'}</dd>
              </div>
              <div>
                <dt>Kết thúc</dt>
                <dd className="tabular-nums">{timing.finished_at ? formatDateTime(timing.finished_at) : 'Đang mở'}</dd>
              </div>
              <div>
                <dt>Tổng thời gian thực thi (từ timestamp gốc)</dt>
                <dd className="tabular-nums">{formatDurationMs(timing.elapsed_ms)}</dd>
              </div>
              <div>
                <dt>Thời gian chờ phê duyệt</dt>
                <dd className="tabular-nums">{formatDurationMs(timing.waiting_approval_ms)}</dd>
              </div>
              <div>
                <dt>Thời gian bị chặn</dt>
                <dd className="tabular-nums">{formatDurationMs(timing.blocked_ms)}</dd>
              </div>
            </dl>
          )}
        </section>
      ) : null}

      {activeTab === 'journal' ? (
        <section className="panel" data-component-id="mc.activity_journal">
          <div className="panel-header">
            <h2>
              Activity Journal gốc ({filteredTimeline.length} / {timeline.length} sự kiện)
            </h2>
            <div className="filter-bar">
              <div className="filter-chips" role="group" aria-label="Lọc loại sự kiện nhật ký">
                {JOURNAL_FILTER_OPTIONS.map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    className={journalCategory === opt.id ? 'filter-chip active' : 'filter-chip'}
                    onClick={() => setJournalCategory(opt.id)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
              <input
                type="search"
                aria-label="Lọc sự kiện theo từ khóa"
                placeholder="Lọc event, actor hoặc mô tả..."
                value={journalQuery}
                onChange={(e) => setJournalQuery(e.target.value)}
              />
            </div>
          </div>

          {filteredTimeline.length === 0 ? (
            <EmptyState
              title={timeline.length === 0 ? 'Chưa có sự kiện nào' : 'Không có sự kiện khớp bộ lọc'}
              description={timeline.length > 0 ? 'Thử chọn Tất cả hoặc xóa từ khóa tìm kiếm.' : ''}
            />
          ) : (
            <ul className="timeline-list">
              {filteredTimeline.map((ev) => {
                const sev = classifyTimelineSeverity(ev);
                const sevClass =
                  sev === 'ERROR' || sev === 'CRITICAL'
                    ? 'timeline-severity-danger'
                    : sev === 'WARNING'
                    ? 'timeline-severity-warn'
                    : '';
                return (
                  <li key={ev.event_id} className={`timeline-item ${sevClass}`}>
                    <span className="seq-tag tabular-nums">#{ev.sequence_number}</span>
                    {sev !== 'INFO' ? <StatusBadge status={sev} /> : null}
                    <span className="mono">{ev.event_type}</span>
                    <span className="timeline-summary">{ev.summary}</span>
                    <span className="muted-text tabular-nums">
                      {ev.actor_id || ev.source} · {formatDateTime(ev.timestamp)}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      ) : null}

      {activeTab === 'scheduler' ? (
        <section className="panel" data-component-id="mc.scheduler">
          <h2>Scheduler &amp; Execution Leases</h2>
          {!scheduler ? (
            <LoadingState />
          ) : !scheduler.queue_entries.length && !scheduler.active_leases.length && !scheduler.schedules.length ? (
            <EmptyState title="Chưa có tác vụ lập lịch hoặc hàng đợi đang chạy" />
          ) : (
            <div className="stack-gap">
              <div>
                <h3>Active Leases ({scheduler.active_leases.length})</h3>
                <ul className="compact-list">
                  {scheduler.active_leases.map((l) => (
                    <li key={l.lease_id} className="list-row">
                      <span>
                        <code>{l.lease_id}</code> · worker <strong>{l.worker_id}</strong> · fencing{' '}
                        <span className="mono tabular-nums">#{l.fencing_token}</span>
                      </span>
                      <StatusBadge status={l.state} />
                    </li>
                  ))}
                </ul>
              </div>
              <div className="home-two-col">
                <div className="list-row">
                  <span>Hàng đợi hiện tại (Queue Entries)</span>
                  <strong className="tabular-nums">{scheduler.queue_entries.length}</strong>
                </div>
                <div className="list-row">
                  <span>Lịch định kỳ (Schedules)</span>
                  <strong className="tabular-nums">{scheduler.schedules.length}</strong>
                </div>
              </div>
              <details className="disclosure-box">
                <summary>Xem dữ liệu JSON kỹ thuật (Schedules &amp; Queue)</summary>
                <pre className="code-pre" style={{ marginTop: '0.5rem' }}>
                  {JSON.stringify({ schedules: scheduler.schedules, queue_entries: scheduler.queue_entries }, null, 2)}
                </pre>
              </details>
            </div>
          )}
        </section>
      ) : null}

      {activeTab === 'qa' ? (
        <section className="panel" data-component-id="mc.qa_station">
          <h2>QA Summary &amp; Run Logs</h2>
          {qaResult ? (
            <div className="stack-gap">
              <div className="row-title">
                Kết luận QA: <StatusBadge status={qaResult.overall_verdict} />
              </div>
              {qaResult.evidence_records.length === 0 ? (
                <EmptyState title="Chưa có biên bản kiểm chứng QA" />
              ) : (
                <ul className="compact-list">
                  {qaResult.evidence_records.map((ev) => (
                    <li key={ev.evidence_id} className="list-row">
                      <div>
                        <strong>{ev.evidence_kind}</strong> · {ev.summary}
                        <div className="muted-text tabular-nums">
                          <span className="mono">{ev.evidence_id}</span> · bởi {ev.created_by} · {formatDateTime(ev.created_at)}
                        </div>
                      </div>
                      <StatusBadge status={ev.verification_status || 'RECORDED'} />
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : null}

          <h3 style={{ marginTop: '1rem' }}>Lịch sử Run ({runs.length})</h3>
          {runs.length === 0 ? (
            <EmptyState title="Chưa có Run thực thi" />
          ) : (
            <ul className="compact-list">
              {runs.map((r) => (
                <li key={r.run_id} className="list-row">
                  <div>
                    <div className="row-title">
                      <StatusBadge status={r.status} /> <code>{r.run_id}</code>
                    </div>
                    {r.error_message ? (
                      <div className="error-text" style={{ marginTop: '0.3rem', padding: '0.35rem 0.5rem', borderRadius: '4px' }}>
                        [{r.error_code}] {r.error_message} (retryable: {String(r.error_retryable)})
                      </div>
                    ) : null}
                  </div>
                  <span className="muted-text tabular-nums">{formatDateTime(r.started_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}
    </div>
  );
}

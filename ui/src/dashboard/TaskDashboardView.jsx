import { useCallback, useEffect, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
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

export function TaskDashboardView({ routeParams }) {
  const { tasks, projects, refreshAll, lastSequence } = useMissionControl();
  const [selectedTaskId, setSelectedTaskId] = useState(routeParams.get('task') || '');
  const [activeTab, setActiveTab] = useState(routeParams.get('tab') || 'checklist');
  const [projectFilter, setProjectFilter] = useState(routeParams.get('project') || '');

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
    if (paramTask) setSelectedTaskId(paramTask);
    if (paramTab) setActiveTab(paramTab);
    if (paramProj !== null) setProjectFilter(paramProj);
  }, [routeParams]);

  useEffect(() => {
    if (!selectedTaskId && tasks.length > 0) {
      setSelectedTaskId(tasks[0].task_id);
    }
  }, [selectedTaskId, tasks]);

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

  const filteredTasks = projectFilter ? tasks.filter((t) => t.project_id === projectFilter) : tasks;

  return (
    <div className="tasks-view">
      <div className="page-header">
        <div>
          <h1>Task Dashboard</h1>
          <p className="muted-text">
            Checklist bước thật, Kanban đồng bộ State Machine, Timing từ timestamp gốc, Event Journal và Scheduler.
          </p>
        </div>
        <div className="header-controls">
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
                {t.title} ({t.status})
              </option>
            ))}
          </select>
        </div>
      </div>

      {guardError ? <ErrorState message={guardError} /> : null}
      {transitionMsg ? <div className="state-box state-info">{transitionMsg}</div> : null}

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
                <div>
                  <h2>
                    {taskDetail.title} <StatusBadge status={taskDetail.status} />
                  </h2>
                  <div className="muted-text">
                    {taskDetail.task_id} · Tiến độ thực tế:{' '}
                    <strong>
                      {checklist?.completed_count ?? taskDetail.checklist_completed_count} /{' '}
                      {checklist?.total_count ?? taskDetail.checklist_total_count} bước
                    </strong>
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
                        <td>{item.order_index}</td>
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
              )}
            </>
          )}
        </section>
      ) : null}

      {activeTab === 'kanban' ? (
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
                  <span className="count-pill">{colTasks.length}</span>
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
                      <div className="muted-text">{t.task_id}</div>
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
                <dd>{formatDateTime(timing.created_at)}</dd>
              </div>
              <div>
                <dt>Bắt đầu thực thi</dt>
                <dd>{timing.started_at ? formatDateTime(timing.started_at) : 'Chưa bắt đầu'}</dd>
              </div>
              <div>
                <dt>Kết thúc</dt>
                <dd>{timing.finished_at ? formatDateTime(timing.finished_at) : 'Đang mở'}</dd>
              </div>
              <div>
                <dt>Tổng thời gian thực thi (từ timestamp gốc)</dt>
                <dd>{formatDurationMs(timing.elapsed_ms)}</dd>
              </div>
              <div>
                <dt>Thời gian chờ phê duyệt</dt>
                <dd>{formatDurationMs(timing.waiting_approval_ms)}</dd>
              </div>
              <div>
                <dt>Thời gian bị chặn</dt>
                <dd>{formatDurationMs(timing.blocked_ms)}</dd>
              </div>
            </dl>
          )}
        </section>
      ) : null}

      {activeTab === 'journal' ? (
        <section className="panel" data-component-id="mc.activity_journal">
          <h2>Activity Journal gốc ({timeline.length} sự kiện)</h2>
          {timeline.length === 0 ? (
            <EmptyState title="Chưa có sự kiện nào" />
          ) : (
            <ul className="timeline-list">
              {timeline.map((ev) => (
                <li key={ev.event_id} className="timeline-item">
                  <span className="seq-tag">#{ev.sequence_number}</span>
                  <span className="mono">{ev.event_type}</span>
                  <span>{ev.summary}</span>
                  <span className="muted-text">
                    {ev.actor_id || ev.source} · {formatDateTime(ev.timestamp)}
                  </span>
                </li>
              ))}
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
                        <code>{l.lease_id}</code> · worker {l.worker_id} · fencing #{l.fencing_token}
                      </span>
                      <StatusBadge status={l.state} />
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <h3>Schedules ({scheduler.schedules.length}) · Queue ({scheduler.queue_entries.length})</h3>
                <pre className="code-pre">
                  {JSON.stringify({ schedules: scheduler.schedules, queue_entries: scheduler.queue_entries }, null, 2)}
                </pre>
              </div>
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
                        <div className="muted-text">
                          {ev.evidence_id} · bởi {ev.created_by} · {formatDateTime(ev.created_at)}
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
                      <div className="error-text">
                        [{r.error_code}] {r.error_message} (retryable: {String(r.error_retryable)})
                      </div>
                    ) : null}
                  </div>
                  <span className="muted-text">{formatDateTime(r.started_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}
    </div>
  );
}

import { useCallback, useEffect, useRef, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { getStatusExplanation, isTerminalTaskStatus } from '../lib/statusLabels.js';
import { RichPromptComposer } from '../components/RichPromptComposer.jsx';
import { EmptyState, ErrorState, LoadingState, StatusBadge, formatDateTime } from '../components/StateBanner.jsx';

export function MasterChatView({ routeParams }) {
  const { projects, tasks, refreshAll, lastSequence } = useMissionControl();
  const [conversations, setConversations] = useState([]);
  const [selectedConvId, setSelectedConvId] = useState('');
  const [convDetail, setConvDetail] = useState(null);
  const [activeTaskId, setActiveTaskId] = useState(routeParams.get('task') || '');
  const [taskDetail, setTaskDetail] = useState(null);
  const [deliverables, setDeliverables] = useState(null);
  const [checklist, setChecklist] = useState(null);
  const [timeline, setTimeline] = useState([]);

  const [message, setMessage] = useState('');
  const [title, setTitle] = useState('');
  const [projectId, setProjectId] = useState('');
  const [attachmentRef, setAttachmentRef] = useState('');
  const [attachments, setAttachments] = useState([]);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [selectedSkills, setSelectedSkills] = useState([]);
  const [executeMode, setExecuteMode] = useState('background');
  const [sending, setSending] = useState(false);
  const [interruptReason, setInterruptReason] = useState('Người vận hành yêu cầu can thiệp');
  const [statusMessage, setStatusMessage] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const loadSeqRef = useRef(0);

  const loadConversations = useCallback(async () => {
    try {
      const list = await apiClient.listConversations();
      setConversations(list || []);
      if (!selectedConvId && list?.length) {
        setSelectedConvId(list[0].conversation_id);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [selectedConvId]);

  const loadConversationAndTask = useCallback(async () => {
    const seq = ++loadSeqRef.current;
    try {
      if (selectedConvId) {
        const detail = await apiClient.getConversation(selectedConvId);
        if (seq !== loadSeqRef.current) return;
        setConvDetail(detail);
        const linked = detail?.conversation?.linked_task_ids || [];
        if (!activeTaskId && linked.length > 0) {
          setActiveTaskId(linked[linked.length - 1]);
        }
      }
      if (activeTaskId) {
        const [td, chk, tl, deliv] = await Promise.all([
          apiClient.getTask(activeTaskId),
          apiClient.getTaskChecklist(activeTaskId),
          apiClient.getTaskTimeline(activeTaskId),
          apiClient.getTaskDeliverables(activeTaskId).catch(() => null),
        ]);
        if (seq !== loadSeqRef.current) return;
        setTaskDetail(td);
        setChecklist(chk);
        setTimeline(tl?.entries || []);
        setDeliverables(deliv);
      }
    } catch (err) {
      if (seq === loadSeqRef.current) {
        setError(err.message);
      }
    }
  }, [selectedConvId, activeTaskId]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    loadConversationAndTask();
  }, [loadConversationAndTask, lastSequence]);

  function addAttachment() {
    const cleaned = attachmentRef.trim();
    if (!cleaned || attachments.includes(cleaned)) return;
    setAttachments((prev) => [...prev, cleaned]);
    setAttachmentRef('');
  }

  async function handleSend(e) {
    e.preventDefault();
    if (!message.trim()) return;
    setSending(true);
    setError(null);
    setStatusMessage(null);
    try {
      const mergedInputs = [
        ...attachments,
        ...uploadedFiles.map((f) => f.relative_path).filter((p) => !attachments.includes(p)),
      ];
      const res = await apiClient.sendChatMessage({
        message: message.trim(),
        title: title.trim() || null,
        conversation_id: selectedConvId || null,
        project_id: projectId || null,
        input_references: mergedInputs,
        skills: selectedSkills,
        execute_mode: executeMode,
      });
      setMessage('');
      setTitle('');
      setAttachments([]);
      setUploadedFiles([]);
      setSelectedSkills([]);
      if (res.conversation_id) setSelectedConvId(res.conversation_id);
      if (res.task_id) {
        loadSeqRef.current += 1;
        setActiveTaskId(res.task_id);
        const [td, chk, tl] = await Promise.all([
          apiClient.getTask(res.task_id),
          apiClient.getTaskChecklist(res.task_id),
          apiClient.getTaskTimeline(res.task_id),
        ]);
        loadSeqRef.current += 1;
        setTaskDetail(td);
        setChecklist(chk);
        setTimeline(tl?.entries || []);
      }
      setStatusMessage(`Đã gửi yêu cầu tới Master: ${res.task_id} (${res.status}).`);
      await refreshAll();
      await loadConversations();
    } catch (err) {
      setError(err.message);
    } finally {
      setSending(false);
    }
  }

  async function handleInterrupt(action) {
    if (!activeTaskId) return;
    setError(null);
    try {
      const res = await apiClient.interruptTask(activeTaskId, {
        action,
        run_id: taskDetail?.active_run_id || null,
        conversation_id: selectedConvId || null,
        reason: interruptReason.trim() || `Operator ${action}`,
      });
      setStatusMessage(`Tín hiệu ${action}: ${res.status} — ${res.message}`);
      await refreshAll();
      await loadConversationAndTask();
    } catch (err) {
      setError(err.message);
    }
  }

  const isTaskTerminal = taskDetail ? isTerminalTaskStatus(taskDetail.status) : true;
  const canPause = taskDetail?.status === 'RUNNING';
  const canResume = Boolean(taskDetail && ['PAUSED', 'WAITING_INPUT', 'BLOCKED'].includes(taskDetail.status));
  const canCancel = Boolean(taskDetail && !isTaskTerminal);

  return (
    <div className="chat-layout" data-component-id="mc.master_desk">
      <div className="page-header">
        <div>
          <h1>Chat với Master &amp; Điều khiển Tác vụ</h1>
          <p className="muted-text">
            Giao việc gắn Project/Conversation, theo dõi kế hoạch checklist, stream sự kiện realtime và can thiệp an toàn.
          </p>
        </div>
      </div>

      {error ? <ErrorState message={error} /> : null}
      {statusMessage ? <div className="state-box state-info">{statusMessage}</div> : null}

      <div className="chat-grid">
        {/* Danh sách phiên hội thoại */}
        <section className="panel" aria-label="Lịch sử phiên hội thoại">
          <div className="panel-header">
            <h2>Phiên hội thoại</h2>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                setSelectedConvId('');
                setConvDetail(null);
              }}
            >
              + Phiên mới
            </button>
          </div>
          {loading ? (
            <LoadingState />
          ) : conversations.length === 0 ? (
            <EmptyState title="Chưa có phiên hội thoại" description="Gửi tin nhắn đầu tiên để tạo phiên." />
          ) : (
            <ul className="compact-list">
              {conversations.map((cv) => (
                <li key={cv.conversation_id}>
                  <button
                    type="button"
                    className={cv.conversation_id === selectedConvId ? 'list-select active' : 'list-select'}
                    onClick={() => {
                      setSelectedConvId(cv.conversation_id);
                      const lastTask = cv.linked_task_ids?.[cv.linked_task_ids.length - 1];
                      if (lastTask) setActiveTaskId(lastTask);
                    }}
                  >
                    <strong>{cv.title || cv.conversation_id}</strong>
                    <span className="muted-text tabular-nums">{cv.linked_task_ids?.length || 0} nhiệm vụ</span>
                  </button>
                </li>
              ))}
            </ul>
          )}

          {convDetail?.turns?.length ? (
            <div className="conv-turns">
              <h3>Lịch sử tin nhắn ({convDetail.turns.length})</h3>
              {convDetail.turns.map((turn) => (
                <div key={turn.turn_id} className={`chat-bubble role-${turn.role || turn.speaker_role || 'user'}`}>
                  <div className="bubble-meta tabular-nums">
                    <strong>{turn.sender_actor_id || turn.speaker_id || 'operator'}</strong> · {formatDateTime(turn.created_at)}
                  </div>
                  <div>{turn.message_text || turn.content}</div>
                </div>
              ))}
            </div>
          ) : null}
        </section>

        {/* Gửi yêu cầu & Điều khiển */}
        <section className="panel" aria-label="Giao việc và điều khiển">
          <h2>Giao việc cho Master</h2>
          <form className="stack-form" onSubmit={handleSend}>
            <div className="form-row-2">
              <label>
                Dự án (Project)
                <select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                  <option value="">Không gắn project</option>
                  {projects.map((p) => (
                    <option key={p.project_id} value={p.project_id}>
                      {p.name || p.project_id}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Chế độ chạy
                <select value={executeMode} onChange={(e) => setExecuteMode(e.target.value)}>
                  <option value="background">Chạy nền realtime (SSE)</option>
                  <option value="sync">Chạy đồng bộ</option>
                  <option value="queue">Chỉ đưa vào hàng đợi</option>
                </select>
              </label>
            </div>
            <label>
              Tiêu đề ngắn (tùy chọn)
              <input
                type="text"
                placeholder="Ví dụ: Tạo báo cáo kiểm định quý 4"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </label>
            <label htmlFor="master-chat-prompt">
              Nội dung yêu cầu
              <RichPromptComposer
                id="master-chat-prompt"
                rows={4}
                required
                maxHeight={240}
                submitOnCtrlEnter
                disabled={sending}
                ariaLabel="Nội dung yêu cầu"
                placeholder="Mô tả rõ mục tiêu, tệp đầu vào hoặc tiêu chí nghiệm thu..."
                value={message}
                onChange={setMessage}
                selectedSkills={selectedSkills}
                onSkillsChange={setSelectedSkills}
                attachments={uploadedFiles}
                onAttachmentsChange={setUploadedFiles}
                onSubmit={handleSend}
              />
              <span className="muted-text" style={{ fontWeight: 400 }}>
                Nhấn Ctrl+Enter để gửi nhanh cho Master.
              </span>
            </label>
            <div className="attach-row">
              <input
                type="text"
                placeholder="Đường dẫn tệp tham chiếu trong workspace/ (tùy chọn)"
                value={attachmentRef}
                onChange={(e) => setAttachmentRef(e.target.value)}
              />
              <button type="button" className="btn btn-secondary btn-sm" onClick={addAttachment}>
                Đính kèm
              </button>
            </div>
            {attachments.length > 0 ? (
              <div className="chip-row">
                {attachments.map((att) => (
                  <span key={att} className="chip">
                    {att}
                    <button
                      type="button"
                      className="chip-x"
                      aria-label={`Gỡ ${att}`}
                      onClick={() => setAttachments((prev) => prev.filter((x) => x !== att))}
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            ) : null}
            <button type="submit" className="btn btn-primary" disabled={sending || !message.trim()}>
              {sending ? 'Đang gửi...' : 'Gửi cho Master'}
            </button>
          </form>

          {/* Task đang theo dõi */}
          <hr className="divider" />
          <div className="panel-header">
            <h3>Theo dõi Tác vụ &amp; Can thiệp</h3>
            <select
              aria-label="Chọn nhiệm vụ đang theo dõi"
              value={activeTaskId}
              onChange={(e) => setActiveTaskId(e.target.value)}
            >
              <option value="">-- Chọn Task --</option>
              {tasks.map((t) => {
                const shortTitle = t.title.length > 56 ? `${t.title.slice(0, 56)}…` : t.title;
                return (
                  <option key={t.task_id} value={t.task_id} title={t.title}>
                    {shortTitle} ({t.status})
                  </option>
                );
              })}
            </select>
          </div>

          {taskDetail ? (
            <div className="task-live-box">
              <div className="row-title">
                <StatusBadge status={taskDetail.status} /> <strong>{taskDetail.title}</strong>
              </div>
              <div className="muted-text tabular-nums">
                Task: <code>{taskDetail.task_id}</code> · Checklist:{' '}
                <strong>
                  {checklist?.completed_count ?? taskDetail.checklist_completed_count} /{' '}
                  {checklist?.total_count ?? taskDetail.checklist_total_count} bước
                </strong>
              </div>
              <div className="muted-text">{getStatusExplanation(taskDetail.status)}</div>

              {deliverables?.direct_answer ? (
                <div className="chat-answer-card">
                  <strong>Phản hồi từ AI Village</strong>
                  <div className="chat-answer-body">{deliverables.direct_answer}</div>
                </div>
              ) : null}

              {checklist?.items?.length ? (
                <ul className="compact-list">
                  {checklist.items.map((step) => (
                    <li key={step.checklist_item_id} className="list-row">
                      <span>
                        <StatusBadge status={step.status} /> {step.title}
                      </span>
                      <span className="muted-text">{step.assigned_agent_id || 'Chưa phân công'}</span>
                    </li>
                  ))}
                </ul>
              ) : null}

              <div className="interrupt-controls">
                <input
                  type="text"
                  aria-label="Lý do can thiệp"
                  value={interruptReason}
                  onChange={(e) => setInterruptReason(e.target.value)}
                />
                <div className="row-actions">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    disabled={!canPause}
                    onClick={() => handleInterrupt('PAUSE')}
                    title={canPause ? 'Tạm dừng tác vụ đang chạy' : 'Chỉ tạm dừng được khi Task đang ở trạng thái RUNNING'}
                  >
                    Tạm dừng (Pause)
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    disabled={!canResume}
                    onClick={() => handleInterrupt('RESUME')}
                    title={canResume ? 'Tiếp tục tác vụ' : 'Chỉ tiếp tục được khi Task đang PAUSED / WAITING_INPUT / BLOCKED'}
                  >
                    Tiếp tục (Resume)
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    disabled={!canCancel}
                    onClick={() => handleInterrupt('CANCEL')}
                    title={canCancel ? 'Hủy tác vụ đang mở' : 'Không thể hủy tác vụ đã ở trạng thái kết thúc'}
                  >
                    Hủy (Cancel)
                  </button>
                </div>
                {isTaskTerminal ? (
                  <div className="muted-text" data-testid="terminal-control-lock-hint">
                    Các nút can thiệp đã khóa an toàn do tác vụ đang ở trạng thái kết thúc ({taskDetail.status}).
                  </div>
                ) : null}
              </div>

              <div className="deep-links">
                <button
                  type="button"
                  className="btn-link"
                  onClick={() => navigateTo(`#/tasks?task=${encodeURIComponent(taskDetail.task_id)}&tab=checklist`)}
                >
                  Mở Checklist đầy đủ
                </button>
                <button
                  type="button"
                  className="btn-link"
                  onClick={() => navigateTo(`#/vault?task=${encodeURIComponent(taskDetail.task_id)}`)}
                >
                  Mở Artifact &amp; QA
                </button>
              </div>

              {(() => {
                const visibleEvents = timeline.filter(
                  (ev) => !String(ev.event_type || '').startsWith('governance.')
                );
                if (visibleEvents.length === 0) return null;
                return (
                  <div className="mini-stream">
                    <h4>Tiến trình thực thi ({visibleEvents.length})</h4>
                    <ul className="timeline-list">
                      {visibleEvents.slice(-5).reverse().map((ev) => (
                        <li key={ev.event_id} className="timeline-item">
                          <span className="seq-tag tabular-nums">#{ev.sequence_number}</span>
                          <span>{ev.summary || ev.event_type}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                );
              })()}
            </div>
          ) : (
            <EmptyState title="Chưa chọn Task để theo dõi" />
          )}
        </section>
      </div>
    </div>
  );
}

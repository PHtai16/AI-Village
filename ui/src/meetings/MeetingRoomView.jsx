import { useEffect, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { AgentAvatar } from '../components/AgentAvatar.jsx';
import { EmptyState, ErrorState, LoadingState, StatusBadge, formatDateTime } from '../components/StateBanner.jsx';

export function MeetingRoomView({ routeParams }) {
  const { tasks } = useMissionControl();
  const [taskFilter, setTaskFilter] = useState(routeParams.get('task') || '');
  const [meetings, setMeetings] = useState([]);
  const [selectedMeetingId, setSelectedMeetingId] = useState(routeParams.get('meeting') || '');
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    async function loadList() {
      setLoading(true);
      try {
        const list = await apiClient.listMeetings(taskFilter);
        if (!cancelled) {
          setMeetings(list || []);
          setSelectedMeetingId((prev) => {
            if (!list?.length) {
              setDetail(null);
              return '';
            }
            return prev && list.some((m) => m.meeting_id === prev) ? prev : list[0].meeting_id;
          });
        }
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    loadList();
    return () => {
      cancelled = true;
    };
  }, [taskFilter]);

  useEffect(() => {
    if (!selectedMeetingId) return;
    let cancelled = false;
    apiClient
      .getMeetingDetail(selectedMeetingId)
      .then((d) => {
        if (!cancelled) setDetail(d);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedMeetingId]);

  return (
    <div className="meetings-view" data-component-id="mc.meeting_room">
      <div className="page-header">
        <div>
          <h1>Phòng họp đa Agent 2D</h1>
          <p className="muted-text">
            Hiển thị transcript, phản biện kèm bằng chứng, xung đột và quyết định của Master từ các sự kiện họp thật.
          </p>
        </div>
        <select aria-label="Lọc theo Task" value={taskFilter} onChange={(e) => setTaskFilter(e.target.value)}>
          <option value="">Tất cả Task</option>
          {tasks.map((t) => (
            <option key={t.task_id} value={t.task_id}>
              {t.title}
            </option>
          ))}
        </select>
      </div>

      {error ? <ErrorState message={error} /> : null}
      {loading ? (
        <LoadingState />
      ) : meetings.length === 0 ? (
        <EmptyState
          title="Nhiệm vụ không phát sinh phiên họp"
          description="Các nhiệm vụ đơn giản chạy thẳng mà không dựng hội thoại họp giả."
        />
      ) : (
        <div className="home-two-col">
          <section className="panel">
            <h2>Danh sách cuộc họp ({meetings.length})</h2>
            <ul className="compact-list">
              {meetings.map((m) => (
                <li key={m.meeting_id}>
                  <button
                    type="button"
                    className={m.meeting_id === selectedMeetingId ? 'list-select active' : 'list-select'}
                    onClick={() => setSelectedMeetingId(m.meeting_id)}
                  >
                    <div>
                      <strong>{m.topic}</strong>
                      <div className="muted-text">
                        {m.meeting_id} · {m.turn_count} lượt · {m.decision_count} quyết định
                      </div>
                    </div>
                    <StatusBadge status={m.status} />
                  </button>
                </li>
              ))}
            </ul>
          </section>

          <section className="panel">
            {!detail ? (
              <EmptyState title="Chọn một cuộc họp để xem biên bản" />
            ) : (
              <div className="stack-gap">
                <div className="row-title">
                  <h2>{detail.topic}</h2>
                  <StatusBadge status={detail.status} />
                </div>
                <div className="muted-text">
                  Thành phần tham dự: {detail.participants.map((p) => `${p.agent_id} (${p.role_in_meeting})`).join(', ')}
                </div>

                <h3>Diễn biến &amp; Phản biện ({detail.turns.length})</h3>
                <ul className="compact-list">
                  {detail.turns.map((t) => {
                    const turnToneClass =
                      t.kind === 'OBJECTION'
                        ? 'turn-card turn-objection'
                        : t.kind === 'PROPOSAL'
                        ? 'turn-card turn-proposal'
                        : 'turn-card';
                    return (
                      <li key={t.turn_id} className={turnToneClass}>
                        <div className="row-title">
                          <AgentAvatar agentId={t.speaker_agent_id} name={t.speaker_agent_id} size="sm" />
                          <strong>{t.speaker_agent_id}</strong>
                          <StatusBadge status={t.kind} />
                          <span className="muted-text tabular-nums">Vòng {t.round_number}</span>
                        </div>
                        <p>{t.content}</p>
                        {t.evidence_refs.length ? (
                          <div className="muted-text mono">Bằng chứng: {t.evidence_refs.join(', ')}</div>
                        ) : null}
                      </li>
                    );
                  })}
                </ul>

                <h3>Quyết định Master &amp; Action Items ({detail.decisions.length})</h3>
                {detail.decisions.map((d) => (
                  <div key={d.decision_id} className="decision-card decision-highlight">
                    <strong>{d.summary}</strong>
                    <p>{d.rationale}</p>
                    {d.action_items.length ? (
                      <ul>
                        {d.action_items.map((ai, i) => (
                          <li key={i}>{ai}</li>
                        ))}
                      </ul>
                    ) : null}
                    <div className="muted-text">
                      Bởi {d.decided_by} · {formatDateTime(d.created_at)}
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

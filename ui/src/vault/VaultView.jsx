import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import { ConfirmationDialog } from '../components/ConfirmationDialog.jsx';
import { EmptyState, ErrorState, LoadingState, StatusBadge, formatDateTime } from '../components/StateBanner.jsx';

export function VaultView({ routeParams }) {
  const { tasks, refreshAll } = useMissionControl();
  const [activeTab, setActiveTab] = useState(routeParams.get('tab') || 'cabinet');
  const [taskFilter, setTaskFilter] = useState(routeParams.get('task') || '');
  const [artifacts, setArtifacts] = useState([]);
  const [selectedArtifactId, setSelectedArtifactId] = useState(routeParams.get('artifact') || '');
  const [preview, setPreview] = useState(null);
  const [qaResult, setQaResult] = useState(null);

  const [leftId, setLeftId] = useState('');
  const [rightId, setRightId] = useState('');
  const [comparison, setComparison] = useState(null);
  const [diffMode, setDiffMode] = useState('unified');

  const [trashItems, setTrashItems] = useState([]);
  const [selectedTrashIds, setSelectedTrashIds] = useState([]);
  const [confirmPermanent, setConfirmPermanent] = useState(false);
  const [purgeCandidateId, setPurgeCandidateId] = useState(null);
  const [artifactQuery, setArtifactQuery] = useState('');
  const [qaFilter, setQaFilter] = useState('ALL');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    const tab = routeParams.get('tab');
    const task = routeParams.get('task');
    const art = routeParams.get('artifact');
    if (tab) setActiveTab(tab);
    if (task !== null) setTaskFilter(task);
    if (art) setSelectedArtifactId(art);
  }, [routeParams]);

  const loadVaultData = useCallback(async () => {
    setLoading(true);
    try {
      const [arts, trashed] = await Promise.all([apiClient.listArtifacts(taskFilter), apiClient.listTrash()]);
      setArtifacts(arts || []);
      setTrashItems(trashed || []);
      if (!selectedArtifactId && arts?.length) {
        setSelectedArtifactId(arts[0].artifact_id);
      }
      if (!leftId && arts?.length) setLeftId(arts[0].artifact_id);
      if (!rightId && arts?.length > 1) setRightId(arts[1].artifact_id);
      else if (!rightId && arts?.length === 1) setRightId(arts[0].artifact_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [taskFilter, selectedArtifactId, leftId, rightId]);

  useEffect(() => {
    loadVaultData();
  }, [loadVaultData]);

  useEffect(() => {
    if (!selectedArtifactId) {
      setPreview(null);
      return;
    }
    apiClient
      .previewArtifact(selectedArtifactId)
      .then((res) => setPreview(res))
      .catch(() => setPreview(null));
  }, [selectedArtifactId]);

  useEffect(() => {
    const qaTaskId = taskFilter || tasks[0]?.task_id;
    if (!qaTaskId) {
      setQaResult(null);
      return;
    }
    apiClient
      .getTaskQa(qaTaskId)
      .then((res) => setQaResult(res))
      .catch(() => setQaResult(null));
  }, [taskFilter, tasks]);

  async function handleCompare() {
    if (!leftId || !rightId) return;
    setError(null);
    try {
      const res = await apiClient.compareArtifacts(leftId, rightId);
      setComparison(res);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleTrash(artifactId) {
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.trashArtifact(artifactId, 'Operator moved artifact to trash');
      setNotice(res.message);
      await loadVaultData();
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRestore(artifactId) {
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.restoreArtifact(artifactId);
      setNotice(res.message);
      await loadVaultData();
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleBulkRestore() {
    if (!selectedTrashIds.length) return;
    setError(null);
    try {
      const res = await apiClient.bulkTrashAction({
        artifact_ids: selectedTrashIds,
        action: 'restore',
        reason: 'Khôi phục hàng loạt từ Trash UI',
      });
      setNotice(`Đã khôi phục ${res.restored_ids?.length || 0} mục.`);
      setSelectedTrashIds([]);
      await loadVaultData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function executeConfirmedPurge() {
    if (!purgeCandidateId) return;
    const targetId = purgeCandidateId;
    setPurgeCandidateId(null);
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.purgeArtifact(targetId);
      setNotice(res.message);
      setConfirmPermanent(false);
      await loadVaultData();
    } catch (err) {
      if (err.errorCode === 'APPROVAL_REQUIRED') {
        setError(
          `Thao tác xóa vĩnh viễn yêu cầu phê duyệt (${err.detail?.approval_id || ''}). Hãy mở Action Inbox / Approvals để duyệt.`
        );
      } else {
        setError(err.message);
      }
    }
  }

  function handlePurge(artifactId) {
    if (!confirmPermanent) {
      setError('Vui lòng tích xác nhận xóa vĩnh viễn trước khi thực hiện Purge.');
      return;
    }
    setPurgeCandidateId(artifactId);
  }

  const visibleArtifacts = useMemo(() => {
    const q = artifactQuery.trim().toLowerCase();
    return artifacts.filter((art) => {
      if (qaFilter !== 'ALL' && String(art.verification_status || '').toUpperCase() !== qaFilter) {
        return false;
      }
      if (q) {
        return (
          String(art.logical_key || '').toLowerCase().includes(q) ||
          String(art.relative_path || '').toLowerCase().includes(q) ||
          String(art.artifact_id || '').toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [artifacts, artifactQuery, qaFilter]);

  const selectedArtifact = artifacts.find((a) => a.artifact_id === selectedArtifactId) || null;
  const sameKeyVersions = useMemo(() => {
    if (!selectedArtifact) return [];
    return artifacts
      .filter((a) => a.logical_key === selectedArtifact.logical_key)
      .sort((a, b) => Number(a.version_number || 0) - Number(b.version_number || 0));
  }, [artifacts, selectedArtifact]);

  const splitDiffRows = useMemo(() => {
    const lines = comparison?.diff_lines || [];
    const rows = [];
    let leftNum = 1;
    let rightNum = 1;
    for (const line of lines) {
      if (line.startsWith('---') || line.startsWith('+++') || line.startsWith('@@')) {
        rows.push({ kind: 'meta', left: line, right: line, ln: '', rn: '' });
      } else if (line.startsWith('-')) {
        rows.push({ kind: 'del', left: line.slice(1), right: '', ln: leftNum++, rn: '' });
      } else if (line.startsWith('+')) {
        rows.push({ kind: 'add', left: '', right: line.slice(1), ln: '', rn: rightNum++ });
      } else {
        const text = line.startsWith(' ') ? line.slice(1) : line;
        rows.push({ kind: 'ctx', left: text, right: text, ln: leftNum++, rn: rightNum++ });
      }
    }
    return rows;
  }, [comparison]);

  return (
    <div className="vault-view">
      <div className="page-header">
        <div>
          <h1>Artifact Vault, QA Station &amp; Comparison</h1>
          <p className="muted-text">
            Quản lý phiên bản SHA-256, xem trước định dạng hỗ trợ, đối chiếu xác định và thùng rác bảo vệ tệp dùng chung.
          </p>
        </div>
        <select aria-label="Lọc Artifact theo Task" value={taskFilter} onChange={(e) => setTaskFilter(e.target.value)}>
          <option value="">Tất cả Task</option>
          {tasks.map((t) => (
            <option key={t.task_id} value={t.task_id}>
              {t.title}
            </option>
          ))}
        </select>
      </div>

      {error ? <ErrorState message={error} /> : null}
      {notice ? <div className="state-box state-info">{notice}</div> : null}

      <div className="tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'cabinet'}
          className={activeTab === 'cabinet' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('cabinet')}
        >
          Artifact Cabinet ({artifacts.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'qa'}
          className={activeTab === 'qa' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('qa')}
        >
          QA Inspection
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'compare'}
          className={activeTab === 'compare' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('compare')}
        >
          Comparison Board
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'trash'}
          className={activeTab === 'trash' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('trash')}
        >
          Trash &amp; Restore ({trashItems.length})
        </button>
      </div>

      {activeTab === 'cabinet' ? (
        <div className="home-two-col" data-component-id="mc.artifact_cabinet">
          <section className="panel">
            <div className="panel-header">
              <h2>Danh sách Artifact hoạt động ({visibleArtifacts.length})</h2>
              <div className="filter-bar">
                <div className="filter-chips" role="group" aria-label="Lọc Artifact theo trạng thái QA">
                  {['ALL', 'VERIFIED_PASS', 'UNVERIFIED', 'VERIFIED_FAIL'].map((st) => (
                    <button
                      key={st}
                      type="button"
                      className={qaFilter === st ? 'filter-chip active' : 'filter-chip'}
                      onClick={() => setQaFilter(st)}
                    >
                      {st === 'ALL' ? 'Tất cả' : st}
                    </button>
                  ))}
                </div>
                <input
                  type="search"
                  aria-label="Tìm kiếm Artifact"
                  placeholder="Tìm tên, đường dẫn, ID..."
                  value={artifactQuery}
                  onChange={(e) => setArtifactQuery(e.target.value)}
                />
              </div>
            </div>
            {loading ? (
              <LoadingState />
            ) : visibleArtifacts.length === 0 ? (
              <EmptyState title={artifacts.length === 0 ? 'Chưa có artifact nào' : 'Không có artifact khớp bộ lọc'} />
            ) : (
              <ul className="compact-list">
                {visibleArtifacts.map((art) => (
                  <li key={art.artifact_id}>
                    <button
                      type="button"
                      className={selectedArtifactId === art.artifact_id ? 'list-select active' : 'list-select'}
                      onClick={() => setSelectedArtifactId(art.artifact_id)}
                    >
                      <div>
                        <strong>
                          {art.logical_key} (v{art.version})
                        </strong>
                        <div className="muted-text">
                          {art.relative_path} · {art.size_bytes} bytes
                        </div>
                      </div>
                      <StatusBadge status={art.verification_status} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="panel">
            <h2>Chi tiết &amp; Xem trước</h2>
            {!selectedArtifact ? (
              <EmptyState title="Chọn một Artifact để xem metadata và nội dung" />
            ) : (
              <div className="stack-gap">
                <dl className="metric-dl">
                  <div>
                    <dt>Artifact ID</dt>
                    <dd className="mono">{selectedArtifact.artifact_id}</dd>
                  </div>
                  <div>
                    <dt>SHA-256</dt>
                    <dd className="mono break-all">{selectedArtifact.sha256}</dd>
                  </div>
                  <div>
                    <dt>Content-Type / Phiên bản</dt>
                    <dd className="tabular-nums">
                      {selectedArtifact.content_type} · v{selectedArtifact.version}
                    </dd>
                  </div>
                  <div>
                    <dt>Trạng thái QA</dt>
                    <dd>
                      <StatusBadge status={selectedArtifact.verification_status} />
                    </dd>
                  </div>
                </dl>

                <div className="row-actions">
                  <a
                    className="btn btn-primary btn-sm"
                    href={`/api/v1/artifacts/${encodeURIComponent(selectedArtifact.artifact_id)}/download`}
                  >
                    Tải xuống tệp thật
                  </a>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => handleTrash(selectedArtifact.artifact_id)}
                  >
                    Đưa vào thùng rác
                  </button>
                </div>

                {sameKeyVersions.length > 0 ? (
                  <div className="version-timeline" aria-label="Dòng thời gian phiên bản Artifact">
                    <span className="muted-text" style={{ fontSize: '0.78rem', fontWeight: 600 }}>
                      Lịch sử phiên bản:
                    </span>
                    <div className="version-nodes">
                      {sameKeyVersions.map((ver, vIdx) => (
                        <button
                          key={ver.artifact_id}
                          type="button"
                          className={
                            ver.artifact_id === selectedArtifact.artifact_id
                              ? 'filter-chip active'
                              : 'filter-chip'
                          }
                          onClick={() => setSelectedArtifactId(ver.artifact_id)}
                        >
                          v{ver.version}
                          {vIdx === sameKeyVersions.length - 1 ? ' (Mới nhất)' : ''}
                        </button>
                      ))}
                      {sameKeyVersions.length > 1 ? (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => {
                            const prev = sameKeyVersions[sameKeyVersions.length - 2];
                            const latest = sameKeyVersions[sameKeyVersions.length - 1];
                            setLeftId(prev.artifact_id);
                            setRightId(latest.artifact_id);
                            setActiveTab('compare');
                          }}
                        >
                          So sánh với bản trước
                        </button>
                      ) : null}
                    </div>
                  </div>
                ) : null}

                <div className="preview-box">
                  <h3>Xem trước ({preview?.preview_kind || 'Đang kiểm tra'})</h3>
                  {!preview ? (
                    <div className="muted-text">Đang tải bản xem trước...</div>
                  ) : preview.preview_kind === 'BINARY' ? (
                    <div className="muted-text">
                      Định dạng không hỗ trợ xem trước trực tiếp. Vui lòng dùng nút tải xuống phía trên.
                    </div>
                  ) : preview.preview_kind === 'TEXT' ? (
                    <pre className="code-pre">{preview.preview_data?.text || ''}</pre>
                  ) : (
                    <pre className="code-pre">{JSON.stringify(preview.preview_data, null, 2)}</pre>
                  )}
                </div>
              </div>
            )}
          </section>
        </div>
      ) : null}

      {activeTab === 'qa' ? (
        <section className="panel" data-component-id="mc.qa_station">
          <h2>Biên bản Kiểm chứng QA</h2>
          {!qaResult ? (
            <EmptyState title="Chưa chọn Task có dữ liệu QA" />
          ) : (
            <div className="stack-gap">
              <div className="row-title">
                Task <code>{qaResult.task_id}</code> · Kết luận: <StatusBadge status={qaResult.overall_verdict} />
              </div>
              {qaResult.evidence_records.length === 0 ? (
                <EmptyState title="Chưa có bằng chứng QA" />
              ) : (
                <ul className="compact-list">
                  {qaResult.evidence_records.map((ev) => (
                    <li key={ev.evidence_id} className="list-row">
                      <div>
                        <strong>{ev.evidence_kind}</strong> — {ev.summary}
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
          )}
        </section>
      ) : null}

      {activeTab === 'compare' ? (
        <section className="panel" data-component-id="mc.comparison_board">
          <h2>Bảng đối chiếu phiên bản xác định (Deterministic Diff)</h2>
          <div className="form-row-2">
            <label>
              Bản bên trái
              <select value={leftId} onChange={(e) => setLeftId(e.target.value)}>
                <option value="">-- Chọn Artifact --</option>
                {artifacts.map((a) => (
                  <option key={a.artifact_id} value={a.artifact_id}>
                    {a.logical_key} v{a.version} ({a.artifact_id})
                  </option>
                ))}
              </select>
            </label>
            <label>
              Bản bên phải
              <select value={rightId} onChange={(e) => setRightId(e.target.value)}>
                <option value="">-- Chọn Artifact --</option>
                {artifacts.map((a) => (
                  <option key={a.artifact_id} value={a.artifact_id}>
                    {a.logical_key} v{a.version} ({a.artifact_id})
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="panel-header" style={{ marginTop: '0.75rem' }}>
            <button type="button" className="btn btn-primary btn-sm" onClick={handleCompare}>
              Đối chiếu hai phiên bản
            </button>
            <div className="filter-chips" role="group" aria-label="Chế độ xem Diff">
              <button
                type="button"
                className={diffMode === 'unified' ? 'filter-chip active' : 'filter-chip'}
                onClick={() => setDiffMode('unified')}
              >
                Unified Diff
              </button>
              <button
                type="button"
                className={diffMode === 'split' ? 'filter-chip active' : 'filter-chip'}
                onClick={() => setDiffMode('split')}
              >
                Split Diff (Song song)
              </button>
            </div>
          </div>
          {comparison ? (
            <div className="stack-gap" style={{ marginTop: '1rem' }}>
              <div className="row-title">
                Chế độ so sánh: <StatusBadge status={comparison.comparison_method} /> · Trùng byte:{' '}
                <strong>{comparison.identical_bytes ? 'Có' : 'Khác nhau'}</strong>
              </div>
              {comparison.diff_lines?.length ? (
                diffMode === 'split' ? (
                  <div className="split-diff-table" role="region" aria-label="Đối chiếu song song">
                    {splitDiffRows.map((r, rIdx) => (
                      <div key={rIdx} className={`split-diff-row split-kind-${r.kind}`}>
                        <div className={r.kind === 'del' ? 'split-diff-cell diff-del' : 'split-diff-cell'}>
                          <span className="split-ln tabular-nums">{r.ln}</span>
                          <code>{r.left}</code>
                        </div>
                        <div className={r.kind === 'add' ? 'split-diff-cell diff-add' : 'split-diff-cell'}>
                          <span className="split-ln tabular-nums">{r.rn}</span>
                          <code>{r.right}</code>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <pre className="code-pre">{comparison.diff_lines.join('\n')}</pre>
                )
              ) : (
                <pre className="code-pre">{JSON.stringify(comparison.summary_metrics, null, 2)}</pre>
              )}
            </div>
          ) : null}
        </section>
      ) : null}

      {activeTab === 'trash' ? (
        <section className="panel" data-component-id="mc.trash_restore">
          <div className="panel-header">
            <h2>Thùng rác &amp; Khôi phục ({trashItems.length})</h2>
            <div className="row-actions">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={selectedTrashIds.length === 0}
                onClick={handleBulkRestore}
              >
                Khôi phục đã chọn ({selectedTrashIds.length})
              </button>
            </div>
          </div>

          <label className="confirm-check">
            <input
              type="checkbox"
              checked={confirmPermanent}
              onChange={(e) => setConfirmPermanent(e.target.checked)}
            />
            Tôi xác nhận hiểu rằng xóa vĩnh viễn (Purge) không thể hoàn tác và phải qua Approval Gate.
          </label>

          {trashItems.length === 0 ? (
            <EmptyState title="Thùng rác đang trống" />
          ) : (
            <ul className="compact-list">
              {trashItems.map((item) => (
                <li
                  key={item.artifact_id}
                  className={item.shared_with_other_tasks ? 'list-row list-row-protected' : 'list-row'}
                >
                  <div className="row-title">
                    <input
                      type="checkbox"
                      aria-label={`Chọn ${item.artifact_id}`}
                      checked={selectedTrashIds.includes(item.artifact_id)}
                      onChange={(e) => {
                        setSelectedTrashIds((prev) =>
                          e.target.checked ? [...prev, item.artifact_id] : prev.filter((x) => x !== item.artifact_id)
                        );
                      }}
                    />
                    <div>
                      <strong>
                        {item.logical_key} (v{item.version})
                      </strong>{' '}
                      {item.shared_with_other_tasks ? (
                        <StatusBadge status="SHARED_PROTECTED" />
                      ) : null}
                      <div className="muted-text">
                        {item.relative_path} · Task tham chiếu: {item.referencing_task_ids.join(', ')}
                      </div>
                      {item.shared_with_other_tasks ? (
                        <div className="muted-text">
                          Nút Xóa vĩnh viễn đã khóa để bảo vệ dữ liệu đang được Task khác sử dụng.
                        </div>
                      ) : null}
                    </div>
                  </div>
                  <div className="row-actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => handleRestore(item.artifact_id)}
                    >
                      Khôi phục
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      disabled={item.shared_with_other_tasks}
                      onClick={() => handlePurge(item.artifact_id)}
                      title={item.shared_with_other_tasks ? 'Không thể xóa vĩnh viễn artifact dùng chung' : 'Yêu cầu xóa vĩnh viễn qua Approval Gate'}
                    >
                      Xóa vĩnh viễn
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <div style={{ marginTop: '0.75rem' }}>
            <button type="button" className="btn-link" onClick={() => navigateTo('#/approvals?tab=approvals')}>
              Mở Approval Center để duyệt yêu cầu Purge
            </button>
          </div>
        </section>
      ) : null}

      <ConfirmationDialog
        open={Boolean(purgeCandidateId)}
        title="Xác nhận yêu cầu xóa vĩnh viễn Artifact"
        message={`Hành động Purge đối với ${purgeCandidateId || ''} không thể hoàn tác và sẽ đi qua Approval Gate nếu hệ thống yêu cầu.`}
        confirmLabel="Tiếp tục yêu cầu Purge"
        onCancel={() => setPurgeCandidateId(null)}
        onConfirm={executeConfirmedPurge}
      />
    </div>
  );
}

import { useCallback, useEffect, useState } from 'react';
import { apiClient } from '../lib/apiClient.js';
import { useMissionControl } from '../lib/missionControlStore.jsx';
import { navigateTo } from '../lib/routes.js';
import {
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
  formatCostUsdOrUnavailable,
  formatDateTime,
  formatMetricOrUnavailable,
} from '../components/StateBanner.jsx';

export function ResourceAndSettingsView({ routeParams }) {
  const { setUiTheme } = useMissionControl();
  const [activeTab, setActiveTab] = useState(routeParams.get('tab') || 'usage');
  const [usage, setUsage] = useState(null);
  const [engines, setEngines] = useState([]);
  const [connections, setConnections] = useState([]);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [pendingApprovalId, setPendingApprovalId] = useState(null);

  const [connForm, setConnForm] = useState({
    provider_id: 'google_gemini',
    connection_id: '',
    display_name: '',
    default_model_id: 'gemini-2.5-flash',
    quota_scope_note: 'project_shared',
    env_var_name: '',
    api_key: '',
  });
  const [prefModel, setPrefModel] = useState('');
  const [prefTheme, setPrefTheme] = useState('light');

  useEffect(() => {
    const t = routeParams.get('tab');
    if (t) setActiveTab(t);
  }, [routeParams]);

  const loadAll = useCallback(async (runHealthCheck = false) => {
    setLoading(true);
    try {
      const [resUsage, engList, connList, sysSettings] = await Promise.all([
        apiClient.getSystemResources(),
        apiClient.listEngineStatuses(runHealthCheck),
        apiClient.listConnections(),
        apiClient.getSettings(),
      ]);
      setUsage(resUsage);
      setEngines(engList || []);
      setConnections(connList || []);
      setSettings(sysSettings);
      setPrefModel(sysSettings?.default_model_id || '');
      setPrefTheme(sysSettings?.preferences?.ui_theme || 'light');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll(false);
  }, [loadAll]);

  async function handleCheckConnection(connectionId) {
    setError(null);
    setNotice(null);
    try {
      const report = await apiClient.checkConnection(connectionId);
      setNotice(`Kiểm tra '${connectionId}': ${report.detail}`);
      await loadAll(false);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleToggleConnection(conn) {
    setError(null);
    setNotice(null);
    setPendingApprovalId(null);
    try {
      await apiClient.updateConnection(conn.provider_id, conn.connection_id, {
        enabled: !conn.enabled,
      });
      setNotice(`Đã cập nhật trạng thái '${conn.connection_id}'.`);
      await loadAll(false);
    } catch (err) {
      if (err.errorCode === 'APPROVAL_REQUIRED') {
        setPendingApprovalId(err.detail?.approval_id || null);
        setError(`Thay đổi kết nối cần phê duyệt tại Approval Center (${err.detail?.approval_id || ''}).`);
      } else {
        setError(err.message);
      }
    }
  }

  async function handleCreateConnection(e) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setPendingApprovalId(null);
    try {
      const payload = {
        provider_id: connForm.provider_id,
        connection_id: connForm.connection_id.trim(),
        display_name: connForm.display_name.trim() || null,
        default_model_id: connForm.default_model_id.trim() || null,
        quota_scope_note: connForm.quota_scope_note,
        env_var_name: connForm.env_var_name.trim() || null,
        api_key: connForm.api_key.trim() || null,
        approval_id: pendingApprovalId,
      };
      const created = await apiClient.createConnection(payload);
      setConnForm((prev) => ({ ...prev, connection_id: '', display_name: '', env_var_name: '', api_key: '' }));
      setPendingApprovalId(null);
      setNotice(`Đã thêm kết nối '${created.connection_id}' (${created.masked_identifier}).`);
      await loadAll(false);
    } catch (err) {
      if (err.errorCode === 'APPROVAL_REQUIRED') {
        setPendingApprovalId(err.detail?.approval_id || null);
        setError(
          `Thêm kết nối BYOK cần phê duyệt (${err.detail?.approval_id || ''}). Duyệt tại Approval Center rồi bấm Lưu lại.`
        );
      } else {
        setError(err.message);
      }
    }
  }

  async function handleSaveSettings(e) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setPendingApprovalId(null);
    try {
      const updated = await apiClient.updateSettings({
        updates: {
          ui_theme: prefTheme,
          default_model_id: prefModel.trim() || null,
        },
        approval_id: pendingApprovalId,
      });
      setSettings(updated);
      setPendingApprovalId(null);
      if (updated?.preferences?.ui_theme) {
        setUiTheme(updated.preferences.ui_theme);
      }
      setNotice('Đã lưu cấu hình Mission Control qua Governance.');
    } catch (err) {
      if (err.errorCode === 'APPROVAL_REQUIRED') {
        setPendingApprovalId(err.detail?.approval_id || null);
        setError(
          `Cập nhật cài đặt cần phê duyệt (${err.detail?.approval_id || ''}). Duyệt tại Approval Center rồi bấm Lưu lại.`
        );
      } else {
        setError(err.message);
      }
    }
  }

  return (
    <div className="resources-view">
      <div className="page-header">
        <div>
          <h1>Tài nguyên, Chi phí, Kết nối &amp; Cài đặt</h1>
          <p className="muted-text">
            Giữ nguyên trạng thái <code>Không có dữ liệu từ Provider</code> khi thiếu số đo và che kín credential BYOK.
          </p>
        </div>
        <button type="button" className="btn btn-secondary btn-sm" onClick={() => loadAll(true)}>
          Kiểm tra sức khỏe Engine thật
        </button>
      </div>

      {error ? (
        <ErrorState
          message={error}
          onRetry={pendingApprovalId ? () => navigateTo('#/approvals?tab=approvals') : undefined}
        />
      ) : null}
      {notice ? <div className="state-box state-info">{notice}</div> : null}

      <div className="tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'usage'}
          className={activeTab === 'usage' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('usage')}
        >
          Usage &amp; Cost
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'providers'}
          className={activeTab === 'providers' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('providers')}
        >
          Provider &amp; BYOK ({connections.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'engines'}
          className={activeTab === 'engines' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('engines')}
        >
          Engine Status ({engines.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'settings'}
          className={activeTab === 'settings' ? 'tab-btn active' : 'tab-btn'}
          onClick={() => setActiveTab('settings')}
        >
          Cài đặt &amp; Governance
        </button>
      </div>

      {loading && !usage ? <LoadingState /> : null}

      {activeTab === 'usage' && usage ? (
        <section className="panel" data-component-id="mc.usage_cost">
          <h2>Giám sát Tài nguyên &amp; Chi phí</h2>
          <dl className="metric-dl">
            <div>
              <dt>Trạng thái Telemetry / Nguồn chi phí</dt>
              <dd>
                <StatusBadge status={usage.telemetry_status} /> · <code>{usage.cost_source}</code>
              </dd>
            </div>
            <div>
              <dt>Input / Output / Total Tokens</dt>
              <dd>
                {formatMetricOrUnavailable(usage.input_tokens)} / {formatMetricOrUnavailable(usage.output_tokens)} /{' '}
                {formatMetricOrUnavailable(usage.total_tokens)}
              </dd>
            </div>
            <div>
              <dt>Actual Cost (USD)</dt>
              <dd>{formatCostUsdOrUnavailable(usage.actual_cost_usd)}</dd>
            </div>
            <div>
              <dt>Estimated Cost (USD)</dt>
              <dd>{formatCostUsdOrUnavailable(usage.estimated_cost_usd)}</dd>
            </div>
            <div>
              <dt>Active Reservations</dt>
              <dd>{usage.active_reservations_count}</dd>
            </div>
          </dl>

          <h3 style={{ marginTop: '1rem' }}>Phân tách theo Provider / Connection ({usage.by_provider.length})</h3>
          {usage.by_provider.length === 0 ? (
            <EmptyState title="Chưa có bản ghi tiêu thụ tài nguyên" />
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Provider</th>
                    <th>Connection</th>
                    <th>Total Tokens</th>
                    <th>Actual Cost</th>
                    <th>Nguồn dữ liệu</th>
                  </tr>
                </thead>
                <tbody>
                  {usage.by_provider.map((row, idx) => (
                    <tr key={idx}>
                      <td>{row.provider_id}</td>
                      <td>{row.connection_id || '—'}</td>
                      <td className="tabular-nums">{formatMetricOrUnavailable(row.total_tokens)}</td>
                      <td className="tabular-nums">{formatCostUsdOrUnavailable(row.actual_cost_usd)}</td>
                      <td>
                        <StatusBadge status={row.telemetry_status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      ) : null}

      {activeTab === 'providers' ? (
        <section className="panel" data-component-id="mc.provider_manager">
          <h2>Quản lý Provider &amp; Kết nối BYOK</h2>
          <p className="muted-text">
            Hai kết nối cùng Project dùng chung hạn mức không được giả định quota độc lập. API key không bao giờ hiển thị lại hay lưu trong trình duyệt.
          </p>
          <ul className="compact-list" style={{ marginBottom: '1rem' }}>
            {connections.map((c) => (
              <li key={`${c.provider_id}-${c.connection_id}`} className="list-row">
                <div>
                  <div className="row-title">
                    <strong>{c.display_name || c.connection_id}</strong> <code>{c.provider_id}</code>{' '}
                    <StatusBadge status={c.enabled ? 'ACTIVE' : 'DISABLED'} />{' '}
                    <StatusBadge status={c.credential_status} />
                  </div>
                  <div className="muted-text">
                    Model: {c.default_model_id || 'Mặc định'} · Scope: {c.quota_scope_note} · Xác thực:{' '}
                    <code>{c.masked_identifier}</code>
                  </div>
                </div>
                <div className="row-actions">
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleCheckConnection(c.connection_id)}>
                    Kiểm tra kết nối
                  </button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleToggleConnection(c)}>
                    {c.enabled ? 'Tắt' : 'Bật'}
                  </button>
                </div>
              </li>
            ))}
          </ul>

          <div className="subpanel-card">
            <h3>Thêm kết nối Provider mở rộng</h3>
            <form className="stack-form" onSubmit={handleCreateConnection}>
            <div className="form-row-2">
              <label>
                Provider
                <select
                  value={connForm.provider_id}
                  onChange={(e) => setConnForm((p) => ({ ...p, provider_id: e.target.value }))}
                >
                  <option value="google_gemini">google_gemini</option>
                  <option value="openai">openai</option>
                  <option value="ollama">ollama</option>
                  <option value="antigravity">antigravity</option>
                </select>
              </label>
              <label>
                Connection ID (snake_case)
                <input
                  type="text"
                  required
                  placeholder="ví dụ: gemini_secondary"
                  value={connForm.connection_id}
                  onChange={(e) => setConnForm((p) => ({ ...p, connection_id: e.target.value }))}
                />
              </label>
            </div>
            <div className="form-row-2">
              <label>
                Tên hiển thị
                <input
                  type="text"
                  placeholder="Gemini Key phụ"
                  value={connForm.display_name}
                  onChange={(e) => setConnForm((p) => ({ ...p, display_name: e.target.value }))}
                />
              </label>
              <label>
                Model mặc định
                <input
                  type="text"
                  value={connForm.default_model_id}
                  onChange={(e) => setConnForm((p) => ({ ...p, default_model_id: e.target.value }))}
                />
              </label>
            </div>
            <div className="form-row-2">
              <label>
                Tên biến môi trường (ưu tiên)
                <input
                  type="text"
                  placeholder="GEMINI_API_KEY_2"
                  value={connForm.env_var_name}
                  onChange={(e) => setConnForm((p) => ({ ...p, env_var_name: e.target.value }))}
                />
              </label>
              <label>
                Hoặc nhập API key (chỉ giữ trong RAM backend)
                <input
                  type="password"
                  autoComplete="new-password"
                  placeholder="Nhập API key mới"
                  value={connForm.api_key}
                  onChange={(e) => setConnForm((p) => ({ ...p, api_key: e.target.value }))}
                />
              </label>
            </div>
            <button type="submit" className="btn btn-primary btn-sm">
              Lưu kết nối BYOK
            </button>
          </form>
          </div>
        </section>
      ) : null}

      {activeTab === 'engines' ? (
        <section className="panel" data-component-id="mc.engine_status">
          <h2>Trạng thái Engine &amp; Phiên xử lý</h2>
          <ul className="compact-list">
            {engines.map((eng) => (
              <li key={eng.connection_id} className="list-row">
                <div>
                  <div className="row-title">
                    <strong>{eng.connection_id}</strong> ({eng.provider_id}) <StatusBadge status={eng.status} />
                  </div>
                  <div className="muted-text">
                    {eng.detail} · Phiên đang mở: {eng.active_sessions} · Kiểm tra lúc:{' '}
                    {eng.checked_at ? formatDateTime(eng.checked_at) : 'Chưa kiểm tra'}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => handleCheckConnection(eng.connection_id)}
                >
                  Kiểm tra ngay
                </button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {activeTab === 'settings' && settings ? (
        <section className="panel" data-component-id="mc.settings_governance">
          <h2>Cài đặt Hệ thống &amp; Chính sách Governance</h2>
          <form className="stack-form" onSubmit={handleSaveSettings}>
            <div className="form-row-2">
              <label>
                Model mặc định ưu tiên
                <input type="text" value={prefModel} onChange={(e) => setPrefModel(e.target.value)} />
              </label>
              <label>
                Chủ đề giao diện 2D
                <select value={prefTheme} onChange={(e) => setPrefTheme(e.target.value)}>
                  <option value="light">Sáng (Mission Slate)</option>
                  <option value="dark">Tối (Mission Dark)</option>
                  <option value="contrast">Tương phản cao</option>
                </select>
              </label>
            </div>
            <button type="submit" className="btn btn-primary btn-sm">
              Lưu cài đặt
            </button>
          </form>

          <div style={{ marginTop: '1rem' }}>
            <h3>Hành động nhạy cảm được khóa bởi Approval Gate</h3>
            <div className="chip-row">
              {settings.governance_protected_actions.map((act) => (
                <span key={act} className="chip">
                  {act}
                </span>
              ))}
            </div>
          </div>
        </section>
      ) : null}
    </div>
  );
}

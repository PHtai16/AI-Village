import { useCallback, useEffect, useMemo, useState } from 'react';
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

function formatStorageKindLabel(storageKind) {
  if (storageKind === 'env_var') return 'Lưu .env cục bộ';
  if (storageKind === 'memory_only') return 'Chỉ RAM';
  return 'Không cần khóa';
}

function defaultSelectionFromCatalog(entry) {
  if (!entry || !Array.isArray(entry.models) || entry.models.length === 0) {
    return { enabledModels: [], defaultModelId: '' };
  }
  const activeModels = entry.models.filter((m) => !m.deprecated);
  const recommended = activeModels.filter((m) => m.recommended);
  const picked = recommended.length > 0 ? recommended : activeModels.slice(0, 3);
  const enabledModels = picked.map((m) => m.model_id);
  return {
    enabledModels,
    defaultModelId: enabledModels[0] || '',
  };
}

function ModelChecklistPicker({
  providerCatalog,
  selectedModels,
  defaultModelId,
  discoveredModels,
  discoverLoading,
  discoverNotice,
  onChangeModels,
  onDiscoverClick,
  idPrefix = 'create',
}) {
  const [showDeprecated, setShowDeprecated] = useState(false);
  const [customModelInput, setCustomModelInput] = useState('');

  const mergedRows = useMemo(() => {
    const curated = Array.isArray(providerCatalog?.models) ? providerCatalog.models : [];
    const seen = new Set();
    const rows = [];
    const selectedSet = new Set(selectedModels);

    for (const m of curated) {
      seen.add(m.model_id);
      if (m.deprecated && !showDeprecated && !selectedSet.has(m.model_id)) {
        continue;
      }
      rows.push({
        model_id: m.model_id,
        label: m.label,
        tier: m.tier,
        context_window: m.context_window,
        capabilities: m.capabilities || [],
        note: m.note || '',
        recommended: Boolean(m.recommended),
        deprecated: Boolean(m.deprecated),
        fromLiveApi: false,
      });
    }

    for (const dm of discoveredModels || []) {
      if (!dm?.model_id || seen.has(dm.model_id)) {
        if (dm?.model_id) {
          const existing = rows.find((r) => r.model_id === dm.model_id);
          if (existing) existing.fromLiveApi = true;
        }
        continue;
      }
      seen.add(dm.model_id);
      rows.push({
        model_id: dm.model_id,
        label: dm.display_name || dm.model_id,
        tier: 'live',
        context_window: null,
        capabilities: dm.owned_by ? [dm.owned_by] : [],
        note: 'Tải trực tiếp từ API Provider',
        recommended: false,
        deprecated: false,
        fromLiveApi: true,
      });
    }

    for (const customId of selectedModels) {
      if (!seen.has(customId)) {
        seen.add(customId);
        rows.push({
          model_id: customId,
          label: customId,
          tier: 'custom',
          context_window: null,
          capabilities: [],
          note: 'Model tùy chỉnh đã chọn',
          recommended: false,
          deprecated: false,
          fromLiveApi: false,
        });
      }
    }
    return rows;
  }, [providerCatalog, discoveredModels, selectedModels, showDeprecated]);

  function toggleModel(modelId) {
    const exists = selectedModels.includes(modelId);
    let nextEnabled;
    let nextDefault = defaultModelId;
    if (exists) {
      nextEnabled = selectedModels.filter((id) => id !== modelId);
      if (nextDefault === modelId) {
        nextDefault = nextEnabled[0] || '';
      }
    } else {
      nextEnabled = [...selectedModels, modelId];
      if (!nextDefault) {
        nextDefault = modelId;
      }
    }
    onChangeModels(nextEnabled, nextDefault);
  }

  function handleSetDefault(modelId) {
    const nextEnabled = selectedModels.includes(modelId) ? selectedModels : [modelId, ...selectedModels];
    onChangeModels(nextEnabled, modelId);
  }

  function selectRecommended() {
    const def = defaultSelectionFromCatalog(providerCatalog);
    onChangeModels(def.enabledModels, def.defaultModelId);
  }

  function selectAllVisible() {
    const ids = mergedRows.map((r) => r.model_id);
    const merged = Array.from(new Set([...selectedModels, ...ids]));
    onChangeModels(merged, defaultModelId || merged[0] || '');
  }

  function clearAll() {
    onChangeModels([], '');
  }

  function addCustomModel() {
    const cleaned = customModelInput.trim();
    if (!cleaned) return;
    const nextEnabled = selectedModels.includes(cleaned) ? selectedModels : [...selectedModels, cleaned];
    onChangeModels(nextEnabled, defaultModelId || cleaned);
    setCustomModelInput('');
  }

  const canDiscover = Boolean(providerCatalog?.supports_live_discovery);

  return (
    <div className="model-picker-box">
      <div className="model-picker-toolbar">
        <div>
          <strong>Danh sách Model cho phép chạy</strong>{' '}
          <span className="muted-text">({selectedModels.length} đã tick)</span>
        </div>
        <div className="model-picker-actions">
          {providerCatalog?.models?.length ? (
            <>
              <button type="button" className="btn btn-secondary btn-xs" onClick={selectRecommended}>
                Chọn gợi ý
              </button>
              <button type="button" className="btn btn-secondary btn-xs" onClick={selectAllVisible}>
                Chọn tất cả
              </button>
              <button type="button" className="btn btn-secondary btn-xs" onClick={clearAll}>
                Bỏ chọn
              </button>
            </>
          ) : null}
          {canDiscover ? (
            <button
              type="button"
              className="btn btn-secondary btn-xs"
              disabled={discoverLoading}
              onClick={onDiscoverClick}
            >
              {discoverLoading ? 'Đang tải API...' : 'Tải model thật từ API'}
            </button>
          ) : null}
        </div>
      </div>

      {providerCatalog?.description ? (
        <p className="muted-text model-picker-desc">{providerCatalog.description}</p>
      ) : null}

      {discoverNotice ? (
        <div className={discoverNotice.ok ? 'state-box state-info' : 'state-box state-warning'}>
          {discoverNotice.text}
        </div>
      ) : null}

      {mergedRows.length === 0 ? (
        <div className="muted-text" style={{ padding: '0.5rem 0' }}>
          {providerCatalog?.provider_id === 'antigravity'
            ? 'Antigravity CLI tự động quản lý model cục bộ. Bạn vẫn có thể nhập model ID tùy chỉnh bên dưới nếu cần.'
            : 'Chưa có model trong danh sách hiển thị. Bấm "Tải model thật từ API" hoặc thêm model ID tùy chỉnh.'}
        </div>
      ) : (
        <div className="model-picker-list" role="group" aria-label="Danh sách chọn model">
          {mergedRows.map((m) => {
            const isChecked = selectedModels.includes(m.model_id);
            const isDefault = defaultModelId === m.model_id;
            return (
              <div
                key={m.model_id}
                className={`model-picker-row${isChecked ? ' is-selected' : ''}${m.deprecated ? ' is-deprecated' : ''}`}
              >
                <label className="inline-check-label model-check-main">
                  <input
                    type="checkbox"
                    checked={isChecked}
                    onChange={() => toggleModel(m.model_id)}
                  />
                  <span className="model-check-meta">
                    <span className="model-check-title">
                      <code>{m.model_id}</code>
                      <span>{m.label !== m.model_id ? m.label : ''}</span>
                      {m.recommended ? <span className="chip chip-recommended">Gợi ý</span> : null}
                      <span className="chip">{m.tier}</span>
                      {m.context_window ? <span className="chip">{m.context_window}</span> : null}
                      {m.fromLiveApi ? <span className="chip chip-live">API Live</span> : null}
                      {m.deprecated ? <span className="chip">Legacy</span> : null}
                    </span>
                    {m.note ? <span className="muted-text model-row-note">{m.note}</span> : null}
                  </span>
                </label>
                <label className="inline-check-label model-default-radio">
                  <input
                    type="radio"
                    name={`default-model-${idPrefix}`}
                    checked={isDefault}
                    onChange={() => handleSetDefault(m.model_id)}
                  />
                  <span>Mặc định</span>
                </label>
              </div>
            );
          })}
        </div>
      )}

      <div className="model-picker-footer">
        <label className="inline-check-label">
          <input
            type="checkbox"
            checked={showDeprecated}
            onChange={(e) => setShowDeprecated(e.target.checked)}
          />
          <span>Hiện model cũ (legacy)</span>
        </label>
        <div className="model-custom-add">
          <input
            type="text"
            placeholder="Thêm model ID tùy chỉnh..."
            value={customModelInput}
            onChange={(e) => setCustomModelInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                addCustomModel();
              }
            }}
          />
          <button type="button" className="btn btn-secondary btn-xs" onClick={addCustomModel}>
            + Thêm
          </button>
        </div>
      </div>

      <div className="form-row-2" style={{ marginTop: '0.55rem' }}>
        <label>
          Model mặc định
          <select
            value={defaultModelId}
            onChange={(e) => {
              const nextDef = e.target.value;
              const nextEnabled =
                nextDef && !selectedModels.includes(nextDef) ? [nextDef, ...selectedModels] : selectedModels;
              onChangeModels(nextEnabled, nextDef);
            }}
          >
            {selectedModels.length === 0 ? <option value="">Hệ thống / Profile tự chọn</option> : null}
            {selectedModels.map((mid) => (
              <option key={mid} value={mid}>
                {mid}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}

export function ResourceAndSettingsView({ routeParams }) {
  const { setUiTheme } = useMissionControl();
  const [activeTab, setActiveTab] = useState(routeParams.get('tab') || 'usage');
  const [usage, setUsage] = useState(null);
  const [engines, setEngines] = useState([]);
  const [connections, setConnections] = useState([]);
  const [catalog, setCatalog] = useState([]);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [pendingApprovalId, setPendingApprovalId] = useState(null);

  const [connForm, setConnForm] = useState({
    provider_id: 'google_gemini',
    connection_id: '',
    display_name: '',
    endpoint_url: 'https://generativelanguage.googleapis.com',
    default_model_id: 'gemini-4-carbon',
    enabled_models: ['gemini-4-carbon', 'gemini-4-neon', 'gemini-4-hydrogen', 'gemini-3.8-flash'],
    quota_scope_note: 'project_shared',
    storage_mode: 'env_file',
    env_var_name: '',
    api_key: '',
  });
  const [discoveredCreateModels, setDiscoveredCreateModels] = useState([]);
  const [discoverCreateLoading, setDiscoverCreateLoading] = useState(false);
  const [discoverCreateNotice, setDiscoverCreateNotice] = useState(null);

  const [editingKey, setEditingKey] = useState(null);
  const [editForm, setEditForm] = useState(null);
  const [editDiscoveredModels, setEditDiscoveredModels] = useState([]);
  const [editDiscoverLoading, setEditDiscoverLoading] = useState(false);
  const [editDiscoverNotice, setEditDiscoverNotice] = useState(null);
  const [editPendingApprovalId, setEditPendingApprovalId] = useState(null);

  const [prefModel, setPrefModel] = useState('');
  const [prefTheme, setPrefTheme] = useState('light');

  useEffect(() => {
    const t = routeParams.get('tab');
    if (t) setActiveTab(t);
  }, [routeParams]);

  const catalogById = useMemo(() => {
    const map = new Map();
    for (const entry of catalog) {
      map.set(entry.provider_id, entry);
    }
    return map;
  }, [catalog]);

  const activeCatalogEntry = catalogById.get(connForm.provider_id) || null;

  const preferredModelSuggestions = useMemo(() => {
    const seen = new Set();
    const list = [];
    for (const c of connections) {
      for (const m of c.enabled_models || []) {
        if (m && !seen.has(m)) {
          seen.add(m);
          list.push(m);
        }
      }
      if (c.default_model_id && !seen.has(c.default_model_id)) {
        seen.add(c.default_model_id);
        list.push(c.default_model_id);
      }
    }
    for (const entry of catalog) {
      for (const m of entry.models || []) {
        if (!m.deprecated && m.recommended && !seen.has(m.model_id)) {
          seen.add(m.model_id);
          list.push(m.model_id);
        }
      }
    }
    return list;
  }, [connections, catalog]);

  const loadAll = useCallback(async (runHealthCheck = false) => {
    setLoading(true);
    try {
      const [resUsage, engList, connList, sysSettings, providerCatalog] = await Promise.all([
        apiClient.getSystemResources(),
        apiClient.listEngineStatuses(runHealthCheck),
        apiClient.listConnections(),
        apiClient.getSettings(),
        apiClient.getProviderCatalog().catch(() => []),
      ]);
      setUsage(resUsage);
      setEngines(engList || []);
      setConnections(connList || []);
      setCatalog(providerCatalog || []);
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

  function handleSelectProvider(nextProviderId) {
    const entry = catalogById.get(nextProviderId);
    const defaults = defaultSelectionFromCatalog(entry);
    setConnForm((prev) => ({
      ...prev,
      provider_id: nextProviderId,
      connection_id: '',
      endpoint_url: entry?.default_endpoint_url || '',
      default_model_id: defaults.defaultModelId,
      enabled_models: defaults.enabledModels,
      quota_scope_note: entry?.default_quota_scope || 'unknown',
      env_var_name: '',
      api_key: '',
    }));
    setDiscoveredCreateModels([]);
    setDiscoverCreateNotice(null);
    setPendingApprovalId(null);
  }

  async function handleDiscoverForCreate() {
    setDiscoverCreateLoading(true);
    setDiscoverCreateNotice(null);
    try {
      const res = await apiClient.discoverProviderModels({
        provider_id: connForm.provider_id,
        endpoint_url: connForm.endpoint_url.trim() || null,
        env_var_name: connForm.env_var_name.trim() || null,
        api_key: connForm.api_key.trim() || null,
      });
      setDiscoveredCreateModels(res.models || []);
      setDiscoverCreateNotice({
        ok: res.source === 'live_api',
        text: res.detail,
      });
    } catch (err) {
      setDiscoverCreateNotice({ ok: false, text: err.message });
    } finally {
      setDiscoverCreateLoading(false);
    }
  }

  async function handleDiscoverForEdit(conn) {
    if (!editForm) return;
    setEditDiscoverLoading(true);
    setEditDiscoverNotice(null);
    try {
      const res = await apiClient.discoverProviderModels({
        provider_id: conn.provider_id,
        connection_id: conn.connection_id,
        endpoint_url: editForm.endpoint_url.trim() || null,
        env_var_name: editForm.env_var_name.trim() || null,
        api_key: editForm.api_key.trim() || null,
      });
      setEditDiscoveredModels(res.models || []);
      setEditDiscoverNotice({
        ok: res.source === 'live_api',
        text: res.detail,
      });
    } catch (err) {
      setEditDiscoverNotice({ ok: false, text: err.message });
    } finally {
      setEditDiscoverLoading(false);
    }
  }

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

  function openEditConnection(conn) {
    const key = `${conn.provider_id}:${conn.connection_id}`;
    if (editingKey === key) {
      setEditingKey(null);
      setEditForm(null);
      return;
    }
    const existingModels =
      Array.isArray(conn.enabled_models) && conn.enabled_models.length > 0
        ? conn.enabled_models
        : conn.default_model_id
          ? [conn.default_model_id]
          : [];
    setEditingKey(key);
    setEditForm({
      display_name: conn.display_name || '',
      endpoint_url: conn.endpoint_url || catalogById.get(conn.provider_id)?.default_endpoint_url || '',
      default_model_id: conn.default_model_id || existingModels[0] || '',
      enabled_models: existingModels,
      storage_mode: conn.storage_kind === 'memory_only' ? 'memory_only' : 'env_file',
      env_var_name: '',
      api_key: '',
    });
    setEditDiscoveredModels([]);
    setEditDiscoverNotice(null);
    setEditPendingApprovalId(null);
  }

  async function handleSaveEditConnection(e, conn) {
    e.preventDefault();
    if (!editForm) return;
    setError(null);
    setNotice(null);
    try {
      const payload = {
        display_name: editForm.display_name.trim() || null,
        endpoint_url: editForm.endpoint_url.trim() || null,
        default_model_id: editForm.default_model_id.trim() || null,
        enabled_models: editForm.enabled_models,
        storage_mode: editForm.storage_mode,
        env_var_name: editForm.env_var_name.trim() || null,
        api_key: editForm.api_key.trim() || null,
        approval_id: editPendingApprovalId,
      };
      const updated = await apiClient.updateConnection(conn.provider_id, conn.connection_id, payload);
      setEditingKey(null);
      setEditForm(null);
      setEditPendingApprovalId(null);
      setNotice(
        `Đã cập nhật '${updated.connection_id}' (${updated.enabled_models?.length || 0} model, ${formatStorageKindLabel(updated.storage_kind)}).`
      );
      await loadAll(false);
    } catch (err) {
      if (err.errorCode === 'APPROVAL_REQUIRED') {
        setEditPendingApprovalId(err.detail?.approval_id || null);
        setError(
          `Cập nhật kết nối BYOK cần phê duyệt (${err.detail?.approval_id || ''}). Duyệt tại Approval Center rồi bấm Lưu thay đổi.`
        );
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
      const finalConnectionId =
        connForm.connection_id.trim() || activeCatalogEntry?.default_connection_id || '';
      const payload = {
        provider_id: connForm.provider_id,
        connection_id: finalConnectionId,
        adapter_id: activeCatalogEntry?.default_adapter_id || null,
        display_name: connForm.display_name.trim() || null,
        endpoint_url: connForm.endpoint_url.trim() || null,
        default_model_id: connForm.default_model_id.trim() || null,
        enabled_models: connForm.enabled_models,
        quota_scope_note: connForm.quota_scope_note,
        storage_mode: connForm.storage_mode,
        env_var_name: connForm.env_var_name.trim() || null,
        api_key: connForm.api_key.trim() || null,
        approval_id: pendingApprovalId,
      };
      const created = await apiClient.createConnection(payload);
      setConnForm((prev) => ({
        ...prev,
        connection_id: '',
        display_name: '',
        env_var_name: '',
        api_key: '',
      }));
      setPendingApprovalId(null);
      setNotice(
        `Đã thêm kết nối '${created.connection_id}' (${created.masked_identifier}, ${formatStorageKindLabel(created.storage_kind)}).`
      );
      await loadAll(false);
    } catch (err) {
      if (err.errorCode === 'APPROVAL_REQUIRED') {
        setPendingApprovalId(err.detail?.approval_id || null);
        setError(
          `Thêm kết nối BYOK cần phê duyệt (${err.detail?.approval_id || ''}). Duyệt tại Approval Center rồi bấm Lưu kết nối lại.`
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
          onRetry={
            pendingApprovalId || editPendingApprovalId
              ? () => navigateTo('#/approvals?tab=approvals')
              : undefined
          }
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
            Chọn đa dạng hãng (Claude, DeepSeek, Gemini, OpenAI, Grok, Mistral, Groq, OpenRouter, Ollama). API key mặc định được ghi an toàn vào tệp <code>.env</code> cục bộ để không mất khi khởi động lại và không bao giờ hiển thị lại ra trình duyệt.
          </p>
          <ul className="compact-list" style={{ marginBottom: '1rem' }}>
            {connections.map((c) => {
              const rowKey = `${c.provider_id}:${c.connection_id}`;
              const isEditing = editingKey === rowKey && editForm;
              const enabledModels = Array.isArray(c.enabled_models) ? c.enabled_models : [];
              const previewModels = enabledModels.slice(0, 6);
              const extraCount = Math.max(0, enabledModels.length - previewModels.length);
              return (
                <li key={rowKey} className="list-row list-row-col">
                  <div className="list-row-top">
                    <div>
                      <div className="row-title">
                        <strong>{c.display_name || c.connection_id}</strong> <code>{c.provider_id}</code>{' '}
                        <StatusBadge status={c.enabled ? 'ACTIVE' : 'DISABLED'} />{' '}
                        <StatusBadge status={c.credential_status} />{' '}
                        <span className="chip">{formatStorageKindLabel(c.storage_kind)}</span>
                      </div>
                      <div className="muted-text">
                        Model mặc định: <code>{c.default_model_id || 'Tự động'}</code> · Scope: {c.quota_scope_note} · Xác thực:{' '}
                        <code>{c.masked_identifier}</code>
                      </div>
                      {enabledModels.length > 0 ? (
                        <div className="model-chip-list">
                          {previewModels.map((mid) => (
                            <span
                              key={mid}
                              className={`chip${mid === c.default_model_id ? ' chip-recommended' : ''}`}
                            >
                              {mid}
                            </span>
                          ))}
                          {extraCount > 0 ? <span className="chip">+{extraCount} model khác</span> : null}
                        </div>
                      ) : null}
                    </div>
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleCheckConnection(c.connection_id)}
                      >
                        Kiểm tra kết nối
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => openEditConnection(c)}
                      >
                        {isEditing ? 'Đóng chỉnh sửa' : 'Chỉnh sửa'}
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleToggleConnection(c)}
                      >
                        {c.enabled ? 'Tắt' : 'Bật'}
                      </button>
                    </div>
                  </div>

                  {isEditing ? (
                    <form className="conn-edit-drawer stack-form" onSubmit={(e) => handleSaveEditConnection(e, c)}>
                      <div className="form-row-2">
                        <label>
                          Tên hiển thị
                          <input
                            type="text"
                            value={editForm.display_name}
                            onChange={(e) => setEditForm((p) => ({ ...p, display_name: e.target.value }))}
                          />
                        </label>
                        <label>
                          Endpoint URL (tùy chọn)
                          <input
                            type="text"
                            value={editForm.endpoint_url}
                            onChange={(e) => setEditForm((p) => ({ ...p, endpoint_url: e.target.value }))}
                          />
                        </label>
                      </div>

                      <ModelChecklistPicker
                        idPrefix={`edit-${c.connection_id}`}
                        providerCatalog={catalogById.get(c.provider_id) || null}
                        selectedModels={editForm.enabled_models}
                        defaultModelId={editForm.default_model_id}
                        discoveredModels={editDiscoveredModels}
                        discoverLoading={editDiscoverLoading}
                        discoverNotice={editDiscoverNotice}
                        onDiscoverClick={() => handleDiscoverForEdit(c)}
                        onChangeModels={(nextEnabled, nextDefault) =>
                          setEditForm((p) => ({
                            ...p,
                            enabled_models: nextEnabled,
                            default_model_id: nextDefault,
                          }))
                        }
                      />

                      {catalogById.get(c.provider_id)?.requires_api_key !== false ? (
                        <div className="form-row-2">
                          <label>
                            Chế độ lưu khi đổi API key
                            <select
                              value={editForm.storage_mode}
                              onChange={(e) => setEditForm((p) => ({ ...p, storage_mode: e.target.value }))}
                            >
                              <option value="env_file">Lưu vào .env cục bộ (giữ sau khởi động lại)</option>
                              <option value="memory_only">Chỉ giữ trong RAM phiên hiện tại</option>
                            </select>
                          </label>
                          <label>
                            Đổi API key mới (để trống nếu giữ khóa cũ)
                            <input
                              type="password"
                              autoComplete="new-password"
                              placeholder="Nhập API key mới để xoay khóa"
                              value={editForm.api_key}
                              onChange={(e) => setEditForm((p) => ({ ...p, api_key: e.target.value }))}
                            />
                          </label>
                        </div>
                      ) : null}

                      <div className="row-actions">
                        <button type="submit" className="btn btn-primary btn-sm">
                          Lưu thay đổi
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => openEditConnection(c)}
                        >
                          Hủy
                        </button>
                      </div>
                    </form>
                  ) : null}
                </li>
              );
            })}
          </ul>

          <div className="subpanel-card">
            <h3>Thêm kết nối Provider mở rộng</h3>
            <form className="stack-form" onSubmit={handleCreateConnection}>
              <div className="form-row-2">
                <label>
                  Provider
                  <select
                    value={connForm.provider_id}
                    onChange={(e) => handleSelectProvider(e.target.value)}
                  >
                    {(catalog.length > 0
                      ? catalog
                      : [
                          { provider_id: 'google_gemini', display_name: 'Google Gemini (Cloud API)' },
                          { provider_id: 'anthropic', display_name: 'Anthropic Claude (Cloud API)' },
                          { provider_id: 'deepseek', display_name: 'DeepSeek (Cloud API)' },
                          { provider_id: 'openai', display_name: 'OpenAI (Cloud API)' },
                          { provider_id: 'xai', display_name: 'xAI Grok (Cloud API)' },
                          { provider_id: 'mistral', display_name: 'Mistral AI (Cloud API)' },
                          { provider_id: 'groq', display_name: 'Groq (Cloud LPU)' },
                          { provider_id: 'openrouter', display_name: 'OpenRouter (Multi-Model Aggregator)' },
                          { provider_id: 'ollama', display_name: 'Ollama (Local Machine)' },
                          { provider_id: 'antigravity', display_name: 'Antigravity CLI (Local Engine)' },
                        ]
                    ).map((entry) => (
                      <option key={entry.provider_id} value={entry.provider_id}>
                        {entry.display_name} ({entry.provider_id})
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Connection ID (snake_case)
                  <input
                    type="text"
                    required
                    placeholder={`ví dụ: ${activeCatalogEntry?.default_connection_id || 'provider_main'}`}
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
                    placeholder={`ví dụ: ${activeCatalogEntry?.display_name || 'Primary Connection'}`}
                    value={connForm.display_name}
                    onChange={(e) => setConnForm((p) => ({ ...p, display_name: e.target.value }))}
                  />
                </label>
                <label>
                  Endpoint URL (để mặc định hoặc đổi URL nội bộ)
                  <input
                    type="text"
                    placeholder={activeCatalogEntry?.default_endpoint_url || 'Tự động theo Provider'}
                    value={connForm.endpoint_url}
                    onChange={(e) => setConnForm((p) => ({ ...p, endpoint_url: e.target.value }))}
                  />
                </label>
              </div>

              <ModelChecklistPicker
                idPrefix="create"
                providerCatalog={activeCatalogEntry}
                selectedModels={connForm.enabled_models}
                defaultModelId={connForm.default_model_id}
                discoveredModels={discoveredCreateModels}
                discoverLoading={discoverCreateLoading}
                discoverNotice={discoverCreateNotice}
                onDiscoverClick={handleDiscoverForCreate}
                onChangeModels={(nextEnabled, nextDefault) =>
                  setConnForm((p) => ({
                    ...p,
                    enabled_models: nextEnabled,
                    default_model_id: nextDefault,
                  }))
                }
              />

              {activeCatalogEntry?.requires_api_key !== false ? (
                <>
                  <div className="storage-mode-grid">
                    <label className="inline-check-label storage-mode-option">
                      <input
                        type="radio"
                        name="create-storage-mode"
                        value="env_file"
                        checked={connForm.storage_mode === 'env_file'}
                        onChange={() => setConnForm((p) => ({ ...p, storage_mode: 'env_file' }))}
                      />
                      <span>
                        <strong>Lưu bền vững vào biến môi trường (.env cục bộ)</strong> — giữ khóa sau khi tắt mở lại server
                      </span>
                    </label>
                    <label className="inline-check-label storage-mode-option">
                      <input
                        type="radio"
                        name="create-storage-mode"
                        value="memory_only"
                        checked={connForm.storage_mode === 'memory_only'}
                        onChange={() => setConnForm((p) => ({ ...p, storage_mode: 'memory_only' }))}
                      />
                      <span>Chỉ giữ trong RAM phiên hiện tại (mất khi khởi động lại)</span>
                    </label>
                  </div>

                  <div className="form-row-2">
                    <label>
                      Tên biến môi trường (.env, tự sinh nếu để trống)
                      <input
                        type="text"
                        placeholder={activeCatalogEntry?.default_env_var || 'AIV_PROVIDER_KEY'}
                        value={connForm.env_var_name}
                        onChange={(e) => setConnForm((p) => ({ ...p, env_var_name: e.target.value }))}
                      />
                    </label>
                    <label>
                      API key
                      <input
                        type="password"
                        autoComplete="new-password"
                        placeholder="Nhập API key mới (chỉ ghi backend, không gửi lại trình duyệt)"
                        value={connForm.api_key}
                        onChange={(e) => setConnForm((p) => ({ ...p, api_key: e.target.value }))}
                      />
                    </label>
                  </div>
                </>
              ) : (
                <div className="muted-text">
                  Provider này không yêu cầu API key cloud. Bạn có thể bấm Lưu kết nối ngay.
                </div>
              )}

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
                <input
                  type="text"
                  list="preferred-models-datalist"
                  placeholder="Chọn từ danh sách model đã kích hoạt hoặc nhập ID"
                  value={prefModel}
                  onChange={(e) => setPrefModel(e.target.value)}
                />
                <datalist id="preferred-models-datalist">
                  {preferredModelSuggestions.map((mid) => (
                    <option key={mid} value={mid} />
                  ))}
                </datalist>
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

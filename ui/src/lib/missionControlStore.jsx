import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { apiClient } from './apiClient.js';
import { connectRealtimeStream } from './realtimeClient.js';

const MissionControlContext = createContext(null);

function normalizeUiTheme(value) {
  if (value === 'dark' || value === 'contrast') return value;
  return 'light';
}

function isReadOnlyAuditEvent(entry) {
  if (entry?.event_type !== 'governance.decision_recorded') return false;
  const summary = String(entry?.summary || '');
  return /\baction=[a-z0-9_]+\.read\b/i.test(summary) && /\bdecision=ALLOW\b/i.test(summary);
}

export function MissionControlProvider({ children }) {
  const [overview, setOverview] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [projects, setProjects] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [actionInbox, setActionInbox] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [agents, setAgents] = useState([]);
  const [meetings, setMeetings] = useState([]);
  const [settings, setSettings] = useState(null);
  const [uiTheme, setUiTheme] = useState('light');
  const [connectionState, setConnectionState] = useState('RECONNECTING');
  const [lastSequence, setLastSequence] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const refreshTimerRef = useRef(null);
  const initialMountDoneRef = useRef(false);
  const snapshotFloorSeqRef = useRef(0);
  const inFlightPromiseRef = useRef(null);
  const pendingRefreshRef = useRef(false);
  const villageEventListenersRef = useRef(new Set());

  const subscribeVillageEvents = useCallback((listener) => {
    if (typeof listener !== 'function') return () => {};
    villageEventListenersRef.current.add(listener);
    return () => {
      villageEventListenersRef.current.delete(listener);
    };
  }, []);

  const refreshAll = useCallback(async () => {
    if (inFlightPromiseRef.current) {
      pendingRefreshRef.current = true;
      return inFlightPromiseRef.current;
    }
    const promise = (async () => {
      try {
        const [ov, taskPage, projs, notes, inbox, aprs, depts, ags, mtgs, sysSettings] = await Promise.all([
          apiClient.getOverview().then((overviewData) => {
            setOverview(overviewData);
            setLastSequence((prev) => Math.max(prev, overviewData?.latest_sequence_number || 0));
            return overviewData;
          }),
          apiClient.listTasks({ limit: 200 }),
          apiClient.listProjects(),
          apiClient.listNotifications(false),
          apiClient.listActionInbox(),
          apiClient.listApprovals(),
          apiClient.listDepartments().catch(() => []),
          apiClient.listAgents().catch(() => []),
          apiClient.listMeetings().catch(() => []),
          apiClient.getSettings().catch(() => null),
        ]);
        setTasks(taskPage?.items || []);
        setProjects(projs || []);
        setNotifications(notes || []);
        setActionInbox(inbox || []);
        setApprovals(aprs || []);
        setDepartments(depts || []);
        setAgents(ags || []);
        setMeetings(mtgs || []);
        if (sysSettings) {
          setSettings(sysSettings);
          const persistedTheme = sysSettings?.preferences?.ui_theme;
          if (persistedTheme) {
            setUiTheme((prev) => (prev === 'light' ? normalizeUiTheme(persistedTheme) : prev));
          }
        }
        setLastSequence((prev) => Math.max(prev, ov?.latest_sequence_number || 0));
        setError(null);
      } catch (err) {
        setError(err?.message || 'Không thể tải dữ liệu Mission Control.');
        if (err?.status === 0) {
          setConnectionState('OFFLINE');
        }
      } finally {
        inFlightPromiseRef.current = null;
        initialMountDoneRef.current = true;
        setLoading(false);
      }
    })();
    inFlightPromiseRef.current = promise;
    await promise;
    if (pendingRefreshRef.current) {
      pendingRefreshRef.current = false;
      return refreshAll();
    }
    return undefined;
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = normalizeUiTheme(uiTheme);
  }, [uiTheme]);

  const scheduleRefresh = useCallback(() => {
    if (refreshTimerRef.current) return;
    refreshTimerRef.current = setTimeout(() => {
      refreshTimerRef.current = null;
      refreshAll();
    }, 500);
  }, [refreshAll]);

  useEffect(() => {
    refreshAll();
    const disconnect = connectRealtimeStream({
      onStateChange: (st) => setConnectionState(st),
      onSnapshot: (snap) => {
        if (snap?.overview) {
          setOverview(snap.overview);
          setLastSequence((prev) => Math.max(prev, snap.last_sequence || 0));
        }
        if (typeof snap?.last_sequence === 'number') {
          snapshotFloorSeqRef.current = Math.max(snapshotFloorSeqRef.current, snap.last_sequence);
        }
        if (initialMountDoneRef.current) {
          scheduleRefresh();
        }
      },
      onJournalEvent: (entry) => {
        if (isReadOnlyAuditEvent(entry)) {
          return;
        }
        villageEventListenersRef.current.forEach((fn) => {
          try {
            fn(entry);
          } catch {
            // Isolate FX subscriber errors from SSE store state
          }
        });
        const seq = typeof entry?.sequence_number === 'number' ? entry.sequence_number : 0;
        if (seq > 0) {
          setLastSequence((prev) => Math.max(prev, seq));
        }
        if (seq > snapshotFloorSeqRef.current) {
          scheduleRefresh();
        }
      },
    });
    return () => {
      if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
      disconnect();
    };
  }, [refreshAll, scheduleRefresh]);

  const ackNotification = useCallback(
    async (notificationId) => {
      await apiClient.ackNotification(notificationId);
      await refreshAll();
    },
    [refreshAll]
  );

  const decideApproval = useCallback(
    async (approvalId, decision, reason) => {
      const res = await apiClient.decideApproval(approvalId, { decision, reason });
      await refreshAll();
      return res;
    },
    [refreshAll]
  );

  return (
    <MissionControlContext.Provider
      value={{
        overview,
        tasks,
        projects,
        notifications,
        actionInbox,
        approvals,
        departments,
        agents,
        meetings,
        settings,
        uiTheme,
        setUiTheme: (next) => setUiTheme(normalizeUiTheme(next)),
        connectionState,
        lastSequence,
        loading,
        error,
        refreshAll,
        ackNotification,
        decideApproval,
        subscribeVillageEvents,
      }}
    >
      {children}
    </MissionControlContext.Provider>
  );
}

export function useMissionControl() {
  const ctx = useContext(MissionControlContext);
  if (!ctx) {
    throw new Error('useMissionControl must be used inside MissionControlProvider');
  }
  return ctx;
}

import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { apiClient } from './apiClient.js';
import { connectRealtimeStream } from './realtimeClient.js';

const MissionControlContext = createContext(null);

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
  const [connectionState, setConnectionState] = useState('RECONNECTING');
  const [lastSequence, setLastSequence] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const refreshTimerRef = useRef(null);

  const refreshAll = useCallback(async () => {
    try {
      const [ov, taskPage, projs, notes, inbox, aprs, depts, ags, mtgs, sysSettings] = await Promise.all([
        apiClient.getOverview(),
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
      setOverview(ov);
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
      }
      setLastSequence(ov?.latest_sequence_number || 0);
      setError(null);
    } catch (err) {
      setError(err?.message || 'Không thể tải dữ liệu Mission Control.');
      if (err?.status === 0) {
        setConnectionState('OFFLINE');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const theme = settings?.preferences?.ui_theme === 'contrast' ? 'contrast' : 'light';
    document.documentElement.dataset.theme = theme;
  }, [settings]);

  const scheduleRefresh = useCallback(() => {
    if (refreshTimerRef.current) return;
    refreshTimerRef.current = setTimeout(() => {
      refreshTimerRef.current = null;
      refreshAll();
    }, 250);
  }, [refreshAll]);

  useEffect(() => {
    refreshAll();
    const disconnect = connectRealtimeStream({
      onStateChange: (st) => setConnectionState(st),
      onSnapshot: (snap) => {
        if (snap?.overview) {
          setOverview(snap.overview);
          setLastSequence(snap.last_sequence || 0);
        }
        scheduleRefresh();
      },
      onJournalEvent: (entry) => {
        if (typeof entry?.sequence_number === 'number') {
          setLastSequence((prev) => Math.max(prev, entry.sequence_number));
        }
        scheduleRefresh();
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
        connectionState,
        lastSequence,
        loading,
        error,
        refreshAll,
        ackNotification,
        decideApproval,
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

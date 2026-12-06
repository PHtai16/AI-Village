import { getApiToken } from './apiClient.js';

export function connectRealtimeStream({ onStateChange, onSnapshot, onJournalEvent }) {
  let source = null;
  let abortCtrl = null;
  let reconnectTimer = null;
  let closed = false;
  let lastSequence = 0;
  const seenEventIds = new Set();

  function dispatchEvent(eventName, dataText) {
    if (!dataText) return;
    if (eventName === 'snapshot') {
      try {
        const data = JSON.parse(dataText);
        if (typeof data.last_sequence === 'number' && data.last_sequence > lastSequence) {
          lastSequence = data.last_sequence;
        }
        onStateChange?.('LIVE');
        onSnapshot?.(data);
      } catch {
        // Ignore malformed snapshot frame safely
      }
    } else if (eventName === 'journal_event') {
      try {
        const entry = JSON.parse(dataText);
        if (typeof entry.sequence_number === 'number' && entry.sequence_number > lastSequence) {
          lastSequence = entry.sequence_number;
        }
        if (entry.event_id && seenEventIds.has(entry.event_id)) {
          return;
        }
        if (entry.event_id) {
          seenEventIds.add(entry.event_id);
          if (seenEventIds.size > 2000) {
            seenEventIds.clear();
            seenEventIds.add(entry.event_id);
          }
        }
        onJournalEvent?.(entry);
      } catch {
        // Ignore malformed event frame safely
      }
    }
  }

  async function openWithBearerFetch(url, token) {
    abortCtrl = new AbortController();
    try {
      const response = await fetch(url, {
        headers: {
          Accept: 'text/event-stream',
          Authorization: `Bearer ${token}`,
        },
        signal: abortCtrl.signal,
      });
      if (!response.ok || !response.body) {
        onStateChange?.('OFFLINE');
        return;
      }
      onStateChange?.('LIVE');
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let evName = 'message';
      let dataLines = [];

      while (!closed) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split(/\r?\n/);
        buffer = lines.pop() || '';
        for (const line of lines) {
          if (line === '') {
            if (dataLines.length > 0) {
              dispatchEvent(evName, dataLines.join('\n'));
            }
            evName = 'message';
            dataLines = [];
          } else if (line.startsWith('event:')) {
            evName = line.slice(6).trim() || 'message';
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trimStart());
          }
        }
      }
    } catch {
      if (!closed) {
        onStateChange?.('OFFLINE');
      }
    } finally {
      if (!closed) {
        reconnectTimer = window.setTimeout(open, 2000);
      }
    }
  }

  function open() {
    if (closed) return;
    onStateChange?.('RECONNECTING');
    const tailFlag = lastSequence === 0 ? 'true' : 'false';
    const url = `/api/v1/events/stream?after_sequence=${lastSequence}&include_snapshot=true&start_from_latest=${tailFlag}&poll_interval_ms=500`;
    const token = getApiToken();

    if (token) {
      openWithBearerFetch(url, token);
      return;
    }

    source = new EventSource(url);
    source.addEventListener('open', () => onStateChange?.('LIVE'));
    source.addEventListener('snapshot', (ev) => dispatchEvent('snapshot', ev.data));
    source.addEventListener('journal_event', (ev) => dispatchEvent('journal_event', ev.data));
    source.onerror = () => {
      if (!closed) onStateChange?.('OFFLINE');
    };
  }

  open();

  return () => {
    closed = true;
    if (reconnectTimer) {
      window.clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (abortCtrl) {
      abortCtrl.abort();
      abortCtrl = null;
    }
    if (source) {
      source.close();
      source = null;
    }
  };
}

export function connectRealtimeStream({ onStateChange, onSnapshot, onJournalEvent }) {
  let source = null;
  let closed = false;
  let lastSequence = 0;
  const seenEventIds = new Set();

  function open() {
    if (closed) return;
    onStateChange?.('RECONNECTING');
    const tailFlag = lastSequence === 0 ? 'true' : 'false';
    const url = `/api/v1/events/stream?after_sequence=${lastSequence}&include_snapshot=true&start_from_latest=${tailFlag}&poll_interval_ms=500`;
    source = new EventSource(url);

    source.addEventListener('open', () => {
      onStateChange?.('LIVE');
    });

    source.addEventListener('snapshot', (ev) => {
      try {
        const data = JSON.parse(ev.data);
        if (typeof data.last_sequence === 'number' && data.last_sequence > lastSequence) {
          lastSequence = data.last_sequence;
        }
        onStateChange?.('LIVE');
        onSnapshot?.(data);
      } catch {
        // Ignore malformed snapshot frame safely
      }
    });

    source.addEventListener('journal_event', (ev) => {
      try {
        const entry = JSON.parse(ev.data);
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
    });

    source.onerror = () => {
      if (closed) return;
      onStateChange?.('OFFLINE');
    };
  }

  open();

  return () => {
    closed = true;
    if (source) {
      source.close();
      source = null;
    }
  };
}

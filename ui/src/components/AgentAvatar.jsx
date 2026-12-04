import { getStatusMeta } from '../lib/statusLabels.js';

function getInitials(name, id) {
  const src = String(name || id || '?').trim();
  const parts = src.split(/[\s._-]+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return src.slice(0, 2).toUpperCase();
}

export function AgentAvatar({ name, agentId, runtimeStatus, size = 'md' }) {
  const tone = getStatusMeta(runtimeStatus || 'IDLE_NO_SESSION').tone;
  const dotClass =
    tone === 'success' || tone === 'info'
      ? `dot-${tone}`
      : tone === 'danger'
      ? 'dot-danger'
      : tone === 'warn'
      ? 'dot-warn'
      : 'dot-neutral';

  return (
    <span
      className={size === 'sm' ? 'agent-avatar agent-avatar-sm' : 'agent-avatar'}
      aria-hidden="true"
    >
      {getInitials(name, agentId)}
      <span className={`agent-avatar-dot ${dotClass}`} />
    </span>
  );
}

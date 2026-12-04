/**
 * Connected corridor, doorway, hub, and room waypoint graph for the 34m x 26m Dollhouse HQ.
 * Ensures walking agents navigate doorways and wooden hallways without clipping partition walls.
 */

export const HQ_WAYPOINTS = {
  // North East-West Oak Corridor (z = -4.5)
  'hall.n_w2': { pos: [-12, 0, -4.5], neighbors: ['door.reception', 'hall.n_w1', 'hall.n_cross_w'] },
  'hall.n_w1': { pos: [-4, 0, -4.5], neighbors: ['hall.n_w2', 'door.hr', 'door.hub_north', 'hall.n_c'] },
  'hall.n_c': { pos: [0, 0, -4.5], neighbors: ['hall.n_w1', 'hall.n_e1', 'hall.c_spine'] },
  'hall.n_e1': { pos: [4, 0, -4.5], neighbors: ['hall.n_c', 'door.marketing', 'door.meeting_n', 'hall.n_e2'] },
  'hall.n_e2': { pos: [12, 0, -4.5], neighbors: ['hall.n_e1', 'door.it', 'door.qa_n'] },
  'hall.n_cross_w': { pos: [-12, 0, -3.5], neighbors: ['hall.n_w2', 'door.vault_n'] },

  // Central East-West / Hub Spine
  'hall.c_spine': { pos: [0, 0, 0], neighbors: ['hall.n_c', 'hall.s_c', 'hub.center', 'hub.meeting_door'] },
  'hub.center': { pos: [-4.0, 0, 0], neighbors: ['hall.c_spine', 'door.hub_north', 'door.hub_south', 'hub.master_desk'] },
  'hub.master_desk': { pos: [-4.2, 0, 0.8], neighbors: ['hub.center'] },
  'hub.meeting_door': { pos: [1.9, 0, 0], neighbors: ['hall.c_spine', 'hub.meeting_table'] },
  'hub.meeting_table': { pos: [4.0, 0, 0], neighbors: ['hub.meeting_door', 'door.meeting_n', 'door.meeting_s'] },

  // South East-West Oak Corridor (z = +4.5)
  'hall.s_w2': { pos: [-12, 0, 4.5], neighbors: ['door.service', 'door.vault_s', 'hall.s_w1'] },
  'hall.s_w1': { pos: [-4, 0, 4.5], neighbors: ['hall.s_w2', 'door.process', 'door.hub_south', 'hall.s_c'] },
  'hall.s_c': { pos: [0, 0, 4.5], neighbors: ['hall.s_w1', 'hall.c_spine', 'hall.s_e1'] },
  'hall.s_e1': { pos: [4, 0, 4.5], neighbors: ['hall.s_c', 'door.resources', 'door.meeting_s', 'hall.s_e2'] },
  'hall.s_e2': { pos: [12, 0, 4.5], neighbors: ['hall.s_e1', 'door.ops', 'door.qa_s'] },

  // Doorways & Room Centers (9 Departments + Hub + Meeting + Ops Station)
  'door.reception': { pos: [-12, 0, -5.7], neighbors: ['hall.n_w2', 'room.reception'] },
  'room.reception': { pos: [-12, 0, -8.5], neighbors: ['door.reception'] },

  'door.hr': { pos: [-4, 0, -5.7], neighbors: ['hall.n_w1', 'room.hr'] },
  'room.hr': { pos: [-4, 0, -8.5], neighbors: ['door.hr'] },

  'door.marketing': { pos: [4, 0, -5.7], neighbors: ['hall.n_e1', 'room.marketing'] },
  'room.marketing': { pos: [4, 0, -8.5], neighbors: ['door.marketing'] },

  'door.it': { pos: [12, 0, -5.7], neighbors: ['hall.n_e2', 'room.it'] },
  'room.it': { pos: [12, 0, -8.5], neighbors: ['door.it'] },

  'door.vault_n': { pos: [-12, 0, -3.3], neighbors: ['hall.n_cross_w', 'room.vault'] },
  'door.vault_s': { pos: [-12, 0, 3.3], neighbors: ['hall.s_w2', 'room.vault'] },
  'room.vault': { pos: [-12, 0, 0], neighbors: ['door.vault_n', 'door.vault_s'] },

  'door.hub_north': { pos: [-4, 0, -3.3], neighbors: ['hall.n_w1', 'hub.center'] },
  'door.hub_south': { pos: [-4, 0, 3.3], neighbors: ['hall.s_w1', 'hub.center'] },
  'door.meeting_n': { pos: [4, 0, -3.3], neighbors: ['hall.n_e1', 'hub.meeting_table'] },
  'door.meeting_s': { pos: [4, 0, 3.3], neighbors: ['hall.s_e1', 'hub.meeting_table'] },

  'door.qa_n': { pos: [12, 0, -3.3], neighbors: ['hall.n_e2', 'room.qa'] },
  'door.qa_s': { pos: [12, 0, 3.3], neighbors: ['hall.s_e2', 'room.qa'] },
  'room.qa': { pos: [12, 0, 0], neighbors: ['door.qa_n', 'door.qa_s'] },

  'door.service': { pos: [-12, 0, 5.7], neighbors: ['hall.s_w2', 'room.service'] },
  'room.service': { pos: [-12, 0, 8.5], neighbors: ['door.service'] },

  'door.process': { pos: [-4, 0, 5.7], neighbors: ['hall.s_w1', 'room.process'] },
  'room.process': { pos: [-4, 0, 8.5], neighbors: ['door.process'] },

  'door.resources': { pos: [4, 0, 5.7], neighbors: ['hall.s_e1', 'room.resources'] },
  'room.resources': { pos: [4, 0, 8.5], neighbors: ['door.resources'] },

  'door.ops': { pos: [12, 0, 5.7], neighbors: ['hall.s_e2', 'station.ops'] },
  'station.ops': { pos: [12, 0, 8.5], neighbors: ['door.ops'] },
};

export function findNearestWaypoint(x, z) {
  let bestId = 'hall.c_spine';
  let bestDist = Infinity;
  for (const [id, node] of Object.entries(HQ_WAYPOINTS)) {
    const [nx, , nz] = node.pos;
    const d = Math.hypot(nx - x, nz - z);
    if (d < bestDist) {
      bestDist = d;
      bestId = id;
    }
  }
  return bestId;
}

/**
 * Find a smooth corridor-following polyline from [sx, sy, sz] to [tx, ty, tz].
 * Falls back cleanly to a direct segment if start and target share the same room node.
 */
export function findCorridorPath(startArr, targetArr) {
  const [sx, , sz] = startArr;
  const [tx, ty, tz] = targetArr;
  const directDist = Math.hypot(tx - sx, tz - sz);
  if (directDist <= 2.6) {
    return [[tx, ty, tz]];
  }

  const startNode = findNearestWaypoint(sx, sz);
  const goalNode = findNearestWaypoint(tx, tz);
  if (startNode === goalNode) {
    return [[tx, ty, tz]];
  }

  const queue = [startNode];
  const parent = new Map([[startNode, null]]);
  let found = false;

  while (queue.length > 0) {
    const cur = queue.shift();
    if (cur === goalNode) {
      found = true;
      break;
    }
    const edges = HQ_WAYPOINTS[cur]?.neighbors || [];
    for (const nxt of edges) {
      if (!parent.has(nxt) && HQ_WAYPOINTS[nxt]) {
        parent.set(nxt, cur);
        queue.push(nxt);
      }
    }
  }

  if (!found) {
    return [[tx, ty, tz]];
  }

  const chain = [];
  let cursor = goalNode;
  while (cursor !== null) {
    chain.push(HQ_WAYPOINTS[cursor].pos);
    cursor = parent.get(cursor) ?? null;
  }
  chain.reverse();

  // Drop first node if agent is already closer to the second waypoint, then append exact desk target
  if (chain.length > 1) {
    const first = chain[0];
    if (Math.hypot(first[0] - sx, first[2] - sz) < 1.1) {
      chain.shift();
    }
  }
  const last = chain[chain.length - 1];
  if (!last || Math.hypot(last[0] - tx, last[2] - tz) > 0.25) {
    chain.push([tx, ty, tz]);
  } else {
    chain[chain.length - 1] = [tx, ty, tz];
  }
  return chain;
}

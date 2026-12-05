import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { CSS2DObject, CSS2DRenderer } from 'three/examples/jsm/renderers/CSS2DRenderer.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { ROOM_DESK_OFFSETS, VILLAGE_MC_OBJECTS, VILLAGE_PALETTE } from './villageConfig.js';
import { findCorridorPath } from './waypointGraph.js';

const CAMERA_OFFSET = new THREE.Vector3(24, 27, 29);

const CAMERA_PRESETS = {
  overview: { target: [0, 0, -0.3], zoom: 1.08 },
  master: { target: [-4.0, 0, -0.5], zoom: 1.85 },
  meeting: { target: [4.0, 0, 0], zoom: 1.85 },
  departments: { target: [-8.0, 0, 4.5], zoom: 1.25 },
  vault: { target: [-12.0, 0, 0], zoom: 1.85 },
  servers: { target: [11.5, 0, 8.8], zoom: 1.85 },
};

function makeContactShadowTexture(textureBag = null) {
  const canvas = document.createElement('canvas');
  canvas.width = 64;
  canvas.height = 64;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  const grad = ctx.createRadialGradient(32, 32, 4, 32, 32, 31);
  grad.addColorStop(0, 'rgba(45, 35, 28, 0.30)');
  grad.addColorStop(0.65, 'rgba(45, 35, 28, 0.14)');
  grad.addColorStop(1, 'rgba(45, 35, 28, 0)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(canvas);
  if (textureBag) textureBag.push(tex);
  return tex;
}

function buildCourtyardTree(crownHex = '#B8DEC4') {
  const g = new THREE.Group();
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.2, 0.9, 8), makePastelMat('#9A7B5C', 0.85));
  trunk.position.y = 0.45;
  const c1 = new THREE.Mesh(new THREE.SphereGeometry(0.62, 10, 10), makePastelMat(crownHex, 0.78));
  c1.position.y = 1.25;
  const c2 = new THREE.Mesh(new THREE.SphereGeometry(0.45, 10, 10), makePastelMat('#CEE8D6', 0.78));
  c2.position.set(0.24, 1.56, 0.12);
  g.add(trunk, c1, c2);
  return g;
}

function buildCourtyardLantern() {
  const g = new THREE.Group();
  const post = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.1, 1.55, 8), makePastelMat('#5B4E47', 0.65));
  post.position.y = 0.78;
  const head = new THREE.Mesh(
    new THREE.BoxGeometry(0.32, 0.36, 0.32),
    new THREE.MeshStandardMaterial({
      color: '#FFF7E0',
      emissive: '#FBBF24',
      emissiveIntensity: 0.42,
      roughness: 0.3,
    })
  );
  head.position.y = 1.65;
  const cap = new THREE.Mesh(new THREE.ConeGeometry(0.28, 0.18, 4), makePastelMat('#5B4E47', 0.6));
  cap.rotation.y = Math.PI / 4;
  cap.position.y = 1.9;
  g.add(post, head, cap);
  return g;
}

const MAX_ACTIVE_PACKETS = 8;

function makePastelMat(hex, roughness = 0.72, extra = {}) {
  return new THREE.MeshStandardMaterial({
    color: hex,
    roughness,
    metalness: 0.04,
    ...extra,
  });
}

function makeWoodPlankTexture(textureBag = null) {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  ctx.fillStyle = '#E6CEAC';
  ctx.fillRect(0, 0, 256, 256);
  const plankH = 32;
  for (let y = 0; y < 256; y += plankH) {
    ctx.fillStyle = (y / plankH) % 2 === 0 ? '#E8D2B2' : '#E2C8A4';
    ctx.fillRect(0, y, 256, plankH - 1);
    ctx.fillStyle = '#CFAF84';
    ctx.fillRect(0, y + plankH - 2, 256, 2);
    const seamX = ((y / plankH) * 96 + 48) % 256;
    ctx.fillRect(seamX, y, 2, plankH);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(8, 4);
  if (textureBag) textureBag.push(tex);
  return tex;
}

function makeSubtleGridTexture(bgHex, lineHex, textureBag = null) {
  const canvas = document.createElement('canvas');
  canvas.width = 128;
  canvas.height = 128;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  ctx.fillStyle = bgHex;
  ctx.fillRect(0, 0, 128, 128);
  ctx.strokeStyle = lineHex;
  ctx.lineWidth = 2;
  ctx.strokeRect(1, 1, 126, 126);
  ctx.globalAlpha = 0.38;
  ctx.beginPath();
  ctx.moveTo(64, 0);
  ctx.lineTo(64, 128);
  ctx.moveTo(0, 64);
  ctx.lineTo(128, 64);
  ctx.stroke();
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(4, 4);
  if (textureBag) textureBag.push(tex);
  return tex;
}

function makeRoomHeaderSprite(title, accentHex = '#F8C8DC', textureBag = null) {
  const canvas = document.createElement('canvas');
  canvas.width = 520;
  canvas.height = 88;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;

  ctx.fillStyle = 'rgba(54, 43, 37, 0.92)';
  ctx.strokeStyle = accentHex;
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.roundRect(6, 6, 508, 76, 22);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = '#FFFDF9';
  ctx.font = 'bold 26px "Segoe UI", Arial, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(String(title || '').slice(0, 28), 260, 45);

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  if (textureBag) textureBag.push(texture);
  const mat = new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(3.5, 0.6, 1);
  return sprite;
}

function buildWorkstationDesk(accentHex, woodMat, darkMat) {
  const g = new THREE.Group();
  const top = new THREE.Mesh(new THREE.BoxGeometry(1.42, 0.08, 0.68), woodMat);
  top.position.set(0, 0.66, -0.46);
  g.add(top);

  const legL = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.64, 0.56), darkMat);
  legL.position.set(-0.6, 0.32, -0.46);
  const legR = legL.clone();
  legR.position.x = 0.6;
  g.add(legL, legR);

  const monScreen = new THREE.Mesh(
    new THREE.BoxGeometry(0.64, 0.34, 0.05),
    new THREE.MeshStandardMaterial({
      color: '#1E293B',
      emissive: accentHex,
      emissiveIntensity: 0.32,
      roughness: 0.35,
    })
  );
  monScreen.position.set(0, 0.9, -0.62);
  const monStand = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.18, 0.08), darkMat);
  monStand.position.set(0, 0.74, -0.62);
  const keyboard = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.025, 0.16), darkMat);
  keyboard.position.set(0, 0.71, -0.34);
  const lamp = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.08, 0.22, 10), makePastelMat(accentHex, 0.55));
  lamp.position.set(0.5, 0.81, -0.52);
  g.add(monScreen, monStand, keyboard, lamp);

  // Sleek low studio chair so Kenney 3D avatars remain completely visible
  const slateMat = makePastelMat('#475569', 0.65);
  const seat = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.07, 0.4), makePastelMat(accentHex, 0.68));
  seat.position.set(0, 0.28, 0.22);
  const back = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.16, 0.07), slateMat);
  back.position.set(0, 0.38, 0.4);
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.13, 0.24, 10), darkMat);
  stem.position.set(0, 0.13, 0.22);
  g.add(seat, back, stem);
  return g;
}

function buildPottedPlant() {
  const g = new THREE.Group();
  const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.17, 0.38, 12), makePastelMat('#D97757', 0.75));
  pot.position.y = 0.22;
  const foliageA = new THREE.Mesh(new THREE.SphereGeometry(0.28, 10, 10), makePastelMat('#529471', 0.75));
  foliageA.position.y = 0.55;
  const foliageB = new THREE.Mesh(new THREE.SphereGeometry(0.2, 10, 10), makePastelMat('#6BB38B', 0.75));
  foliageB.position.set(0.12, 0.74, 0.06);
  g.add(pot, foliageA, foliageB);
  return g;
}

function buildBookcase(woodMat) {
  const g = new THREE.Group();
  const frame = new THREE.Mesh(new THREE.BoxGeometry(1.15, 1.32, 0.36), woodMat);
  frame.position.y = 0.72;
  g.add(frame);
  const bookColors = ['#F87171', '#60A5FA', '#34D399', '#FBBF24'];
  for (let row = 0; row < 2; row += 1) {
    for (let i = 0; i < 4; i += 1) {
      const book = new THREE.Mesh(
        new THREE.BoxGeometry(0.18, 0.26, 0.28),
        makePastelMat(bookColors[(i + row) % bookColors.length], 0.6)
      );
      book.position.set(-0.32 + i * 0.21, 0.48 + row * 0.46, 0.08);
      g.add(book);
    }
  }
  return g;
}

function makeAlertBeacon() {
  const geo = new THREE.OctahedronGeometry(0.2, 0);
  const mat = new THREE.MeshStandardMaterial({
    color: '#F59E0B',
    emissive: '#F59E0B',
    emissiveIntensity: 0.45,
    roughness: 0.4,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.visible = false;
  return mesh;
}

function buildProceduralChibi(accentHex) {
  const root = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.65, 0.38), makePastelMat(accentHex, 0.6));
  body.position.y = 0.58;
  body.castShadow = true;
  root.add(body);

  const head = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.54, 0.52), makePastelMat('#FDE7D4', 0.65));
  head.position.y = 1.24;
  head.castShadow = true;
  root.add(head);

  const legL = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.28, 0.2), makePastelMat('#475569'));
  legL.position.set(-0.14, 0.14, 0);
  const legR = legL.clone();
  legR.position.x = 0.14;
  root.add(legL, legR);
  return root;
}

function buildMcObjectGroup(spec, textureBag, contactShadowMat = null) {
  const group = new THREE.Group();
  const baseY = spec.zone === 'master_hub' ? 0.1 : spec.position[1];
  group.position.set(spec.position[0], baseY, spec.position[2]);
  group.userData = { pickType: 'mc_object', componentId: spec.componentId, spec };

  if (contactShadowMat) {
    const shadowDisc = new THREE.Mesh(new THREE.CircleGeometry(0.92, 18), contactShadowMat);
    shadowDisc.rotation.x = -Math.PI / 2;
    shadowDisc.position.y = 0.012;
    group.add(shadowDisc);
  }

  const base = new THREE.Mesh(
    new THREE.CylinderGeometry(0.74, 0.82, 0.12, 18),
    makePastelMat('#FAF0E1', 0.82)
  );
  base.position.y = 0.06;
  base.receiveShadow = true;
  group.add(base);

  const accentMat = makePastelMat(spec.color, 0.55);
  const woodMat = makePastelMat(VILLAGE_PALETTE.woodPath, 0.75);
  const screenMat = new THREE.MeshStandardMaterial({
    color: '#FFFFFF',
    emissive: spec.color,
    emissiveIntensity: 0.22,
    roughness: 0.35,
  });

  switch (spec.propKind) {
    case 'desk': {
      const top = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.14, 0.96), makePastelMat('#FFF9F0', 0.6));
      top.position.y = 0.78;
      const body = new THREE.Mesh(new THREE.BoxGeometry(1.72, 0.66, 0.82), accentMat);
      body.position.y = 0.4;
      const monitor = new THREE.Mesh(new THREE.BoxGeometry(0.84, 0.5, 0.08), screenMat);
      monitor.position.set(0, 1.15, -0.18);
      group.add(top, body, monitor);
      break;
    }
    case 'table_round': {
      const top = new THREE.Mesh(new THREE.CylinderGeometry(1.08, 1.08, 0.12, 24), woodMat);
      top.position.y = 0.76;
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.26, 0.66, 12), accentMat);
      stem.position.y = 0.38;
      group.add(top, stem);
      for (let i = 0; i < 4; i += 1) {
        const a = (i / 4) * Math.PI * 2;
        const chair = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.2, 0.42, 12), accentMat);
        chair.position.set(Math.cos(a) * 1.38, 0.24, Math.sin(a) * 1.38);
        group.add(chair);
      }
      break;
    }
    case 'screen': {
      const stand = new THREE.Mesh(new THREE.BoxGeometry(0.22, 1.2, 0.22), woodMat);
      stand.position.y = 0.68;
      const panel = new THREE.Mesh(new THREE.BoxGeometry(1.55, 0.98, 0.1), screenMat);
      panel.position.y = 1.32;
      const frame = new THREE.Mesh(new THREE.BoxGeometry(1.68, 1.1, 0.08), accentMat);
      frame.position.set(0, 1.32, -0.04);
      group.add(stand, frame, panel);
      break;
    }
    case 'board':
    case 'board_small': {
      const w = spec.propKind === 'board_small' ? 1.15 : 1.48;
      const postL = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 1.3, 8), woodMat);
      postL.position.set(-w * 0.4, 0.7, 0);
      const postR = postL.clone();
      postR.position.x = w * 0.4;
      const board = new THREE.Mesh(new THREE.BoxGeometry(w, 0.96, 0.09), accentMat);
      board.position.y = 1.18;
      const face = new THREE.Mesh(new THREE.BoxGeometry(w - 0.16, 0.78, 0.11), makePastelMat('#FFF9F0', 0.5));
      face.position.y = 1.18;
      group.add(postL, postR, board, face);
      break;
    }
    case 'cabinet':
    case 'server_rack': {
      const box = new THREE.Mesh(new THREE.BoxGeometry(0.92, 1.5, 0.66), accentMat);
      box.position.y = 0.84;
      group.add(box);
      const rackLedMats = [];
      for (let i = 0; i < 3; i += 1) {
        const isRack = spec.propKind === 'server_rack';
        const stripeMat = isRack
          ? new THREE.MeshStandardMaterial({
              color: '#334155',
              emissive: '#64748B',
              emissiveIntensity: 0.2,
              roughness: 0.35,
            })
          : makePastelMat('#FFF9F0', 0.4);
        if (isRack) rackLedMats.push(stripeMat);
        const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.24, 0.7), stripeMat);
        stripe.position.y = 0.44 + i * 0.4;
        group.add(stripe);
      }
      group.userData.rackLedMats = rackLedMats;
      break;
    }
    case 'clock': {
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.13, 1.25, 10), woodMat);
      post.position.y = 0.7;
      const face = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.5, 0.12, 24), accentMat);
      face.rotation.x = Math.PI / 2;
      face.position.y = 1.4;
      const inner = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.36, 0.14, 20), makePastelMat('#FFF9F0'));
      inner.rotation.x = Math.PI / 2;
      inner.position.y = 1.4;
      group.add(post, face, inner);
      break;
    }
    case 'bell_post':
    case 'mailbox': {
      const pillar = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.14, 0.88, 12), woodMat);
      pillar.position.y = 0.5;
      const top =
        spec.propKind === 'bell_post'
          ? new THREE.Mesh(new THREE.ConeGeometry(0.34, 0.48, 16), accentMat)
          : new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.42, 0.48), accentMat);
      top.position.y = 1.1;
      group.add(pillar, top);
      break;
    }
    case 'bin': {
      const body = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.34, 0.76, 16), accentMat);
      body.position.y = 0.46;
      const lid = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 0.1, 16), woodMat);
      lid.position.y = 0.88;
      group.add(body, lid);
      break;
    }
    default: {
      const stand = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.88, 0.6), woodMat);
      stand.position.y = 0.52;
      const top = new THREE.Mesh(new THREE.BoxGeometry(0.84, 0.5, 0.22), accentMat);
      top.position.y = 1.16;
      top.rotation.x = -0.25;
      group.add(stand, top);
      break;
    }
  }

  const hitbox = new THREE.Mesh(
    new THREE.BoxGeometry(1.55, 2.0, 1.55),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  hitbox.position.y = 1.0;
  group.add(hitbox);

  const rackLedMats = group.userData.rackLedMats || [];
  group.traverse((child) => {
    if (child.isMesh && child.material?.visible !== false && child.material !== contactShadowMat) {
      child.castShadow = true;
      child.receiveShadow = true;
    }
    child.userData = { pickType: 'mc_object', componentId: spec.componentId, spec };
  });

  const accentRingMat = new THREE.MeshStandardMaterial({
    color: spec.color,
    emissive: spec.color,
    emissiveIntensity: 0.25,
    roughness: 0.45,
  });
  const accentRing = new THREE.Mesh(new THREE.RingGeometry(0.76, 0.9, 24), accentRingMat);
  accentRing.rotation.x = -Math.PI / 2;
  accentRing.position.y = 0.125;
  group.add(accentRing);

  const diegeticEl = document.createElement('div');
  diegeticEl.className = 'v25-diegetic-pill';
  diegeticEl.style.display = 'none';
  const diegeticObj = new CSS2DObject(diegeticEl);
  diegeticObj.position.set(0, 2.35, 0);
  group.add(diegeticObj);

  const beacon = makeAlertBeacon();
  beacon.position.y = 2.45;
  group.add(beacon);

  return { group, beacon, screenMat, accentRingMat, accentRing, diegeticEl, rackLedMats };
}

function buildDepartmentRoom(deptLayout, cutawayWallList, textureBag) {
  const group = new THREE.Group();
  const [cx, , cz] = deptLayout.position;
  const [rw, rd] = deptLayout.size || [7.2, 6.0];
  group.position.set(cx, 0, cz);

  // Cream floor border + pastel interior rug
  const floorBase = new THREE.Mesh(
    new THREE.BoxGeometry(rw, 0.14, rd),
    makePastelMat('#FFF9F0', 0.86)
  );
  floorBase.position.y = 0.07;
  floorBase.receiveShadow = true;
  group.add(floorBase);

  const rugTex = makeSubtleGridTexture(deptLayout.color, 'rgba(91, 78, 71, 0.14)', textureBag);
  const rug = new THREE.Mesh(
    new THREE.BoxGeometry(rw - 0.55, 0.04, rd - 0.55),
    makePastelMat('#FFFFFF', 0.84, rugTex ? { map: rugTex } : { color: deptLayout.color })
  );
  rug.position.y = 0.16;
  rug.receiveShadow = true;
  group.add(rug);

  const creamWallHex = '#FFF5E8';
  const wallH = 2.05;
  const wallY = wallH / 2 + 0.14;
  const thick = 0.16;
  const doorGap = 1.9;
  const sideSeg = Math.max(0.8, (rw - doorGap) / 2);

  const addWallSeg = (w, h, d, x, y, z, isCutaway = false, hex = creamWallHex) => {
    const mat = makePastelMat(hex, 0.78, isCutaway ? { transparent: true, opacity: 1.0 } : {});
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
    mesh.position.set(x, y, z);
    if (isCutaway) {
      mesh.userData.isCutawayWall = true;
      cutawayWallList.push(mesh);
    }
    group.add(mesh);
    return mesh;
  };

  // Left & Right structural walls (cutaway lowered height along center viewing axis)
  const nsDoor = deptLayout.doorFace === 'ns';
  addWallSeg(thick, wallH, rd, -rw / 2 + thick / 2, wallY, 0, false);
  addWallSeg(thick, wallH, rd, rw / 2 - thick / 2, wallY, 0, true);

  // North wall (+ doorway when facing north or ns)
  if (deptLayout.doorFace === 'north' || nsDoor) {
    addWallSeg(sideSeg, 0.42, thick, -rw / 2 + sideSeg / 2, 0.35, -rd / 2 + thick / 2, true);
    addWallSeg(sideSeg, 0.42, thick, rw / 2 - sideSeg / 2, 0.35, -rd / 2 + thick / 2, true);
    const glassMat = new THREE.MeshStandardMaterial({
      color: deptLayout.color,
      transparent: true,
      opacity: 0.22,
      roughness: 0.25,
      depthWrite: false,
    });
    const glassL = new THREE.Mesh(new THREE.BoxGeometry(sideSeg, 0.95, 0.08), glassMat);
    glassL.position.set(-rw / 2 + sideSeg / 2, 1.02, -rd / 2 + thick / 2);
    const glassR = glassL.clone();
    glassR.position.x = rw / 2 - sideSeg / 2;
    group.add(glassL, glassR);
  } else {
    addWallSeg(rw, wallH, thick, 0, wallY, -rd / 2 + thick / 2, false);
    // Top pastel crown trim on back wall
    addWallSeg(rw + 0.1, 0.18, 0.26, 0, wallH + 0.22, -rd / 2 + thick / 2, false, deptLayout.color);
  }

  // South wall (+ low cutaway & frosted divider when facing south or ns)
  if (deptLayout.doorFace === 'south' || nsDoor) {
    addWallSeg(sideSeg, 0.34, thick, -rw / 2 + sideSeg / 2, 0.31, rd / 2 - thick / 2, true);
    addWallSeg(sideSeg, 0.34, thick, rw / 2 - sideSeg / 2, 0.31, rd / 2 - thick / 2, true);
    const glassMat = new THREE.MeshStandardMaterial({
      color: '#FFFFFF',
      transparent: true,
      opacity: 0.22,
      roughness: 0.2,
      depthWrite: false,
    });
    const glassL = new THREE.Mesh(new THREE.BoxGeometry(sideSeg, 0.82, 0.07), glassMat);
    glassL.position.set(-rw / 2 + sideSeg / 2, 0.88, rd / 2 - thick / 2);
    const glassR = glassL.clone();
    glassR.position.x = rw / 2 - sideSeg / 2;
    group.add(glassL, glassR);
  } else {
    addWallSeg(rw, 0.36, thick, 0, 0.32, rd / 2 - thick / 2, true);
    addWallSeg(rw + 0.1, 0.14, 0.22, 0, 0.56, rd / 2 - thick / 2, true, deptLayout.color);
  }

  // Rich Cozy Studio Room Interiors (workstations aligned to agent slots + bookcases + potted plants)
  const woodMat = makePastelMat(VILLAGE_PALETTE.woodPath, 0.72);
  const accentMat = makePastelMat(deptLayout.color, 0.55);
  const darkMat = makePastelMat('#475569', 0.45);
  const backZ = deptLayout.doorFace === 'north' ? 2.35 : -2.35;

  const deskCount = Math.min(3, Math.max(2, (deptLayout.agent_ids || []).length || 2));
  for (let i = 0; i < deskCount; i += 1) {
    const off = ROOM_DESK_OFFSETS[i];
    const ws = buildWorkstationDesk(deptLayout.color, woodMat, darkMat);
    ws.position.set(off[0], 0, off[2]);
    ws.rotation.y = (deptLayout.facingYaw || 0) + Math.PI;
    group.add(ws);
  }

  const shelf = buildBookcase(woodMat);
  shelf.position.set(-2.35, 0, backZ);
  if (deptLayout.doorFace === 'north') shelf.rotation.y = Math.PI;
  group.add(shelf);

  const plantL = buildPottedPlant();
  plantL.position.set(2.75, 0, backZ);
  group.add(plantL);

  if (deptLayout.propKind === 'reception_counter') {
    const counter = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.85, 0.65), makePastelMat('#FFF9F0', 0.6));
    counter.position.set(0.4, 0.52, backZ);
    const trim = new THREE.Mesh(new THREE.BoxGeometry(2.3, 0.18, 0.7), accentMat);
    trim.position.set(0.4, 0.94, backZ);
    group.add(counter, trim);
  } else if (deptLayout.propKind === 'vault_archive' || deptLayout.propKind === 'qa_bench') {
    const cabinet = new THREE.Mesh(new THREE.BoxGeometry(1.4, 1.32, 0.55), woodMat);
    cabinet.position.set(0.55, 0.76, backZ);
    const topAccent = new THREE.Mesh(new THREE.BoxGeometry(1.48, 0.14, 0.6), accentMat);
    topAccent.position.set(0.55, 1.46, backZ);
    group.add(cabinet, topAccent);
  }

  group.traverse((child) => {
    if (child.isMesh && !child.material?.transparent) {
      child.castShadow = true;
      child.receiveShadow = true;
    }
    child.userData = {
      ...child.userData,
      pickType: 'department',
      departmentId: deptLayout.department_id,
      deptLayout,
    };
  });

  const sign = makeRoomHeaderSprite(deptLayout.displayTitle || deptLayout.name || deptLayout.department_id, deptLayout.color, textureBag);
  if (sign) {
    if (deptLayout.doorFace === 'north') {
      sign.position.set(0, 0.72, 3.28);
    } else if (deptLayout.doorFace === 'ns') {
      sign.position.set(cx < 0 ? -3.3 : 3.3, 2.55, -3.1);
    } else {
      sign.position.set(0, 2.55, -3.0);
    }
    group.add(sign);
  }

  return group;
}

export class VillageSceneEngine {
  constructor({
    containerEl,
    gpuMode = 'high',
    onSelectObject,
    onSelectDepartment,
    onSelectAgent,
    onHoverInfo,
    onWebGLUnavailable,
  }) {
    this.containerEl = containerEl;
    this.gpuMode = gpuMode;
    this.onSelectObject = onSelectObject;
    this.onSelectDepartment = onSelectDepartment;
    this.onSelectAgent = onSelectAgent;
    this.onHoverInfo = onHoverInfo;
    this.onWebGLUnavailable = onWebGLUnavailable;

    this.disposed = false;
    this.paused = false;
    this.rafId = null;
    this.lastRenderTime = 0;
    this.lastWallCheckTime = 0;
    this.lastLabelLayoutTime = 0;
    this._lastFrameMs = performance.now();
    this.raycaster = new THREE.Raycaster();
    this.wallRaycaster = new THREE.Raycaster();
    this._tmpProjVec = new THREE.Vector3();
    this._tmpCamDir = new THREE.Vector3();
    this.pointerDownPos = null;
    this.camTween = null;
    this.viewportWidth = 800;
    this.viewportHeight = 520;
    this.selectedAgentId = null;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(VILLAGE_PALETTE.studioBg);
    this.scene.fog = new THREE.FogExp2(VILLAGE_PALETTE.studioBg, 0.0085);

    this.archGroup = new THREE.Group();
    this.deptGroup = new THREE.Group();
    this.agentsGroup = new THREE.Group();
    this.objectsGroup = new THREE.Group();
    this.fxGroup = new THREE.Group();

    this.mcObjectMap = new Map();
    this.agentEntries = new Map();
    this.gltfCache = new Map();
    this.cutawayWalls = [];
    this.activePackets = [];
    this.createdTextures = [];
    this.deptSignature = '';
    this.hoveredKey = null;
    this.meetingRingMat = null;
    this.meetingLanternMat = null;
    this.needsRender = true;
    const shadowTex = makeContactShadowTexture(this.createdTextures);
    this.contactShadowMat = shadowTex
      ? new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false })
      : null;

    this._initRendererAndScene();
  }

  _initRendererAndScene() {
    const width = Math.max(320, this.containerEl.clientWidth || 800);
    const height = Math.max(280, this.containerEl.clientHeight || 520);
    this.viewportWidth = width;
    this.viewportHeight = height;

    try {
      this.renderer = new THREE.WebGLRenderer({
        antialias: this.gpuMode !== 'eco',
        powerPreference: 'high-performance',
      });
    } catch (err) {
      this.onWebGLUnavailable?.(err);
      return;
    }

    const gl = this.renderer.getContext();
    if (!gl) {
      this.renderer.dispose();
      this.onWebGLUnavailable?.(new Error('WebGL context unavailable'));
      return;
    }

    this.renderer.setSize(width, height);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;

    this.containerEl.innerHTML = '';
    this.containerEl.appendChild(this.renderer.domElement);

    // Crisp CSS2DRenderer overlay for anti-overlapping agent labels
    this.labelRenderer = new CSS2DRenderer();
    this.labelRenderer.setSize(width, height);
    this.labelRenderer.domElement.style.position = 'absolute';
    this.labelRenderer.domElement.style.inset = '0';
    this.labelRenderer.domElement.style.pointerEvents = 'none';
    this.labelRenderer.domElement.style.overflow = 'hidden';
    this.containerEl.appendChild(this.labelRenderer.domElement);

    // 2.5D Orthographic Camera with fit-contain frustum covering 34m x 26m HQ
    this.camera = new THREE.OrthographicCamera(-20, 20, 15, -15, 0.5, 160);
    this.camera.position.copy(CAMERA_OFFSET);
    this._updateOrthoFrustum(width, height);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.minZoom = 0.65;
    this.controls.maxZoom = 3.2;
    this.controls.minPolarAngle = Math.PI * 0.16;
    this.controls.maxPolarAngle = Math.PI * 0.4;
    this.controls.target.set(...CAMERA_PRESETS.overview.target);
    this.camera.zoom = CAMERA_PRESETS.overview.zoom;
    this.camera.position.copy(this.controls.target).add(CAMERA_OFFSET);
    this.camera.updateProjectionMatrix();
    this.controls.update();
    this.controls.addEventListener('change', () => {
      this.needsRender = true;
    });

    this._applyGpuSettings();
    this._buildLighting();
    this._buildDollhouseFloorplan();
    this._buildMcObjects();

    this.scene.add(this.archGroup);
    this.scene.add(this.deptGroup);
    this.scene.add(this.objectsGroup);
    this.scene.add(this.agentsGroup);
    this.scene.add(this.fxGroup);

    this._bindEvents();
    this._animate();
  }

  _updateOrthoFrustum(width, height) {
    if (!this.camera) return;
    const aspect = Math.max(0.35, width / Math.max(1, height));
    const halfH = Math.max(13.8, 20.8 / aspect);
    const halfW = halfH * aspect;
    this.camera.left = -halfW;
    this.camera.right = halfW;
    this.camera.top = halfH;
    this.camera.bottom = -halfH;
    this.camera.updateProjectionMatrix();
    this.viewportWidth = width;
    this.viewportHeight = height;
    this.labelRenderer?.setSize(width, height);
  }

  _buildLighting() {
    // 3-layer studio lighting: cool sky + warm cream earth hemisphere, soft key sun, and rim fill
    const hemi = new THREE.HemisphereLight('#F0F7FF', '#EFE2CE', 1.18);
    this.scene.add(hemi);

    this.sunLight = new THREE.DirectionalLight('#FFF5E2', 1.15);
    this.sunLight.position.set(18, 28, 20);
    this.sunLight.castShadow = true;
    this.sunLight.shadow.mapSize.set(1024, 1024);
    this.sunLight.shadow.camera.near = 4;
    this.sunLight.shadow.camera.far = 80;
    const d = 24;
    this.sunLight.shadow.camera.left = -d;
    this.sunLight.shadow.camera.right = d;
    this.sunLight.shadow.camera.top = d;
    this.sunLight.shadow.camera.bottom = -d;
    this.scene.add(this.sunLight);

    const rimLight = new THREE.DirectionalLight('#E0F2FE', 0.36);
    rimLight.position.set(-16, 18, -18);
    this.scene.add(rimLight);
  }

  _buildDollhouseFloorplan() {
    // Soft sage garden courtyard framing the 36m x 27.2m HQ + stone entrance & reflection pond
    const gardenLawn = new THREE.Mesh(
      new THREE.BoxGeometry(40.6, 0.22, 31.8),
      makePastelMat('#DCEBD9', 0.92)
    );
    gardenLawn.position.y = -0.25;
    gardenLawn.receiveShadow = true;
    this.archGroup.add(gardenLawn);

    const pondRim = new THREE.Mesh(
      new THREE.BoxGeometry(8.2, 0.07, 2.25),
      makePastelMat('#CBB89D', 0.88)
    );
    pondRim.position.set(-4.0, -0.12, 14.35);
    pondRim.receiveShadow = true;
    this.archGroup.add(pondRim);

    const pond = new THREE.Mesh(
      new THREE.BoxGeometry(7.7, 0.06, 1.85),
      makePastelMat('#63B8E6', 0.68)
    );
    pond.position.set(-4.0, -0.09, 14.35);
    pond.receiveShadow = true;
    this.archGroup.add(pond);

    const lilyPadA = new THREE.Mesh(
      new THREE.CylinderGeometry(0.28, 0.28, 0.02, 14),
      makePastelMat('#84C498', 0.85)
    );
    lilyPadA.position.set(-5.7, -0.05, 14.2);
    const lilyPadB = new THREE.Mesh(
      new THREE.CylinderGeometry(0.22, 0.22, 0.02, 14),
      makePastelMat('#84C498', 0.85)
    );
    lilyPadB.position.set(-2.3, -0.05, 14.55);
    const lotus = new THREE.Mesh(
      new THREE.SphereGeometry(0.11, 10, 8),
      makePastelMat('#F8C8DC', 0.7)
    );
    lotus.position.set(-5.7, 0.01, 14.2);
    this.archGroup.add(lilyPadA, lilyPadB, lotus);

    const entranceWalk = new THREE.Mesh(
      new THREE.BoxGeometry(2.6, 0.07, 2.6),
      makePastelMat('#EADBC4', 0.85)
    );
    entranceWalk.position.set(-12.0, -0.1, -14.2);
    entranceWalk.receiveShadow = true;
    this.archGroup.add(entranceWalk);

    const treeSpots = [
      [-18.8, -13.8, '#B8DEC4'],
      [18.8, -13.8, '#FADAC1'],
      [-18.8, 13.8, '#CBE4F9'],
      [18.8, 13.8, '#B8DEC4'],
      [-18.9, 0.0, '#D2E5D3'],
      [18.9, 0.0, '#F8C8DC'],
    ];
    for (const [tx, tz, tint] of treeSpots) {
      const tree = buildCourtyardTree(tint);
      tree.position.set(tx, -0.14, tz);
      this.archGroup.add(tree);
    }
    const lanternSpots = [
      [-14.2, -14.1],
      [17.8, -14.1],
      [-17.8, 14.1],
      [17.8, 14.1],
    ];
    for (const [lx, lz] of lanternSpots) {
      const lantern = buildCourtyardLantern();
      lantern.position.set(lx, -0.14, lz);
      this.archGroup.add(lantern);
    }

    // Unified 35.6m x 26.8m Dollhouse slab + textured architectural surface
    const outerSlab = new THREE.Mesh(
      new THREE.BoxGeometry(36.0, 0.34, 27.2),
      makePastelMat(VILLAGE_PALETTE.floorSlab, 0.9)
    );
    outerSlab.position.y = -0.17;
    outerSlab.receiveShadow = true;
    this.archGroup.add(outerSlab);

    const floorTex = makeSubtleGridTexture(VILLAGE_PALETTE.plazaTile, '#DFCCB3', this.createdTextures);
    const creamSurface = new THREE.Mesh(
      new THREE.BoxGeometry(34.6, 0.06, 25.8),
      makePastelMat('#FFFFFF', 0.86, floorTex ? { map: floorTex } : { color: VILLAGE_PALETTE.plazaTile })
    );
    creamSurface.position.y = 0.01;
    creamSurface.receiveShadow = true;
    this.archGroup.add(creamSurface);

    // Connected Oak Wood Planks Corridors linking North Row, Central Spine & South Row
    const plankTex = makeWoodPlankTexture(this.createdTextures);
    const oakMat = makePastelMat('#FFFFFF', 0.78, plankTex ? { map: plankTex } : { color: VILLAGE_PALETTE.woodPath });
    const northHall = new THREE.Mesh(new THREE.BoxGeometry(32.2, 0.07, 1.85), oakMat);
    northHall.position.set(0, 0.025, -4.5);
    northHall.receiveShadow = true;
    const southHall = new THREE.Mesh(new THREE.BoxGeometry(32.2, 0.07, 1.85), oakMat);
    southHall.position.set(0, 0.025, 4.5);
    southHall.receiveShadow = true;
    const centerConnector = new THREE.Mesh(new THREE.BoxGeometry(1.85, 0.07, 10.6), oakMat);
    centerConnector.position.set(0, 0.025, 0);
    centerConnector.receiveShadow = true;
    const westConnector = new THREE.Mesh(new THREE.BoxGeometry(1.85, 0.07, 10.6), oakMat);
    westConnector.position.set(-12, 0.025, 0);
    westConnector.receiveShadow = true;
    const eastConnector = new THREE.Mesh(new THREE.BoxGeometry(1.85, 0.07, 10.6), oakMat);
    eastConnector.position.set(12, 0.025, 0);
    eastConnector.receiveShadow = true;
    this.archGroup.add(northHall, southHall, centerConnector, westConnector, eastConnector);

    // Elevated Central Master Hub Plinth (x=-4, z=0) — primary visual anchor
    const hubPlinth = new THREE.Mesh(
      new THREE.BoxGeometry(7.1, 0.14, 6.5),
      makePastelMat('#E8D4B8', 0.84)
    );
    hubPlinth.position.set(-4.0, 0.06, 0);
    hubPlinth.receiveShadow = true;
    this.archGroup.add(hubPlinth);

    const hubTex = makeSubtleGridTexture('#FFFDF9', '#E6D3B8', this.createdTextures);
    const hubRug = new THREE.Mesh(
      new THREE.BoxGeometry(6.7, 0.08, 6.1),
      makePastelMat('#FFFFFF', 0.8, hubTex ? { map: hubTex } : { color: '#FFFDF9' })
    );
    hubRug.position.set(-4.0, 0.14, 0);
    hubRug.receiveShadow = true;
    this.archGroup.add(hubRug);
    const hubPlant = buildPottedPlant();
    hubPlant.position.set(-6.9, 0.12, -2.5);
    this.archGroup.add(hubPlant);

    const hubLabel = makeRoomHeaderSprite('BÀN ĐIỀU PHỐI MASTER', '#F8C8DC', this.createdTextures);
    if (hubLabel) {
      hubLabel.position.set(-4.0, 2.65, -3.15);
      this.archGroup.add(hubLabel);
    }

    // Open-Air Meeting Pavilion (x=+4, z=0) — 4 columns + open pergola top + active meeting lantern
    const meetTex = makeSubtleGridTexture('#EFE8FB', '#D7C9F2', this.createdTextures);
    const meetingFloor = new THREE.Mesh(
      new THREE.BoxGeometry(6.8, 0.08, 6.2),
      makePastelMat('#FFFFFF', 0.8, meetTex ? { map: meetTex } : { color: '#EFE8FB' })
    );
    meetingFloor.position.set(4.0, 0.04, 0);
    meetingFloor.receiveShadow = true;
    this.archGroup.add(meetingFloor);

    this.meetingRingMat = new THREE.MeshStandardMaterial({
      color: '#DCD0F5',
      emissive: '#8B5CF6',
      emissiveIntensity: 0.06,
      roughness: 0.45,
    });
    const meetingRing = new THREE.Mesh(new THREE.RingGeometry(1.75, 2.02, 32), this.meetingRingMat);
    meetingRing.rotation.x = -Math.PI / 2;
    meetingRing.position.set(4.0, 0.09, 0.2);
    this.archGroup.add(meetingRing);

    const colMat = makePastelMat(VILLAGE_PALETTE.woodDark, 0.72);
    const colOffsets = [
      [1.0, -2.6],
      [7.0, -2.6],
      [1.0, 2.6],
      [7.0, 2.6],
    ];
    for (const [cx, cz] of colOffsets) {
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.13, 2.32, 10), colMat);
      col.position.set(cx, 1.2, cz);
      col.castShadow = true;
      this.archGroup.add(col);
    }
    const beamNorth = new THREE.Mesh(new THREE.BoxGeometry(6.2, 0.14, 0.16), colMat);
    beamNorth.position.set(4.0, 2.38, -2.6);
    const beamWest = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.14, 5.4), colMat);
    beamWest.position.set(1.0, 2.38, 0);
    const beamEast = beamWest.clone();
    beamEast.position.x = 7.0;
    this.archGroup.add(beamNorth, beamWest, beamEast);

    this.meetingLanternMat = new THREE.MeshStandardMaterial({
      color: '#F5F3FF',
      emissive: '#8B5CF6',
      emissiveIntensity: 0.12,
      roughness: 0.25,
    });
    const lanternOrb = new THREE.Mesh(new THREE.SphereGeometry(0.24, 12, 12), this.meetingLanternMat);
    lanternOrb.position.set(4.0, 2.2, 0.2);
    this.archGroup.add(lanternOrb);

    const meetLabel = makeRoomHeaderSprite('PHÒNG HỌP KÍNH', '#DCD0F5', this.createdTextures);
    if (meetLabel) {
      meetLabel.position.set(4.0, 2.68, -3.15);
      this.archGroup.add(meetLabel);
    }

    // South-East Operations & Cozy Lounge Corner (x=+12, z=+8.8)
    const opsTex = makeSubtleGridTexture('#E8EEF5', '#CFDCEB', this.createdTextures);
    const opsFloor = new THREE.Mesh(
      new THREE.BoxGeometry(7.2, 0.1, 6.0),
      makePastelMat('#FFFFFF', 0.85, opsTex ? { map: opsTex } : { color: '#E8EEF5' })
    );
    opsFloor.position.set(12.0, 0.05, 8.8);
    opsFloor.receiveShadow = true;
    this.archGroup.add(opsFloor);

    // Cozy espresso counter & pastel lounge sofa inside South-East Lounge
    const sofaBase = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.42, 0.85), makePastelMat('#F8C8DC', 0.7));
    sofaBase.position.set(11.2, 0.26, 10.95);
    const sofaBack = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.5, 0.22), makePastelMat('#E8A8C3', 0.7));
    sofaBack.position.set(11.2, 0.62, 11.28);
    const coffeeBar = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.86, 0.65), makePastelMat(VILLAGE_PALETTE.woodDark, 0.65));
    coffeeBar.position.set(13.8, 0.48, 11.0);
    const espresso = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.44, 0.36), makePastelMat('#334155', 0.35));
    espresso.position.set(13.8, 1.12, 11.0);
    const opsPlant = buildPottedPlant();
    opsPlant.position.set(9.1, 0, 11.0);
    this.archGroup.add(sofaBase, sofaBack, coffeeBar, espresso, opsPlant);

    const opsLabel = makeRoomHeaderSprite('TRẠM HẠ TẦNG & CAFE', '#CBE4F9', this.createdTextures);
    if (opsLabel) {
      opsLabel.position.set(12.0, 2.55, 11.8);
      this.archGroup.add(opsLabel);
    }
  }

  _buildMcObjects() {
    for (const spec of VILLAGE_MC_OBJECTS) {
      const item = buildMcObjectGroup(spec, this.createdTextures, this.contactShadowMat);
      this.mcObjectMap.set(spec.componentId, item);
      this.objectsGroup.add(item.group);
    }
  }

  setGpuMode(mode) {
    this.gpuMode = mode;
    this.needsRender = true;
    this._applyGpuSettings();
  }

  setPaused(paused) {
    const next = Boolean(paused);
    if (this.paused === next) return;
    this.paused = next;
    if (next) {
      if (this.rafId !== null) {
        cancelAnimationFrame(this.rafId);
        this.rafId = null;
      }
    } else if (!this.disposed && this.renderer && this.rafId === null) {
      this._lastFrameMs = performance.now();
      this._animate();
    }
  }

  _applyGpuSettings() {
    if (!this.renderer) return;
    const isEco = this.gpuMode === 'eco';
    const isAutomated = typeof navigator !== 'undefined' && navigator.webdriver === true;
    this.renderer.setPixelRatio(isEco || isAutomated ? 1 : Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.shadowMap.enabled = !isEco;
    if (this.sunLight) {
      this.sunLight.castShadow = !isEco;
    }
  }

  focusCamera(presetName, customPos = null, customTarget = null) {
    if (!this.camera || !this.controls) return;
    let endTarget;
    let endZoom;
    if (customTarget) {
      endTarget = new THREE.Vector3(...customTarget);
      endZoom = 1.9;
    } else {
      const preset = CAMERA_PRESETS[presetName] || CAMERA_PRESETS.overview;
      endTarget = new THREE.Vector3(...preset.target);
      endZoom = preset.zoom;
    }
    const endPos = endTarget.clone().add(CAMERA_OFFSET);
    this.camTween = {
      startPos: this.camera.position.clone(),
      endPos: customPos && !this.camera.isOrthographicCamera ? new THREE.Vector3(...customPos) : endPos,
      startTarget: this.controls.target.clone(),
      endTarget,
      startZoom: this.camera.zoom,
      endZoom,
      progress: 0,
    };
    this.needsRender = true;
  }

  focusPosition(positionArr) {
    if (Array.isArray(positionArr) && positionArr.length >= 3) {
      this.focusCamera(null, null, [positionArr[0], 0, positionArr[2]]);
    }
  }

  enqueueFxEvent(entry) {
    if (this.disposed || this.gpuMode === 'eco' || !entry) return;
    const type = String(entry.event_type || '').toLowerCase();
    const interested =
      type.startsWith('handoff.') ||
      type.startsWith('meeting.') ||
      type === 'artifact.submitted' ||
      type.includes('tool_execution') ||
      type.startsWith('worker_session.');
    if (!interested) return;

    while (this.activePackets.length >= MAX_ACTIVE_PACKETS) {
      const oldest = this.activePackets.shift();
      this._disposePacket(oldest);
    }

    const actorEntry = entry.actor_id ? this.agentEntries.get(entry.actor_id) : null;
    const targetEntry = entry.redacted_payload?.to_agent_id
      ? this.agentEntries.get(entry.redacted_payload.to_agent_id)
      : null;

    const startVec = actorEntry
      ? actorEntry.group.position.clone().add(new THREE.Vector3(0, 1.3, 0))
      : new THREE.Vector3(-4.0, 1.3, -0.5);
    let endVec = new THREE.Vector3(-4.0, 1.3, -0.5);
    if (targetEntry) {
      endVec = targetEntry.group.position.clone().add(new THREE.Vector3(0, 1.3, 0));
    } else if (type.startsWith('meeting.')) {
      endVec = new THREE.Vector3(4.0, 1.2, 0.2);
    } else if (type === 'artifact.submitted') {
      endVec = new THREE.Vector3(-14.0, 1.2, -1.8);
    }

    const midVec = startVec.clone().lerp(endVec, 0.5);
    midVec.y += Math.max(2.2, startVec.distanceTo(endVec) * 0.28);

    const curve = new THREE.QuadraticBezierCurve3(startVec, midVec, endVec);
    const color = type.startsWith('meeting.')
      ? '#8B5CF6'
      : type === 'artifact.submitted'
      ? '#10B981'
      : '#F59E0B';
    const mesh = new THREE.Mesh(
      new THREE.SphereGeometry(0.24, 10, 10),
      new THREE.MeshStandardMaterial({
        color,
        emissive: color,
        emissiveIntensity: 0.6,
        roughness: 0.25,
      })
    );
    mesh.position.copy(startVec);
    this.fxGroup.add(mesh);
    this.activePackets.push({ mesh, curve, progress: 0 });
    this.needsRender = true;

    // Trigger physical corridor walk excursion for specialists on worker start / handoff / artifact submit
    if (
      type === 'worker_session.started' ||
      type.startsWith('handoff.') ||
      type === 'artifact.submitted'
    ) {
      const payload = entry.redacted_payload || {};
      const moverId =
        payload.agent_id ||
        payload.to_agent_id ||
        payload.owner_agent_id ||
        entry.actor_id;
      const mover = moverId ? this.agentEntries.get(moverId) : null;
      if (
        mover &&
        !mover.stateData?.visual?.isMaster &&
        mover.stateData?.villageState !== 'IN_MEETING' &&
        mover.waypoints.length === 0 &&
        mover.stateData?.anchor
      ) {
        const curArr = [mover.group.position.x, mover.group.position.y, mover.group.position.z];
        const midTarget = type === 'artifact.submitted' ? [-11.2, 0, 0.2] : [-4.0, 0, 0.65];
        const outbound = findCorridorPath(curArr, midTarget);
        const inbound = findCorridorPath(midTarget, mover.stateData.anchor);
        mover.waypoints = [...outbound, ...inbound].map((pt) => new THREE.Vector3(...pt));
      }
    }
  }

  _disposePacket(pkt) {
    if (!pkt?.mesh) return;
    this.fxGroup.remove(pkt.mesh);
    pkt.mesh.geometry?.dispose?.();
    pkt.mesh.material?.dispose?.();
  }

  syncWorldState(worldState) {
    if (!this.renderer || this.disposed) return;

    // 1. Sync dynamic Department Rooms inside 34m x 26m Dollhouse
    const deptSig = (worldState.departmentLayouts || []).map((d) => d.department_id).join('|');
    if (deptSig !== this.deptSignature) {
      this.deptSignature = deptSig;
      this.cutawayWalls = [];
      this._clearGroup(this.deptGroup);
      for (const layout of worldState.departmentLayouts || []) {
        this.deptGroup.add(buildDepartmentRoom(layout, this.cutawayWalls, this.createdTextures));
      }
    }

    // 2. Sync real beacons on 18 mc.* objects + glass meeting room status
    const inboxItem = this.mcObjectMap.get('mc.action_inbox');
    if (inboxItem) inboxItem.beacon.visible = worldState.pendingInboxCount > 0;
    const notifItem = this.mcObjectMap.get('mc.notifications');
    if (notifItem) notifItem.beacon.visible = worldState.unreadNotificationCount > 0;
    const monitorItem = this.mcObjectMap.get('mc.operations_monitor');
    if (monitorItem) {
      monitorItem.screenMat.emissiveIntensity = worldState.activeTasksCount > 0 ? 0.55 : 0.2;
    }
    const hasActiveMeeting = (worldState.activeMeetings || []).length > 0;
    const meetItem = this.mcObjectMap.get('mc.meeting_room');
    if (meetItem) {
      meetItem.beacon.visible = hasActiveMeeting;
      meetItem.beacon.material.color.set('#8B5CF6');
      meetItem.beacon.material.emissive.set('#8B5CF6');
    }
    if (this.meetingRingMat) {
      this.meetingRingMat.emissiveIntensity = hasActiveMeeting ? 0.65 : 0.06;
    }
    if (this.meetingLanternMat) {
      this.meetingLanternMat.emissiveIntensity = hasActiveMeeting ? 0.85 : 0.12;
      this.meetingLanternMat.emissive.set(hasActiveMeeting ? '#F59E0B' : '#8B5CF6');
    }

    const pills = worldState.diegeticPills || {};
    for (const [cid, item] of this.mcObjectMap.entries()) {
      if (item.diegeticEl) {
        const txt = pills[cid] || '';
        item.diegeticEl.textContent = txt;
        item.diegeticEl.style.display = txt ? 'inline-flex' : 'none';
        item.diegeticEl.dataset.tone =
          txt.includes('FAIL') || txt.includes('sự cố') || txt.includes('chờ duyệt')
            ? 'alert'
            : txt.includes('họp')
            ? 'meeting'
            : 'ok';
      }
    }

    const serverItem = this.mcObjectMap.get('mc.engine_status');
    if (serverItem?.rackLedMats?.length) {
      const ledColor =
        worldState.engineLedState === 'online'
          ? '#10B981'
          : worldState.engineLedState === 'warn'
          ? '#F59E0B'
          : '#64748B';
      const ledIntensity = worldState.engineLedState === 'idle' ? 0.14 : 0.65;
      for (const mat of serverItem.rackLedMats) {
        mat.emissive.set(ledColor);
        mat.emissiveIntensity = ledIntensity;
      }
    }
    this.needsRender = true;

    // 3. Sync real Agent avatars + corridor waypoint routes
    const incomingIds = new Set(Object.keys(worldState.agentStates || {}));
    for (const [aid, existing] of this.agentEntries.entries()) {
      if (!incomingIds.has(aid)) {
        this.agentsGroup.remove(existing.group);
        existing.labelObj?.element?.remove();
        if (existing.mixer) {
          existing.mixer.stopAllAction();
          existing.mixer.uncacheRoot(existing.group);
        }
        this.agentEntries.delete(aid);
      }
    }

    for (const [aid, st] of Object.entries(worldState.agentStates || {})) {
      let entry = this.agentEntries.get(aid);
      if (!entry) {
        entry = this._createAgentEntry(st);
        this.agentEntries.set(aid, entry);
        this.agentsGroup.add(entry.group);
        this._loadKenneyModelForEntry(entry, st.visual.modelUrl, st.visual.scale || 1.0, st.animationClip);
      }
      entry.stateData = st;

      const destChanged =
        Math.hypot(entry.finalTargetPos.x - st.anchor[0], entry.finalTargetPos.z - st.anchor[2]) > 0.22;
      if (destChanged) {
        entry.finalTargetPos.set(st.anchor[0], st.anchor[1], st.anchor[2]);
        const curArr = [entry.group.position.x, entry.group.position.y, entry.group.position.z];
        entry.waypoints = findCorridorPath(curArr, st.anchor).map((pt) => new THREE.Vector3(...pt));
      }
      entry.targetYaw = st.yaw;

      const stateColor =
        st.villageState === 'RUNNING'
          ? VILLAGE_PALETTE.runningGreen
          : st.villageState === 'BLOCKED'
          ? VILLAGE_PALETTE.alertOrange
          : st.villageState === 'IN_MEETING'
          ? '#8B5CF6'
          : st.visual.badgeColor;

      entry.ringMat.color.set(stateColor);
      entry.beacon.visible = st.villageState === 'BLOCKED' || st.villageState === 'RUNNING';
      entry.beacon.material.color.set(
        st.villageState === 'BLOCKED' ? VILLAGE_PALETTE.alertOrange : VILLAGE_PALETTE.runningGreen
      );
      entry.beacon.material.emissive.set(
        st.villageState === 'BLOCKED' ? VILLAGE_PALETTE.alertOrange : VILLAGE_PALETTE.runningGreen
      );
      entry.labelInnerEl.dataset.state = st.villageState;
      entry.dotEl.style.background = stateColor;
      if (entry.speechEl) {
        entry.speechEl.dataset.state = st.villageState;
        entry.speechEl.textContent = st.speechText || '';
        entry.speechEl.style.display = st.speechText ? 'block' : 'none';
      }

      if (entry.waypoints.length === 0) {
        this._playEntryClip(entry, st.animationClip);
      }
    }
  }

  _createAgentEntry(st) {
    const group = new THREE.Group();
    group.position.set(st.anchor[0], st.anchor[1], st.anchor[2]);
    group.rotation.y = st.yaw;

    if (this.contactShadowMat) {
      const shadowDisc = new THREE.Mesh(new THREE.CircleGeometry(0.58, 16), this.contactShadowMat);
      shadowDisc.rotation.x = -Math.PI / 2;
      shadowDisc.position.y = 0.012;
      group.add(shadowDisc);
    }

    const ringMat = makePastelMat(st.visual.badgeColor, 0.5);
    const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.56, 0.07, 18), ringMat);
    ring.position.y = 0.035;
    group.add(ring);

    const avatarHolder = new THREE.Group();
    avatarHolder.add(buildProceduralChibi(st.visual.accentColor));
    group.add(avatarHolder);

    // Crisp CSS2DRenderer badge + live speech bubble above active/meeting/blocked agents
    const labelRootEl = document.createElement('div');
    labelRootEl.className = 'v25-label-root';

    const speechEl = document.createElement('div');
    speechEl.className = 'v25-speech-bubble';
    speechEl.dataset.state = st.villageState;
    speechEl.textContent = st.speechText || '';
    speechEl.style.display = st.speechText ? 'block' : 'none';

    const labelInnerEl = document.createElement('div');
    labelInnerEl.className = 'v25-label-inner';
    labelInnerEl.dataset.state = st.villageState;

    const dotEl = document.createElement('span');
    dotEl.className = 'v25-label-dot';
    dotEl.style.background = st.visual.badgeColor;

    const textEl = document.createElement('span');
    textEl.className = 'v25-label-text';
    textEl.textContent = st.visual.isMaster ? 'Master' : st.visual.roleTag || st.agent.name;

    labelInnerEl.append(dotEl, textEl);
    labelRootEl.append(speechEl, labelInnerEl);

    const labelObj = new CSS2DObject(labelRootEl);
    labelObj.position.set(0, 2.22, 0);
    group.add(labelObj);

    const beacon = makeAlertBeacon();
    beacon.position.y = 2.65;
    group.add(beacon);

    const hitbox = new THREE.Mesh(
      new THREE.CylinderGeometry(0.62, 0.62, 2.1, 10),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    hitbox.position.y = 1.05;
    group.add(hitbox);

    group.traverse((c) => {
      c.userData = { pickType: 'agent', agentId: st.agent.agent_id };
    });

    return {
      agentId: st.agent.agent_id,
      group,
      avatarHolder,
      ringMat,
      beacon,
      labelObj,
      labelRootEl,
      speechEl,
      labelInnerEl,
      dotEl,
      finalTargetPos: new THREE.Vector3(st.anchor[0], st.anchor[1], st.anchor[2]),
      waypoints: [],
      targetYaw: st.yaw,
      mixer: null,
      actions: new Map(),
      currentClip: '',
      stateData: st,
    };
  }

  _loadKenneyModelForEntry(entry, modelUrl, scaleFactor, initialClip) {
    const loadPromise =
      this.gltfCache.get(modelUrl) ||
      new Promise((resolve, reject) => {
        const loader = new GLTFLoader();
        loader.load(modelUrl, resolve, undefined, reject);
      });
    this.gltfCache.set(modelUrl, loadPromise);

    loadPromise
      .then((gltf) => {
        if (this.disposed || !this.agentEntries.has(entry.agentId)) return;
        const cloned = SkeletonUtils.clone(gltf.scene);
        cloned.scale.setScalar(1.42 * (scaleFactor || 1.0));
        cloned.traverse((node) => {
          node.userData = { pickType: 'agent', agentId: entry.agentId };
          if (node.isMesh) {
            node.castShadow = true;
            node.receiveShadow = true;
          }
        });
        this._clearGroup(entry.avatarHolder);
        entry.avatarHolder.add(cloned);

        const mixer = new THREE.AnimationMixer(cloned);
        entry.mixer = mixer;
        entry.actions.clear();
        for (const clip of gltf.animations || []) {
          entry.actions.set(clip.name, mixer.clipAction(clip));
        }
        this._playEntryClip(entry, entry.stateData?.animationClip || initialClip || 'idle');
        mixer.update(0.016);
        this.needsRender = true;
      })
      .catch(() => {
        // Keep clean procedural chibi placeholder if GLB fails offline
      });
  }

  _playEntryClip(entry, clipName) {
    if (!entry.mixer || entry.actions.size === 0) return;
    const chosen = entry.actions.has(clipName) ? clipName : entry.actions.has('idle') ? 'idle' : null;
    if (!chosen || chosen === entry.currentClip) return;
    const prevAction = entry.currentClip ? entry.actions.get(entry.currentClip) : null;
    const nextAction = entry.actions.get(chosen);
    if (!nextAction) return;
    nextAction.reset().fadeIn(0.25).play();
    if (prevAction && prevAction !== nextAction) {
      prevAction.fadeOut(0.25);
    }
    entry.currentClip = chosen;
  }

  _bindEvents() {
    const dom = this.renderer.domElement;

    this._onContextLost = (e) => {
      e.preventDefault();
      this.onWebGLUnavailable?.(new Error('WebGL context lost'));
    };
    dom.addEventListener('webglcontextlost', this._onContextLost);

    this._onPointerDown = (e) => {
      this.pointerDownPos = { x: e.clientX, y: e.clientY };
    };
    this._onPointerMove = (e) => {
      const hit = this._pickAtPointer(e);
      dom.style.cursor = hit ? 'pointer' : 'grab';
      const nextKey = hit ? `${hit.pickType}:${hit.componentId || hit.departmentId || hit.agentId}` : null;
      if (nextKey !== this.hoveredKey) {
        this.hoveredKey = nextKey;
        const hoveredObjId = hit?.pickType === 'mc_object' ? hit.componentId : null;
        for (const [cid, item] of this.mcObjectMap.entries()) {
          const isHovered = cid === hoveredObjId;
          if (item.accentRingMat) {
            item.accentRingMat.emissiveIntensity = isHovered ? 0.9 : 0.25;
          }
          if (item.accentRing) {
            item.accentRing.scale.setScalar(isHovered ? 1.12 : 1.0);
          }
        }
        this.needsRender = true;
        this.onHoverInfo?.(hit);
      }
    };
    this._onPointerUp = (e) => {
      if (!this.pointerDownPos) return;
      const dist = Math.hypot(e.clientX - this.pointerDownPos.x, e.clientY - this.pointerDownPos.y);
      this.pointerDownPos = null;
      if (dist > 6) return;
      const hit = this._pickAtPointer(e);
      if (!hit) return;
      if (hit.pickType === 'mc_object') {
        this.selectedAgentId = null;
        this.onSelectObject?.(hit.spec);
      } else if (hit.pickType === 'department') {
        this.selectedAgentId = null;
        this.onSelectDepartment?.(hit.deptLayout);
      } else if (hit.pickType === 'agent') {
        this.selectedAgentId = hit.agentId;
        const st = this.agentEntries.get(hit.agentId)?.stateData;
        if (st) this.onSelectAgent?.(st);
      }
    };

    this._onResize = () => {
      if (!this.renderer || !this.camera || !this.containerEl) return;
      const w = Math.max(320, this.containerEl.clientWidth || 800);
      const h = Math.max(280, this.containerEl.clientHeight || 520);
      this.renderer.setSize(w, h);
      this._updateOrthoFrustum(w, h);
      this.needsRender = true;
    };

    dom.addEventListener('pointerdown', this._onPointerDown);
    dom.addEventListener('pointermove', this._onPointerMove);
    dom.addEventListener('pointerup', this._onPointerUp);

    if (typeof ResizeObserver !== 'undefined') {
      this._resizeObserver = new ResizeObserver(() => this._onResize());
      this._resizeObserver.observe(this.containerEl);
    }
    window.addEventListener('resize', this._onResize);
  }

  _pickAtPointer(e) {
    if (!this.renderer || !this.camera) return null;
    const rect = this.renderer.domElement.getBoundingClientRect();
    const ndc = new THREE.Vector2(
      ((e.clientX - rect.left) / rect.width) * 2 - 1,
      -((e.clientY - rect.top) / rect.height) * 2 + 1
    );
    this.raycaster.setFromCamera(ndc, this.camera);
    const hits = this.raycaster.intersectObjects(
      [this.objectsGroup, this.agentsGroup, this.deptGroup],
      true
    );
    for (const h of hits) {
      let cur = h.object;
      while (cur) {
        if (cur.userData?.pickType) return cur.userData;
        cur = cur.parent;
      }
    }
    return null;
  }

  _updateCutawayWallsFade(delta) {
    if (!this.camera || !this.controls || this.cutawayWalls.length === 0) return;
    this._tmpCamDir.subVectors(this.controls.target, this.camera.position).normalize();
    this.wallRaycaster.set(this.camera.position, this._tmpCamDir);
    this.wallRaycaster.far = this.camera.position.distanceTo(this.controls.target);

    const hits = new Set(
      this.wallRaycaster.intersectObjects(this.cutawayWalls, false).map((h) => h.object)
    );
    const lerpRate = Math.min(1, delta * 12);
    for (const wall of this.cutawayWalls) {
      const targetOp = hits.has(wall) ? 0.22 : 1.0;
      if (Math.abs(wall.material.opacity - targetOp) > 0.01) {
        wall.material.opacity += (targetOp - wall.material.opacity) * lerpRate;
      }
    }
  }

  _updateCssLabelsAntiOverlap() {
    if (!this.camera || this.agentEntries.size === 0) return;
    const isEco = this.gpuMode === 'eco';
    const zoom = this.camera.zoom || 1;
    const hideIdle = isEco || zoom < 0.85 || this.viewportWidth < 640;
    const halfW = this.viewportWidth * 0.5;
    const halfH = this.viewportHeight * 0.5;

    const placed = [];
    for (const entry of this.agentEntries.values()) {
      const st = entry.stateData?.villageState || 'IDLE';
      const isUrgentOrSelected =
        st !== 'IDLE' ||
        entry.stateData?.visual?.isMaster ||
        entry.agentId === this.selectedAgentId;
      if (hideIdle && !isUrgentOrSelected) {
        entry.labelInnerEl.style.display = 'none';
        if (entry.speechEl) entry.speechEl.style.display = 'none';
        continue;
      }
      entry.labelInnerEl.style.display = 'inline-flex';
      if (entry.speechEl) {
        entry.speechEl.style.display = entry.stateData?.speechText ? 'block' : 'none';
      }
      this._tmpProjVec.setFromMatrixPosition(entry.labelObj.matrixWorld).project(this.camera);
      const sx = (this._tmpProjVec.x + 1) * halfW;
      const sy = (-this._tmpProjVec.y + 1) * halfH;

      let offsetY = 0;
      for (let attempt = 0; attempt < 5; attempt += 1) {
        const collides = placed.some(
          (p) => Math.abs(p.x - sx) < 104 && Math.abs(p.y - (sy - offsetY)) < 26
        );
        if (!collides) break;
        offsetY += 26;
      }
      placed.push({ x: sx, y: sy - offsetY });
      entry.labelInnerEl.style.transform = `translate(-50%, calc(-100% - ${offsetY}px))`;
      if (entry.speechEl) {
        entry.speechEl.style.transform = `translate(-50%, calc(-100% - ${offsetY + 24}px))`;
      }
    }
  }

  _animate = (now = 0) => {
    if (this.disposed || this.paused) return;
    this.rafId = requestAnimationFrame(this._animate);
    if (typeof document !== 'undefined' && document.hidden) return;
    const isAutomated = typeof navigator !== 'undefined' && navigator.webdriver === true;
    const minInterval = this.gpuMode === 'eco' ? 66 : isAutomated ? 85 : 32;
    if (now - this.lastRenderTime < minInterval) return;
    this.lastRenderTime = now;

    const nowMs = performance.now();
    const delta = Math.min(0.1, Math.max(0, (nowMs - this._lastFrameMs) / 1000));
    this._lastFrameMs = nowMs;

    if (this.camTween) {
      this.camTween.progress = Math.min(1, this.camTween.progress + delta * 2.5);
      const t = 1 - Math.pow(1 - this.camTween.progress, 3);
      this.camera.position.lerpVectors(this.camTween.startPos, this.camTween.endPos, t);
      this.controls.target.lerpVectors(this.camTween.startTarget, this.camTween.endTarget, t);
      if (typeof this.camTween.endZoom === 'number') {
        this.camera.zoom = this.camTween.startZoom + (this.camTween.endZoom - this.camTween.startZoom) * t;
        this.camera.updateProjectionMatrix();
      }
      if (this.camTween.progress >= 1) this.camTween = null;
    }

    // Clamp pan strictly within 34m x 26m HQ bounds
    this.controls.target.x = Math.max(-17, Math.min(17, this.controls.target.x));
    this.controls.target.z = Math.max(-13, Math.min(13, this.controls.target.z));
    this.controls.target.y = 0;

    // Update agents along corridor waypoints
    for (const entry of this.agentEntries.values()) {
      entry.mixer?.update(delta);
      const wp = entry.waypoints[0] || entry.finalTargetPos;
      const dx = wp.x - entry.group.position.x;
      const dz = wp.z - entry.group.position.z;
      const horizDist = Math.hypot(dx, dz);
      const desiredYaw = Number.isFinite(entry.targetYaw) ? entry.targetYaw : 0;

      if (horizDist > 0.14) {
        const step = Math.min(horizDist, delta * 3.8);
        entry.group.position.x += (dx / horizDist) * step;
        entry.group.position.z += (dz / horizDist) * step;
        const moveYaw = Math.atan2(dx, dz);
        const diff = Math.atan2(Math.sin(moveYaw - entry.group.rotation.y), Math.cos(moveYaw - entry.group.rotation.y));
        entry.group.rotation.y += diff * Math.min(1, delta * 10);
        this._playEntryClip(entry, 'walk');
      } else if (entry.waypoints.length > 0) {
        entry.group.position.copy(wp);
        entry.waypoints.shift();
      } else {
        entry.group.position.copy(entry.finalTargetPos);
        const diff = Math.atan2(Math.sin(desiredYaw - entry.group.rotation.y), Math.cos(desiredYaw - entry.group.rotation.y));
        entry.group.rotation.y += diff * Math.min(1, delta * 8);
        this._playEntryClip(entry, entry.stateData?.animationClip || 'idle');
      }

      if (entry.beacon.visible) {
        entry.beacon.rotation.y += delta * 2.2;
      }
    }

    for (const item of this.mcObjectMap.values()) {
      if (item.beacon.visible) {
        item.beacon.rotation.y += delta * 2.0;
      }
    }

    // Animate bounded QuadraticBezierCurve3 SSE arc packets
    for (let i = this.activePackets.length - 1; i >= 0; i -= 1) {
      const pkt = this.activePackets[i];
      pkt.progress += delta * 0.9;
      if (pkt.progress >= 1) {
        this._disposePacket(pkt);
        this.activePackets.splice(i, 1);
      } else {
        pkt.curve.getPointAt(pkt.progress, pkt.mesh.position);
      }
    }

    // Throttle raycast wall auto-fade & CSS2D label anti-overlap to ~8-10Hz
    if (now - this.lastWallCheckTime >= 150) {
      this.lastWallCheckTime = now;
      this._updateCutawayWallsFade(delta * 4);
    }
    if (now - this.lastLabelLayoutTime >= 110) {
      this.lastLabelLayoutTime = now;
      this._updateCssLabelsAntiOverlap();
    }

    const hasMotion =
      Boolean(this.camTween) ||
      this.activePackets.length > 0 ||
      Array.from(this.agentEntries.values()).some(
        (e) => e.waypoints.length > 0 || (e.stateData?.villageState && e.stateData.villageState !== 'IDLE')
      );
    const controlsChanged = Boolean(this.controls?.update());
    if ((this.gpuMode === 'eco' || isAutomated) && !hasMotion && !this.needsRender && !controlsChanged) {
      return;
    }
    this.needsRender = false;
    this.renderer.render(this.scene, this.camera);
    this.labelRenderer?.render(this.scene, this.camera);
  };

  _clearGroup(group) {
    while (group.children.length > 0) {
      const child = group.children.pop();
      group.remove(child);
      child.traverse?.((node) => {
        if (node.isCSS2DObject && node.element?.remove) {
          node.element.remove();
        }
        node.geometry?.dispose?.();
        if (Array.isArray(node.material)) {
          node.material.forEach((m) => m.dispose?.());
        } else {
          node.material?.dispose?.();
        }
      });
    }
  }

  dispose() {
    this.disposed = true;
    if (this.rafId !== null) cancelAnimationFrame(this.rafId);
    this._resizeObserver?.disconnect();
    window.removeEventListener('resize', this._onResize);

    if (this.renderer?.domElement) {
      const dom = this.renderer.domElement;
      dom.removeEventListener('webglcontextlost', this._onContextLost);
      dom.removeEventListener('pointerdown', this._onPointerDown);
      dom.removeEventListener('pointermove', this._onPointerMove);
      dom.removeEventListener('pointerup', this._onPointerUp);
    }

    for (const entry of this.agentEntries.values()) {
      entry.labelObj?.element?.remove();
      if (entry.mixer) {
        entry.mixer.stopAllAction();
        entry.mixer.uncacheRoot(entry.group);
      }
    }
    this.agentEntries.clear();

    for (const pkt of this.activePackets) {
      this._disposePacket(pkt);
    }
    this.activePackets = [];

    for (const tex of this.createdTextures) {
      tex.dispose?.();
    }
    this.createdTextures = [];

    this.labelRenderer?.domElement?.remove();
    this.controls?.dispose();
    this._clearGroup(this.scene);
    this.renderer?.dispose();
  }
}

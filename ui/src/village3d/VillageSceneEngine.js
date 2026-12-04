import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { VILLAGE_MC_OBJECTS, VILLAGE_PALETTE } from './villageConfig.js';

const CAMERA_PRESETS = {
  overview: { pos: [0, 23, 32], target: [0, 0, 1] },
  master: { pos: [4.8, 7.5, 5.8], target: [0, 0.9, -1.6] },
  meeting: { pos: [-1.2, 7.2, 11.2], target: [-4.5, 0.9, 3.8] },
  vault: { pos: [-1.8, 8.2, 6.2], target: [-7.2, 0.9, -0.5] },
  servers: { pos: [8.8, 8.2, 2.2], target: [4.2, 0.9, -5.2] },
};

function makePlaqueSprite(title, bgHex = '#FFF9F0', borderHex = '#C9AD86') {
  const canvas = document.createElement('canvas');
  canvas.width = 320;
  canvas.height = 84;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;

  ctx.fillStyle = bgHex;
  ctx.strokeStyle = borderHex;
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.roundRect(6, 6, 308, 72, 20);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = VILLAGE_PALETTE.textBrown;
  ctx.font = 'bold 26px "Segoe UI", Arial, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const trimmed = String(title || '').slice(0, 22);
  ctx.fillText(trimmed, 160, 43);

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const mat = new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(2.4, 0.64, 1);
  return sprite;
}

function makeAlertBeacon() {
  const geo = new THREE.OctahedronGeometry(0.22, 0);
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

function buildPastelMat(hex, roughness = 0.72) {
  return new THREE.MeshStandardMaterial({
    color: hex,
    roughness,
    metalness: 0.04,
  });
}

function buildProceduralChibi(accentHex) {
  const root = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.65, 0.38), buildPastelMat(accentHex, 0.6));
  body.position.y = 0.58;
  body.castShadow = true;
  root.add(body);

  const head = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.54, 0.52), buildPastelMat('#FDE7D4', 0.65));
  head.position.y = 1.24;
  head.castShadow = true;
  root.add(head);

  const legL = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.28, 0.2), buildPastelMat('#475569'));
  legL.position.set(-0.14, 0.14, 0);
  const legR = legL.clone();
  legR.position.x = 0.14;
  root.add(legL, legR);
  return root;
}

function buildMcObjectGroup(spec) {
  const group = new THREE.Group();
  group.position.set(spec.position[0], spec.position[1], spec.position[2]);
  group.userData = { pickType: 'mc_object', componentId: spec.componentId, spec };

  // Rounded pedestal
  const base = new THREE.Mesh(
    new THREE.CylinderGeometry(0.85, 0.92, 0.14, 18),
    buildPastelMat('#FAF0E1', 0.8)
  );
  base.position.y = 0.07;
  base.receiveShadow = true;
  group.add(base);

  const accentMat = buildPastelMat(spec.color, 0.55);
  const woodMat = buildPastelMat(VILLAGE_PALETTE.woodPath, 0.75);
  const screenMat = new THREE.MeshStandardMaterial({
    color: '#FFFFFF',
    emissive: spec.color,
    emissiveIntensity: 0.22,
    roughness: 0.35,
  });

  switch (spec.propKind) {
    case 'desk': {
      const top = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.14, 1.05), buildPastelMat('#FFF9F0', 0.6));
      top.position.y = 0.8;
      const body = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.68, 0.88), accentMat);
      body.position.y = 0.41;
      const monitor = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.55, 0.08), screenMat);
      monitor.position.set(0, 1.18, -0.2);
      group.add(top, body, monitor);
      break;
    }
    case 'table_round': {
      const top = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.15, 0.12, 24), woodMat);
      top.position.y = 0.78;
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.28, 0.68, 12), accentMat);
      stem.position.y = 0.4;
      group.add(top, stem);
      for (let i = 0; i < 4; i += 1) {
        const a = (i / 4) * Math.PI * 2;
        const chair = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.22, 0.44, 12), accentMat);
        chair.position.set(Math.cos(a) * 1.45, 0.25, Math.sin(a) * 1.45);
        group.add(chair);
      }
      break;
    }
    case 'screen': {
      const stand = new THREE.Mesh(new THREE.BoxGeometry(0.24, 1.3, 0.24), woodMat);
      stand.position.y = 0.75;
      const panel = new THREE.Mesh(new THREE.BoxGeometry(1.75, 1.1, 0.12), screenMat);
      panel.position.y = 1.42;
      const frame = new THREE.Mesh(new THREE.BoxGeometry(1.9, 1.24, 0.08), accentMat);
      frame.position.set(0, 1.42, -0.04);
      group.add(stand, frame, panel);
      break;
    }
    case 'board':
    case 'board_small': {
      const w = spec.propKind === 'board_small' ? 1.25 : 1.65;
      const postL = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 1.4, 8), woodMat);
      postL.position.set(-w * 0.42, 0.75, 0);
      const postR = postL.clone();
      postR.position.x = w * 0.42;
      const board = new THREE.Mesh(new THREE.BoxGeometry(w, 1.05, 0.1), accentMat);
      board.position.y = 1.25;
      const face = new THREE.Mesh(new THREE.BoxGeometry(w - 0.18, 0.86, 0.12), buildPastelMat('#FFF9F0', 0.5));
      face.position.y = 1.25;
      group.add(postL, postR, board, face);
      break;
    }
    case 'cabinet':
    case 'server_rack': {
      const box = new THREE.Mesh(new THREE.BoxGeometry(1.0, 1.65, 0.72), accentMat);
      box.position.y = 0.92;
      group.add(box);
      for (let i = 0; i < 3; i += 1) {
        const stripe = new THREE.Mesh(
          new THREE.BoxGeometry(0.76, 0.28, 0.76),
          buildPastelMat(spec.propKind === 'server_rack' ? '#475569' : '#FFF9F0', 0.4)
        );
        stripe.position.y = 0.48 + i * 0.44;
        group.add(stripe);
      }
      break;
    }
    case 'clock': {
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.14, 1.35, 10), woodMat);
      post.position.y = 0.75;
      const face = new THREE.Mesh(new THREE.CylinderGeometry(0.56, 0.56, 0.14, 24), accentMat);
      face.rotation.x = Math.PI / 2;
      face.position.y = 1.5;
      const inner = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.16, 20), buildPastelMat('#FFF9F0'));
      inner.rotation.x = Math.PI / 2;
      inner.position.y = 1.5;
      group.add(post, face, inner);
      break;
    }
    case 'bell_post':
    case 'mailbox': {
      const pillar = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.16, 0.95, 12), woodMat);
      pillar.position.y = 0.54;
      const top =
        spec.propKind === 'bell_post'
          ? new THREE.Mesh(new THREE.ConeGeometry(0.38, 0.52, 16), accentMat)
          : new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.45, 0.52), accentMat);
      top.position.y = 1.18;
      group.add(pillar, top);
      break;
    }
    case 'bin': {
      const body = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.36, 0.82, 16), accentMat);
      body.position.y = 0.5;
      const lid = new THREE.Mesh(new THREE.CylinderGeometry(0.49, 0.49, 0.12, 16), woodMat);
      lid.position.y = 0.94;
      group.add(body, lid);
      break;
    }
    default: {
      const stand = new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.95, 0.65), woodMat);
      stand.position.y = 0.56;
      const top = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.55, 0.25), accentMat);
      top.position.y = 1.24;
      top.rotation.x = -0.25;
      group.add(stand, top);
      break;
    }
  }

  // Invisible generous click hitbox
  const hitbox = new THREE.Mesh(
    new THREE.BoxGeometry(1.75, 2.2, 1.75),
    new THREE.MeshBasicMaterial({ visible: false })
  );
  hitbox.position.y = 1.1;
  hitbox.userData = { pickType: 'mc_object', componentId: spec.componentId, spec };
  group.add(hitbox);

  group.traverse((child) => {
    if (child.isMesh && child.material?.visible !== false) {
      child.castShadow = true;
      child.receiveShadow = true;
    }
    child.userData = { pickType: 'mc_object', componentId: spec.componentId, spec };
  });

  const plaque = makePlaqueSprite(spec.shortLabel, '#FFF9F0', spec.color);
  if (plaque) {
    plaque.position.y = 2.35;
    group.add(plaque);
  }

  const beacon = makeAlertBeacon();
  beacon.position.y = 2.85;
  group.add(beacon);

  return { group, beacon, screenMat };
}

function buildDepartmentCottage(deptLayout) {
  const group = new THREE.Group();
  group.position.set(deptLayout.position[0], 0, deptLayout.position[2]);
  group.rotation.y = deptLayout.facingYaw;

  const basePad = new THREE.Mesh(
    new THREE.BoxGeometry(5.6, 0.18, 4.8),
    buildPastelMat('#FFF9F0', 0.85)
  );
  basePad.position.y = 0.09;
  basePad.receiveShadow = true;
  group.add(basePad);

  const rug = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.04, 3.8), buildPastelMat(deptLayout.color, 0.85));
  rug.position.y = 0.2;
  rug.receiveShadow = true;
  group.add(rug);

  const wallMat = buildPastelMat('#FFF5E8', 0.78);
  const backWall = new THREE.Mesh(new THREE.BoxGeometry(5.3, 2.35, 0.18), wallMat);
  backWall.position.set(0, 1.35, -2.15);
  const leftWall = new THREE.Mesh(new THREE.BoxGeometry(0.18, 2.1, 4.4), wallMat);
  leftWall.position.set(-2.55, 1.22, 0);
  const rightWall = new THREE.Mesh(new THREE.BoxGeometry(0.18, 2.1, 4.4), wallMat);
  rightWall.position.set(2.55, 1.22, 0);

  // Cutaway colorful pastel gable trim at back so front stays open
  const roofTrim = new THREE.Mesh(new THREE.BoxGeometry(5.7, 0.35, 1.25), buildPastelMat(deptLayout.color, 0.65));
  roofTrim.position.set(0, 2.65, -1.75);
  group.add(backWall, leftWall, rightWall, roofTrim);

  // Interior work desk + monitor
  const desk = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.12, 1.0), buildPastelMat(VILLAGE_PALETTE.woodPath, 0.7));
  desk.position.set(0, 0.84, -1.1);
  const legL = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.7, 0.8), buildPastelMat(VILLAGE_PALETTE.woodDark));
  legL.position.set(-1.1, 0.45, -1.1);
  const legR = legL.clone();
  legR.position.x = 1.1;
  const monitor = new THREE.Mesh(new THREE.BoxGeometry(0.75, 0.45, 0.08), buildPastelMat('#CBE4F9', 0.4));
  monitor.position.set(0, 1.12, -1.25);
  group.add(desk, legL, legR, monitor);

  // Mini tree beside cottage entrance
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.16, 0.65, 8), buildPastelMat('#C9AD86'));
  trunk.position.set(2.9, 0.35, 1.8);
  const crown = new THREE.Mesh(new THREE.SphereGeometry(0.55, 10, 10), buildPastelMat('#B7E4C7', 0.85));
  crown.position.set(2.9, 0.95, 1.8);
  group.add(trunk, crown);

  group.traverse((child) => {
    if (child.isMesh) {
      child.castShadow = true;
      child.receiveShadow = true;
      child.userData = { pickType: 'department', departmentId: deptLayout.department_id, deptLayout };
    }
  });

  const sign = makePlaqueSprite(deptLayout.department_id.toUpperCase(), deptLayout.color, '#FFF9F0');
  if (sign) {
    sign.position.set(0, 3.25, -1.4);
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
    this.clock = new THREE.Clock();
    this.raycaster = new THREE.Raycaster();
    this.pointerDownPos = null;
    this.camTween = null;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(VILLAGE_PALETTE.creamBg);
    this.scene.fog = new THREE.Fog(VILLAGE_PALETTE.creamBg, 46, 95);

    this.deptGroup = new THREE.Group();
    this.foliageGroup = new THREE.Group();
    this.agentsGroup = new THREE.Group();
    this.objectsGroup = new THREE.Group();
    this.mcObjectMap = new Map();
    this.agentEntries = new Map();
    this.gltfCache = new Map();
    this.deptSignature = '';
    this.hoveredKey = null;

    this._initRendererAndScene();
  }

  _initRendererAndScene() {
    const width = Math.max(320, this.containerEl.clientWidth || 800);
    const height = Math.max(280, this.containerEl.clientHeight || 520);

    try {
      this.renderer = new THREE.WebGLRenderer({ antialias: this.gpuMode !== 'eco', powerPreference: 'high-performance' });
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
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this._applyGpuSettings();

    this.containerEl.innerHTML = '';
    this.containerEl.appendChild(this.renderer.domElement);

    this.camera = new THREE.PerspectiveCamera(42, width / height, 0.5, 160);
    this.camera.position.set(...CAMERA_PRESETS.overview.pos);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.minDistance = 8;
    this.controls.maxDistance = 54;
    this.controls.minPolarAngle = 0.25;
    this.controls.maxPolarAngle = Math.PI / 2 - 0.12;
    this.controls.target.set(...CAMERA_PRESETS.overview.target);
    this.controls.update();

    this._buildLighting();
    this._buildStaticVillageGround();
    this._buildMcObjects();

    this.scene.add(this.foliageGroup);
    this.scene.add(this.deptGroup);
    this.scene.add(this.objectsGroup);
    this.scene.add(this.agentsGroup);

    this._bindEvents();
    this._animate();
  }

  _buildLighting() {
    const hemi = new THREE.HemisphereLight('#FFFDF7', '#E2D4C0', 1.15);
    this.scene.add(hemi);

    this.sunLight = new THREE.DirectionalLight('#FFF6E5', 1.25);
    this.sunLight.position.set(18, 28, 20);
    this.sunLight.castShadow = true;
    this.sunLight.shadow.mapSize.set(1024, 1024);
    this.sunLight.shadow.camera.near = 4;
    this.sunLight.shadow.camera.far = 75;
    const d = 28;
    this.sunLight.shadow.camera.left = -d;
    this.sunLight.shadow.camera.right = d;
    this.sunLight.shadow.camera.top = d;
    this.sunLight.shadow.camera.bottom = -d;
    this.scene.add(this.sunLight);
  }

  _buildStaticVillageGround() {
    // Large soft meadow base
    const meadow = new THREE.Mesh(
      new THREE.CylinderGeometry(30, 31, 0.8, 48),
      buildPastelMat(VILLAGE_PALETTE.meadow, 0.92)
    );
    meadow.position.y = -0.45;
    meadow.receiveShadow = true;
    this.scene.add(meadow);

    // Central Plaza stone/cream platform
    const plaza = new THREE.Mesh(
      new THREE.CylinderGeometry(10.6, 10.9, 0.14, 36),
      buildPastelMat(VILLAGE_PALETTE.plazaTile, 0.86)
    );
    plaza.position.y = 0.02;
    plaza.receiveShadow = true;
    this.scene.add(plaza);

    // Glass Meeting Gazebo roof ring
    const gazeboRoof = new THREE.Mesh(
      new THREE.CylinderGeometry(2.6, 3.0, 0.25, 16),
      buildPastelMat('#DCD0F5', 0.6)
    );
    gazeboRoof.position.set(-4.5, 2.75, 3.8);
    this.scene.add(gazeboRoof);
    for (let i = 0; i < 4; i += 1) {
      const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 2.65, 8), buildPastelMat('#FFF9F0'));
      col.position.set(-4.5 + Math.cos(a) * 2.2, 1.35, 3.8 + Math.sin(a) * 2.2);
      this.scene.add(col);
    }

    // Perimeter low-poly village trees (can be hidden in Eco mode)
    for (let i = 0; i < 16; i += 1) {
      const a = (i / 16) * Math.PI * 2;
      const r = 25.5 + (i % 2) * 1.8;
      const tree = new THREE.Group();
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.22, 1.0, 8), buildPastelMat('#C9AD86'));
      trunk.position.y = 0.5;
      const crown = new THREE.Mesh(
        new THREE.DodecahedronGeometry(0.95, 0),
        buildPastelMat(i % 2 === 0 ? '#B7E4C7' : '#CDE7F7', 0.85)
      );
      crown.position.y = 1.45;
      tree.add(trunk, crown);
      tree.position.set(Math.cos(a) * r, 0, Math.sin(a) * r);
      this.foliageGroup.add(tree);
    }
  }

  _buildMcObjects() {
    for (const spec of VILLAGE_MC_OBJECTS) {
      const item = buildMcObjectGroup(spec);
      this.mcObjectMap.set(spec.componentId, item);
      this.objectsGroup.add(item.group);
    }
  }

  setGpuMode(mode) {
    this.gpuMode = mode;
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
      this.clock.getDelta();
      this._animate();
    }
  }

  _applyGpuSettings() {
    if (!this.renderer) return;
    const isEco = this.gpuMode === 'eco';
    this.renderer.setPixelRatio(isEco ? 1 : Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.shadowMap.enabled = !isEco;
    if (this.sunLight) {
      this.sunLight.castShadow = !isEco;
    }
    this.foliageGroup.visible = !isEco;
  }

  focusCamera(presetName, customPos = null, customTarget = null) {
    const preset = customPos && customTarget ? { pos: customPos, target: customTarget } : CAMERA_PRESETS[presetName];
    if (!preset || !this.camera || !this.controls) return;
    this.camTween = {
      startPos: this.camera.position.clone(),
      endPos: new THREE.Vector3(...preset.pos),
      startTarget: this.controls.target.clone(),
      endTarget: new THREE.Vector3(...preset.target),
      progress: 0,
    };
  }

  syncWorldState(worldState) {
    if (!this.renderer || this.disposed) return;

    // 1. Sync dynamic Department Cottages & walkways when layout changes
    const deptSig = (worldState.departmentLayouts || []).map((d) => d.department_id).join('|');
    if (deptSig !== this.deptSignature) {
      this.deptSignature = deptSig;
      this._clearGroup(this.deptGroup);
      for (const layout of worldState.departmentLayouts || []) {
        const walkway = new THREE.Mesh(
          new THREE.BoxGeometry(1.5, 0.06, layout.walkwayLength),
          buildPastelMat(VILLAGE_PALETTE.woodPath, 0.85)
        );
        walkway.position.set(...layout.walkwayMidpoint);
        walkway.rotation.y = layout.facingYaw;
        walkway.receiveShadow = true;
        this.deptGroup.add(walkway);
        this.deptGroup.add(buildDepartmentCottage(layout));
      }
    }

    // 2. Sync real beacons on 18 mc.* objects
    const inboxItem = this.mcObjectMap.get('mc.action_inbox');
    if (inboxItem) {
      inboxItem.beacon.visible = worldState.pendingInboxCount > 0;
    }
    const notifItem = this.mcObjectMap.get('mc.notifications');
    if (notifItem) {
      notifItem.beacon.visible = worldState.unreadNotificationCount > 0;
    }
    const monitorItem = this.mcObjectMap.get('mc.operations_monitor');
    if (monitorItem) {
      monitorItem.screenMat.emissiveIntensity = worldState.activeTasksCount > 0 ? 0.55 : 0.2;
    }
    const meetItem = this.mcObjectMap.get('mc.meeting_room');
    if (meetItem) {
      meetItem.beacon.visible = (worldState.activeMeetings || []).length > 0;
      meetItem.beacon.material.color.set('#8B5CF6');
      meetItem.beacon.material.emissive.set('#8B5CF6');
    }

    // 3. Sync real Agent avatars + Kenney GLB clips
    const incomingIds = new Set(Object.keys(worldState.agentStates || {}));
    for (const [aid, existing] of this.agentEntries.entries()) {
      if (!incomingIds.has(aid)) {
        this.agentsGroup.remove(existing.group);
        existing.mixer?.stopAllAction();
        this.agentEntries.delete(aid);
      }
    }

    for (const [aid, st] of Object.entries(worldState.agentStates || {})) {
      let entry = this.agentEntries.get(aid);
      if (!entry) {
        entry = this._createAgentEntry(st);
        this.agentEntries.set(aid, entry);
        this.agentsGroup.add(entry.group);
        this._loadKenneyModelForEntry(entry, st.visual.modelUrl, st.animationClip);
      }
      entry.stateData = st;
      entry.targetPos.set(st.anchor[0], st.anchor[1], st.anchor[2]);
      entry.targetYaw = st.yaw;
      entry.ringMat.color.set(
        st.villageState === 'RUNNING'
          ? VILLAGE_PALETTE.runningGreen
          : st.villageState === 'BLOCKED'
          ? VILLAGE_PALETTE.alertOrange
          : st.villageState === 'IN_MEETING'
          ? '#8B5CF6'
          : st.visual.badgeColor
      );
      entry.beacon.visible = st.villageState === 'BLOCKED' || st.villageState === 'RUNNING';
      entry.beacon.material.color.set(
        st.villageState === 'BLOCKED' ? VILLAGE_PALETTE.alertOrange : VILLAGE_PALETTE.runningGreen
      );
      entry.beacon.material.emissive.set(
        st.villageState === 'BLOCKED' ? VILLAGE_PALETTE.alertOrange : VILLAGE_PALETTE.runningGreen
      );
      if (entry.group.position.distanceTo(entry.targetPos) <= 0.12) {
        this._playEntryClip(entry, st.animationClip);
      }
    }
  }

  _createAgentEntry(st) {
    const group = new THREE.Group();
    group.position.set(st.anchor[0], st.anchor[1], st.anchor[2]);
    group.rotation.y = st.yaw;

    const ringMat = buildPastelMat(st.visual.badgeColor, 0.5);
    const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.56, 0.62, 0.08, 18), ringMat);
    ring.position.y = 0.04;
    group.add(ring);

    const avatarHolder = new THREE.Group();
    avatarHolder.add(buildProceduralChibi(st.visual.accentColor));
    group.add(avatarHolder);

    const plaque = makePlaqueSprite(st.agent.name || st.agent.agent_id, '#FFF9F0', st.visual.badgeColor);
    if (plaque) {
      plaque.position.y = 2.15;
      group.add(plaque);
    }

    const beacon = makeAlertBeacon();
    beacon.position.y = 2.65;
    group.add(beacon);

    const hitbox = new THREE.Mesh(
      new THREE.CylinderGeometry(0.65, 0.65, 2.2, 10),
      new THREE.MeshBasicMaterial({ visible: false })
    );
    hitbox.position.y = 1.1;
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
      targetPos: new THREE.Vector3(st.anchor[0], st.anchor[1], st.anchor[2]),
      targetYaw: st.yaw,
      mixer: null,
      actions: new Map(),
      currentClip: '',
      stateData: st,
    };
  }

  _loadKenneyModelForEntry(entry, modelUrl, initialClip) {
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
        cloned.scale.setScalar(1.35);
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
      })
      .catch(() => {
        // Keep clean procedural chibi placeholder if GLB fails to decode offline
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
        this.onSelectObject?.(hit.spec);
      } else if (hit.pickType === 'department') {
        this.onSelectDepartment?.(hit.deptLayout);
      } else if (hit.pickType === 'agent') {
        const st = this.agentEntries.get(hit.agentId)?.stateData;
        if (st) this.onSelectAgent?.(st);
      }
    };
    this._onResize = () => {
      if (!this.renderer || !this.camera || !this.containerEl) return;
      const w = Math.max(320, this.containerEl.clientWidth || 800);
      const h = Math.max(280, this.containerEl.clientHeight || 520);
      this.camera.aspect = w / h;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(w, h);
    };

    dom.addEventListener('pointerdown', this._onPointerDown);
    dom.addEventListener('pointermove', this._onPointerMove);
    dom.addEventListener('pointerup', this._onPointerUp);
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

  _animate = (now = 0) => {
    if (this.disposed || this.paused) return;
    this.rafId = requestAnimationFrame(this._animate);
    if (typeof document !== 'undefined' && document.hidden) return;
    const minInterval = this.gpuMode === 'eco' ? 66 : 32;
    if (now - this.lastRenderTime < minInterval) return;
    this.lastRenderTime = now;

    const delta = Math.min(0.1, this.clock.getDelta());

    if (this.camTween) {
      this.camTween.progress = Math.min(1, this.camTween.progress + delta * 2.4);
      const t = 1 - Math.pow(1 - this.camTween.progress, 3);
      this.camera.position.lerpVectors(this.camTween.startPos, this.camTween.endPos, t);
      this.controls.target.lerpVectors(this.camTween.startTarget, this.camTween.endTarget, t);
      if (this.camTween.progress >= 1) this.camTween = null;
    }

    for (const entry of this.agentEntries.values()) {
      entry.mixer?.update(delta);
      const dx = entry.targetPos.x - entry.group.position.x;
      const dz = entry.targetPos.z - entry.group.position.z;
      const horizDist = Math.hypot(dx, dz);
      const desiredYaw = Number.isFinite(entry.targetYaw) ? entry.targetYaw : 0;

      if (horizDist > 0.12) {
        const step = Math.min(horizDist, delta * 3.8);
        entry.group.position.x += (dx / horizDist) * step;
        entry.group.position.z += (dz / horizDist) * step;
        entry.group.position.y += (entry.targetPos.y - entry.group.position.y) * Math.min(1, delta * 8);
        const moveYaw = Math.atan2(dx, dz);
        const diff = Math.atan2(Math.sin(moveYaw - entry.group.rotation.y), Math.cos(moveYaw - entry.group.rotation.y));
        entry.group.rotation.y += diff * Math.min(1, delta * 10);
        this._playEntryClip(entry, 'walk');
      } else {
        entry.group.position.copy(entry.targetPos);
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

    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  };

  _clearGroup(group) {
    while (group.children.length > 0) {
      const child = group.children.pop();
      group.remove(child);
      child.traverse?.((node) => {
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
    if (this.renderer?.domElement) {
      const dom = this.renderer.domElement;
      dom.removeEventListener('webglcontextlost', this._onContextLost);
      dom.removeEventListener('pointerdown', this._onPointerDown);
      dom.removeEventListener('pointermove', this._onPointerMove);
      dom.removeEventListener('pointerup', this._onPointerUp);
    }
    window.removeEventListener('resize', this._onResize);
    this.controls?.dispose();
    this._clearGroup(this.scene);
    this.renderer?.dispose();
  }
}

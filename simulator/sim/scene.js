// Three.js rendering of the tabletop prototype.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { L, CAR } from './world.js';
import { drawLCD } from './lcd.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const yawTo = (dx, dz) => Math.atan2(dx, dz);           // rotation.y so that local +z faces (dx,dz)

// ---------- procedural textures ----------
function canvasTex(w, h, draw, { repeat = null, aniso = 8 } = {}) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = aniso;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
  return t;
}
function speckle(ctx, w, h, n, colors, size = 2, alpha = 0.25) {
  let seed = 12345;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  ctx.globalAlpha = alpha;
  for (let i = 0; i < n; i++) {
    ctx.fillStyle = colors[i % colors.length];
    ctx.fillRect(rnd() * w, rnd() * h, size * (0.5 + rnd()), size * (0.5 + rnd()));
  }
  ctx.globalAlpha = 1;
}

function boardTexture() {
  const S = 4096, k = S / 80;                    // board spans x 0..80, z -24..56
  const X = (x) => x * k, Z = (z) => (z + 24) * k;
  return canvasTex(S, S, (ctx) => {
    // felt / grass
    ctx.fillStyle = '#5c9a47'; ctx.fillRect(0, 0, S, S);
    speckle(ctx, S, S, 160000, ['#4f8a3d', '#6aab52', '#3f7a33', '#7cba60'], 3, 0.35);
    // asphalt
    const asphalt = (x0, z0, x1, z1, r = 0) => {
      ctx.fillStyle = '#3b3f45';
      ctx.beginPath(); ctx.roundRect(X(x0), Z(z0), X(x1) - X(x0), Z(z1) - Z(z0), r * k); ctx.fill();
    };
    asphalt(7, -24, 17, 33, 0);
    asphalt(7, 23, 73, 33, 2.5);
    asphalt(63, -24, 73, 33, 0);
    for (const cx of L.spotX) asphalt(cx - 5.5, 33, cx + 5.5, 50.5, 0.6);
    asphalt(24.5, 33, 59.5, 34.5, 0);
    // asphalt grain (only on road pixels)
    let seed = 99; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < 90000; i++) {
      const x = rnd() * 80, z = rnd() * 80 - 24;
      const onRoad = (x > 7 && x < 17 && z < 33) || (x > 63 && x < 73 && z < 33) || (z > 23 && z < 33 && x > 7 && x < 73) ||
        (z > 33 && z < 50.5 && L.spotX.some((c) => Math.abs(x - c) < 5.5));
      if (!onRoad) continue;
      ctx.fillStyle = rnd() > 0.5 ? 'rgba(255,255,255,0.07)' : 'rgba(0,0,0,0.12)';
      ctx.fillRect(X(x), Z(z), 2 + rnd() * 3, 2 + rnd() * 3);
    }
    // kerb lines
    ctx.strokeStyle = 'rgba(235,235,225,0.85)'; ctx.lineWidth = 0.18 * k;
    const line = (pts) => { ctx.beginPath(); pts.forEach(([x, z], i) => (i ? ctx.lineTo(X(x), Z(z)) : ctx.moveTo(X(x), Z(z)))); ctx.stroke(); };
    line([[7.4, -24], [7.4, 32.6], [24.5, 32.6]]);
    line([[59.5, 32.6], [72.6, 32.6], [72.6, -24]]);
    line([[16.6, -24], [16.6, 23.4], [63.4, 23.4], [63.4, -24]]);
    // spot separators + back line
    ctx.lineWidth = 0.35 * k;
    for (const x of [24.5, 36, 48, 59.5]) line([[x, 33], [x, 50.5]]);
    line([[24.5, 50.3], [59.5, 50.3]]);
    // dashed centre line
    ctx.setLineDash([2.2 * k, 1.6 * k]); ctx.lineWidth = 0.22 * k; ctx.strokeStyle = 'rgba(245,245,235,0.8)';
    line([[21, 28], [59, 28]]);
    line([[L.entryX, -22], [L.entryX, 6]]);
    line([[L.exitX, 6], [L.exitX, -22]]);
    ctx.setLineDash([]);
    // stop lines before barriers
    ctx.lineWidth = 0.45 * k; ctx.strokeStyle = 'rgba(250,250,250,0.9)';
    line([[7.4, 14.2], [16.6, 14.2]]);
    // spot labels
    ctx.fillStyle = 'rgba(250,250,250,0.92)'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.font = `bold ${4.2 * k}px "Segoe UI", Arial`;
    L.spotX.forEach((cx, i) => ctx.fillText('P' + (i + 1), X(cx), Z(42)));
    // direction arrows + words
    const arrow = (x, z, dir) => {
      ctx.save(); ctx.translate(X(x), Z(z)); ctx.rotate(dir === 'down' ? 0 : Math.PI);
      ctx.beginPath(); ctx.moveTo(0, 2.2 * k); ctx.lineTo(-1.4 * k, 0); ctx.lineTo(-0.5 * k, 0); ctx.lineTo(-0.5 * k, -2 * k);
      ctx.lineTo(0.5 * k, -2 * k); ctx.lineTo(0.5 * k, 0); ctx.lineTo(1.4 * k, 0); ctx.closePath(); ctx.fill(); ctx.restore();
    };
    arrow(L.entryX, -4, 'down'); arrow(L.exitX, 0, 'up');
    ctx.font = `bold ${1.9 * k}px "Segoe UI", Arial`;
    ctx.fillText('ENTRÉE', X(L.entryX), Z(-13));
    ctx.fillText('SORTIE', X(L.exitX), Z(-9));
    // island title
    ctx.fillStyle = 'rgba(255,255,255,0.85)';
    ctx.font = `600 ${2.3 * k}px "Segoe UI", Arial`;
    ctx.fillText('SMART PARKING', X(40), Z(18.6));
    ctx.font = `${1.2 * k}px "Segoe UI", Arial`;
    ctx.fillText('ESP32 · LCD 1602 · plate recognition · 3 spots', X(40), Z(20.8));
  }, { aniso: 16 });
}

function woodTexture() {
  return canvasTex(1024, 1024, (ctx, w, h) => {
    ctx.fillStyle = '#4a3122'; ctx.fillRect(0, 0, w, h);
    for (let i = 0; i < 260; i++) {
      const y = (i / 260) * h + Math.sin(i * 1.7) * 6;
      ctx.strokeStyle = `rgba(${i % 3 ? 30 : 90},${i % 3 ? 18 : 60},${i % 3 ? 10 : 40},${0.18 + (i % 5) * 0.04})`;
      ctx.lineWidth = 1 + (i % 4);
      ctx.beginPath(); ctx.moveTo(0, y);
      for (let x = 0; x <= w; x += 32) ctx.lineTo(x, y + Math.sin(x * 0.01 + i) * 5 + Math.sin(x * 0.033 + i * 0.3) * 2);
      ctx.stroke();
    }
  }, { repeat: [3, 3] });
}

function stripeTexture() {
  return canvasTex(256, 32, (ctx, w, h) => {
    for (let i = 0; i < 8; i++) { ctx.fillStyle = i % 2 ? '#f4f4f4' : '#d0141f'; ctx.fillRect((i * w) / 8, 0, w / 8, h); }
  });
}

function plateTexture(text) {
  return canvasTex(512, 150, (ctx, w, h) => {
    ctx.fillStyle = '#f7f7f2'; ctx.beginPath(); ctx.roundRect(0, 0, w, h, 16); ctx.fill();
    ctx.strokeStyle = '#111'; ctx.lineWidth = 8; ctx.beginPath(); ctx.roundRect(6, 6, w - 12, h - 12, 12); ctx.stroke();
    ctx.fillStyle = '#111'; ctx.font = 'bold 104px "Arial Narrow", "Segoe UI", Arial';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(text, w / 2, h / 2 + 5);
  });
}

function glowTexture() {
  return canvasTex(128, 128, (ctx, w, h) => {
    const g = ctx.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(0.25, 'rgba(255,255,255,0.45)'); g.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  });
}

// ---------- materials ----------
const M = {
  pcbBlue: new THREE.MeshStandardMaterial({ color: '#1d4f9e', roughness: 0.55, metalness: 0.1 }),
  pcbGreen: new THREE.MeshStandardMaterial({ color: '#1f6b3a', roughness: 0.55 }),
  pcbBlack: new THREE.MeshStandardMaterial({ color: '#16181b', roughness: 0.5 }),
  silver: new THREE.MeshStandardMaterial({ color: '#c9ccd1', roughness: 0.28, metalness: 0.9 }),
  meshDark: new THREE.MeshStandardMaterial({ color: '#2a2b2e', roughness: 0.9 }),
  plasticDark: new THREE.MeshStandardMaterial({ color: '#2b2d31', roughness: 0.45 }),
  plasticWhite: new THREE.MeshStandardMaterial({ color: '#eceae4', roughness: 0.5 }),
  servoBlue: new THREE.MeshStandardMaterial({ color: '#2f6fd6', roughness: 0.35, transparent: true, opacity: 0.92 }),
  post: new THREE.MeshStandardMaterial({ color: '#d9c7a3', roughness: 0.8 }),
  mdf: new THREE.MeshStandardMaterial({ color: '#b89068', roughness: 0.9 }),
  glass: new THREE.MeshPhysicalMaterial({ color: '#101a24', roughness: 0.08, metalness: 0.2, clearcoat: 1 }),
  tyre: new THREE.MeshStandardMaterial({ color: '#141414', roughness: 0.85 }),
  rim: new THREE.MeshStandardMaterial({ color: '#b8bcc2', roughness: 0.3, metalness: 0.8 }),
  header: new THREE.MeshStandardMaterial({ color: '#111', roughness: 0.6 }),
  gold: new THREE.MeshStandardMaterial({ color: '#d4a640', roughness: 0.3, metalness: 0.9 }),
};

// ---------- components ----------
function makeHCSR04() {
  const g = new THREE.Group();
  const pcb = new THREE.Mesh(new THREE.BoxGeometry(4.5, 2.0, 0.16), M.pcbBlue); g.add(pcb);
  for (const x of [-1.3, 1.3]) {
    const can = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 0.8, 1.2, 28), M.silver);
    can.rotation.x = Math.PI / 2; can.position.set(x, 0, 0.68); g.add(can);
    const mesh = new THREE.Mesh(new THREE.CircleGeometry(0.66, 28), M.meshDark);
    mesh.position.set(x, 0, 1.285); g.add(mesh);
  }
  const xtal = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.35, 0.3), M.silver); xtal.position.set(0, 0.62, 0.2); g.add(xtal);
  const pins = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.5, 0.25), M.header); pins.position.set(0, -1.0, -0.15); g.add(pins);
  return g;
}
function makeFC51() {
  const g = new THREE.Group();
  g.add(new THREE.Mesh(new THREE.BoxGeometry(3.1, 1.45, 0.12), M.pcbBlue));
  const pot = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.7, 0.5), new THREE.MeshStandardMaterial({ color: '#2457c9' }));
  pot.position.set(0.3, 0, 0.3); g.add(pot);
  const ledMatA = new THREE.MeshPhysicalMaterial({ color: '#dfe8ff', roughness: 0.1, transmission: 0.3 });
  const e = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.9, 16), ledMatA); e.rotation.x = Math.PI / 2; e.position.set(-1.25, 0.35, 0.45); g.add(e);
  const r = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.9, 16), M.plasticDark); r.rotation.x = Math.PI / 2; r.position.set(-1.25, -0.35, 0.45); g.add(r);
  const ind = new THREE.Mesh(new THREE.BoxGeometry(0.25, 0.15, 0.1), new THREE.MeshStandardMaterial({ color: '#30ff40', emissive: '#30ff40', emissiveIntensity: 0 }));
  ind.position.set(0.9, 0.5, 0.11); g.add(ind); g.userData.indicator = ind;
  return g;
}
function makeSharp() {
  const g = new THREE.Group();
  g.add(new THREE.Mesh(new THREE.BoxGeometry(4.0, 1.35, 1.3), M.plasticDark));
  for (const x of [-0.85, 0.85]) {
    const lens = new THREE.Mesh(new THREE.SphereGeometry(0.48, 20, 12, 0, Math.PI * 2, 0, Math.PI / 2), M.glass);
    lens.rotation.x = Math.PI / 2; lens.position.set(x, 0, 0.65); g.add(lens);
  }
  for (const x of [-2.4, 2.4]) { const tab = new THREE.Mesh(new THREE.BoxGeometry(0.9, 1.2, 0.15), M.plasticDark); tab.position.set(x, 0, -0.55); g.add(tab); }
  return g;
}
function stand(h, w = 0.6) {
  const g = new THREE.Group();
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), M.post); m.position.y = h / 2; m.castShadow = true; g.add(m); return g;
}

class Led {
  constructor(scene, glowTex, x, z, color, { rgb = false, y = 0 } = {}) {
    this.group = new THREE.Group(); this.group.position.set(x, y, z);
    this.mat = new THREE.MeshStandardMaterial({ color: rgb ? '#e9eef2' : '#f3f6f8', roughness: 0.25, transparent: true, opacity: 0.95, emissive: new THREE.Color(color), emissiveIntensity: 0 });
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.27, 0.3, 0.5, 18), this.mat); body.position.y = 0.25 + 0.35;
    const dome = new THREE.Mesh(new THREE.SphereGeometry(0.27, 18, 10, 0, Math.PI * 2, 0, Math.PI / 2), this.mat); dome.position.y = 0.5 + 0.35;
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.33, 0.33, 0.08, 18), this.mat); rim.position.y = 0.39;
    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.35, 18), M.pcbBlack); base.position.y = 0.175;
    this.group.add(body, dome, rim, base);
    this.glow = new THREE.Mesh(new THREE.PlaneGeometry(4, 4), new THREE.MeshBasicMaterial({ map: glowTex, color, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
    this.glow.rotation.x = -Math.PI / 2; this.glow.position.set(x, 0.03, z);
    this.halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
    this.halo.scale.set(1.5, 1.5, 1); this.halo.position.set(x, 0.85, z);
    scene.add(this.group, this.glow, this.halo);
    this.color = new THREE.Color(color);
  }
  set(on, color) {
    if (color) { this.color.set(color); this.mat.emissive.copy(this.color); this.glow.material.color.copy(this.color); this.halo.material.color.copy(this.color); }
    this.mat.emissiveIntensity = on ? 9 : 0;
    this.glow.material.opacity = on ? 0.42 : 0;
    this.halo.material.opacity = on ? 0.32 : 0;
  }
}

class Barrier {
  constructor(scene, { postX, z, x0, x1 }, stripes) {
    const dir = (x0 + x1) / 2 < postX ? -1 : 1;
    this.dir = dir;
    const H = 0.55;                                   // wooden block under the servo
    const root = new THREE.Group(); root.position.set(postX, 0, z - 1.05); scene.add(root);
    const p = new THREE.Mesh(new THREE.BoxGeometry(2.6, H, 1.6), M.post); p.position.set(-dir * 0.4, H / 2, 0); p.castShadow = true; root.add(p);
    const servo = new THREE.Mesh(new THREE.BoxGeometry(2.3, 2.25, 1.25), M.servoBlue); servo.position.set(-dir * 0.4, H + 1.12, 0); servo.castShadow = true; root.add(servo);
    const tabs = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.25, 1.25), M.servoBlue); tabs.position.set(-dir * 0.4, H + 1.6, 0); root.add(tabs);
    this.pivot = new THREE.Group(); this.pivot.position.set(dir * 0.35, H + 1.6, 0.75); root.add(this.pivot);
    const horn = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 0.3, 20), M.plasticWhite); horn.rotation.x = Math.PI / 2; this.pivot.add(horn);
    const len = Math.abs(x1 - x0) + 0.4;
    const arm = new THREE.Mesh(new THREE.BoxGeometry(len, 0.55, 0.3), new THREE.MeshStandardMaterial({ map: stripes, roughness: 0.45 }));
    arm.position.set(dir * len / 2, 0, 0.3); arm.castShadow = true; this.pivot.add(arm);
    const tip = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.9, 0.3), M.plasticDark); tip.position.set(dir * (len - 0.1), -0.2, 0.3); this.pivot.add(tip);
    // little wooden rest at the far side
    const rest = new THREE.Mesh(new THREE.BoxGeometry(0.7, H + 1.35, 0.7), M.post);
    rest.position.set(dir > 0 ? x1 + 0.35 : x0 - 0.35, (H + 1.35) / 2, z - 0.3); rest.castShadow = true; scene.add(rest);
  }
  set(angleDeg) { this.pivot.rotation.z = this.dir * THREE.MathUtils.degToRad(angleDeg); }
}

function makeCarMesh(color, plate) {
  const g = new THREE.Group();
  const paint = new THREE.MeshPhysicalMaterial({ color, metalness: 0.35, roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.08 });
  const body = new THREE.Mesh(new RoundedBoxGeometry(CAR.len, 1.55, CAR.wid, 4, 0.55), paint); body.position.y = 1.32; body.castShadow = true; body.receiveShadow = true;
  const cabin = new THREE.Mesh(new RoundedBoxGeometry(4.3, 1.45, 3.7, 4, 0.55), M.glass); cabin.position.set(-0.35, 2.5, 0); cabin.castShadow = true;
  const roof = new THREE.Mesh(new RoundedBoxGeometry(3.4, 0.28, 3.55, 3, 0.12), paint); roof.position.set(-0.45, 3.22, 0); roof.castShadow = true;
  const pillar = new THREE.Mesh(new THREE.BoxGeometry(0.35, 1.3, 3.72), paint); pillar.position.set(-0.4, 2.5, 0);
  g.add(body, cabin, roof, pillar);
  const wheels = [], steer = [];
  for (const [x, z] of [[2.5, 1.95], [2.5, -1.95], [-2.5, 1.95], [-2.5, -1.95]]) {
    const holder = new THREE.Group(); holder.position.set(x, 0.75, z);
    const w = new THREE.Group();
    const tyre = new THREE.Mesh(new THREE.CylinderGeometry(0.75, 0.75, 0.6, 24), M.tyre); tyre.rotation.x = Math.PI / 2; tyre.castShadow = true;
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 0.62, 14), M.rim); rim.rotation.x = Math.PI / 2;
    w.add(tyre, rim); holder.add(w); g.add(holder);
    wheels.push(w); if (x > 0) steer.push(holder);
  }
  const head = new THREE.MeshStandardMaterial({ color: '#fffbe8', emissive: '#fff3c4', emissiveIntensity: 2.6 });
  const tail = new THREE.MeshStandardMaterial({ color: '#7a0000', emissive: '#ff1a1a', emissiveIntensity: 0.6 });
  const rev = new THREE.MeshStandardMaterial({ color: '#dddddd', emissive: '#ffffff', emissiveIntensity: 0 });
  for (const z of [1.45, -1.45]) {
    const h = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.38, 0.85), head); h.position.set(4.0, 1.55, z); g.add(h);
    const t = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.34, 0.8), tail); t.position.set(-4.0, 1.6, z); g.add(t);
    const r = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.2, 0.35), rev); r.position.set(-4.0, 1.25, z * 0.72); g.add(r);
  }
  const pmat = new THREE.MeshStandardMaterial({ map: plateTexture(plate), roughness: 0.4 });
  const pf = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 0.76), pmat); pf.position.set(4.06, 1.05, 0); pf.rotation.y = Math.PI / 2; g.add(pf);
  const pr = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 0.76), pmat); pr.position.set(-4.06, 1.05, 0); pr.rotation.y = -Math.PI / 2; g.add(pr);
  g.userData = { wheels, steer, tail, rev, plateFront: pf };
  return g;
}

function tube(scene, pts, color, r = 0.09) {
  const curve = new THREE.CatmullRomCurve3(pts.map(([x, y, z]) => V(x, y, z)));
  const m = new THREE.Mesh(new THREE.TubeGeometry(curve, 64, r, 8, false), new THREE.MeshStandardMaterial({ color, roughness: 0.5 }));
  m.castShadow = true; scene.add(m); return m;
}

// ---------- camera director ----------
const SHOTS = {
  overview: { pos: [40, 66, 104], target: [40, 0, 17], push: 0.06 },
  entry: { pos: [37, 27, -14], target: [14, 1.2, 13], push: 0.1 },
  approach: { pos: [34, 26, -24], target: [12, 1, 2], push: 0.06 },
  spots: { pos: [41, 30, 88], target: [41, 1, 37], push: 0.07 },
  exit: { pos: [48, 19, 38], target: [67, 2, 12], push: 0.07 },
};

export class Scene3D {
  constructor(canvas, { width, height, panelWidth = 0 }) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(1);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.0;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.panelWidth = panelWidth;

    const scene = this.scene = new THREE.Scene();
    scene.background = new THREE.Color('#1a1d22');
    scene.fog = new THREE.Fog('#1a1d22', 260, 520);
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

    // lights
    scene.add(new THREE.HemisphereLight('#f3f6ff', '#3a2c20', 0.55));
    const sun = new THREE.DirectionalLight('#fff6e8', 2.0);
    sun.position.set(-30, 110, 60); sun.target.position.set(40, 0, 16);
    sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
    Object.assign(sun.shadow.camera, { left: -62, right: 62, top: 62, bottom: -62, near: 10, far: 260 });
    sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02; sun.shadow.radius = 4;
    scene.add(sun, sun.target);
    const fill = new THREE.DirectionalLight('#cfe0ff', 0.45); fill.position.set(120, 60, -40); scene.add(fill);

    // table + board
    const table = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), new THREE.MeshStandardMaterial({ map: woodTexture(), roughness: 0.6 }));
    table.rotation.x = -Math.PI / 2; table.position.y = -1.25; table.receiveShadow = true; scene.add(table);
    const top = new THREE.MeshStandardMaterial({ map: boardTexture(), roughness: 0.92 });
    const board = new THREE.Mesh(new THREE.BoxGeometry(80, 1.2, 80), [M.mdf, M.mdf, top, M.mdf, M.mdf, M.mdf]);
    board.position.set(40, -0.6, 16); board.receiveShadow = true; board.castShadow = true; scene.add(board);

    const glowTex = glowTexture();
    // white guide LEDs + RGB spot LEDs
    this.white = {};
    for (const [name, [x, z]] of Object.entries(L.white)) this.white[name] = new Led(scene, glowTex, x, z, '#fff7e6');
    this.rgb = L.rgb.map(([x, z]) => new Led(scene, glowTex, x, z, '#2a6bff', { rgb: true }));

    // sensors
    const es = makeHCSR04(); es.position.set(L.entrySensor.x, 1.55, L.entrySensor.z); es.rotation.y = yawTo(...L.entrySensor.dir); scene.add(es);
    const esPost = stand(0.55, 1.2); esPost.position.set(L.entrySensor.x - 0.3, 0, L.entrySensor.z); scene.add(esPost);
    const xs = makeHCSR04(); xs.position.set(L.exitSensor.x, 1.55, L.exitSensor.z); xs.rotation.y = yawTo(...L.exitSensor.dir); scene.add(xs);
    const xsPost = stand(0.55, 1.2); xsPost.position.set(L.exitSensor.x + 0.3, 0, L.exitSensor.z); scene.add(xsPost);
    const s1 = makeHCSR04(); s1.position.set(L.spotSensor[0].x, 1.55, L.spotSensor[0].z); s1.rotation.y = Math.PI; scene.add(s1);
    const s2 = makeFC51(); s2.position.set(L.spotSensor[1].x, 1.2, L.spotSensor[1].z); s2.rotation.y = Math.PI; scene.add(s2); this.fc51 = s2;
    const s3 = makeSharp(); s3.position.set(L.spotSensor[2].x, 1.3, L.spotSensor[2].z + 0.3); s3.rotation.y = Math.PI; scene.add(s3);
    for (const s of [s1, s2, s3]) { s.traverse((o) => { if (o.isMesh) o.castShadow = true; }); }

    // barriers
    const stripes = stripeTexture();
    this.entryBarrier = new Barrier(scene, L.entryBarrier, stripes);
    this.exitBarrier = new Barrier(scene, L.exitBarrier, stripes);

    // LCD 1602 on a stand, facing the arriving car
    this.lcdCanvas = document.createElement('canvas'); this.lcdCanvas.width = 640; this.lcdCanvas.height = 150;
    this.lcdTex = new THREE.CanvasTexture(this.lcdCanvas); this.lcdTex.colorSpace = THREE.SRGBColorSpace; this.lcdTex.anisotropy = 8;
    const lcd = new THREE.Group(); lcd.position.set(L.lcd.x, 0, L.lcd.z); lcd.rotation.y = yawTo(12 - L.lcd.x, 0 - L.lcd.z);
    for (const x of [-3, 3]) { const p = stand(4.2, 0.5); p.position.x = x; p.position.z = -0.4; lcd.add(p); }
    const face = new THREE.Group(); face.position.set(0, 5.6, 0); face.rotation.x = -0.25; lcd.add(face);
    const pcb = new THREE.Mesh(new THREE.BoxGeometry(8.0, 3.6, 0.16), M.pcbGreen); pcb.castShadow = true; face.add(pcb);
    const bezel = new THREE.Mesh(new THREE.BoxGeometry(7.1, 2.45, 0.45), M.pcbBlack); bezel.position.z = 0.3; face.add(bezel);
    this.lcdMat = new THREE.MeshStandardMaterial({ map: this.lcdTex, emissiveMap: this.lcdTex, emissive: '#ffffff', emissiveIntensity: 0.55, roughness: 0.3 });
    const screen = new THREE.Mesh(new THREE.PlaneGeometry(6.5, 1.55), this.lcdMat); screen.position.z = 0.53; face.add(screen);
    const i2c = new THREE.Mesh(new THREE.BoxGeometry(4.2, 1.9, 0.4), M.pcbBlack); i2c.position.set(0, 0, -0.32); face.add(i2c);
    scene.add(lcd); this.lcdLines = null;

    // buzzer
    const bz = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 0.95, 24), M.plasticDark); bz.position.set(L.buzzer.x, 0.47, L.buzzer.z); bz.castShadow = true; scene.add(bz);
    const hole = new THREE.Mesh(new THREE.CircleGeometry(0.12, 12), new THREE.MeshBasicMaterial({ color: '#000' })); hole.rotation.x = -Math.PI / 2; hole.position.set(L.buzzer.x, 0.96, L.buzzer.z); scene.add(hole);
    this.buzzerRing = new THREE.Mesh(new THREE.RingGeometry(0.8, 0.95, 32), new THREE.MeshBasicMaterial({ color: '#ffd04a', transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false }));
    this.buzzerRing.rotation.x = -Math.PI / 2; this.buzzerRing.position.set(L.buzzer.x, 1.0, L.buzzer.z); scene.add(this.buzzerRing);

    // iPhone on a mini tripod, looking at the front plate of the waiting car
    const phone = new THREE.Group(); phone.position.set(L.phone.x, 0, L.phone.z);
    const look = V(L.entryX, 1.3, 13.2);
    for (let i = 0; i < 3; i++) {
      const a = (i / 3) * Math.PI * 2;
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.12, 5.2, 8), M.plasticDark);
      leg.position.set(Math.cos(a) * 1.1, 2.4, Math.sin(a) * 1.1); leg.rotation.z = Math.cos(a) * 0.35; leg.rotation.x = -Math.sin(a) * 0.35; phone.add(leg);
    }
    const head = new THREE.Group(); head.position.y = 5.2; phone.add(head);
    const body = new THREE.Mesh(new RoundedBoxGeometry(14.7, 7.15, 0.8, 4, 0.9), new THREE.MeshPhysicalMaterial({ color: '#2c2f35', metalness: 0.6, roughness: 0.25, clearcoat: 1 }));
    head.add(body);
    const bump = new THREE.Mesh(new RoundedBoxGeometry(3.6, 3.6, 0.35, 3, 0.6), new THREE.MeshPhysicalMaterial({ color: '#3a3d44', metalness: 0.5, roughness: 0.2 }));
    bump.position.set(5.0, 1.4, 0.55); head.add(bump);
    for (const [x, y] of [[4.3, 2.1], [5.7, 2.1], [4.3, 0.7]]) {
      const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.55, 0.3, 24), M.glass); lens.rotation.x = Math.PI / 2; lens.position.set(x, y, 0.85); head.add(lens);
    }
    scene.add(phone);
    phone.updateMatrixWorld(true);
    const headWorld = V(L.phone.x, 5.2, L.phone.z);
    head.lookAt(look.clone().setY(look.y + (headWorld.y - look.y) * 0)); // face the car (local +z → target)
    head.rotation.y += 0; head.updateMatrixWorld(true);
    const lensWorld = V(4.3, 2.1, 1.0).applyMatrix4(head.matrixWorld);
    head.traverse((o) => { if (o.isMesh) o.castShadow = true; });
    this.phoneCam = new THREE.PerspectiveCamera(42, 16 / 9, 0.3, 400);
    this.phoneCam.position.copy(lensWorld); this.phoneCam.lookAt(look);

    // ESP32 on its expansion board + USB cable to the laptop
    const esp = new THREE.Group(); esp.position.set(L.esp32.x, 0, L.esp32.z);
    const exp = new THREE.Mesh(new THREE.BoxGeometry(9.0, 0.3, 6.6), M.pcbBlack); exp.position.y = 0.6; esp.add(exp);
    for (const z of [-2.7, 2.7]) { const h = new THREE.Mesh(new THREE.BoxGeometry(7.6, 0.9, 0.5), new THREE.MeshStandardMaterial({ color: '#e1b11a', roughness: 0.6 })); h.position.set(0, 1.1, z); esp.add(h); }
    for (const x of [-4, 4]) for (const z of [-2.9, 2.9]) { const s = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.6, 8), M.gold); s.position.set(x, 0.3, z); esp.add(s); }
    const dev = new THREE.Mesh(new THREE.BoxGeometry(5.2, 0.16, 2.8), M.pcbBlack); dev.position.y = 1.95; esp.add(dev);
    const shield = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.3, 1.6), M.silver); shield.position.set(1.4, 2.18, 0); esp.add(shield);
    const ant = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.05, 1.6), M.gold); ant.position.set(2.45, 2.05, 0); esp.add(ant);
    for (const z of [-1.2, 1.2]) { const pins = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.6, 0.3), M.header); pins.position.set(0, 1.6, z); esp.add(pins); }
    const usb = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.35, 0.8), M.silver); usb.position.set(-2.7, 2.1, 0); esp.add(usb);
    this.espLed = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.1, 0.2), new THREE.MeshStandardMaterial({ color: '#f33', emissive: '#ff2a2a', emissiveIntensity: 4 })); this.espLed.position.set(-1.8, 2.06, 0.9); esp.add(this.espLed);
    esp.traverse((o) => { if (o.isMesh) o.castShadow = true; });
    scene.add(esp);
    tube(scene, [[L.esp32.x - 3.1, 2.1, L.esp32.z], [L.esp32.x - 5, 0.4, L.esp32.z - 2], [L.esp32.x - 6, 0.12, L.esp32.z - 9], [L.esp32.x - 4, 0.12, -14], [L.esp32.x - 3, 0.12, -24.5]], '#222', 0.22);
    // jumper wires to the LCD and the two servos (the rest run under the board)
    const wcol = ['#d22', '#111', '#f2c200', '#1e9e3e', '#2a62d8', '#ff8a00'];
    const ex = L.esp32.x, ez = L.esp32.z;
    [[L.lcd.x + 1, 4.0, L.lcd.z - 1], [L.lcd.x + 1.5, 4.0, L.lcd.z - 0.6]].forEach((end, i) =>
      tube(scene, [[ex - 2 + i * 0.4, 1.8, ez + 1.2], [ex - 6, 0.2, ez + 5], [L.lcd.x + 4, 0.15, L.lcd.z - 0.5], end], wcol[i * 2 + 2]));
    [[L.entryBarrier.postX + 0.5, 3.6, L.entryBarrier.z - 0.6, 0], [L.exitBarrier.postX - 0.5, 3.6, L.exitBarrier.z - 0.6, 1]].forEach(([x, y, z, k]) => {
      for (let j = 0; j < 3; j++) tube(scene, [[ex + (k ? 2 : -2) + j * 0.3, 1.8, ez - 1.2], [ex + (k ? 6 : -6), 0.15, ez - 3 + j * 0.3], [x + (k ? -3 : 3), 0.15, z - 0.5 + j * 0.3], [x, y, z + j * 0.25]], ['#8b4513', '#d22', '#f29b00'][j], 0.07);
    });

    // cars
    this.carMeshes = new Map();

    // cameras
    this.camera = new THREE.PerspectiveCamera(36, width / height, 0.5, 1500);
    this.shot = 'overview'; this.shotStart = 0; this.shotPending = null;
    this.controls = null; this.cameraMode = 'auto';

    // post-processing
    this.composer = new EffectComposer(this.renderer);
    this.composer.addPass(new RenderPass(scene, this.camera));
    this.bloom = new UnrealBloomPass(new THREE.Vector2(width, height), 0.7, 0.3, 2.2);   // only LEDs/lamps exceed 2.2
    this.composer.addPass(this.bloom);
    this.composer.addPass(new OutputPass());
    this.resize(width, height);
  }

  resize(width, height) {
    this.width = width; this.height = height;
    this.renderer.setSize(width, height, false);
    this.composer.setSize(width, height);
    this.camera.aspect = width / height;
    this.camera.setViewOffset(width, height, this.panelWidth / 2, 0, width, height);
    this.camera.updateProjectionMatrix();
  }

  enableFreeCamera(domElement) {
    if (!this.controls) {
      this.controls = new OrbitControls(this.camera, domElement);
      this.controls.target.set(40, 0, 18);
      this.controls.maxPolarAngle = Math.PI * 0.48;
    }
    this.controls.enabled = true;
  }

  // ---------- director ----------
  wantedShot(sim) {
    const fw = sim.fw;
    if (sim.rate > 1) return 'overview';
    const cars = sim.world.visibleCars();
    const moving = cars.filter((c) => c.v > 0.3);
    const atEntry = cars.some((c) => c.pos[0] < 20 && c.pos[1] > -8 && c.pos[1] < 21);
    if (fw.entryState === 'CHECKING' || fw.entryState === 'REFUSED') return 'entry';
    if (atEntry && (fw.entryState === 'OPEN' || moving.some((c) => c.pos[0] < 20 && c.pos[1] > -8))) return 'entry';
    if (moving.some((c) => c.pos[0] > 57 && c.pos[1] < 27)) return 'exit';
    if (moving.some((c) => c.pos[1] > 21 && c.pos[0] < 62)) return 'spots';
    if (moving.some((c) => c.pos[1] < -8 && c.pos[0] < 20)) return 'approach';
    if (fw.exitOpen) return 'exit';
    return 'overview';
  }

  direct(sim) {
    const t = sim.t;
    const want = this.wantedShot(sim);
    if (want !== this.shot) {
      const minHold = this.shot === 'overview' ? 1200 : 2600;
      if (t - this.shotStart >= minHold || t < 400) { this.shot = want; this.shotStart = t; }
    }
    const s = SHOTS[this.shot];
    const k = Math.min(1, (t - this.shotStart) / 12000);
    const ease = k * k * (3 - 2 * k);
    const pos = V(...s.pos), tgt = V(...s.target);
    pos.lerp(tgt, s.push * ease);
    // gentle lateral drift so static shots still feel filmed
    const drift = Math.sin((t - this.shotStart) / 5200) * 1.2;
    pos.x += drift;
    this.camera.position.copy(pos);
    this.camera.lookAt(tgt);
  }

  // ---------- per-frame sync from the simulation ----------
  sync(sim) {
    const fw = sim.fw, w = sim.world;
    // LEDs (what the pins drive)
    this.white.W1.set(true);
    this.white.W2.set(!!fw.pins.w[0]); this.white.W3.set(!!fw.pins.w[1]); this.white.W4.set(!!fw.pins.w[2]); this.white.W5.set(!!fw.pins.w5);
    for (let i = 0; i < 3; i++) {
      const b = fw.pins.blue[i], g = fw.pins.green[i];
      this.rgb[i].set(b || g, g ? '#20ff60' : '#2a6bff');
    }
    if (this.fc51.userData.indicator) this.fc51.userData.indicator.material.emissiveIntensity = w.sensorLast.P2 === 0 ? 4 : 0;
    // barriers (actual servo angles)
    this.entryBarrier.set(w.gate.entry); this.exitBarrier.set(w.gate.exit);
    // buzzer
    const ph = (sim.t % 400) / 400;
    this.buzzerRing.material.opacity = fw.buzzerOn ? 0.8 * (1 - ph) : 0;
    this.buzzerRing.scale.setScalar(fw.buzzerOn ? 1 + ph * 1.8 : 1);
    // LCD
    const key = fw.lcdL1 + '|' + fw.lcdL2;
    if (key !== this.lcdLines) {
      this.lcdLines = key;
      drawLCD(this.lcdCanvas.getContext('2d'), this.lcdCanvas.width, this.lcdCanvas.height, fw.lcdL1, fw.lcdL2);
      this.lcdTex.needsUpdate = true;
    }
    // cars
    for (const car of w.cars) {
      let m = this.carMeshes.get(car.id);
      if (!m) { m = makeCarMesh(car.color, car.plate); this.scene.add(m); this.carMeshes.set(car.id, m); }
      m.visible = car.visible && !car.done;
      if (!m.visible) continue;
      m.position.set(car.pos[0], 0, car.pos[1]);
      m.rotation.y = Math.atan2(-car.heading[1], car.heading[0]);
      const ud = m.userData;
      for (const wh of ud.wheels) wh.rotation.z = -car.odometer / 0.75;
      for (const s of ud.steer) s.rotation.y = -car.steer * 0.9;
      ud.tail.emissiveIntensity = car.braking && car.v > 0.05 ? 4 : (car.v < 0.05 ? 1.0 : 0.5);
      ud.rev.emissiveIntensity = car.reversing ? 3 : 0;
    }
  }

  // project the front plate of a car into the phone camera, normalized [0..1]
  plateBoxInPhone(car) {
    const m = car && this.carMeshes.get(car.id);
    if (!m || !m.visible) return null;
    m.updateMatrixWorld(true);
    const pts = [[4.07, 1.43, 1.3], [4.07, 0.67, 1.3], [4.07, 1.43, -1.3], [4.07, 0.67, -1.3]].map(([x, y, z]) => V(x, y, z).applyMatrix4(m.matrixWorld).project(this.phoneCam));
    if (pts.some((p) => p.z > 1)) return null;
    const xs = pts.map((p) => (p.x + 1) / 2), ys = pts.map((p) => (1 - p.y) / 2);
    return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
  }

  render(sim, pipRect) {
    this.sync(sim);
    if (this.cameraMode === 'auto') this.direct(sim);
    else if (this.cameraMode === 'free') { this.controls && this.controls.update(); }
    else if (this.cameraMode === 'chase') {
      const car = sim.world.visibleCars().find((c) => c.v > 0.1) || sim.world.visibleCars()[0];
      if (car) {
        const want = V(car.pos[0] - car.heading[0] * 20, 13, car.pos[1] - car.heading[1] * 20);
        this.camera.position.lerp(want, 0.08); this.camera.lookAt(car.pos[0], 1.5, car.pos[1]);
      } else this.camera.lookAt(40, 0, 18);
    } else {
      const s = SHOTS[this.cameraMode]; this.camera.position.set(...s.pos); this.camera.lookAt(...s.target);
    }
    this.composer.render();
    if (pipRect) {
      const r = this.renderer;
      r.autoClear = false;
      r.setScissorTest(true);
      const y = this.height - pipRect.y - pipRect.h;
      r.setScissor(pipRect.x, y, pipRect.w, pipRect.h); r.setViewport(pipRect.x, y, pipRect.w, pipRect.h);
      this.phoneCam.aspect = pipRect.w / pipRect.h; this.phoneCam.updateProjectionMatrix();
      r.clear(true, true, true);
      r.render(this.scene, this.phoneCam);
      r.setScissorTest(false); r.setViewport(0, 0, this.width, this.height); r.autoClear = true;
    }
  }
}

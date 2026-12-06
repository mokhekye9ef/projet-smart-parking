// Player (interactive) and frame-by-frame renderer (?render=1) for the simulator.
import { Simulation, DT } from './engine.js';
import { SCENARIOS, byId } from './scenarios.js';
import { Scene3D } from './scene.js';
import { HUD, PIP, PANEL_W } from './hud.js';

const params = new URLSearchParams(location.search);
const RENDER = params.get('render') === '1';
const FPS = +(params.get('fps') || 60);
const W = 1920, H = 1080;
const visible = SCENARIOS.filter((s) => !s.hidden);

if (RENDER) document.body.classList.add('render');
const stage = document.getElementById('stage');
const canvas = document.getElementById('view');
const scene3d = new Scene3D(canvas, { width: W, height: H, panelWidth: PANEL_W });

let sc, sim, hud, preview;

function precompute(scenario) {
  // run once without rendering: duration + markers for the timeline
  const s = new Simulation(scenario);
  let guard = 0;
  while (!s.done && guard++ < 60 * 400) s.step();
  return { duration: s.t, events: s.events };
}

function load(id) {
  sc = byId(id) || visible[0];
  for (const n of [...stage.children]) if (n !== canvas) n.remove();
  sim = new Simulation(sc);
  hud = new HUD(stage, sc, visible.length);
  scene3d.shot = 'overview'; scene3d.shotStart = 0;
  for (const m of scene3d.carMeshes.values()) scene3d.scene.remove(m);
  scene3d.carMeshes.clear();
  if (!RENDER) {
    preview = precompute(sc);
    buildMarkers();
    const u = new URL(location.href); u.searchParams.set('scenario', sc.id); history.replaceState(null, '', u);
  }
  draw();
}

function draw() {
  scene3d.render(sim, PIP);
  hud.update(sim, scene3d, scene3d.cameraMode === 'auto' ? scene3d.shot : scene3d.cameraMode);
}

// ---------- render mode API (driven by render.py through Playwright) ----------
if (RENDER) {
  let frame = 0;
  window.SIM = {
    scenarios: SCENARIOS.map((s) => ({ id: s.id, slug: s.slug, title: s.title, hidden: !!s.hidden })),
    load(id) { load(id); frame = 0; return { id: sc.id, slug: sc.slug, title: sc.title }; },
    // advance one video frame, render it, report what the audio track needs
    renderFrame() {
      if (frame > 0) sim.advance(1000 / FPS);
      frame++;
      draw();
      const w = sim.world;
      return {
        frame, t: sim.t, done: sim.done, rate: sim.rate, buzzer: sim.fw.buzzerOn,
        gateMoving: w.gateMoving.entry || w.gateMoving.exit,
        carsMoving: w.visibleCars().filter((c) => c.v > 0.3).length,
      };
    },
    timeline() { return sim.timeline(); },
    // jump to a sim time (for stills); the director re-cuts at the new time
    seek(tMs) { while (sim.t < tMs && !sim.done) sim.advance(1000 / FPS); draw(); return { t: sim.t, done: sim.done }; },
  };
  window.SIM_READY = true;
} else {
  // ---------- interactive player ----------
  const $ = (id) => document.getElementById(id);
  const sel = $('scenario'), play = $('play'), scrub = $('scrub'), time = $('time'), speed = $('speed'), cam = $('camera');
  for (const s of SCENARIOS) {
    const o = document.createElement('option'); o.value = s.id; o.textContent = s.hidden ? 'Intro — idle parking' : `${s.id}. ${s.title}`; sel.append(o);
  }
  let playing = true, last = performance.now(), acc = 0;
  const fit = () => {
    const wrap = $('wrap').getBoundingClientRect();
    const k = Math.min(wrap.width / W, wrap.height / H);
    stage.style.transform = `scale(${k})`;
  };
  addEventListener('resize', fit); fit();

  window.buildMarkers = buildMarkers;
  function seek(tTarget) {
    sim = new Simulation(sc);
    while (sim.t < tTarget && !sim.done) sim.step();
    scene3d.shotStart = -1e9;
  }
  sel.onchange = () => { load(sel.value); playing = true; play.textContent = '❚❚'; };
  play.onclick = () => { playing = !playing; play.textContent = playing ? '❚❚' : '▶'; last = performance.now(); };
  $('restart').onclick = () => { seek(0); playing = true; play.textContent = '❚❚'; };
  scrub.oninput = () => { seek((scrub.value / 1000) * preview.duration); draw(); };
  cam.onchange = () => {
    scene3d.cameraMode = cam.value;
    if (cam.value === 'free') scene3d.enableFreeCamera(canvas); else if (scene3d.controls) scene3d.controls.enabled = false;
  };
  addEventListener('keydown', (e) => {
    if (e.code === 'Space') { e.preventDefault(); play.click(); }
    if (e.key === 'r' || e.key === 'R') $('restart').click();
  });

  const tick = (now) => {
    const dt = Math.min(100, now - last); last = now;
    if (playing && !sim.done) {
      acc += dt * +speed.value;
      const ms = Math.floor(acc / DT) * DT;
      if (ms > 0) { sim.advance(ms); acc -= ms; }
    }
    if (sim.done && playing) { playing = false; play.textContent = '▶'; }
    draw();
    scrub.value = Math.round((sim.t / preview.duration) * 1000);
    time.textContent = `${(sim.t / 1000).toFixed(1)} / ${(preview.duration / 1000).toFixed(1)} s`;
    requestAnimationFrame(tick);
  };
  load(params.get('scenario') || 1);
  sel.value = sc.id;
  requestAnimationFrame(tick);
}

function buildMarkers() {
  const box = document.getElementById('markers');
  if (!box) return;
  const colors = { OPEN: '#2fe07a', REFUSED: '#ff5a5a', CHECKING: '#ffb547' };
  box.innerHTML = preview.events
    .filter((e) => e.type === 'state' && colors[e.state])
    .map((e) => `<i style="left:${((e.t / preview.duration) * 100).toFixed(2)}%;background:${colors[e.state]}" title="${e.state} @ ${(e.t / 1000).toFixed(1)} s"></i>`)
    .join('');
}

// Digital twin page (simulator/twin.html, served by laptop/plate_server.py on /twin/).
// Sources:  live (default)          the real board through plate_server.py
//           ?source=replay          the last 10 minutes recorded by plate_server.py, 4x speed
//           ?source=sim&scenario=9  the firmware simulator (no hardware needed): its TWIN lines go through
//                                   exactly the same parser, so the twin can be shown and tested anywhere
import { Scene3D } from './scene.js';
import { Simulation } from './engine.js';
import { SCENARIOS, byId } from './scenarios.js';
import { parseTwin, PlateTracker, TwinModel } from './twinmodel.js';

// ---------- page ----------
const params = new URLSearchParams(location.search);
const $ = (id) => document.getElementById(id);
const canvas = $('view');
const PANEL = 380;
let scene3d, model, mode = params.get('source') || 'live', voiceOn = false, lastSpoken = '';

function resetModel() {
  if (scene3d) { for (const m of scene3d.carMeshes.values()) scene3d.scene.remove(m); scene3d.carMeshes.clear(); }
  model = new TwinModel();
}

function fit() {
  const w = innerWidth, h = innerHeight;
  canvas.width = w; canvas.height = h;
  if (!scene3d) scene3d = new Scene3D(canvas, { width: w, height: h, panelWidth: w > 900 ? PANEL : 0 });
  else { scene3d.panelWidth = w > 900 ? PANEL : 0; scene3d.resize(w, h); }
}

// ----- live source: poll the server -----
let lastLine = '', liveAge = null, liveConnected = false, liveEvents = [];
async function pollLive() {
  try {
    const r = await (await fetch('/api/twin', { cache: 'no-store' })).json();
    liveAge = r.age; liveConnected = r.connected; liveEvents = r.events || [];
    // re-apply when the plates change too: a plate is often read while the TWIN line stays the same
    const key = r.line + '#' + (r.entry_plate || '') + '#' + JSON.stringify(r.spot_plates || {});
    if (mode === 'live' && r.line && key !== lastLine) {
      lastLine = key;
      model.apply(parseTwin(r.line), r.spot_plates, r.entry_plate || '');
    }
  } catch { liveAge = null; liveConnected = false; }
}

// ----- replay source -----
let replay = null;
async function startReplay() {
  const r = await (await fetch('/api/twin/history?minutes=10', { cache: 'no-store' })).json();
  if (!r.lines.length) { alert('Aucune donnée enregistrée pour le moment : branchez la maquette et lancez plate_server.py.'); return setMode('live'); }
  resetModel();
  replay = { lines: r.lines, i: 0, t0: r.lines[0][0], clock: r.lines[0][0], speed: 4 };
}
function stepReplay(dt) {
  if (!replay) return;
  replay.clock += (dt / 1000) * replay.speed;
  while (replay.i < replay.lines.length && replay.lines[replay.i][0] <= replay.clock) model.apply(parseTwin(replay.lines[replay.i++][1]));
  if (replay.i >= replay.lines.length) { replay = null; setMode('live'); }
}

// ----- simulator source -----
let sim = null, simRead = 0, simPlates = null;
function startSim() {
  const sc = byId(params.get('scenario') || $('scenario').value || 9) || SCENARIOS[1];
  $('scenario').value = sc.id;
  resetModel();
  sim = new Simulation(sc); simRead = 0; simPlates = new PlateTracker();
}
function stepSim(dt) {
  if (!sim) return;
  sim.advance(dt);
  for (; simRead < sim.serialLog.length; simRead++) {
    const { line } = sim.serialLog[simRead];
    if (line.startsWith('TWIN ')) model.apply(parseTwin(line), simPlates.spots, simPlates.entry);
    else simPlates.onLine(line);
  }
  if (sim.done) startSim();                 // loop the scenario
}

function setMode(m) {
  mode = m; replay = null; sim = null;
  for (const b of document.querySelectorAll('[data-mode]')) b.classList.toggle('on', b.dataset.mode === m);
  $('scenario').style.display = m === 'sim' ? '' : 'none';
  if (m === 'live') { resetModel(); lastLine = ''; }
  if (m === 'replay') startReplay();
  if (m === 'sim') startSim();
}

// ----- voice -----
function speak(fw) {
  const key = fw.lcdL1 + '|' + fw.lcdL2;
  if (!voiceOn || key === lastSpoken) return;
  lastSpoken = key;
  if (/^(Approchez|Lecture plaque|Smart Parking)/.test(fw.lcdL1) || (fw.lcdL1 === 'Parking complet' && fw.lcdL2 === 'Revenez bientot')) return;
  const say = `${fw.lcdL1}. ${fw.lcdL2}`.replace(/\b([A-Z]{2,}\d+)\b/g, (p) => p.split('').join(' ')).replace(/P(\d)/g, 'P $1');
  const u = new SpeechSynthesisUtterance(say); u.lang = 'fr-FR'; speechSynthesis.cancel(); speechSynthesis.speak(u);
}

// ----- panel -----
const NAMES = { IDLE: 'repos', CHECKING: 'lecture de la plaque', OPEN: 'entrée autorisée', REFUSED: 'refus' };
const esc = (t) => String(t ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
function panel() {
  const fw = model.fw, s = model.s;
  let badge = ['SIMULATION', 'sim'];
  if (mode === 'replay') badge = ['RELECTURE ×4', 'replay'];
  if (mode === 'live') badge = liveAge !== null && liveAge < 4 ? ['EN DIRECT', 'live'] : liveConnected ? ['ATTENTE DU TWIN', 'wait'] : ['HORS LIGNE', 'off'];
  $('badge').textContent = badge[0]; $('badge').className = 'badge ' + badge[1];
  $('lcd1').textContent = (fw.lcdL1 || '').padEnd(16).slice(0, 16);
  $('lcd2').textContent = (fw.lcdL2 || '').padEnd(16).slice(0, 16);
  $('state').textContent = s ? `${s.state} · ${NAMES[s.state] || ''}${model.entryPlate && s.state !== 'IDLE' ? ' · ' + model.entryPlate : ''}` : '—';
  $('gates').textContent = `entrée ${Math.round(model.world.gate.entry)}° · sortie ${Math.round(model.world.gate.exit)}°`;
  $('buzz').classList.toggle('on', !!fw.buzzerOn);
  $('spots').innerHTML = [0, 1, 2].map((i) => {
    const st = !s ? 'free' : s.occ[i] ? 'occupied' : s.res[i] ? 'reserved' : 'free';
    const car = model.spotCar[i];
    const plate = model.plates[i + 1] || (car && car.plate !== '???' ? car.plate : '');
    return `<div class="spot ${st}"><b>P${i + 1}</b><span>${{ free: 'libre', reserved: 'réservée', occupied: 'occupée' }[st]}</span><small>${esc(plate)}</small></div>`;
  }).join('');
  const free = s ? s.occ.filter((o, i) => !o && !s.res[i]).length : 0;
  $('free').textContent = s ? `${free} / 3` : '—';
  const events = mode === 'live' && liveEvents.length ? liveEvents.map((e) => `${e.t} · ${esc(e.plate)} · ${esc(e.result)}`) : model.log.map((e) => `${e.t} · ${esc(e.text)}`);
  $('events').innerHTML = events.slice(0, 8).map((e) => `<li>${e}</li>`).join('');
}

// ----- main loop -----
function boot() {
  fit(); addEventListener('resize', fit);
  resetModel();
  for (const sc of SCENARIOS.filter((x) => !x.hidden)) $('scenario').add(new Option(`${sc.id}. ${sc.title}`, sc.id));
  $('scenario').onchange = () => { params.set('scenario', $('scenario').value); startSim(); };
  for (const b of document.querySelectorAll('[data-mode]')) b.onclick = () => setMode(b.dataset.mode);
  $('camera').onchange = () => {
    scene3d.cameraMode = $('camera').value;
    if ($('camera').value === 'free') scene3d.enableFreeCamera(canvas); else if (scene3d.controls) scene3d.controls.enabled = false;
  };
  $('voice').onclick = () => { voiceOn = !voiceOn; $('voice').classList.toggle('on', voiceOn); lastSpoken = model.fw.lcdL1 + '|' + model.fw.lcdL2; };
  setMode(mode);
  setInterval(pollLive, 150); pollLive();
  let last = performance.now();
  const tick = (now) => {
    const dt = Math.min(100, now - last); last = now;
    stepReplay(dt); stepSim(dt);
    model.step(dt);
    scene3d.render(model, null);
    panel(); speak(model.fw);
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  window.TWIN = { get model() { return model; }, parseTwin, setMode };   // for debugging and tests
}
boot();

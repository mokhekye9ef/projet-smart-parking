// 2D overlay: live firmware state next to the 3D view. Laid out on a fixed 1920x1080 stage.
import { drawLCD } from './lcd.js';
import { C } from './firmware.js';

export const PIP = { x: 28, y: 772, w: 480, h: 270 };
export const PANEL_W = 470;

const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html !== undefined) e.innerHTML = html; return e; };
const fmt = (ms) => (ms / 1000).toFixed(1) + ' s';

export class HUD {
  constructor(stage, scenario, total) {
    this.stage = stage; this.sc = scenario; this.total = total;
    this.cache = new Map();

    // ----- top-left title -----
    const title = el('div', 'hud-title');
    title.append(el('div', 'kicker', scenario.id === 0 ? 'SMART PARKING · SIMULATOR' : `SCENARIO ${scenario.id} / ${total}`), el('div', 'name', scenario.title), el('div', 'sum', scenario.summary || ''));
    stage.append(title);

    // ----- badges -----
    this.badges = el('div', 'hud-badges'); stage.append(this.badges);
    this.ff = el('div', 'badge ff', '▶▶ FAST-FORWARD ×8'); this.buzz = el('div', 'badge buzz', '<span class="dot"></span>BUZZER 2 kHz');
    this.cam = el('div', 'badge cam', 'CAM');
    this.badges.append(this.ff, this.buzz, this.cam);

    // ----- caption -----
    this.caption = el('div', 'hud-caption'); stage.append(this.caption);

    // ----- PiP (iPhone camera) -----
    this.pip = el('div', 'hud-pip');
    Object.assign(this.pip.style, { left: PIP.x + 'px', top: PIP.y + 'px', width: PIP.w + 'px', height: PIP.h + 'px' });
    this.pipLabel = el('div', 'pip-label', '<b>iPhone camera</b> → laptop OCR');
    this.pipBox = el('div', 'pip-box'); this.pipTag = el('div', 'pip-tag'); this.pipScan = el('div', 'pip-scan'); this.pipRec = el('div', 'pip-rec', '● LIVE');
    this.pip.append(this.pipLabel, this.pipBox, this.pipTag, this.pipScan, this.pipRec);
    stage.append(this.pip);

    // ----- right panel -----
    const p = this.panel = el('div', 'hud-panel'); p.style.width = PANEL_W + 'px'; stage.append(p);
    const head = el('div', 'p-head'); head.append(el('span', 'p-chip', 'ESP32'), el('span', 'p-head-t', 'parking_esp32.ino — live'));
    this.millis = el('span', 'p-millis'); head.append(this.millis); p.append(head);

    p.append(el('div', 'p-sec', 'LCD 1602 · I2C 0x27'));
    this.lcdCanvas = el('canvas', 'p-lcd'); this.lcdCanvas.width = 840; this.lcdCanvas.height = 196; p.append(this.lcdCanvas);

    p.append(el('div', 'p-sec', 'Entry state machine'));
    const sm = el('div', 'p-sm');
    this.smChips = {};
    for (const s of ['IDLE', 'CHECKING', 'OPEN', 'REFUSED']) { const c = el('div', 'sm-chip sm-' + s.toLowerCase(), s); this.smChips[s] = c; sm.append(c); }
    p.append(sm);
    this.smBar = el('div', 'p-bar'); this.smBarFill = el('div', 'p-bar-fill'); this.smBarMarks = el('div', 'p-bar-marks');
    this.smBar.append(this.smBarFill, this.smBarMarks);
    this.smText = el('div', 'p-smtext');
    p.append(this.smBar, this.smText);

    p.append(el('div', 'p-sec', 'Entry / exit'));
    const ge = el('div', 'p-grid2');
    this.gEntry = this.gateCard('Entry HC-SR04', 'entry'); this.gExit = this.gateCard('Exit HC-SR04', 'exit');
    ge.append(this.gEntry.root, this.gExit.root); p.append(ge);

    p.append(el('div', 'p-sec', 'Spots'));
    const sp = el('div', 'p-grid3');
    this.spots = ['HC-SR04', 'FC-51', 'Sharp IR'].map((k, i) => this.spotCard(i, k));
    this.spots.forEach((s) => sp.append(s.root)); p.append(sp);

    p.append(el('div', 'p-sec', 'Guide LEDs'));
    this.ledMap = el('div', 'p-ledmap', this.ledMapSvg()); p.append(this.ledMap);

    p.append(el('div', 'p-sec', 'USB serial 115200'));
    this.console = el('div', 'p-console'); p.append(this.console);

    // ----- intro card -----
    this.intro = el('div', 'hud-intro');
    const ic = el('div', 'intro-card');
    ic.append(el('div', 'kicker', scenario.id === 0 ? 'FIRMWARE-ACCURATE SIMULATION' : `SCENARIO ${scenario.id}`), el('div', 'name', scenario.title), el('div', 'sum', scenario.summary || ''));
    if (scenario.id === 0) ic.append(el('div', 'intro-list', 'Registered car · Unknown plate · Parking full · No answer · Car leaves early · Reservation timeout · Wrong spot · Exit · Rush hour · Refused car stays'));
    this.intro.append(ic); stage.append(this.intro);
  }

  gateCard(name, which) {
    const root = el('div', 'card');
    const limit = which === 'entry' ? C.ENTRY_CM : C.EXIT_CM;
    root.append(el('div', 'c-name', name));
    const val = el('div', 'c-val'); const bar = el('div', 'c-bar'); const fill = el('div', 'c-fill'); const thr = el('div', 'c-thr');
    bar.append(fill, thr); thr.style.left = (limit / 30) * 100 + '%';
    const servo = el('div', 'c-sub');
    root.append(val, bar, servo);
    return { root, val, fill, servo, which };
  }
  spotCard(i, kind) {
    const root = el('div', 'card spot');
    const top = el('div', 'c-name'); top.innerHTML = `<b>P${i + 1}</b> · ${kind}`;
    const led = el('span', 'c-led'); top.prepend(led);
    const val = el('div', 'c-val'); const st = el('div', 'c-sub');
    const bar = el('div', 'c-bar'); const fill = el('div', 'c-fill'); bar.append(fill);
    root.append(top, val, bar, st);
    return { root, led, val, st, fill };
  }
  ledMapSvg() {
    // tiny schematic of the U road with W1..W5 and the 3 RGB spot LEDs
    return `<svg viewBox="0 0 420 120" width="420" height="120">
      <path d="M40 0 V78 H380 V0" fill="none" stroke="#3d434c" stroke-width="22" stroke-linejoin="round"/>
      <path d="M40 0 V78 H380 V0" fill="none" stroke="#59616d" stroke-width="1.5" stroke-dasharray="6 6"/>
      ${[120, 210, 300].map((x, i) => `<rect x="${x - 30}" y="92" width="60" height="24" rx="3" fill="#2a2f36" stroke="#59616d"/><text x="${x}" y="108" fill="#9aa4b1" font-size="12" text-anchor="middle">P${i + 1}</text><circle id="rgb${i}" cx="${x + 22}" cy="104" r="6" fill="#222"/>`).join('')}
      ${[['W1', 18, 40], ['W2', 120, 96 - 26], ['W3', 210, 96 - 26], ['W4', 300, 96 - 26], ['W5', 402, 40]].map(([n, x, y]) => `<circle id="${n}" cx="${x}" cy="${y}" r="6" fill="#222"/><text x="${x}" y="${y - 10}" fill="#9aa4b1" font-size="11" text-anchor="middle">${n}</text>`).join('')}
    </svg>`;
  }

  set(key, node, prop, value) {
    const k = key + prop;
    if (this.cache.get(k) === value) return;
    this.cache.set(k, value);
    if (prop === 'text') node.textContent = value;
    else if (prop === 'html') node.innerHTML = value;
    else if (prop === 'class') node.className = value;
    else node.style[prop] = value;
  }

  update(sim, scene, shot) {
    const fw = sim.fw, w = sim.world, t = sim.t;
    this.set('ms', this.millis, 'text', `millis() ${Math.round(fw.now).toLocaleString('en-US')}`);

    // LCD
    const lcdKey = fw.lcdL1 + '|' + fw.lcdL2;
    if (this.cache.get('lcd') !== lcdKey) {
      this.cache.set('lcd', lcdKey);
      drawLCD(this.lcdCanvas.getContext('2d'), this.lcdCanvas.width, this.lcdCanvas.height, fw.lcdL1, fw.lcdL2);
    }

    // state machine
    for (const [s, c] of Object.entries(this.smChips)) this.set('sm' + s, c, 'class', `sm-chip sm-${s.toLowerCase()}${fw.entryState === s ? ' on' : ''}`);
    let frac = 0, text = '', marks = '';
    const since = fw.now - fw.entryTimer;
    if (fw.entryState === 'CHECKING') {
      frac = Math.min(1, since / C.PLATE_WAIT_MS);
      marks = `<i style="left:${(C.BUZZ_MS / C.PLATE_WAIT_MS) * 100}%"></i>`;
      text = `since detection ${fmt(since)} · buzzer ${fmt(C.BUZZ_MS)} · timeout ${fmt(C.PLATE_WAIT_MS)}${fw.answerReady ? ' · <b>answer received</b>' : ''}`;
    } else if (fw.entryState === 'OPEN') {
      const clear = fw.now - fw.entryClear;
      frac = Math.min(1, clear / C.CLEAR_MS);
      text = `barrier open · sensor clear for ${fmt(Math.max(0, clear))} / ${fmt(C.CLEAR_MS)} → close`;
    } else if (fw.entryState === 'REFUSED') {
      const r = fw.now - fw.entryClear;
      frac = Math.min(1, r / C.REFUSED_SHOW_MS);
      text = fw.refuseReason === 'full' ? `parking full · the car waits, checked again when a spot frees up (${fmt(r)})`
        : fw.refuseReason === 'unreadable' && fw.checks < C.MAX_CHECKS ? `unreadable · one more try after ${fmt(C.REFUSED_SHOW_MS)} (${fmt(r)})`
        : `refused · back to IDLE when the car leaves (${fmt(r)})`;
    } else text = `waiting for a car < ${C.ENTRY_CM} cm · requests sent: ${fw.requestId}`;
    this.set('smf', this.smBarFill, 'width', (frac * 100).toFixed(1) + '%');
    this.set('smfc', this.smBarFill, 'class', 'p-bar-fill ' + fw.entryState.toLowerCase());
    this.set('smm', this.smBarMarks, 'html', marks);
    this.set('smt', this.smText, 'html', text);

    // gates
    for (const g of [this.gEntry, this.gExit]) {
      const cm = g.which === 'entry' ? w.sensorLast.ENTRY : w.sensorLast.EXIT;
      const det = cm < (g.which === 'entry' ? C.ENTRY_CM : C.EXIT_CM);
      this.set(g.which + 'v', g.val, 'html', `${cm >= 999 ? '—' : cm} <small>cm</small> ${det ? '<span class="tag car">CAR</span>' : ''}`);
      this.set(g.which + 'f', g.fill, 'width', Math.min(100, (Math.min(cm, 30) / 30) * 100).toFixed(1) + '%');
      this.set(g.which + 'fc', g.fill, 'class', 'c-fill' + (det ? ' hot' : ''));
      const ang = Math.round(g.which === 'entry' ? w.gate.entry : w.gate.exit);
      const target = g.which === 'entry' ? fw.entryGate : fw.exitGate;
      this.set(g.which + 's', g.servo, 'html', `servo <b>${ang}°</b> ${target === 90 ? '<span class="tag open">OPEN</span>' : '<span class="tag">CLOSED</span>'}`);
    }

    // spots
    const readings = [
      () => { const v = w.sensorLast.P1; return [`${v} <small>cm</small>`, Math.min(1, v / 25), v < C.SPOT_CM]; },
      () => { const v = w.sensorLast.P2; return [v === 0 ? 'LOW' : 'HIGH', v === 0 ? 1 : 0.05, v === 0]; },
      () => { const v = w.sensorLast.P3; return [`${v} <small>mV</small>`, Math.min(1, v / 3150), v > C.P3_CAR_MV]; },
    ];
    for (let i = 0; i < 3; i++) {
      const s = this.spots[i];
      const [val, f, raw] = readings[i]();
      this.set('sv' + i, s.val, 'html', val + (raw ? ' <span class="tag car">CAR</span>' : ''));
      this.set('sf' + i, s.fill, 'width', (f * 100).toFixed(1) + '%');
      let st = 'free', cls = 'c-led blue';
      if (fw.occupied[i]) { st = 'occupied'; cls = 'c-led green'; }
      else if (fw.reserved[i]) { st = `reserved · ${fmt(Math.max(0, C.RESERVE_MS - (fw.now - fw.reservedAt[i])))} left`; cls = 'c-led blue' + (fw.pins.blue[i] ? '' : ' off'); }
      this.set('ss' + i, s.st, 'text', st);
      this.set('sl' + i, s.led, 'class', cls);
      this.set('sc' + i, s.root, 'class', 'card spot' + (fw.reserved[i] ? ' reserved' : '') + (fw.occupied[i] ? ' occupied' : ''));
    }

    // LED map
    const svg = this.ledMap;
    const on = { W1: 1, W2: fw.pins.w[0], W3: fw.pins.w[1], W4: fw.pins.w[2], W5: fw.pins.w5 };
    for (const [n, v] of Object.entries(on)) { const c = svg.querySelector('#' + n); if (c) this.set('led' + n, c, 'fill', v ? '#fff6d8' : '#20242a'); }
    for (let i = 0; i < 3; i++) {
      const c = svg.querySelector('#rgb' + i);
      this.set('rgb' + i, c, 'fill', fw.pins.green[i] ? '#33ff77' : fw.pins.blue[i] ? '#3d7bff' : '#20242a');
    }

    // console
    const lines = sim.serialLog.filter((l) => !l.line.startsWith('TWIN ')).slice(-10);
    const html = lines.map((l) => {
      const ts = `<span class="ts">${String(Math.round(l.t)).padStart(6, ' ')}</span>`;
      if (l.dir === 'out') return `<div class="ln out">${ts}<span class="who">ESP32 →</span>${l.line}</div>`;
      if (l.dir === 'in') return `<div class="ln in">${ts}<span class="who">laptop →</span>${l.line}</div>`;
      return `<div class="ln note">${ts}${l.line}</div>`;
    }).join('');
    this.set('con', this.console, 'html', html);

    // caption
    const cap = sim.currentCaption();
    if (cap) {
      this.set('cap', this.caption, 'text', cap.text);
      const a = Math.min(1, (t - cap.t) / 350);
      this.set('capo', this.caption, 'opacity', a.toFixed(2));
      this.set('capt', this.caption, 'transform', `translateY(${((1 - a) * 12).toFixed(1)}px)`);
    }

    // badges
    this.set('ff', this.ff, 'display', sim.rate > 1 ? 'flex' : 'none');
    this.set('bz', this.buzz, 'display', fw.buzzerOn ? 'flex' : 'none');
    this.set('cam', this.cam, 'text', 'CAM · ' + shot);

    // PiP overlay (plate detection box)
    const lv = sim.laptop.view;
    const car = lv.carId ? w.cars.find((c) => c.id === lv.carId) : sim.laptop.carAtEntry();
    const box = scene.plateBoxInPhone(car);
    const age = t - lv.t;
    const showResult = lv.state === 'done' && age < 4500;
    const reading = lv.state === 'reading';
    if (box && (reading || showResult)) {
      const pad = 0.01;
      this.set('pbl', this.pipBox, 'left', ((box.x0 - pad) * PIP.w).toFixed(1) + 'px');
      this.set('pbt', this.pipBox, 'top', ((box.y0 - pad) * PIP.h).toFixed(1) + 'px');
      this.set('pbw', this.pipBox, 'width', ((box.x1 - box.x0 + 2 * pad) * PIP.w).toFixed(1) + 'px');
      this.set('pbh', this.pipBox, 'height', ((box.y1 - box.y0 + 2 * pad) * PIP.h).toFixed(1) + 'px');
      this.set('pbd', this.pipBox, 'display', 'block');
      const cls = reading ? 'pip-box reading' : lv.ok ? 'pip-box ok' : 'pip-box bad';
      this.set('pbc', this.pipBox, 'class', cls);
      this.set('ptl', this.pipTag, 'left', ((box.x0 - pad) * PIP.w).toFixed(1) + 'px');
      this.set('ptt', this.pipTag, 'top', ((box.y1 + pad) * PIP.h + 4).toFixed(1) + 'px');
      this.set('ptd', this.pipTag, 'display', 'block');
      this.set('ptc', this.pipTag, 'class', cls.replace('pip-box', 'pip-tag'));
      const frame = Math.min(8, Math.floor((age / sim.laptop.ocrMs) * 8) + 1);
      this.set('ptx', this.pipTag, 'html', reading
        ? `EasyOCR · frame ${frame}/8`
        : lv.plate ? `<b>${lv.plate}</b> ${lv.conf.toFixed(2)} · ${lv.ok ? 'registered · ' + lv.owner : 'not in database'}` : 'no plate read');
    } else {
      this.set('pbd', this.pipBox, 'display', 'none');
      this.set('ptd', this.pipTag, 'display', 'none');
    }
    this.set('pscan', this.pipScan, 'display', reading ? 'block' : 'none');
    if (reading) this.set('pscant', this.pipScan, 'top', (((t % 900) / 900) * PIP.h).toFixed(0) + 'px');
    this.set('prec', this.pipRec, 'class', 'pip-rec' + (sim.laptop.online ? '' : ' offline'));
    this.set('prect', this.pipRec, 'text', sim.laptop.online ? '● LIVE' : '● LAPTOP OFFLINE');

    // intro card fades out
    const hold = this.sc.id === 0 ? 4300 : 2300;
    const io = t < hold ? 1 : Math.max(0, 1 - (t - hold) / 700);
    this.set('intro', this.intro, 'opacity', io.toFixed(2));
    this.set('introd', this.intro, 'display', io <= 0 ? 'none' : 'flex');
  }
}

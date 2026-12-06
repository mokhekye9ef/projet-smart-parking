import sys
svg = open(sys.argv[1], encoding="utf-8").read()

rows = [
 ("Entry HC-SR04", "VCC / Trig / Echo / GND", "D2 V / D2 S / D3 S / D2 G", "sensor"),
 ("Exit HC-SR04", "VCC / Trig / Echo / GND", "A0 V / A0 S / A1 S / A0 G", "sensor"),
 ("Buzzer HW-508", "S / + / −", "D5 S / D5 V / D5 G", "buzzer"),
 ("Entry servo SG90", "orange / red / brown", "D7 S / breadboard + rail / breadboard − rail", "servo"),
 ("Exit servo SG90", "orange / red / brown", "D6 S / breadboard + rail / breadboard − rail", "servo"),
 ("RGB LED S1", "G leg via 220 Ω · − leg", "D13 S · breadboard − rail", "spot"),
 ("RGB LED S2", "G leg via 220 Ω · − leg", "D12 S · breadboard − rail", "spot"),
 ("RGB LED S3", "G leg via 220 Ω · − leg", "D11 S · breadboard − rail", "spot"),
 ("RGB LED S4", "G leg via 220 Ω · − leg", "D10 S · breadboard − rail", "spot"),
 ("RGB LEDs S1–S4", "R and B legs", "not connected (only green is used)", "spot"),
 ("White LED W1 (entrance)", "+ via 220 Ω · −", "breadboard + rail (5V, always ON) · − rail", "path"),
 ("White LED W2 (between S1 and S3)", "+ via 220 Ω · −", "D8 S · − rail", "path"),
 ("White LED W3 (between S2 and S4)", "+ via 220 Ω · −", "D4 S · − rail", "path"),
 ("White LEDs W4 + W5 (exit path)", "+ via 220 Ω each · −", "both on A2 S (pin 16) · − rail", "path"),
 ("Spot sensor S1 — HC-SR04", "VCC / Trig+Echo joined / GND", "D9 V / D9 S / D9 G", "spot sensor"),
 ("Spot sensor S2 — HC-SR04", "VCC / Trig+Echo joined / GND", "A3 V / A3 S (pin 17) / A3 G", "spot sensor"),
 ("Spot sensor S3 — FC-51", "VCC / GND / OUT", "A4 V / A4 G / A4 S (pin 18)", "spot sensor"),
 ("Spot sensor S4 — KY-033", "V+ / G / S", "A5 V / A5 G / A5 S (pin 19)", "spot sensor"),
 ("Common ground", "—", "D4 header G ↔ breadboard − rail", "GND"),
 ("5V 2A adapter", "—", "MB102 USB input (both rail jumpers on 5V)", "power"),
 ("Arduino UNO", "USB", "PC (power + upload)", "power"),
]
tr = "".join(f"<tr><td><input type=checkbox></td><td>{a}</td><td>{b}</td><td><b>{c}</b></td><td>{d}</td></tr>" for a, b, c, d in rows)

proto = r"""
<section id="proto">
<h2>Parking prototype (live simulation of the Arduino logic)</h2>
<div class="controls">
  <button id="btnIn">🚗 Car arrives at entrance</button>
  <button id="btnOut">↗ A parked car leaves</button>
  <span class="hint">or click a parked car</span>
  <span id="stateLine"></span>
</div>
<div class="protowrap">
<svg id="lot" viewBox="0 0 960 520" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <filter id="glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="6"/></filter>
  </defs>
  <rect width="960" height="520" fill="#d9dde3"/>
  <!-- roads and lot -->
  <rect x="0" y="190" width="960" height="140" fill="#4b5563"/>
  <rect x="140" y="40" width="680" height="440" rx="6" fill="#4b5563"/>
  <line x1="0" y1="260" x2="960" y2="260" stroke="#9ca3af" stroke-width="2" stroke-dasharray="14 12"/>
  <!-- spots -->
  <g id="spots" fill="none" stroke="#f8fafc" stroke-width="4">
    <rect id="spot0" x="300" y="40" width="140" height="150"/>
    <rect id="spot1" x="480" y="40" width="140" height="150"/>
    <rect id="spot2" x="300" y="330" width="140" height="150"/>
    <rect id="spot3" x="480" y="330" width="140" height="150"/>
  </g>
  <g font-size="30" font-weight="800" fill="#e5e7eb" text-anchor="middle" opacity=".55">
    <text x="370" y="128">S1</text><text x="550" y="128">S2</text><text x="370" y="418">S3</text><text x="550" y="418">S4</text>
  </g>
  <g id="assignTags" font-size="12" font-weight="800" text-anchor="middle"></g>
  <!-- spot sensors (at the back of each spot) -->
  <g id="spotSensors" font-size="10" font-weight="800" text-anchor="middle"></g>
  <!-- guidance arrow -->
  <path id="arrow" d="" fill="none" stroke="#fde047" stroke-width="6" stroke-dasharray="16 12" opacity="0" stroke-linecap="round"/>
  <!-- RGB spot LEDs -->
  <g id="rgbs"></g>
  <!-- white path LEDs -->
  <g id="whites"></g>
  <!-- cars -->
  <g id="cars"></g>
  <!-- barriers -->
  <g>
    <rect x="138" y="332" width="24" height="20" rx="4" fill="#2563eb"/>
    <rect id="armIn" x="146" y="196" width="8" height="140" rx="3" fill="url(#none)" style="fill:#ef4444;transform-box:view-box;transform-origin:150px 340px;transition:transform .6s"/>
    <rect x="808" y="332" width="24" height="20" rx="4" fill="#2563eb"/>
    <rect id="armOut" x="816" y="196" width="8" height="140" rx="3" style="fill:#ef4444;transform-box:view-box;transform-origin:820px 340px;transition:transform .6s"/>
  </g>
  <!-- sensors -->
  <rect x="92" y="338" width="30" height="14" rx="3" fill="#1d4ed8"/>
  <line id="beamIn" x1="107" y1="336" x2="107" y2="196" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 6" opacity="0"/>
  <rect x="770" y="338" width="30" height="14" rx="3" fill="#1d4ed8"/>
  <line id="beamOut" x1="785" y1="336" x2="785" y2="196" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 6" opacity="0"/>
  <!-- buzzer -->
  <g id="buzzer"><circle cx="60" cy="420" r="18" fill="#18181b"/><circle cx="60" cy="420" r="5" fill="#52525b"/>
    <circle id="buzzWave" cx="60" cy="420" r="28" fill="none" stroke="#f59e0b" stroke-width="3" opacity="0"/></g>
  <text x="60" y="458" font-size="12" font-weight="800" text-anchor="middle" fill="#334155">Buzzer</text>
  <text x="70" y="180" font-size="15" font-weight="800" text-anchor="middle" fill="#334155">ENTRANCE</text>
  <text x="890" y="180" font-size="15" font-weight="800" text-anchor="middle" fill="#334155">EXIT</text>
  <text x="107" y="372" font-size="10" font-weight="700" text-anchor="middle" fill="#334155">entry sensor</text>
  <text x="785" y="372" font-size="10" font-weight="700" text-anchor="middle" fill="#334155">exit sensor</text>
</svg>
<div class="panel">
  <h3>LED states</h3>
  <table id="ledTable"></table>
  <h3>Spots</h3>
  <div id="spotGrid"></div>
  <h3>Timers</h3>
  <div id="timers">—</div>
  <h3>Event log</h3>
  <ol id="log"></ol>
</div>
</div>
</section>
<script>
const NS = "http://www.w3.org/2000/svg";
// ---- same constants as the Arduino sketch ----
const BUZZ_MS = 3000, GREEN_MS = 10000, RESET_WAIT_MS = 3000, CLEAR_MS = 2000, RESERVE_MS = 30000;
const SPOT_PIN = ["D13", "D12", "D11", "D10"];
const SENSOR = [{type:"HC-SR04", pin:"D9"}, {type:"HC-SR04", pin:"A3"}, {type:"FC-51", pin:"A4"}, {type:"KY-033", pin:"A5"}];
const SPOT_POS = [{x:370,y:115},{x:550,y:115},{x:370,y:405},{x:550,y:405}];
const RGB_POS  = [{x:330,y:56},{x:510,y:56},{x:330,y:464},{x:510,y:464}];
const SENS_POS = [{x:395,y:50},{x:575,y:50},{x:395,y:470},{x:575,y:470}];
const WHITE = [{n:"W1",x:205,pin:"5V",role:"entrance"},{n:"W2",x:370,pin:"D8",role:"to S1 / S3"},
               {n:"W3",x:550,pin:"D4",role:"to S2 / S4"},{n:"W4",x:670,pin:"A2",role:"exit path"},
               {n:"W5",x:735,pin:"A2",role:"exit path"}];
const AISLE_Y = 260;

// ---- state (mirrors the Arduino variables) ----
let occupied = [false,false,false,false];      // from the spot sensors
let reserved = [false,false,false,false], reservedAt = [0,0,0,0];
let parked = [null,null,null,null];
let greenSpot = -1, guiding = false, guideStart = 0, assignedSpot = -1;
let white = [1,1,1,1,1];
let entryState = "IDLE", entering = false, exitOpen = false, exitBusy = false, buzz = false;

const $ = id => document.getElementById(id);
function el(tag, attrs, parent) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); parent.appendChild(e); return e; }
const rgbEls = RGB_POS.map(p => { const g = el("g", {}, $("rgbs"));
  const halo = el("circle", {cx:p.x, cy:p.y, r:20, fill:"#22c55e", filter:"url(#glow)", opacity:0}, g);
  const c = el("circle", {cx:p.x, cy:p.y, r:10, fill:"#374151", stroke:"#e5e7eb", "stroke-width":2}, g);
  return {halo, c}; });
const sensEls = SENS_POS.map((p,i) => { const g = el("g", {}, $("spotSensors"));
  const r = el("rect", {x:p.x - 26, y:p.y - 9, width:52, height:18, rx:4, fill:"#1d4ed8", stroke:"#e5e7eb", "stroke-width":1.5}, g);
  const t = el("text", {x:p.x, y:p.y + 4, fill:"#fff"}, g); t.textContent = SENSOR[i].type;
  return r; });
const whiteEls = WHITE.map(w => { const g = el("g", {}, $("whites"));
  const halo = el("circle", {cx:w.x, cy:AISLE_Y, r:18, fill:"#fffbe6", filter:"url(#glow)", opacity:0}, g);
  const c = el("circle", {cx:w.x, cy:AISLE_Y, r:9, fill:"#6b7280", stroke:"#e5e7eb", "stroke-width":2}, g);
  const t = el("text", {x:w.x, y:AISLE_Y + 30, "font-size":11, "font-weight":800, "text-anchor":"middle", fill:"#e5e7eb"}, g);
  t.textContent = w.n; return {halo, c}; });

function log(msg) { const li = document.createElement("li"); const t = new Date().toLocaleTimeString();
  li.textContent = `${t} — ${msg}`; $("log").prepend(li); while ($("log").children.length > 16) $("log").lastChild.remove(); }
const sleep = ms => new Promise(r => setTimeout(r, ms));
const available = () => [0,1,2,3].filter(i => !occupied[i] && !reserved[i]);

function render() {
  rgbEls.forEach((e,i) => { const on = i === greenSpot; e.c.setAttribute("fill", on ? "#22c55e" : "#374151"); e.halo.setAttribute("opacity", on ? 0.9 : 0); });
  whiteEls.forEach((e,i) => { const on = !!white[i]; e.c.setAttribute("fill", on ? "#fffbe6" : "#6b7280"); e.halo.setAttribute("opacity", on ? 0.95 : 0); });
  sensEls.forEach((r,i) => r.setAttribute("fill", occupied[i] ? "#dc2626" : "#1d4ed8"));
  for (let i = 0; i < 4; i++) $("spot" + i).setAttribute("stroke", i === assignedSpot && guiding ? "#fde047" : "#f8fafc");
  if (guiding && assignedSpot >= 0) { const p = SPOT_POS[assignedSpot];
    $("arrow").setAttribute("d", `M205,${AISLE_Y} L${p.x},${AISLE_Y} L${p.x},${p.y < AISLE_Y ? 200 : 320}`); $("arrow").setAttribute("opacity", 0.9);
  } else $("arrow").setAttribute("opacity", 0);
  $("armIn").style.transform = entryState === "OPEN" ? "rotate(-90deg)" : "rotate(0deg)";
  $("armOut").style.transform = exitOpen ? "rotate(90deg)" : "rotate(0deg)";
  $("buzzWave").setAttribute("opacity", buzz ? 1 : 0);
  let rows = "<tr><th>LED</th><th>Pin</th><th>State</th></tr>";
  for (let i = 0; i < 4; i++) rows += `<tr><td>RGB S${i+1}</td><td>${SPOT_PIN[i]}</td><td>${i === greenSpot ? '<b class="g">GREEN</b>' : "off"}</td></tr>`;
  WHITE.forEach((w,i) => rows += `<tr><td>${w.n} (${w.role})</td><td>${w.pin}</td><td>${white[i] ? '<b class="w">ON</b>' : "off"}</td></tr>`);
  $("ledTable").innerHTML = rows;
  $("spotGrid").innerHTML = [0,1,2,3].map(i => { const st = occupied[i] ? "occupied" : reserved[i] ? "reserved" : "free";
    return `<span class="chip ${st}">S${i+1} · ${SENSOR[i].type} (${SENSOR[i].pin}): ${st}</span>`; }).join("");
  $("stateLine").textContent = `Entry: ${entryState} · Exit barrier: ${exitOpen ? "OPEN" : "closed"}`;
  $("btnIn").disabled = entering || entryState !== "IDLE";
  $("btnOut").disabled = exitBusy || !parked.some(Boolean);
}
function timers() {
  if (!guiding) { $("timers").textContent = "Idle — white LEDs in initial state (all ON), RGB LEDs off"; return; }
  const t = performance.now() - guideStart;
  const g = Math.max(0, GREEN_MS - t) / 1000, r = Math.max(0, GREEN_MS + RESET_WAIT_MS - t) / 1000;
  $("timers").textContent = `S${assignedSpot+1}: green ${g > 0 ? g.toFixed(1) + " s left" : "finished"} · white LEDs reset in ${r.toFixed(1)} s`;
}

// ---- Arduino-equivalent functions ----
function whiteInitial() { white = [1,1,1,1,1]; }
function whiteGuide(s) { const left = (s === 0 || s === 2); white = [1, left ? 1 : 0, left ? 0 : 1, 0, 0]; }
function assignSpot() {
  const a = available(); const s = a[Math.floor(Math.random() * a.length)];
  reserved[s] = true; reservedAt[s] = performance.now();
  greenSpot = s; assignedSpot = s; whiteGuide(s); guiding = true; guideStart = performance.now();
  log(`Assigned spot S${s+1} — RGB green 10 s, ${s === 0 || s === 2 ? "W2" : "W3"} guides, W4/W5 off`);
  return s;
}
function setSpotSensor(i, occ) {             // what updateSpots() sees
  if (occupied[i] === occ) return;
  occupied[i] = occ;
  if (occ) reserved[i] = false;
  log(`Spot sensor S${i+1} (${SENSOR[i].type}): ${occ ? "car detected → occupied" : "no car → free"}`);
  render();
}
setInterval(() => {
  const now = performance.now();
  for (let i = 0; i < 4; i++) if (reserved[i] && now - reservedAt[i] >= RESERVE_MS) { reserved[i] = false; log(`S${i+1} reservation expired`); }
  if (guiding) { const t = now - guideStart;
    if (greenSpot >= 0 && t >= GREEN_MS) { log(`S${greenSpot+1} green OFF (10 s)`); greenSpot = -1; }
    if (t >= GREEN_MS + RESET_WAIT_MS) { guiding = false; whiteInitial(); log("White LEDs reset to initial state"); }
  }
  render(); timers();
}, 100);

// ---- cars ----
const COLORS = ["#3b82f6", "#ef4444", "#f59e0b", "#10b981", "#a855f7", "#e5e7eb"];
function makeCar() { const g = el("g", {style:"cursor:pointer"}, $("cars")); const col = COLORS[Math.floor(Math.random() * COLORS.length)];
  g.innerHTML = `<rect x="-34" y="-17" width="68" height="34" rx="9" fill="${col}" stroke="#111827" stroke-width="1.5"/>
  <rect x="6" y="-13" width="13" height="26" rx="3" fill="#1e293b" opacity=".85"/><rect x="-25" y="-12" width="9" height="24" rx="3" fill="#1e293b" opacity=".6"/>
  <circle cx="32" cy="-10" r="3" fill="#fef9c3"/><circle cx="32" cy="10" r="3" fill="#fef9c3"/>`;
  const c = {g, x:-60, y:AISLE_Y, a:0};
  g.addEventListener("click", () => { const s = parked.indexOf(c); if (s >= 0) carLeaves(s); });
  return c; }
function place(c) { c.g.setAttribute("transform", `translate(${c.x},${c.y}) rotate(${c.a})`); }
function drive(c, pts, speed = 150) { return new Promise(res => { let i = 0, last = performance.now();
  function step(t) { let remain = speed * (t - last) / 1000; last = t;
    while (remain > 0 && i < pts.length) { const [tx,ty] = pts[i], dx = tx - c.x, dy = ty - c.y, d = Math.hypot(dx,dy);
      if (d < 0.01) { i++; continue; } c.a = Math.atan2(dy,dx) * 180 / Math.PI;
      if (d <= remain) { c.x = tx; c.y = ty; remain -= d; i++; } else { c.x += dx / d * remain; c.y += dy / d * remain; remain = 0; } }
    place(c); if (i < pts.length) requestAnimationFrame(step); else res(); }
  requestAnimationFrame(step); }); }

async function carArrives() {
  if (entering || entryState !== "IDLE") return;
  entering = true; render();
  const c = makeCar(); place(c);
  await drive(c, [[60, AISLE_Y]]);
  $("beamIn").setAttribute("opacity", 1); log("Entry sensor: car detected");
  if (available().length === 0) {
    entryState = "FULL"; log("No spot available — 3 short beeps, barrier stays closed"); render();
    for (let i = 0; i < 3; i++) { buzz = true; render(); await sleep(150); buzz = false; render(); await sleep(150); }
    await drive(c, [[-80, AISLE_Y]]); c.g.remove(); $("beamIn").setAttribute("opacity", 0);
    entryState = "IDLE"; entering = false; render(); return;
  }
  entryState = "BUZZING"; buzz = true; render(); log("Buzzer ON (3 s)");
  await sleep(BUZZ_MS);
  buzz = false; entryState = "OPEN"; const s = assignSpot(); log("Entry barrier OPEN"); render();
  await sleep(700);
  $("beamIn").setAttribute("opacity", 0);
  setTimeout(() => { entryState = "IDLE"; log("Entry barrier CLOSED"); render(); }, CLEAR_MS);
  entering = false;
  const p = SPOT_POS[s];
  await drive(c, [[p.x, AISLE_Y], [p.x, p.y]]);
  parked[s] = c; setSpotSensor(s, true);
}
async function carLeaves(s) {
  if (exitBusy) return;
  if (s === undefined) { const list = [0,1,2,3].filter(i => parked[i]); if (!list.length) return; s = list[Math.floor(Math.random() * list.length)]; }
  if (!parked[s]) return;
  exitBusy = true; const c = parked[s]; parked[s] = null; render();
  await drive(c, [[c.x, (c.y + AISLE_Y) / 2]]);
  setSpotSensor(s, false);
  await drive(c, [[c.x, AISLE_Y], [740, AISLE_Y]]);
  $("beamOut").setAttribute("opacity", 1); log("Exit sensor: car detected");
  exitOpen = true; log("Exit barrier OPEN"); render();
  await sleep(700);
  $("beamOut").setAttribute("opacity", 0);
  setTimeout(() => { exitOpen = false; exitBusy = false; log("Exit barrier CLOSED"); render(); }, CLEAR_MS);
  await drive(c, [[1020, AISLE_Y]]); c.g.remove();
}
$("btnIn").onclick = carArrives; $("btnOut").onclick = () => carLeaves();
render(); timers(); log("System ready — RGB LEDs off, W1–W5 ON");
</script>
"""

page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Automated parking — Arduino wiring and prototype</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:0;background:#f4f5f7;color:#111827}}
main{{max-width:1300px;margin:0 auto;padding:28px 20px 60px}} section{{background:#fff;border:1px solid #e4e4e7;border-radius:14px;padding:20px;margin-bottom:22px}}
h1{{margin:0 0 6px}} h2{{margin:0 0 12px}} h3{{margin:14px 0 6px;font-size:14px;color:#334155}} svg{{width:100%;height:auto;display:block}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{text-align:left;padding:6px 9px;border-bottom:1px solid #eceef1}} th{{background:#f8fafc}}
ul{{margin:0;padding-left:20px}} li{{margin:4px 0}}
.controls{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:12px}}
button{{font:inherit;font-weight:700;padding:9px 14px;border-radius:9px;border:1px solid #1d4ed8;background:#2563eb;color:#fff;cursor:pointer}}
button:disabled{{background:#cbd5e1;border-color:#cbd5e1;cursor:not-allowed}} #stateLine{{color:#475569;font-weight:600}}
.protowrap{{display:grid;grid-template-columns:minmax(0,1fr) 330px;gap:16px}} @media (max-width:980px){{.protowrap{{grid-template-columns:1fr}}}}
#lot{{border-radius:10px}} .panel{{font-size:13px}} .g{{color:#16a34a}} .w{{color:#a16207}}
.chip{{display:inline-block;padding:4px 8px;margin:2px;border-radius:999px;background:#ecfdf5;color:#065f46;font-weight:700;font-size:12px}}
.chip.occupied{{background:#fee2e2;color:#991b1b}} .chip.reserved{{background:#fef9c3;color:#854d0e}} .hint{{color:#64748b;font-size:13px}}
#log{{padding-left:18px;margin:0;max-height:220px;overflow:auto}} #log li{{margin:2px 0}} #timers{{font-weight:600}}</style></head><body><main>
<h1>Automated parking — Arduino UNO + Sensor Shield V5</h1>
<p>Entry sensor → buzzer 3 s → entry barrier opens and one random free spot is assigned (RGB green 10 s, white LEDs guide) → white LEDs reset 3 s later · Exit sensor → exit barrier opens.</p>
{proto}
<section><h2>Wiring diagram</h2>{svg}</section>
<section><h2>Pin-by-pin wiring table</h2><table><tr><th></th><th>Component</th><th>Pin / wire</th><th>Connect to</th><th>Group</th></tr>{tr}</table></section>
<section><h2>LED behaviour (Arduino and prototype)</h2><table>
<tr><th>Phase</th><th>RGB S1–S4</th><th>W1 entrance</th><th>W2 (S1/S3)</th><th>W3 (S2/S4)</th><th>W4, W5 exit</th></tr>
<tr><td>Initial / idle</td><td>all off</td><td>ON</td><td>ON</td><td>ON</td><td>ON</td></tr>
<tr><td>Spot assigned (0–10 s)</td><td>assigned spot green, others off</td><td>ON</td><td>ON only if S1/S3</td><td>ON only if S2/S4</td><td>off</td></tr>
<tr><td>10–13 s (wait)</td><td>all off</td><td>ON</td><td colspan="2">guidance kept</td><td>off</td></tr>
<tr><td>After 13 s (reset)</td><td>all off</td><td>ON</td><td>ON</td><td>ON</td><td>ON</td></tr></table></section>
<section><h2>Notes</h2><ul>
<li><b>Shield headers:</b> each pin column has <b>G</b> (GND), <b>V</b> (5V), <b>S</b> (signal). Keep the shield's <b>SEL jumper on</b> so V = Arduino 5V for the sensors and the buzzer.</li>
<li><b>Servos</b> are powered from the breadboard (MB102 + 5V 2A adapter); only their orange signal wire goes to the shield.</li>
<li><b>Common ground:</b> the A4 header G pin is wired to the breadboard − rail.</li>
<li><b>RGB LEDs:</b> only the green leg is wired (with its 220 Ω resistor); the longest leg (−) goes to the − rail; R and B stay unconnected.</li>
<li><b>Availability:</b> each spot has its own sensor (S1, S2: HC-SR04 with Trig and Echo joined; S3: FC-51; S4: KY-033). A spot is assigned only if its sensor sees no car and it is not already reserved for a car on its way (reservation ends when the car parks, or after 30 s). If no spot is available, the buzzer beeps 3 times and the barrier stays closed.</li>
<li>A0–A5 are used as digital pins 14–19. W1 is wired to 5V (always ON); W4 and W5 share A2, each with its own 220 Ω resistor.</li><li><b>HC-SR04 single-pin mode:</b> join Trig and Echo on the module with a short wire. If one of your modules does not work that way, tell me and the pins will be reassigned.</li>
</ul></section></main></body></html>"""
open(sys.argv[2], "w", encoding="utf-8").write(page)
print("ok")

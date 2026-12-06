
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

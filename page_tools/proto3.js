
const NS = "http://www.w3.org/2000/svg";
// ---- same constants as parking_esp32.ino ----
const BUZZ_MS = 3000, CLEAR_MS = 2000, RESERVE_MS = 30000, RESET_WAIT_MS = 3000, BLINK_MS = 400;
const SPOT_X = [260, 380, 500], PARK_Y = 450, AISLE_Y = 330, LEFT_X = 110, RIGHT_X = 650, SPOT_TOP = 382;
const RGB_PIN = [["GPIO4","GPIO16"],["GPIO17","GPIO5"],["GPIO14","GPIO26"]];
const REGISTERED = ["AB123", "CD456", "EF789"];   // plates in the database (demo)
const PLATE_WAIT_MS = 3000;
const SENSOR = [{type:"HC-SR04", pin:"GPIO13 / 39"}, {type:"FC-51", pin:"GPIO32"}, {type:"Sharp IR", pin:"GPIO33"}];
const WHITE = [{n:"W1",pin:"5V",role:"entrance"},{n:"W2",pin:"GPIO23",role:"in front of P1"},{n:"W3",pin:"GPIO15",role:"in front of P2"},
               {n:"W4",pin:"GPIO2",role:"in front of P3"},{n:"W5",pin:"GPIO27",role:"exit"}];

// ---- state (mirrors the ESP32 variables) ----
let occupied = [false,false,false], reserved = [false,false,false], reservedAt = [0,0,0];
let parked = [null,null,null];
let guideSpot = -1, resetAt = 0, resetPending = false;
let white = [1,1,1,1,1];
let entryState = "IDLE", entering = false, exitOpen = false, exitBusy = false, buzz = false;

const $ = id => document.getElementById(id);
const sleep = ms => new Promise(r => setTimeout(r, ms));
function log(msg) { const li = document.createElement("li"); li.textContent = `${new Date().toLocaleTimeString()} — ${msg}`;
  $("log").prepend(li); while ($("log").children.length > 16) $("log").lastChild.remove(); }
const available = () => [0,1,2].filter(i => !occupied[i] && !reserved[i]);

function spotColor(i, now) {
  if (occupied[i]) return "green";
  if (reserved[i]) return Math.floor(now / BLINK_MS) % 2 ? "blue" : "off";
  return "blue";
}
function render() {
  const now = performance.now();
  for (let i = 0; i < 3; i++) {
    const c = spotColor(i, now), fill = c === "green" ? "#22c55e" : c === "blue" ? "#3b82f6" : "#1e293b";
    $("rgb"+i).setAttribute("fill", fill); $("rgbhalo"+i).setAttribute("fill", fill); $("rgbhalo"+i).setAttribute("opacity", c === "off" ? 0 : .9);
    $("sens"+i).setAttribute("fill", occupied[i] ? "#dc2626" : "#1d4ed8");
    $("spot"+i).setAttribute("stroke", reserved[i] ? "#fde047" : "#f8fafc");
  }
  white.forEach((on,i) => { $("w"+i).setAttribute("fill", on ? "#fffbe6" : "#6b7280"); $("whalo"+i).setAttribute("opacity", on ? .95 : 0); });
  if (guideSpot >= 0) { $("arrow").setAttribute("d", `M${LEFT_X},125 V${AISLE_Y} H${SPOT_X[guideSpot]} V${SPOT_TOP}`); $("arrow").setAttribute("opacity", .9); }
  else $("arrow").setAttribute("opacity", 0);
  $("armIn").style.transform = entryState === "OPEN" ? "rotate(-90deg)" : "rotate(0deg)";
  $("armOut").style.transform = exitOpen ? "rotate(90deg)" : "rotate(0deg)";
  $("buzzWave").setAttribute("opacity", buzz ? 1 : 0);
  let rows = "<tr><th>LED</th><th>Pins</th><th>State</th></tr>";
  for (let i = 0; i < 3; i++) { const c = occupied[i] ? '<b class="g">GREEN (parked)</b>' : reserved[i] ? '<b class="b">BLUE flashing (assigned)</b>' : '<b class="b">BLUE (free)</b>';
    rows += `<tr><td>P${i+1} RGB</td><td>${RGB_PIN[i][0]} blue · ${RGB_PIN[i][1]} green</td><td>${c}</td></tr>`; }
  WHITE.forEach((w,i) => rows += `<tr><td>${w.n} (${w.role})</td><td>${w.pin}</td><td>${white[i] ? '<b class="w">ON</b>' : "off"}</td></tr>`);
  $("ledTable").innerHTML = rows;
  $("spotGrid").innerHTML = [0,1,2].map(i => { const st = occupied[i] ? "occupied" : reserved[i] ? "reserved" : "free";
    return `<span class="chip ${st}">P${i+1} · ${SENSOR[i].type} (${SENSOR[i].pin}): ${st}</span>`; }).join("");
  $("stateLine").textContent = `Entry: ${entryState} · Exit barrier: ${exitOpen ? "OPEN" : "closed"}`;
  $("btnIn").disabled = entering || entryState !== "IDLE";
  $("btnUnknown").disabled = entering || entryState !== "IDLE";
  $("btnOut").disabled = exitBusy || !parked.some(Boolean);
}
function lcd(a, b) { $("lcd1").textContent = a; $("lcd2").textContent = b; $("lcdMirror").textContent = a + "  |  " + b; }
function lcdDefault() { lcd("Approchez-vous", "jusqu'a sonnerie"); }
function whiteInitial() { white = [1,1,1,1,1]; guideSpot = -1; }
function whiteGuide(s) { white = [1, s === 0 ? 1 : 0, s === 1 ? 1 : 0, s === 2 ? 1 : 0, 0]; guideSpot = s; }
function setSpotSensor(i, occ) {
  if (occupied[i] === occ) return;
  occupied[i] = occ;
  log(`Spot sensor P${i+1} (${SENSOR[i].type}): ${occ ? "car detected → GREEN" : "no car → BLUE"}`);
  if (occ && reserved[i]) { reserved[i] = false; if (guideSpot === i) { resetPending = true; resetAt = performance.now() + RESET_WAIT_MS; } }
}
setInterval(() => {
  const now = performance.now();
  for (let i = 0; i < 3; i++) if (reserved[i] && now - reservedAt[i] >= RESERVE_MS) { reserved[i] = false; if (guideSpot === i) whiteInitial(); log(`P${i+1} reservation expired`); }
  if (resetPending && now >= resetAt) { resetPending = false; whiteInitial(); log("White LEDs reset (all ON)"); }
  if (guideSpot >= 0) { const st = Math.floor(now / 250) % (guideSpot + 1); for (let i = 0; i < 3; i++) white[i + 1] = i === guideSpot || i === st ? 1 : 0; render(); }   // guide wave toward the spot
  render();
  $("timers").textContent = guideSpot >= 0 ? (resetPending ? `Car parked in P${guideSpot+1} — white LEDs reset in ${((resetAt - now)/1000).toFixed(1)} s`
      : `Guiding to P${guideSpot+1} (blue flashing) — reservation ends in ${((RESERVE_MS - (now - reservedAt[guideSpot]))/1000).toFixed(0)} s`)
      : "Idle — W1–W5 ON, free spots blue";
}, 100);

// ---- cars ----
const COLORS = ["#3b82f6", "#ef4444", "#f59e0b", "#10b981", "#a855f7", "#f1f5f9"];
function makeCar(plate) { const g = document.createElementNS(NS, "g"); g.style.cursor = "pointer"; $("cars").appendChild(g);
  const col = COLORS[Math.floor(Math.random() * COLORS.length)];
  g.innerHTML = `CARSHAPE`.replace("{col}", col) + `<rect x="24" y="-7" width="7" height="14" rx="1" fill="#fff" stroke="#111" stroke-width=".8"/>`;
  g.dataset.plate = plate;
  const c = {g, x: LEFT_X, y: -50, a: 90};
  g.addEventListener("click", () => { const s = parked.indexOf(c); if (s >= 0) carLeaves(s); });
  return c; }
function place(c) { c.g.setAttribute("transform", `translate(${c.x},${c.y}) rotate(${c.a})`); }
function drive(c, pts, speed = 160) { return new Promise(res => { let i = 0, last = performance.now();
  function step(t) { let remain = speed * (t - last) / 1000; last = t;
    while (remain > 0 && i < pts.length) { const [tx,ty] = pts[i], dx = tx - c.x, dy = ty - c.y, d = Math.hypot(dx,dy);
      if (d < 0.01) { i++; continue; } c.a = Math.atan2(dy,dx) * 180 / Math.PI;
      if (d <= remain) { c.x = tx; c.y = ty; remain -= d; i++; } else { c.x += dx/d*remain; c.y += dy/d*remain; remain = 0; } }
    place(c); if (i < pts.length) requestAnimationFrame(step); else res(); }
  requestAnimationFrame(step); }); }

async function carArrives(plate) {
  if (entering || entryState !== "IDLE") return;
  entering = true; render();
  const c = makeCar(plate); place(c);
  await drive(c, [[LEFT_X, 5]]);
  $("beamIn").setAttribute("opacity", 1); log(`Entry sensor: car detected — plate request sent to the laptop`);
  entryState = "CHECKING"; buzz = true; lcd("Lecture plaque", "Patientez...");
  $("camCone").setAttribute("opacity", .25);
  await sleep(PLATE_WAIT_MS);
  buzz = false; $("camCone").setAttribute("opacity", 0);
  const known = REGISTERED.includes(plate);
  log(`YOLO + OCR read "${plate}" → ${known ? "registered ✔" : "NOT registered ✘"}`);
  if (!known || available().length === 0) {
    entryState = "REFUSED";
    if (!known) lcd("Plaque inconnue", "Veuillez partir"); else lcd("Parking complet", "Veuillez partir");
    log(known ? "Parking full — barrier stays closed" : "Unknown plate — barrier stays closed");
    await sleep(1500);
    await drive(c, [[LEFT_X, -80]]); c.g.remove(); $("beamIn").setAttribute("opacity", 0);
    entryState = "IDLE"; entering = false; lcdDefault(); return;
  }
  const a = available(), s = a[Math.floor(Math.random() * a.length)];
  reserved[s] = true; reservedAt[s] = performance.now(); resetPending = false; whiteGuide(s);
  entryState = "OPEN"; lcd(`Bienvenue ${plate}`, `Votre place: P${s+1}`);
  log(`Entry barrier OPEN — assigned P${s+1}: blue flashing, W${s+2} guides, other spot LEDs + W5 off`);
  await sleep(700);
  $("beamIn").setAttribute("opacity", 0);
  setTimeout(() => { entryState = "IDLE"; lcdDefault(); log("Entry barrier CLOSED — LCD back to default"); }, CLEAR_MS);
  entering = false;
  await drive(c, [[LEFT_X, AISLE_Y], [SPOT_X[s], AISLE_Y], [SPOT_X[s], PARK_Y]]);
  parked[s] = c; setSpotSensor(s, true);
}
async function carLeaves(s) {
  if (exitBusy) return;
  if (s === undefined) { const l = [0,1,2].filter(i => parked[i]); if (!l.length) return; s = l[Math.floor(Math.random() * l.length)]; }
  if (!parked[s]) return;
  exitBusy = true; const c = parked[s]; parked[s] = null;
  await drive(c, [[SPOT_X[s], 400]]);
  setSpotSensor(s, false);
  await drive(c, [[SPOT_X[s], AISLE_Y], [RIGHT_X, AISLE_Y], [RIGHT_X, 140]]);
  $("beamOut").setAttribute("opacity", 1); exitOpen = true; log("Exit sensor: car detected — exit barrier OPEN");
  await sleep(700);
  $("beamOut").setAttribute("opacity", 0);
  setTimeout(() => { exitOpen = false; exitBusy = false; log("Exit barrier CLOSED"); }, CLEAR_MS);
  await drive(c, [[RIGHT_X, -70]]); c.g.remove();
}
$("btnIn").onclick = () => carArrives(REGISTERED[Math.floor(Math.random() * REGISTERED.length)]);
$("btnUnknown").onclick = () => carArrives("XY999"); $("btnOut").onclick = () => carLeaves();
render(); log("System ready — P1–P3 blue, W1–W5 ON");

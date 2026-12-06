// Physical world of the tabletop prototype: layout (cm), car paths, kinematic cars,
// servo barriers, and the sensor models the firmware reads.
// Coordinates: x to the right, z "down" the board (south), y up. 1 unit = 1 cm.

import { CatmullRomCurve3, Vector3 } from 'three';

export const L = {
  board: { x0: 0, x1: 80, z0: -24, z1: 56 },
  entryX: 12, exitX: 68, laneZ: 28, laneHalf: 5,
  spotX: [30, 42, 54], spotHalfW: 5.5, spotZ0: 33.5, spotZ1: 50.5, parkZ: 43.5,
  entryBarrier: { postX: 18.2, z: 15, x0: 6.4, x1: 18.2 },   // arm spans the entry lane
  exitBarrier: { postX: 61.8, z: 13, x0: 61.8, x1: 73.6 },   // arm spans the exit lane
  entrySensor: { x: 6.2, z: 10.5, dir: [1, 0] },             // HC-SR04 on the west kerb, looking across
  exitSensor: { x: 73.8, z: 17.5, dir: [-1, 0] },            // HC-SR04 on the east kerb, looking across
  spotSensor: [                                              // at the back of each spot, looking at the lane
    { x: 28.2, z: 50.6, dir: [0, -1], kind: 'HC-SR04' },
    { x: 42.0, z: 50.6, dir: [0, -1], kind: 'FC-51' },
    { x: 54.0, z: 50.6, dir: [0, -1], kind: 'Sharp' },
  ],
  rgb: [[33.8, 51.2], [45.8, 51.2], [57.8, 51.2]],
  white: { W1: [5.4, 21], W2: [25.6, 33.2], W3: [37.6, 33.2], W4: [49.6, 33.2], W5: [74.6, 22] },
  lcd: { x: 21.5, z: 18.5 },
  phone: { x: 0.8, z: 29 },
  buzzer: { x: 4.2, z: 13.6 },
  esp32: { x: 40, z: 9 },
};

export const CAR = { len: 8, wid: 4.2, height: 3.0, wheelBase: 5.0 };

// ---------- small seeded RNG (mulberry32) ----------
export function makeRng(seed) {
  let a = seed >>> 0;
  const next = () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return { next, int: (n) => Math.floor(next() * n), gauss: () => (next() + next() + next() - 1.5) / 1.5 };
}

// ---------- Paths ----------
export class Path {
  constructor(points) {
    const pts = points.map(([x, z]) => new Vector3(x, 0, z));
    const curve = new CatmullRomCurve3(pts, false, 'centripetal');
    const n = Math.max(40, Math.ceil(curve.getLength() * 4));
    this.pts = curve.getSpacedPoints(n).map((v) => [v.x, v.z]);
    this.cum = [0];
    for (let i = 1; i < this.pts.length; i++) {
      const [ax, az] = this.pts[i - 1], [bx, bz] = this.pts[i];
      this.cum.push(this.cum[i - 1] + Math.hypot(bx - ax, bz - az));
    }
    this.length = this.cum[this.cum.length - 1];
  }
  _seg(s) {
    s = Math.max(0, Math.min(this.length, s));
    let lo = 0, hi = this.cum.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (this.cum[m] <= s) lo = m; else hi = m; }
    const span = this.cum[hi] - this.cum[lo] || 1;
    return { i: lo, f: (s - this.cum[lo]) / span };
  }
  point(s) {
    const { i, f } = this._seg(s);
    const a = this.pts[i], b = this.pts[Math.min(i + 1, this.pts.length - 1)];
    return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
  }
  tangent(s) {
    const d = 0.6;
    const a = this.point(Math.max(0, s - d)), b = this.point(Math.min(this.length, s + d));
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return [(b[0] - a[0]) / l, (b[1] - a[1]) / l];
  }
}

// Path builders. `from` = car's current [x,z] and heading so paths start where the car is.
export const P = {
  entryApproach: () => new Path([[L.entryX, -22], [L.entryX, -10], [L.entryX, 2], [L.entryX, 10.6]]),
  // continue from the stop at the barrier to a spot
  entryToSpot: (car, i) => {
    const cx = L.spotX[i];
    return new Path([car.pos, [L.entryX, car.pos[1] + 4], [L.entryX, 20], [13.8, 25.4], [18, 28], [cx - 9, 28], [cx - 4, 29.4], [cx - 0.6, 34], [cx, 38.5], [cx, L.parkZ]]);
  },
  entryToLaneStop: (car, x) => new Path([car.pos, [L.entryX, car.pos[1] + 4], [L.entryX, 20], [13.8, 25.4], [18, 28], [x - 4, 28], [x, 28]]),
  laneToSpot: (car, i) => {
    const cx = L.spotX[i];
    return new Path([car.pos, [car.pos[0] + 2, 28], [cx - 9, 28], [cx - 4, 29.4], [cx - 0.6, 34], [cx, 38.5], [cx, L.parkZ]]);
  },
  // reverse out of spot i back onto the lane (car keeps facing +x at the end)
  reverseOut: (i) => {
    const cx = L.spotX[i];
    return new Path([[cx, L.parkZ], [cx, 37], [cx - 0.8, 33], [cx - 4.5, 29.3], [cx - 10, 28]]);
  },
  // from anywhere on the lane to the exit and off the board
  laneToExit: (car) => new Path([car.pos, [car.pos[0] + 3, 28], [57, 28], [63.6, 26.2], [67.3, 21.5], [L.exitX, 16], [L.exitX, 4], [L.exitX, -10], [L.exitX, -24]]),
  // refused car: back up the entry road and off the board
  backOut: (car) => new Path([car.pos, [L.entryX, car.pos[1] - 6], [L.entryX, -8], [L.entryX, -26]]),
  backOff: (car, dz) => new Path([car.pos, [L.entryX, car.pos[1] - dz / 2], [L.entryX, car.pos[1] - dz]]),
};

// ---------- Geometry helpers ----------
function rectContains(rect, x, z, pad = 0) {
  const dx = x - rect.cx, dz = z - rect.cz;
  const u = dx * rect.ux + dz * rect.uz, v = -dx * rect.uz + dz * rect.ux;
  return Math.abs(u) <= rect.hl + pad && Math.abs(v) <= rect.hw + pad;
}

// Ray (origin o, dir d) vs oriented rectangle: distance to first hit or Infinity.
function rayRect(ox, oz, dx, dz, rect) {
  // to rect local frame
  const rx = ox - rect.cx, rz = oz - rect.cz;
  const lox = rx * rect.ux + rz * rect.uz, loz = -rx * rect.uz + rz * rect.ux;
  const ldx = dx * rect.ux + dz * rect.uz, ldz = -dx * rect.uz + dz * rect.ux;
  let tmin = -Infinity, tmax = Infinity;
  for (const [o, d, h] of [[lox, ldx, rect.hl], [loz, ldz, rect.hw]]) {
    if (Math.abs(d) < 1e-9) { if (Math.abs(o) > h) return Infinity; continue; }
    let t1 = (-h - o) / d, t2 = (h - o) / d;
    if (t1 > t2) [t1, t2] = [t2, t1];
    tmin = Math.max(tmin, t1); tmax = Math.min(tmax, t2);
    if (tmin > tmax) return Infinity;
  }
  if (tmax < 0) return Infinity;
  return Math.max(0, tmin);
}

// ---------- Car ----------
let carSerial = 0;
export class Car {
  constructor({ id, plate, color, script = [], spot = null, hidden = false, dirtyPlate = false }) {
    this.id = id || 'car' + (++carSerial);
    this.plate = plate; this.color = color; this.dirtyPlate = dirtyPlate;
    this.script = script.slice(); this.action = null; this.actionT0 = 0;
    this.path = null; this.s = 0; this.v = 0; this.dirSign = 1;
    this.pos = [L.entryX, -22]; this.heading = [0, 1];
    this.visible = !hidden; this.done = false;
    this.odometer = 0; this.steer = 0; this.braking = false; this.reversing = false;
    this.assigned = -1; this.flags = {};
    if (spot !== null && spot !== undefined) {   // pre-parked car
      this.pos = [L.spotX[spot], L.parkZ]; this.heading = [0, 1]; this.visible = true;
    }
  }
  rect(pad = 0) {
    return { cx: this.pos[0], cz: this.pos[1], ux: this.heading[0], uz: this.heading[1], hl: CAR.len / 2 + pad, hw: CAR.wid / 2 + pad };
  }
  front() { return [this.pos[0] + this.heading[0] * CAR.len / 2, this.pos[1] + this.heading[1] * CAR.len / 2]; }
}

// ---------- World ----------
export class World {
  constructor({ seed = 1 } = {}) {
    this.cars = [];
    this.rng = makeRng(seed * 7919 + 13);
    this.gate = { entry: 0, exit: 0 };            // actual servo angles (deg)
    this.gateTarget = { entry: 0, exit: 0 };
    this.gateMoving = { entry: false, exit: false };
    this.sensorLast = { ENTRY: 999, EXIT: 999, P1: 999, P2: 1, P3: 600, P2cm: 999, P3cm: 999 };
  }

  addCar(car) { this.cars.push(car); return car; }
  visibleCars() { return this.cars.filter((c) => c.visible && !c.done); }

  barrierRects() {
    const out = [];
    const mk = (b, angle) => {
      if (angle >= 70) return;
      out.push({ cx: (b.x0 + b.x1) / 2, cz: b.z, ux: 1, uz: 0, hl: (b.x1 - b.x0) / 2, hw: 0.5 });
    };
    mk(L.entryBarrier, this.gate.entry);
    mk(L.exitBarrier, this.gate.exit);
    return out;
  }

  // ---------- sensors (what the firmware reads) ----------
  ray(sensor, spreadDeg = 7) {
    let best = Infinity;
    const [dx, dz] = sensor.dir;
    for (const a of [-spreadDeg, 0, spreadDeg]) {
      const r = (a * Math.PI) / 180, c = Math.cos(r), s = Math.sin(r);
      const rx = dx * c - dz * s, rz = dx * s + dz * c;
      for (const car of this.visibleCars()) best = Math.min(best, rayRect(sensor.x, sensor.z, rx, rz, car.rect()));
    }
    return best;
  }
  noise(sd) { return this.rng.gauss() * sd; }

  hcsr04(sensor, emptyCm) {
    const d = this.ray(sensor, 7.5);                    // ~15 deg beam
    const cm = d === Infinity ? emptyCm : d + 0.3 + this.noise(0.15);
    // firmware: us / 58 with integer division
    const us = Math.max(0, cm * 58);
    return Math.floor(us / 58);
  }

  readCm(which) {
    let v;
    if (which === 'ENTRY') v = this.hcsr04(L.entrySensor, 31);     // empty: sees the LCD stand across the road
    else if (which === 'EXIT') v = this.hcsr04(L.exitSensor, 29);
    else v = this.hcsr04(L.spotSensor[0], 23);                    // P1 empty: sees the far kerb
    this.sensorLast[which] = v;
    return v;
  }
  digitalRead(pin) {      // FC-51 obstacle module on P2: output LOW when something is within ~6 cm
    const d = this.ray(L.spotSensor[1], 4);
    this.sensorLast.P2cm = d;
    const v = d < 6 ? 0 : 1;
    this.sensorLast.P2 = v;
    return v;
  }
  analogMv(pin) {         // Sharp GP2Y0A41SK0F (4-30 cm) on P3: V ~= 13 V.cm / (d + 0.42)
    const d = this.ray(L.spotSensor[2], 3);
    this.sensorLast.P3cm = d;
    const dist = d === Infinity ? 30 : Math.max(2.5, d + 0.6);
    let mv = 13000 / (dist + 0.42) + this.noise(18);
    mv = Math.max(280, Math.min(3150, Math.round(mv)));
    this.sensorLast.P3 = mv;
    return mv;
  }

  // ---------- servo barriers ----------
  updateGates(dt) {
    const rate = 360; // deg/s (SG90 with a light arm)
    for (const g of ['entry', 'exit']) {
      const diff = this.gateTarget[g] - this.gate[g];
      const step = rate * dt / 1000;
      this.gateMoving[g] = Math.abs(diff) > 0.01;
      this.gate[g] = Math.abs(diff) <= step ? this.gateTarget[g] : this.gate[g] + Math.sign(diff) * step;
    }
  }

  // ---------- cars ----------
  // distance along the car's path until it would touch an obstacle (other car / closed barrier)
  freeDistance(car, maxLook = 14) {
    if (!car.path) return Infinity;
    const others = this.visibleCars().filter((c) => c !== car).map((c) => c.rect(0.5));
    const bars = this.barrierRects();
    const sign = car.dirSign;
    for (let k = 0.5; k <= maxLook; k += 0.5) {
      const s = car.s + k;
      if (s > car.path.length) break;
      const p = car.path.point(s), t = car.path.tangent(s);
      const fx = p[0] + t[0] * (CAR.len / 2) * 1, fz = p[1] + t[1] * (CAR.len / 2);   // leading edge in travel direction
      const lx = -t[1] * CAR.wid * 0.45, lz = t[0] * CAR.wid * 0.45;
      const probes = [[fx, fz], [fx + lx, fz + lz], [fx - lx, fz - lz]];
      for (const [x, z] of probes) {
        for (const r of others) if (rectContains(r, x, z)) return k - 0.5;
        for (const r of bars) if (rectContains(r, x, z, 0.2)) return k - 0.5;
      }
      void sign;
    }
    return Infinity;
  }

  moveCar(car, dt, { maxSpeed, stopNow }) {
    const sec = dt / 1000;
    const remaining = car.path.length - car.s;
    const free = this.freeDistance(car);
    const decel = 22, accel = 14;
    let target = maxSpeed;
    target = Math.min(target, Math.sqrt(2 * decel * Math.max(0, remaining)));
    target = Math.min(target, Math.sqrt(2 * decel * Math.max(0, free - 0.4)));
    if (stopNow) target = 0;
    if (car.v < target) car.v = Math.min(target, car.v + accel * sec);
    else car.v = Math.max(target, car.v - (stopNow ? 30 : decel) * sec);
    car.braking = car.v > 0.05 ? target < car.v - 0.5 : true;
    const ds = Math.min(car.v * sec, remaining);
    car.s += ds; car.odometer += ds * car.dirSign;
    const p = car.path.point(car.s), t = car.path.tangent(car.s);
    // steering angle from path curvature (for the front wheels)
    const t2 = car.path.tangent(Math.min(car.path.length, car.s + 1.5));
    const cross = t[0] * t2[1] - t[1] * t2[0];
    car.steer += ((Math.atan(CAR.wheelBase * cross / 1.5) * car.dirSign) - car.steer) * Math.min(1, sec * 8);
    car.pos = p;
    car.heading = car.dirSign > 0 ? t : [-t[0], -t[1]];
    return car.s >= car.path.length - 1e-3 && car.v < 0.05;
  }
}

// ---------- Laptop (iPhone camera + EasyOCR + plate database) ----------
export class Laptop {
  constructor(world, { online = true, ocrMs = 2200, db }) {
    this.world = world; this.online = online; this.ocrMs = ocrMs; this.db = db;
    this.jobs = [];                  // pending OCR jobs
    this.view = { state: 'idle', plate: '', conf: 0, ok: null, t: 0, carId: null };
  }
  carAtEntry() {
    let best = null, bestZ = -Infinity;
    for (const c of this.world.visibleCars()) {
      if (Math.abs(c.pos[0] - L.entryX) < 4 && c.pos[1] > -2 && c.pos[1] < 16 && c.heading[1] > 0.5) {
        if (c.pos[1] > bestZ) { bestZ = c.pos[1]; best = c; }
      }
    }
    return best;
  }
  onSerial(line, t) {
    const m = /^PLATE_REQ (\d+)/.exec(line);
    if (!m || !this.online) return;
    const car = this.carAtEntry();
    this.jobs.push({ id: +m[1], due: t + this.ocrMs, car });
    this.view = { state: 'reading', plate: '', conf: 0, ok: null, t, carId: car && car.id };
  }
  update(t, send) {
    while (this.jobs.length && this.jobs[0].due <= t) {
      const job = this.jobs.shift();
      const car = job.car && job.car.visible ? job.car : null;
      const plate = car && !car.dirtyPlate ? car.plate.replace(/[^A-Z0-9]/g, '') : '';
      const ok = plate !== '' && Object.prototype.hasOwnProperty.call(this.db, plate);
      const conf = plate ? 0.86 + ((plate.charCodeAt(0) * 7 + plate.length) % 12) / 100 : 0;
      this.view = { state: 'done', plate, conf, ok, t, carId: car && car.id, owner: ok ? this.db[plate] : '' };
      send(`RESULT ${job.id} ${ok ? 1 : 0} ${plate}`);
    }
  }
}

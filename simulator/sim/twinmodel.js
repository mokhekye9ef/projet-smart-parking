// Digital twin of the real prototype: TWIN line parser + the model the 3D scene draws.
// The ESP32 sends one "TWIN ..." line over USB whenever something changes (and every 2 s);
// laptop/plate_server.py relays it on /api/twin. The twin rebuilds the board from those lines only:
// barrier angles, buzzer, LCD text, spot LEDs, white guide LEDs, and cars inferred from the sensors.
// No DOM here: twin.js draws it, test/twin.test.mjs checks it in Node.
import { World, Car, Path, P, L } from './world.js';

// ---------- protocol ----------
export function parseTwin(line) {
  // TWIN <state> <entry angle> <exit angle> <buzzer> <car in> <car out> <occ> <res> <white> <lcd1>|<lcd2>
  if (!line || !line.startsWith('TWIN ')) return null;
  const p = line.split(' ');
  if (p.length < 11) return null;
  const lcd = p.slice(10).join(' ');
  const bar = lcd.indexOf('|');
  const bits = (s) => [...s].map((c) => c === '1');
  const t = {
    state: p[1], entry: +p[2], exit: +p[3], buzzer: p[4] === '1', carIn: p[5] === '1', carOut: p[6] === '1',
    occ: bits(p[7]), res: bits(p[8]), white: bits(p[9]),
    lcd: bar >= 0 ? [lcd.slice(0, bar), lcd.slice(bar + 1)] : [lcd, ''],
  };
  return Number.isFinite(t.entry) && Number.isFinite(t.exit) && t.occ.length === 3 ? t : null;
}

// plate per spot from the ESP32 debug lines (sim mode; the server does the same in live mode)
export class PlateTracker {
  constructor() { this.spots = { 1: '', 2: '', 3: '' }; this.entry = ''; }
  onLine(line) {
    let m;
    if ((m = /^RESULT \d+ [01] (\S+)/.exec(line))) this.entry = m[1];
    else if ((m = /^Plate (\S+) accepted -> P(\d)/.exec(line))) this.spots[m[2]] = m[1];
    else if ((m = /^WRONG_SPOT P(\d) expected P(\d)/.exec(line))) { this.spots[m[1]] = this.spots[m[2]]; this.spots[m[2]] = ''; }
    else if ((m = /^Spot P(\d) free/.exec(line))) this.spots[m[1]] = '';
  }
}

const COLORS = ['#c8102e', '#1f5fbf', '#f2b705', '#1d7a46', '#e8641b', '#138d90', '#e8e8e8', '#6b3fa0'];
const STOP_Z = 7.5;                         // where a car waits at the entry barrier

// ---------- the model the 3D scene reads (same shape as a Simulation: t, rate, fw, world) ----------
export class TwinModel {
  constructor() {
    this.t = 0; this.rate = 1;
    this.world = new World({ seed: 5 });
    this.fw = {
      pins: { blue: [1, 1, 1], green: [0, 0, 0], w: [1, 1, 1], w5: 1 }, buzzerOn: false,
      lcdL1: '', lcdL2: '', entryState: 'IDLE', exitOpen: false, entryGate: 0, exitGate: 0, guideSpot: -1,
    };
    this.s = null;                          // last TWIN state
    this.plates = { 1: '', 2: '', 3: '' }; this.entryPlate = '';
    this.spotCar = [null, null, null];      // car parked in / heading to each spot
    this.entryCar = null;
    this.n = 0;
    this.log = [];                          // what the twin inferred, for the panel
  }

  note(text) { this.log.unshift({ t: new Date().toLocaleTimeString('fr-FR'), text }); this.log.length = Math.min(this.log.length, 12); }

  newCar(plate, pos, heading) {
    const c = new Car({ id: `t${++this.n}-${plate || 'x'}`, plate: plate || '???', color: COLORS[this.n % COLORS.length] });
    c.pos = pos.slice(); c.heading = heading.slice(); c.visible = true;
    this.world.addCar(c);
    return c;
  }
  replate(car, plate) {                     // the plate is baked into the mesh: swap for a new car in place
    if (!car || car.plate === plate || !plate) return car;
    const c = this.newCar(plate, car.pos, car.heading);
    Object.assign(c, { path: car.path, s: car.s, dirSign: car.dirSign, reversing: car.reversing, job: car.job, v: car.v, target: car.target });
    this.remove(car);
    return c;
  }
  remove(car) { if (car) { car.done = true; car.visible = false; car.goneAt = this.t; } }
  drive(car, path, { speed = 11, reverse = false, then = null } = {}) {
    car.path = path; car.s = 0; car.dirSign = reverse ? -1 : 1; car.reversing = reverse;
    car.job = { speed, then, t0: this.t };
  }
  inSpot(car) { return car.pos[1] > 33; }   // in a spot area (below the lane)
  leaveBoard(car) {                         // reverse out of its spot, drive to the exit and off the board
    const i = car.target;
    const out = () => this.drive(car, P.laneToExit(car), { speed: 11, then: () => this.remove(car) });
    if (i >= 0 && this.inSpot(car)) this.drive(car, P.reverseOut(i), { speed: 5, reverse: true, then: out }); else out();
  }
  toSpot(car, i) {                          // from wherever the car is to spot i
    const from = car.target; car.target = i;
    const go = () => this.drive(car, P.laneToSpot(car, i), { speed: 9 });
    if (from >= 0 && this.inSpot(car)) this.drive(car, P.reverseOut(from), { speed: 5, reverse: true, then: go }); else go();
  }

  // ---------- one TWIN line ----------
  apply(s, plates = null, entryPlate = null) {
    if (!s) return;
    const prev = this.s; this.s = s;
    if (plates) this.plates = { ...plates };
    if (entryPlate !== null) this.entryPlate = entryPlate;
    const fw = this.fw;
    fw.entryState = s.state; fw.buzzerOn = s.buzzer; fw.lcdL1 = s.lcd[0]; fw.lcdL2 = s.lcd[1];
    fw.entryGate = s.entry; fw.exitGate = s.exit; fw.exitOpen = s.exit >= 45;
    fw.pins.w = s.white.slice(0, 3).map(Number); fw.pins.w5 = +s.white[3];
    fw.guideSpot = s.white[3] ? -1 : s.white.slice(0, 3).lastIndexOf(true);   // the wave ends on the guided spot
    this.world.gateTarget.entry = s.entry; this.world.gateTarget.exit = s.exit;

    // first line: show what is already there, no animation
    if (!prev) {
      s.occ.forEach((o, i) => { if (o) { const c = this.newCar(this.plates[i + 1], [L.spotX[i], L.parkZ], [0, 1]); c.target = i; this.spotCar[i] = c; } });
      if (s.carIn) this.entryCar = this.newCar(this.entryPlate, [L.entryX, STOP_Z], [0, 1]);
      this.note('Jumeau synchronisé avec la maquette');
      return;
    }
    // a car arrives at the entry
    if (s.carIn && !prev.carIn && !this.entryCar) {
      this.entryCar = this.newCar('', [L.entryX, -18], [0, 1]);
      this.drive(this.entryCar, new Path([[L.entryX, -18], [L.entryX, -6], [L.entryX, STOP_Z]]), { speed: 10 });
      this.note('Voiture détectée à l\'entrée');
    }
    if (this.entryCar && this.entryPlate && s.state !== 'IDLE') this.entryCar = this.replate(this.entryCar, this.entryPlate);
    if (s.state !== prev.state) {
      if (s.state === 'OPEN') this.note(`Accès accordé → P${s.res.indexOf(true) + 1}`);
      if (s.state === 'REFUSED') this.note(`Refus : ${s.lcd[0]}`);
    }
    // the car at the entry leaves the sensor
    if (!s.carIn && prev.carIn && this.entryCar) {
      const car = this.entryCar; this.entryCar = null;
      const spot = fw.guideSpot >= 0 ? fw.guideSpot : s.res.indexOf(true);
      if ((s.state === 'OPEN' || prev.state === 'OPEN') && spot >= 0) {      // drives in to its spot
        car.target = spot; this.spotCar[spot] = car;
        this.drive(car, P.entryToSpot(car, spot), { speed: 11 });
      } else {                                                              // turned back
        this.drive(car, P.backOut(car), { speed: 7, reverse: true, then: () => this.remove(car) });
      }
    }
    // spot sensors
    for (let i = 0; i < 3; i++) {
      if (s.occ[i] && !prev.occ[i]) {
        const heading = this.spotCar.findIndex((c, k) => c && k !== i && !s.occ[k]);
        if (this.spotCar[i]) { /* expected car: it finishes its path */ }
        else if (heading >= 0) {                                            // wrong spot: redirect the guided car
          const car = this.spotCar[heading]; this.spotCar[heading] = null; this.spotCar[i] = car;
          this.toSpot(car, i);
          this.note(`Mauvaise place : P${i + 1} au lieu de P${heading + 1}`);
        } else {                                                            // nothing seen coming: just appears
          const c = this.newCar(this.plates[i + 1], [L.spotX[i], L.parkZ], [0, 1]); c.target = i; this.spotCar[i] = c;
        }
        this.note(`P${i + 1} occupée`);
      }
      if (!s.occ[i] && prev.occ[i] && this.spotCar[i]) {
        const car = this.spotCar[i]; this.spotCar[i] = null;
        this.leaveBoard(car);
        this.note(`P${i + 1} libérée`);
      }
      // a parked car without a known plate gets it as soon as the server knows it
      const c = this.spotCar[i];
      if (c && !c.job && this.plates[i + 1] && c.plate !== this.plates[i + 1]) this.spotCar[i] = this.replate(c, this.plates[i + 1]);
    }
    // reservation over without the spot being taken (after the wrong-spot redirects above): the car gave up
    for (let i = 0; i < 3; i++) {
      if (!s.occ[i] && prev.res[i] && !s.res[i] && this.spotCar[i]) {
        const car = this.spotCar[i]; this.spotCar[i] = null;
        this.leaveBoard(car);
        this.note(`Réservation de P${i + 1} expirée`);
      }
    }
    if (s.exit >= 45 && prev.exit < 45) this.note('Barrière de sortie ouverte');
  }

  // ---------- animation between two lines ----------
  step(dt) {
    this.t += dt;
    const w = this.world, s = this.s;
    w.updateGates(dt);
    if (s) {
      const blinkOn = Math.floor(this.t / 400) % 2 === 1;
      for (let i = 0; i < 3; i++) {
        this.fw.pins.green[i] = +s.occ[i];
        this.fw.pins.blue[i] = +(!s.occ[i] && (!s.res[i] || blinkOn));
      }
      w.sensorLast.P2 = s.occ[1] ? 0 : 1;
    }
    for (const car of w.cars) {
      if (car.done || !car.job) continue;
      const arrived = w.moveCar(car, dt, { maxSpeed: car.job.speed, stopNow: false });
      if (arrived) { const then = car.job.then; car.job = null; car.reversing = false; car.v = 0; if (then) then(car); }
      else if (this.t - car.job.t0 > 30000) this.remove(car);          // stuck (e.g. exit never opened)
    }
    w.cars = w.cars.filter((c) => !c.done || this.t - c.goneAt < 1000);
  }
}

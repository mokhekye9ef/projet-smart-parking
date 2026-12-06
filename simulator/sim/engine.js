// Deterministic simulation: firmware port + physical world + laptop + scenario scripts.
import { Firmware, LOOP_MS, SETUP_MS, C } from './firmware.js';
import { World, Laptop, Car, makeRng } from './world.js';

export const DT = 1000 / 60;            // fixed physics step (ms)
const TAIL_MS = 2500;                   // keep rolling a bit after the scenario ends

export class Simulation {
  constructor(scenario) {
    this.sc = scenario;
    this.t = 0;
    this.rate = 1;
    this.events = [];
    this.serialLog = [];
    this.captions = [];                 // { t, text }
    this.firedCaptions = new Set();
    this.endAt = null;
    this.done = false;

    this.world = new World({ seed: scenario.seed || 1 });
    const fwRng = makeRng((scenario.seed || 1) * 31 + 7);
    this.fw = new Firmware(this.world, { random: (n) => fwRng.int(n), emit: (type, data) => this.onFirmware(type, data) });
    this.laptop = new Laptop(this.world, { online: scenario.laptopOnline !== false, ocrMs: scenario.ocrMs || 2200, db: scenario.db });

    for (const spec of scenario.cars) {
      const car = new Car({ ...spec, hidden: spec.spot === undefined });
      if (spec.spot === undefined) car.visible = false;
      this.world.addCar(car);
    }
    this.ctx = {
      sim: this, fw: this.fw, world: this.world, laptop: this.laptop,
      car: (id) => this.world.cars.find((c) => c.id === id),
      seen: (type, pred) => this.events.some((e) => e.type === type && (!pred || pred(e))),
      count: (type, pred) => this.events.filter((e) => e.type === type && (!pred || pred(e))).length,
      get t() { return this._sim.t; }, _sim: this,
    };
    this.fw.setup();
    this.booted = false;
    this.nextLoop = SETUP_MS;
    this.caption(scenario.captions && scenario.captions.length && !scenario.captions[0].when ? scenario.captions[0].text : '');
  }

  snapshot() {
    const fw = this.fw;
    return {
      lcd: [fw.lcdL1, fw.lcdL2], state: fw.entryState,
      entryGate: fw.entryGate, exitGate: fw.exitGate, buzzer: fw.buzzerOn,
      leds: { blue: fw.pins.blue.slice(), green: fw.pins.green.slice(), W1: 1, W2: fw.pins.w[0], W3: fw.pins.w[1], W4: fw.pins.w[2], W5: fw.pins.w5 },
      occupied: fw.occupied.slice(), reserved: fw.reserved.slice(),
    };
  }

  log(type, data) {
    const e = { t: Math.round(this.t), millis: Math.round(this.fw.now), type, ...data };
    if (type !== 'pin') e.snapshot = this.snapshot();
    this.events.push(e);
    return e;
  }

  onFirmware(type, data) {
    if (type === 'serial') {
      this.serialLog.push({ t: this.t, dir: 'out', line: data.line });
      this.laptop.onSerial(data.line, this.t);
    }
    if (type === 'answerIgnored') this.serialLog.push({ t: this.t, dir: 'note', line: `(RESULT ${data.id} ignored: state ${data.state})` });
    this.log(type, data);
  }

  caption(text) {
    if (!text) return;
    if (this.captions.length && this.captions[this.captions.length - 1].text === text) return;
    this.captions.push({ t: this.t, text });
  }

  currentCaption() {
    return this.captions.length ? this.captions[this.captions.length - 1] : null;
  }

  // ---------- car scripts ----------
  runCar(car, dt) {
    if (car.done) return;
    for (let guard = 0; guard < 12; guard++) {
      if (!car.action) {
        if (!car.script.length) { car.v = 0; return; }
        car.action = { ...car.script.shift() };
        car.actionT0 = this.t;
        this.startAction(car, car.action);
      }
      if (!this.tickAction(car, car.action, dt)) return;
      car.action = null;
    }
  }

  startAction(car, a) {
    if (a.do === 'drive') {
      const path = typeof a.path === 'function' ? a.path(this.ctx, car) : a.path;
      car.path = path; car.s = 0; car.dirSign = a.reverse ? -1 : 1;
      car.reversing = !!a.reverse;
      if (!car.visible) { car.visible = true; car.v = a.entrySpeed || a.speed || 9; }
      const p = path.point(0), t = path.tangent(0);
      car.pos = p; car.heading = car.dirSign > 0 ? t : [-t[0], -t[1]];
      a.stopping = false;
    }
  }

  tickAction(car, a, dt) {
    switch (a.do) {
      case 'drive': {
        if (a.stopWhen && !a.stopping && a.stopWhen(this.ctx, car)) a.stopping = true;
        const hold = a.holdWhen ? a.holdWhen(this.ctx, car) : false;
        const arrived = this.world.moveCar(car, dt, { maxSpeed: a.speed || 11, stopNow: a.stopping || hold });
        if (a.stopping && car.v < 0.05) { car.reversing = false; return true; }
        if (arrived) {
          car.reversing = false; car.v = 0;
          if (a.hideAtEnd) { car.done = true; car.visible = false; this.log('carGone', { car: car.id }); }
          if (a.event) this.log(a.event, { car: car.id });
          return true;
        }
        return false;
      }
      case 'wait': car.v = 0; return this.t - car.actionT0 >= a.ms;
      case 'waitFor': car.v = 0; return !!a.cond(this.ctx, car);
      case 'call': a.fn(this.ctx, car); return true;
      case 'branch': { const more = a.fn(this.ctx, car) || []; car.script.unshift(...more); return true; }
      case 'mark': this.log(a.event, { car: car.id, ...(a.data || {}) }); return true;
      default: return true;
    }
  }

  // ---------- one fixed step ----------
  step() {
    const dt = DT;
    // firmware loop() passes that are due
    while (this.nextLoop <= this.t) {
      if (!this.booted) { this.fw.afterSetup(); this.booted = true; }
      this.fw.loop(this.nextLoop);
      this.nextLoop += LOOP_MS;
    }
    // laptop answers
    this.laptop.update(this.t, (line) => {
      this.serialLog.push({ t: this.t, dir: 'in', line });
      this.fw.serialInbox.push({ t: this.t + 4, line });   // ~40 bytes at 115200 baud
      this.log('laptop', { line, plate: this.laptop.view.plate, ok: this.laptop.view.ok });
    });
    // servos follow the PWM target
    this.world.gateTarget.entry = this.fw.entryGate;
    this.world.gateTarget.exit = this.fw.exitGate;
    this.world.updateGates(dt);
    // cars
    for (const car of this.world.cars) this.runCar(car, dt);
    // narration
    const caps = this.sc.captions || [];
    for (let i = 0; i < caps.length; i++) {
      if (this.firedCaptions.has(i)) continue;
      const c = caps[i];
      if (!c.when) { this.firedCaptions.add(i); continue; }
      if (c.when(this.ctx)) {
        this.firedCaptions.add(i);
        this.caption(typeof c.text === 'function' ? c.text(this.ctx) : c.text);
        if (c.rate) this.rate = c.rate;
      }
    }
    if (this.sc.rate) this.rate = this.sc.rate(this.ctx) || 1;
    // end condition
    if (this.endAt === null && this.sc.end(this.ctx)) { this.endAt = this.t + TAIL_MS; this.log('scenarioEnd', {}); }
    if (this.endAt !== null && this.t >= this.endAt) this.done = true;
    if (this.t > (this.sc.maxMs || 240000)) { this.done = true; this.log('timeout', {}); }
    this.t += dt;
  }

  // advance by `ms` of video time (playback rate applied)
  advance(ms) {
    let budget = ms * this.rate;
    while (budget > 1e-6 && !this.done) { this.step(); budget -= DT; }
  }

  timeline() {
    return {
      scenario: { id: this.sc.id, slug: this.sc.slug, title: this.sc.title },
      constants: C, loopMs: LOOP_MS, setupMs: SETUP_MS, durationMs: Math.round(this.t),
      events: this.events.filter((e) => e.type !== 'pin'),
      serial: this.serialLog.map((s) => ({ t: Math.round(s.t), dir: s.dir, line: s.line })),
      captions: this.captions.map((c) => ({ t: Math.round(c.t), text: c.text })),
    };
  }
}

// Line-by-line JavaScript port of arduino_parking/parking_esp32/parking_esp32.ino
// The port only sees sensor VALUES through `hw` (cm, digital level, mV) and serial lines.
// It never looks at the scenario script, so it behaves like the real board would.

export const C = {
  ENTRY_CM: 15, EXIT_CM: 6, SPOT_CM: 8,
  P3_CAR_MV: 1800,
  FC51_CAR_LEVEL: 0,               // LOW
  GATE_CLOSED: 0, GATE_OPEN: 90,
  BUZZ_MS: 3000,
  PLATE_WAIT_MS: 8000,
  REFUSED_SHOW_MS: 6000,
  CLEAR_MS: 6000,
  RESERVE_MS: 30000,
  RESET_WAIT_MS: 3000,
  BLINK_MS: 400,
  WAVE_MS: 250,
  NOTICE_MS: 4000,
  ALERT_BEEP_MS: 400,
  TWIN_EVERY_MS: 2000,
  MAX_CHECKS: 2,
};

// One pass of loop() fires readCm() three times (entry, exit, P1). Each readCm() is
// ~12 us of trigger + the echo pulse (<= a few ms at these distances) + delay(30),
// plus I2C/servo/serial work: about 100 ms per loop on the real board.
export const LOOP_MS = 100;
// setup(): servo delay(300) + LCD "Demarrage..." delay(1500) before the first loop().
export const SETUP_MS = 1800;

export const IDLE = 'IDLE', CHECKING = 'CHECKING', OPEN = 'OPEN', REFUSED = 'REFUSED';
const R_UNKNOWN = 'unknown', R_FULL = 'full', R_UNREADABLE = 'unreadable';

export class Firmware {
  /**
   * @param hw   { readCm(which:'ENTRY'|'EXIT'|'P1'), digitalRead(pin:'P2'), analogMv(pin:'P3') }
   * @param opts { random(n) -> int in [0,n), emit(type, data) }
   */
  constructor(hw, { random, emit }) {
    this.hw = hw;
    this.random = random;
    this.emit = emit || (() => {});
    this.now = 0;

    this.entryState = IDLE;
    this.entryTimer = 0; this.entryClear = 0;
    this.requestId = 0;
    this.checks = 0; this.sameCar = false; this.refuseReason = R_UNKNOWN;
    this.answerReady = false; this.answerOk = false; this.answerPlate = '';

    this.exitOpen = false; this.exitClear = 0;
    this.occupied = [false, false, false];
    this.spotCount = [0, 0, 0];
    this.reserved = [false, false, false];
    this.reservedAt = [0, 0, 0];
    this.guideSpot = -1; this.resetPending = false; this.resetAt = 0;
    this.entryCount = 0; this.exitCount = 0;
    this.lcdL1 = ''; this.lcdL2 = '';
    this.noticeOn = false; this.noticeAt = 0; this.noticeL1 = ''; this.noticeL2 = '';
    this.alertBeep = false; this.alertAt = 0;
    this.whiteState = '1111';
    this.lastTwin = ''; this.lastTwinAt = 0;

    // outputs (what the pins / peripherals are doing)
    this.buzzerOn = false;
    this.entryGate = C.GATE_CLOSED;
    this.exitGate = C.GATE_CLOSED;
    this.pins = { blue: [0, 0, 0], green: [0, 0, 0], w: [0, 0, 0], w5: 0 };

    this.serialInbox = [];          // { t, line } lines arriving on the USB serial port
    this.serialLine = '';
    this.lastLoop = 0;
  }

  // ---------- Helpers ----------
  print(line) { this.emit('serial', { dir: 'out', line }); }

  buzzer(on) {
    if (on !== this.buzzerOn) { this.buzzerOn = on; this.emit('buzzer', { on }); }
  }

  lcdShow(a, b) {
    if (a === this.lcdL1 && b === this.lcdL2) return;
    this.lcdL1 = a; this.lcdL2 = b;
    this.emit('lcd', { l1: a.substring(0, 16), l2: b.substring(0, 16) });
  }
  freeSpots() { let n = 0; for (let i = 0; i < 3; i++) if (!this.occupied[i] && !this.reserved[i]) n++; return n; }

  // idle text: a short notice first, then the number of free spots
  lcdIdle(now) {
    if (this.noticeOn && now - this.noticeAt < C.NOTICE_MS) { this.lcdShow(this.noticeL1, this.noticeL2); return; }
    this.noticeOn = false;
    const n = this.freeSpots();
    if (n === 0) this.lcdShow('Parking complet', 'Revenez bientot');
    else this.lcdShow('Approchez-vous', 'Places libres: ' + n);
  }

  writeGate(which, angle) {
    if (which === 'entry') this.entryGate = angle; else this.exitGate = angle;
    this.emit('gate', { gate: which, angle });
  }

  digitalWrite(group, i, v) {
    const val = v ? 1 : 0;
    if (group === 'w5') { if (this.pins.w5 !== val) { this.pins.w5 = val; this.emit('pin', { pin: 'W5', v: val }); } return; }
    if (this.pins[group][i] !== val) {
      this.pins[group][i] = val;
      if (group === 'w') this.emit('pin', { pin: 'W' + (i + 2), v: val });
    }
  }

  readCm(which) { return this.hw.readCm(which); }

  debounce(raw, key, idx) {
    let count = idx === undefined ? this[key] : this[key][idx];
    if (raw) { if (count < 3) count++; } else { if (count > 0) count--; }
    if (idx === undefined) this[key] = count; else this[key][idx] = count;
    return count >= 2;
  }

  spotRaw(i) {
    switch (i) {
      case 0: return this.readCm('P1') < C.SPOT_CM;
      case 1: return this.hw.digitalRead('P2') === C.FC51_CAR_LEVEL;
      default: {
        const mv = this.hw.analogMv('P3');
        return this.occupied[2] ? mv > C.P3_CAR_MV * 3 / 4 : mv > C.P3_CAR_MV;
      }
    }
  }

  // ---------- White LEDs + spot RGB ----------
  whiteInitial() {
    for (let i = 0; i < 3; i++) this.digitalWrite('w', i, 1);
    this.digitalWrite('w5', 0, 1);
    if (this.guideSpot !== -1) this.emit('guide', { spot: -1 });
    this.guideSpot = -1; this.whiteState = '1111';
  }
  whiteGuide(s) {
    for (let i = 0; i < 3; i++) this.digitalWrite('w', i, i === s ? 1 : 0);
    this.digitalWrite('w5', 0, 0);
    this.guideSpot = s;
    this.whiteState = [0, 1, 2, 3].map((k) => (k === s ? '1' : '0')).join('');
    this.emit('guide', { spot: s });
  }
  // guide wave: the white LEDs light one after another toward the chosen spot, whose LED stays on
  whiteWave(now) {
    const g = this.guideSpot;
    if (g < 0) return;
    const step = Math.floor(now / C.WAVE_MS) % (g + 1);
    const w = [0, 1, 2].map((i) => (i === g || i === step ? 1 : 0));
    w.forEach((v, i) => this.digitalWrite('w', i, v));
    this.whiteState = w.join('') + '0';
  }

  renderSpots(now) {
    const blinkOn = Math.floor(now / C.BLINK_MS) % 2 === 1;
    for (let i = 0; i < 3; i++) {
      this.digitalWrite('green', i, this.occupied[i]);
      this.digitalWrite('blue', i, !this.occupied[i] && (!this.reserved[i] || blinkOn));
    }
  }

  updateSpots(now) {
    for (let i = 0; i < 3; i++) {
      const occ = this.debounce(this.spotRaw(i), 'spotCount', i);
      if (occ !== this.occupied[i]) {
        this.occupied[i] = occ;
        this.print(`Spot P${i + 1} ${occ ? 'occupied' : 'free'}`);
        this.emit('spot', { spot: i, occupied: occ });
        if (occ && this.reserved[i]) {
          this.reserved[i] = false;
          this.emit('reserve', { spot: i, reserved: false, why: 'parked' });
          if (this.guideSpot === i) { this.resetPending = true; this.resetAt = now + C.RESET_WAIT_MS; }
        } else if (occ && this.guideSpot >= 0 && this.guideSpot !== i && this.reserved[this.guideSpot]) {
          // the guided car took another free spot: free its reservation at once and tell the driver
          const expected = this.guideSpot;
          this.reserved[expected] = false;
          this.emit('reserve', { spot: expected, reserved: false, why: 'wrongSpot' });
          this.resetPending = true; this.resetAt = now + C.RESET_WAIT_MS;
          this.print(`WRONG_SPOT P${i + 1} expected P${expected + 1}`);
          this.emit('wrongSpot', { spot: i, expected });
          this.noticeOn = true; this.noticeAt = now;
          this.noticeL1 = 'Mauvaise place!';
          this.noticeL2 = `P${i + 1} au lieu de P${expected + 1}`;
          if (this.entryState === IDLE || this.entryState === OPEN) this.lcdShow(this.noticeL1, this.noticeL2);
          if (this.entryState !== CHECKING) { this.buzzer(true); this.alertBeep = true; this.alertAt = now; }
        }
      }
      if (this.reserved[i] && now - this.reservedAt[i] >= C.RESERVE_MS) {
        this.reserved[i] = false;
        this.emit('reserve', { spot: i, reserved: false, why: 'expired' });
        if (this.guideSpot === i) this.whiteInitial();
      }
    }
  }

  pickAvailableSpot() {
    const list = []; let n = 0;
    for (let i = 0; i < 3; i++) if (!this.occupied[i] && !this.reserved[i]) list[n++] = i;
    return n === 0 ? -1 : list[this.random(n)];
  }

  // ---------- USB serial link with the laptop ----------
  readSerial() {
    while (this.serialInbox.length && this.serialInbox[0].t <= this.now) {
      const { line: raw } = this.serialInbox.shift();
      const line = raw.trim();
      if (line === 'OPEN_IN')   { this.writeGate('entry', C.GATE_OPEN);   this.print('Entry gate -> OPEN (manual)'); }
      if (line === 'CLOSE_IN')  { this.writeGate('entry', C.GATE_CLOSED); this.print('Entry gate -> CLOSED (manual)'); }
      if (line === 'OPEN_OUT')  { this.writeGate('exit', C.GATE_OPEN);    this.print('Exit gate -> OPEN (manual)'); }
      if (line === 'CLOSE_OUT') { this.writeGate('exit', C.GATE_CLOSED);  this.print('Exit gate -> CLOSED (manual)'); }
      if (line.startsWith('RESULT ')) {
        const a = line.indexOf(' ', 7), b = line.indexOf(' ', a + 1);
        const id = parseInt(line.substring(7, a), 10) || 0;
        if (a > 0 && this.entryState === CHECKING && id === this.requestId) {
          this.answerOk = (parseInt(line.substring(a + 1, b > 0 ? b : line.length), 10) || 0) === 1;
          this.answerPlate = b > 0 ? line.substring(b + 1) : '';
          this.answerReady = true;
          this.emit('answer', { id, ok: this.answerOk, plate: this.answerPlate });
        } else {
          this.emit('answerIgnored', { id, state: this.entryState, requestId: this.requestId });
        }
      }
    }
  }

  // ---------- Digital twin ----------
  sendTwin(now, carIn, carOut) {
    const bits = (a) => a.map((x) => (x ? '1' : '0')).join('');
    const t = `TWIN ${this.entryState} ${this.entryGate} ${this.exitGate} ${this.buzzerOn ? 1 : 0} ${carIn ? 1 : 0} ${carOut ? 1 : 0} ` +
              `${bits(this.occupied)} ${bits(this.reserved)} ${this.whiteState} ${this.lcdL1}|${this.lcdL2}`;
    if (t !== this.lastTwin || now - this.lastTwinAt >= C.TWIN_EVERY_MS) {
      this.print(t);
      this.lastTwin = t; this.lastTwinAt = now;
    }
  }

  setState(s) {
    if (s !== this.entryState) { this.entryState = s; this.emit('state', { state: s }); }
  }

  // ---------- Setup ----------
  setup() {
    this.now = 0;
    this.whiteInitial(); this.renderSpots(0);
    this.writeGate('entry', C.GATE_CLOSED); this.writeGate('exit', C.GATE_CLOSED);
    this.buzzer(false);
    this.lcdShow('Smart Parking', 'Demarrage...');
    // delay(300) + delay(1500) happen here on the real board; the simulation starts loop() at SETUP_MS
  }
  afterSetup() {
    this.lcdIdle(this.now);
    this.print('Parking ready');
  }

  // ---------- Main loop (one pass) ----------
  loop(now) {
    this.now = now;
    this.readSerial();

    // ===== ENTRY =====
    const carIn = this.debounce(this.readCm('ENTRY') < C.ENTRY_CM, 'entryCount');
    switch (this.entryState) {
      case IDLE:
        if (carIn) {
          if (!this.sameCar) this.checks = 0;
          this.sameCar = false;
          this.checks++;
          this.requestId++; this.answerReady = false;
          this.buzzer(true); this.alertBeep = false;
          this.entryTimer = now;
          this.setState(CHECKING);
          this.lcdShow('Lecture plaque', 'Patientez...');
          this.print(`PLATE_REQ ${this.requestId}`);
        } else {
          this.sameCar = false;
          this.lcdIdle(now);                     // free-spot count follows the spot sensors
        }
        break;

      case CHECKING:
        if (now - this.entryTimer >= C.BUZZ_MS) this.buzzer(false);
        if (!carIn && now - this.entryTimer > 1000) { this.buzzer(false); this.setState(IDLE); this.lcdIdle(now); break; }
        if (this.answerReady && now - this.entryTimer >= C.BUZZ_MS) {
          const spot = this.pickAvailableSpot();
          if (this.answerOk && spot >= 0) {
            this.reserved[spot] = true; this.reservedAt[spot] = now; this.resetPending = false;
            this.emit('reserve', { spot, reserved: true, plate: this.answerPlate });
            this.whiteGuide(spot);
            this.writeGate('entry', C.GATE_OPEN);
            this.print('Entry gate -> OPEN');
            this.entryClear = now;
            this.setState(OPEN);
            this.lcdShow('Bienvenue ' + this.answerPlate, 'Votre place: P' + (spot + 1));
            this.print(`Plate ${this.answerPlate} accepted -> P${spot + 1}`);
          } else {
            this.setState(REFUSED); this.entryClear = now;
            if (this.answerOk) { this.refuseReason = R_FULL;    this.lcdShow('Parking complet', 'Attente place...'); }
            else               { this.refuseReason = R_UNKNOWN; this.lcdShow('Plaque inconnue', 'Veuillez partir'); }
            this.print(`Plate ${this.answerPlate} refused`);
          }
        } else if (!this.answerReady && now - this.entryTimer >= C.PLATE_WAIT_MS) {
          this.buzzer(false);
          this.setState(REFUSED); this.entryClear = now; this.refuseReason = R_UNREADABLE;
          this.lcdShow('Plaque illisible', 'Veuillez partir');
        }
        break;

      case OPEN:
        if (carIn) this.entryClear = now;
        else if (now - this.entryClear >= C.CLEAR_MS) {
          this.writeGate('entry', C.GATE_CLOSED);
          this.print('Entry gate -> CLOSED (car passed)');
          this.setState(IDLE);
          this.lcdIdle(now);
        }
        break;

      case REFUSED:
        if (!carIn) { this.setState(IDLE); this.lcdIdle(now); break; }                     // the car left
        if (this.refuseReason === R_FULL && this.pickAvailableSpot() >= 0) {               // queue: a spot just freed up
          this.sameCar = true; this.setState(IDLE); this.emit('queueRecheck', {});
        } else if (this.refuseReason === R_UNREADABLE && this.checks < C.MAX_CHECKS && now - this.entryClear >= C.REFUSED_SHOW_MS) {
          this.sameCar = true; this.setState(IDLE);                                        // one more try
        }
        break;                                   // unknown plate: stays refused until the car leaves
    }

    // ===== EXIT =====
    const carOut = this.debounce(this.readCm('EXIT') < C.EXIT_CM, 'exitCount');
    if (!this.exitOpen && carOut) { this.writeGate('exit', C.GATE_OPEN); this.exitOpen = true; this.exitClear = now; }
    if (this.exitOpen) {
      if (carOut) this.exitClear = now;
      else if (now - this.exitClear >= C.CLEAR_MS) { this.writeGate('exit', C.GATE_CLOSED); this.exitOpen = false; }
    }

    // ===== SPOTS + LEDs =====
    this.updateSpots(now);
    this.renderSpots(now);
    this.whiteWave(now);
    if (this.resetPending && now - this.resetAt >= 0) { this.whiteInitial(); this.resetPending = false; this.emit('ledsReset', {}); }
    if (this.alertBeep && now - this.alertAt >= C.ALERT_BEEP_MS) { this.alertBeep = false; if (this.entryState !== CHECKING) this.buzzer(false); }

    this.sendTwin(now, carIn, carOut);
    this.lastLoop = now;
  }
}

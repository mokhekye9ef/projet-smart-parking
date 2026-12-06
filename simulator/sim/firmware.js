// Line-by-line JavaScript port of arduino_parking/parking_esp32/parking_esp32.ino
// The port only sees sensor VALUES through `hw` (cm, digital level, mV) and serial lines.
// It never looks at the scenario script, so it behaves like the real board would.

export const C = {
  CAR_CM: 10, SPOT_CM: 8,
  P3_CAR_MV: 1400,
  FC51_CAR_LEVEL: 0,               // LOW
  GATE_CLOSED: 0, GATE_OPEN: 90,
  BUZZ_MS: 3000,
  PLATE_WAIT_MS: 8000,
  REFUSED_SHOW_MS: 6000,
  CLEAR_MS: 2000,
  RESERVE_MS: 30000,
  RESET_WAIT_MS: 3000,
  BLINK_MS: 400,
};

// One pass of loop() fires readCm() three times (entry, exit, P1). Each readCm() is
// ~12 us of trigger + the echo pulse (<= a few ms at these distances) + delay(30),
// plus I2C/servo/serial work: about 100 ms per loop on the real board.
export const LOOP_MS = 100;
// setup(): servo delay(300) + LCD "Demarrage..." delay(1500) before the first loop().
export const SETUP_MS = 1800;

export const IDLE = 'IDLE', CHECKING = 'CHECKING', OPEN = 'OPEN', REFUSED = 'REFUSED';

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
    this.answerReady = false; this.answerOk = false; this.answerPlate = '';

    this.exitOpen = false; this.exitClear = 0;
    this.occupied = [false, false, false];
    this.spotCount = [0, 0, 0];
    this.reserved = [false, false, false];
    this.reservedAt = [0, 0, 0];
    this.guideSpot = -1; this.resetPending = false; this.resetAt = 0;
    this.entryCount = 0; this.exitCount = 0;
    this.lcdL1 = ''; this.lcdL2 = '';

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
  lcdDefault() { this.lcdShow('Approchez-vous', "jusqu'a sonnerie"); }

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
    this.guideSpot = -1;
  }
  whiteGuide(s) {
    for (let i = 0; i < 3; i++) this.digitalWrite('w', i, i === s ? 1 : 0);
    this.digitalWrite('w5', 0, 0);
    this.guideSpot = s;
    this.emit('guide', { spot: s });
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
    this.lcdDefault();
    this.print('Parking ready');
  }

  // ---------- Main loop (one pass) ----------
  loop(now) {
    this.now = now;
    this.readSerial();

    // ===== ENTRY =====
    const carIn = this.debounce(this.readCm('ENTRY') < C.CAR_CM, 'entryCount');
    switch (this.entryState) {
      case IDLE:
        if (carIn) {
          this.requestId++; this.answerReady = false;
          this.buzzer(true);
          this.entryTimer = now;
          this.setState(CHECKING);
          this.lcdShow('Lecture plaque', 'Patientez...');
          this.print(`PLATE_REQ ${this.requestId}`);
        }
        break;

      case CHECKING:
        if (now - this.entryTimer >= C.BUZZ_MS) this.buzzer(false);
        if (!carIn && now - this.entryTimer > 1000) { this.buzzer(false); this.setState(IDLE); this.lcdDefault(); break; }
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
            if (this.answerOk) this.lcdShow('Parking complet', 'Veuillez partir');
            else               this.lcdShow('Plaque inconnue', 'Veuillez partir');
            this.print(`Plate ${this.answerPlate} refused`);
          }
        } else if (!this.answerReady && now - this.entryTimer >= C.PLATE_WAIT_MS) {
          this.buzzer(false);
          this.setState(REFUSED); this.entryClear = now;
          this.lcdShow('Plaque illisible', 'Veuillez partir');
        }
        break;

      case OPEN:
        if (carIn) this.entryClear = now;
        else if (now - this.entryClear >= C.CLEAR_MS) {
          this.writeGate('entry', C.GATE_CLOSED);
          this.print('Entry gate -> CLOSED (car passed)');
          this.setState(IDLE);
          this.lcdDefault();
        }
        break;

      case REFUSED:
        if (carIn) { if (now - this.entryClear >= C.REFUSED_SHOW_MS) { this.setState(IDLE); this.lcdDefault(); } }
        else { this.setState(IDLE); this.lcdDefault(); }
        break;
    }

    // ===== EXIT =====
    const carOut = this.debounce(this.readCm('EXIT') < C.CAR_CM, 'exitCount');
    if (!this.exitOpen && carOut) { this.writeGate('exit', C.GATE_OPEN); this.exitOpen = true; this.exitClear = now; }
    if (this.exitOpen) {
      if (carOut) this.exitClear = now;
      else if (now - this.exitClear >= C.CLEAR_MS) { this.writeGate('exit', C.GATE_CLOSED); this.exitOpen = false; }
    }

    // ===== SPOTS + LEDs =====
    this.updateSpots(now);
    this.renderSpots(now);
    if (this.resetPending && now - this.resetAt >= 0) { this.whiteInitial(); this.resetPending = false; this.emit('ledsReset', {}); }
    this.lastLoop = now;
  }
}

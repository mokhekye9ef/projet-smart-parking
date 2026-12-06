// Scenario scripts. Cars only act like drivers (approach, wait, follow the light, leave);
// everything the parking does comes from the firmware port reacting to its sensors.
import { P, L } from './world.js';
import { C } from './firmware.js';

// Registered plates: laptop/plate_server.py SEED + two simulator-only test entries
const DB = { AB123: 'Sami', CD456: 'Lina', EF789: 'Omar', GH012: 'Yasmine (sim)', JK345: 'Karim (sim)' };

const COLORS = { red: '#c8102e', blue: '#1f5fbf', yellow: '#f2b705', white: '#e8e8e8', green: '#1d7a46', orange: '#e8641b', black: '#22252a', teal: '#138d90' };

const st = (s) => (c) => c.fw.entryState === s;
const spotName = (i) => 'P' + (i + 1);
const lastReserve = (c) => { const e = [...c.sim.events].reverse().find((x) => x.type === 'reserve' && x.reserved); return e ? e.spot : -1; };

// ---------- building blocks ----------
const approach = () => ({ do: 'drive', path: () => P.entryApproach(), speed: 9, stopWhen: (c) => c.fw.buzzerOn });
const waitDecision = () => ({ do: 'waitFor', cond: (c) => c.fw.entryState === 'OPEN' || c.fw.entryState === 'REFUSED' });
const backOut = () => ({ do: 'drive', path: (c, car) => P.backOut(car), reverse: true, speed: 7, hideAtEnd: true });
const park = (spotFn) => ({ do: 'drive', path: (c, car) => P.entryToSpot(car, spotFn(c, car)), speed: 11, event: 'carParked' });
const leaveSpot = (i) => [
  { do: 'drive', path: (c, car) => P.reverseOut(typeof i === 'function' ? i(c, car) : i), reverse: true, speed: 5 },
  { do: 'wait', ms: 450 },
  { do: 'drive', path: (c, car) => P.laneToExit(car), speed: 11, hideAtEnd: true },
];

// a normal visitor: approach, wait for the decision, park in the assigned spot or back out
const visitor = ({ startWhen, refusedWaitMs = 1800, afterAccepted } = {}) => [
  ...(startWhen ? [{ do: 'waitFor', cond: startWhen }] : []),
  approach(),
  waitDecision(),
  {
    do: 'branch', fn: (c, car) => c.fw.entryState === 'OPEN'
      ? [{ do: 'call', fn: (cc, cr) => { cr.assigned = cc.fw.guideSpot; } }, { do: 'wait', ms: 700 },
         ...(afterAccepted ? afterAccepted : [park((cc, cr) => cr.assigned)])]
      : [{ do: 'wait', ms: refusedWaitMs }, backOut()],
  },
];

const passedEntry = (id) => (c) => { const car = c.car(id); return car && car.visible && car.pos[1] > 19; };

// ---------- scenarios ----------
export const SCENARIOS = [
  {
    id: 0, slug: 'intro', title: 'Smart Parking — firmware-accurate simulation', seed: 3, db: DB, hidden: true,
    summary: 'ESP32 + LCD 1602 + 2 servo barriers + 3 spot sensors + iPhone plate reading',
    cars: [], captions: [{ text: 'Idle parking: W1–W5 white guide LEDs on, all spots blue (free), LCD waiting for a car.' }],
    end: (c) => c.t > 5200,
  },
  {
    id: 1, slug: 'registered_car', title: 'Registered car, free spot', seed: 11, db: DB,
    summary: 'AB123 is in the database: barrier opens and the LEDs guide it to its spot.',
    cars: [{ id: 'a', plate: 'AB123', color: COLORS.red, script: visitor() }],
    captions: [
      { text: 'Empty parking. The LCD asks drivers to come forward until the buzzer sounds.' },
      { when: st('CHECKING'), text: 'Entry HC-SR04 sees the car (< 15 cm): buzzer for 3 s, LCD "Lecture plaque", the ESP32 sends PLATE_REQ over USB.' },
      { when: (c) => c.seen('laptop'), text: 'The laptop reads the plate from the iPhone camera (OCR) — AB123 is registered → RESULT … 1 AB123.' },
      { when: st('OPEN'), text: (c) => `Accepted after the 3 s buzzer: random free spot ${spotName(c.fw.guideSpot)}, barrier opens, ${spotName(c.fw.guideSpot)} flashes blue, only its white LED stays on.` },
      { when: (c) => c.seen('gate', (e) => e.gate === 'entry' && e.angle === 0 && e.t > 4000), text: 'The car left the entry sensor 6 s ago: barrier closes, LCD back to "Approchez-vous / Places libres".' },
      { when: (c) => c.seen('spot', (e) => e.occupied), text: (c) => { const i = c.fw.occupied.indexOf(true); return `Spot sensor confirms the car: ${spotName(i)} turns green and its reservation is cleared.`; } },
      { when: (c) => c.seen('ledsReset'), text: '3 s after parking the white LEDs return to idle (W2–W5 on). Done.' },
    ],
    end: (c) => c.seen('ledsReset') && c.fw.entryState === 'IDLE',
  },
  {
    id: 2, slug: 'unknown_plate', title: 'Unknown plate', seed: 12, db: DB,
    summary: 'XY999 is not registered: the barrier stays closed.',
    cars: [{ id: 'a', plate: 'XY999', color: COLORS.blue, script: visitor({ refusedWaitMs: 2600 }) }],
    captions: [
      { text: 'A car that is not in the database arrives.' },
      { when: st('CHECKING'), text: 'Detected at the entry: buzzer 3 s, PLATE_REQ sent to the laptop.' },
      { when: (c) => c.seen('laptop'), text: 'OCR reads XY999 — not in the plates table → RESULT … 0 XY999.' },
      { when: st('REFUSED'), text: 'Refused: LCD "Plaque inconnue / Veuillez partir". The barrier never moves.' },
      { when: (c) => c.seen('state', (e) => e.state === 'IDLE' && e.t > 6000), text: 'The car backs away, the entry sensor clears → IDLE, LCD reset.' },
    ],
    end: (c) => c.car('a').done && c.fw.entryState === 'IDLE',
  },
  {
    id: 3, slug: 'parking_full', title: 'Parking full', seed: 13, db: DB,
    summary: 'All 3 spots are taken: even a registered car is turned away.',
    cars: [
      { id: 'p1', plate: 'CD456', color: COLORS.yellow, spot: 0 },
      { id: 'p2', plate: 'EF789', color: COLORS.white, spot: 1 },
      { id: 'p3', plate: 'JK345', color: COLORS.green, spot: 2 },
      { id: 'a', plate: 'AB123', color: COLORS.red, script: [{ do: 'wait', ms: 2600 }, ...visitor({ refusedWaitMs: 2600 })] },
    ],
    captions: [
      { text: 'P1, P2 and P3 are occupied: all spot LEDs are green.' },
      { when: st('CHECKING'), text: 'AB123 arrives: buzzer, PLATE_REQ.' },
      { when: (c) => c.seen('laptop'), text: 'AB123 is registered → RESULT … 1 AB123.' },
      { when: st('REFUSED'), text: 'But pickAvailableSpot() finds no free spot → LCD "Parking complet / Attente place...".' },
      { when: (c) => c.seen('state', (e) => e.state === 'IDLE' && e.t > 8000), text: 'This driver does not wait: the car leaves, the LCD shows "Parking complet / Revenez bientot".' },
    ],
    end: (c) => c.car('a').done && c.fw.entryState === 'IDLE',
  },
  {
    id: 4, slug: 'laptop_no_answer', title: 'Plate unreadable / laptop not answering', seed: 14, db: DB, laptopOnline: false,
    summary: 'No RESULT within 8 s: the ESP32 refuses the car on its own.',
    cars: [{ id: 'a', plate: 'CD456', color: COLORS.orange, script: visitor({ refusedWaitMs: 2600 }) }],
    captions: [
      { text: 'The laptop script is not running (or the USB cable is unplugged).' },
      { when: st('CHECKING'), text: 'Car detected: buzzer 3 s, PLATE_REQ sent… nobody answers.' },
      { when: (c) => c.seen('buzzer', (e) => !e.on), text: 'Buzzer stops after 3 s. The ESP32 keeps waiting for a RESULT line (PLATE_WAIT_MS = 8 s).' },
      { when: st('REFUSED'), text: 'Timeout: LCD "Plaque illisible / Veuillez partir". Barrier stays closed.' },
      { when: (c) => c.seen('state', (e) => e.state === 'IDLE' && e.t > 12000), text: 'The car backs away, the system is ready again.' },
    ],
    end: (c) => c.car('a').done && c.fw.entryState === 'IDLE',
  },
  {
    id: 5, slug: 'car_leaves_early', title: 'Car leaves before the answer', seed: 15, db: DB, ocrMs: 2600,
    summary: 'The driver backs away during the plate check: the ESP32 cancels it.',
    cars: [{
      id: 'a', plate: 'EF789', color: COLORS.teal, script: [
        approach(), { do: 'wait', ms: 500 },
        { do: 'drive', path: (c, car) => P.backOut(car), reverse: true, speed: 7, hideAtEnd: true },
      ],
    }],
    captions: [
      { text: 'A driver approaches the entry…' },
      { when: st('CHECKING'), text: 'Buzzer + PLATE_REQ… but the driver changes their mind and reverses.' },
      { when: (c) => c.seen('state', (e) => e.state === 'IDLE' && e.t > 4000), text: 'Sensor clear for more than 1 s → back to IDLE, buzzer off, LCD reset.' },
      { when: (c) => c.seen('answerIgnored'), text: 'The late RESULT from the laptop arrives but is ignored: the ESP32 is no longer CHECKING.' },
    ],
    end: (c) => c.car('a').done && c.seen('answerIgnored'),
  },
  {
    id: 6, slug: 'reservation_timeout', title: 'Reservation timeout (30 s)', seed: 16, db: DB,
    summary: 'The accepted car never parks: the reservation expires after RESERVE_MS.',
    cars: [{
      id: 'a', plate: 'AB123', color: COLORS.red, script: visitor({
        afterAccepted: [
          { do: 'drive', path: (c, car) => P.entryToLaneStop(car, 22.5), speed: 10 },
          { do: 'mark', event: 'carHesitates' },
          { do: 'waitFor', cond: (c) => c.seen('reserve', (e) => e.why === 'expired') },
          { do: 'wait', ms: 1500 },
          { do: 'drive', path: (c, car) => P.laneToExit(car), speed: 11, hideAtEnd: true },
        ],
      }),
    }],
    rate: (c) => (c.seen('carHesitates') && !c.seen('reserve', (e) => e.why === 'expired') && (c.t - c.sim.events.find((e) => e.type === 'carHesitates').t) > 2500 ? 8 : 1),
    captions: [
      { text: 'A registered car is accepted…' },
      { when: st('OPEN'), text: (c) => `…and gets ${spotName(c.fw.guideSpot)} (flashing blue, guide LED on).` },
      { when: (c) => c.seen('carHesitates'), text: 'The driver stops on the road and does not park. The reservation timer keeps running.' },
      { when: (c) => c.sim.rate > 1, text: 'Fast-forward ×8 — the firmware constants are unchanged (RESERVE_MS = 30 000 ms).' },
      { when: (c) => c.seen('reserve', (e) => e.why === 'expired'), text: (c) => `30 s after the barrier opened the reservation expires: ${spotName(lastReserve(c))} solid blue again, white LEDs back to idle.` },
      { when: (c) => c.fw.exitOpen, text: 'The driver finally leaves: exit sensor → exit barrier opens.' },
    ],
    end: (c) => c.car('a').done && !c.fw.exitOpen,
  },
  {
    id: 7, slug: 'wrong_spot', title: 'Car parks in the wrong spot', seed: 17, db: DB,
    summary: 'The driver ignores the guide light: the ESP32 detects it, warns and frees the reserved spot.',
    cars: [
      { id: 'p3', plate: 'EF789', color: COLORS.white, spot: 2 },
      {
        id: 'a', plate: 'AB123', color: COLORS.red, script: [{ do: 'wait', ms: 1500 }, ...visitor({
          afterAccepted: [park((c, car) => [0, 1].find((i) => i !== car.assigned))],
        })],
      },
    ],
    captions: [
      { text: 'P3 is taken. A registered car arrives.' },
      { when: st('OPEN'), text: (c) => `The ESP32 assigns ${spotName(c.fw.guideSpot)} and lights its guide LED…` },
      { when: (c) => c.seen('wrongSpot'), text: (c) => { const e = c.sim.events.find((x) => x.type === 'wrongSpot'); return `…but the driver parks in ${spotName(e.spot)}. The ESP32 notices it: short beep, LCD "Mauvaise place! / ${spotName(e.spot)} au lieu de ${spotName(e.expected)}", WRONG_SPOT sent to the laptop.`; } },
      { when: (c) => c.seen('reserve', (e) => e.why === 'wrongSpot'), text: (c) => `${spotName(c.car('a').assigned)} is released at once (solid blue) instead of staying reserved for 30 s.` },
      { when: (c) => c.seen('ledsReset'), text: 'The guide LEDs return to idle 3 s later.' },
    ],
    end: (c) => c.seen('ledsReset', (e) => c.seen('wrongSpot') && e.t > c.sim.events.find((x) => x.type === 'wrongSpot').t) && c.fw.entryState === 'IDLE',
  },
  {
    id: 8, slug: 'car_exits', title: 'A car leaves the parking', seed: 18, db: DB,
    summary: 'Spot frees up, exit barrier opens on the exit sensor and closes 6 s after.',
    cars: [
      { id: 'p1', plate: 'CD456', color: COLORS.yellow, spot: 0 },
      { id: 'a', plate: 'AB123', color: COLORS.red, spot: 1, script: [{ do: 'wait', ms: 3200 }, ...leaveSpot(1)] },
    ],
    captions: [
      { text: 'P1 and P2 are occupied (green).' },
      { when: (c) => c.car('a').v > 0.5, text: 'The car in P2 reverses out…' },
      { when: (c) => c.seen('spot', (e) => !e.occupied), text: 'P2 sensor clears → P2 back to blue (free).' },
      { when: (c) => c.fw.exitOpen, text: 'Exit HC-SR04 sees the car (< 6 cm) → exit barrier opens. No plate check on the way out.' },
      { when: (c) => c.seen('gate', (e) => e.gate === 'exit' && e.angle === 0 && e.t > 5000), text: 'The car has passed: the exit barrier closes 6 s after the sensor clears.' },
    ],
    end: (c) => c.car('a').done && !c.fw.exitOpen,
  },
  {
    id: 9, slug: 'rush_hour', title: 'Rush hour', seed: 19, db: DB,
    summary: 'Six arrivals and one departure: accepted, refused, full, then a freed spot.',
    cars: [
      {
        id: 'c1', plate: 'AB123', color: COLORS.red, script: visitor({
          afterAccepted: [
            park((c, car) => car.assigned),
            { do: 'waitFor', cond: (c) => c.car('c5').done },
            { do: 'wait', ms: 800 },
            ...leaveSpot((c, car) => car.assigned),
          ],
        }),
      },
      { id: 'c2', plate: 'XY999', color: COLORS.blue, script: visitor({ startWhen: (c) => passedEntry('c1')(c) && c.fw.entryState === 'IDLE' }) },
      { id: 'c3', plate: 'CD456', color: COLORS.yellow, script: visitor({ startWhen: (c) => c.car('c2').done && c.fw.entryState === 'IDLE' }) },
      { id: 'c4', plate: 'EF789', color: COLORS.white, script: visitor({ startWhen: (c) => passedEntry('c3')(c) && c.fw.entryState === 'IDLE' }) },
      { id: 'c5', plate: 'GH012', color: COLORS.green, script: visitor({ startWhen: (c) => passedEntry('c4')(c) && c.fw.entryState === 'IDLE' && c.seen('carParked', (e) => e.car === 'c4'), refusedWaitMs: 2200 }) },
      {
        id: 'c1x', plate: 'GH012', color: COLORS.green, script: visitor({ startWhen: (c) => c.seen('carGone', (e) => e.car === 'c1') && c.fw.occupied.includes(false) && c.fw.entryState === 'IDLE' && c.car('c5').done }),
      },
    ],
    captions: [
      { text: 'Rush hour: cars arrive one after another.' },
      { when: (c) => c.seen('reserve', (e) => e.reserved && e.plate === 'AB123'), text: (c) => `AB123 accepted → ${spotName(lastReserve(c))}.` },
      { when: (c) => c.seen('lcd', (e) => e.l1 === 'Plaque inconnue'), text: 'XY999 is unknown → refused.' },
      { when: (c) => c.seen('reserve', (e) => e.reserved && e.plate === 'CD456'), text: (c) => `CD456 accepted → ${spotName(lastReserve(c))}.` },
      { when: (c) => c.seen('reserve', (e) => e.reserved && e.plate === 'EF789'), text: (c) => `EF789 accepted → ${spotName(lastReserve(c))} — last free spot.` },
      { when: (c) => c.seen('lcd', (e) => e.l1 === 'Parking complet'), text: 'GH012 is registered but the parking is full → "Parking complet".' },
      { when: (c) => c.car('c1').v > 0.3 && c.seen('carParked', (e) => e.car === 'c4') && c.car('c5').done, text: 'AB123 leaves: its spot turns blue, the exit barrier opens.' },
      { when: (c) => c.seen('reserve', (e) => e.reserved && e.plate === 'GH012'), text: (c) => `GH012 comes back and gets the freed spot ${spotName(lastReserve(c))}.` },
    ],
    end: (c) => c.seen('carParked', (e) => e.car === 'c1x') && c.seen('ledsReset', (e) => e.t > c.sim.events.find((x) => x.type === 'carParked' && x.car === 'c1x').t),
    maxMs: 260000,
  },
  {
    id: 10, slug: 'refused_car_stays', title: 'Refused car that does not leave', seed: 20, db: DB,
    summary: 'An unknown plate stays refused: no new buzzer or plate check while the car stays.',
    cars: [{
      id: 'a', plate: 'XY999', color: COLORS.black, script: [
        approach(),
        { do: 'waitFor', cond: st('REFUSED') },
        { do: 'wait', ms: 14000 },
        backOut(),
      ],
    }],
    captions: [
      { text: 'An unknown car arrives and simply stays in front of the barrier.' },
      { when: st('REFUSED'), text: '"Plaque inconnue / Veuillez partir" — but the driver does not move.' },
      { when: (c) => c.seen('state', (e) => e.state === 'REFUSED') && c.t - c.sim.events.find((e) => e.type === 'state' && e.state === 'REFUSED').t > 7000, text: 'The ESP32 keeps the refusal on the LCD: no new buzzer, no new plate check for the same unknown car.' },
      { when: (c) => c.car('a').reversing, text: 'The driver finally backs away; the entry is ready for the next car.' },
    ],
    end: (c) => c.car('a').done && c.fw.entryState === 'IDLE',
  },
  {
    id: 11, slug: 'queue_when_full', title: 'Waiting queue when the parking is full', seed: 21, db: DB,
    summary: 'A registered car waits at the full entry and is let in as soon as a spot frees up.',
    cars: [
      { id: 'p1', plate: 'CD456', color: COLORS.yellow, spot: 0 },
      {
        id: 'p2', plate: 'EF789', color: COLORS.white, spot: 1, script: [
          { do: 'waitFor', cond: st('REFUSED') }, { do: 'wait', ms: 3500 }, ...leaveSpot(1),
        ],
      },
      { id: 'p3', plate: 'JK345', color: COLORS.green, spot: 2 },
      {
        id: 'a', plate: 'AB123', color: COLORS.red, script: [
          { do: 'wait', ms: 2600 }, approach(),
          { do: 'waitFor', cond: st('OPEN') },
          { do: 'call', fn: (c, car) => { car.assigned = c.fw.guideSpot; } }, { do: 'wait', ms: 700 },
          park((c, car) => car.assigned),
        ],
      },
    ],
    captions: [
      { text: 'All 3 spots are taken. LCD: "Parking complet / Revenez bientot".' },
      { when: st('CHECKING'), text: 'AB123 arrives anyway: buzzer, PLATE_REQ.' },
      { when: st('REFUSED'), text: 'Registered but no free spot → "Parking complet / Attente place...". The car waits at the barrier.' },
      { when: (c) => c.seen('spot', (e) => !e.occupied), text: 'The car in P2 leaves: P2 turns blue.' },
      { when: (c) => c.seen('queueRecheck'), text: 'The ESP32 sees a free spot while the car is still waiting → new plate check at once.' },
      { when: st('OPEN'), text: (c) => `Accepted → ${spotName(c.fw.guideSpot)}. The waiting car enters without leaving and coming back.` },
    ],
    end: (c) => c.seen('carParked', (e) => e.car === 'a') && c.seen('ledsReset', (e) => e.t > c.sim.events.find((x) => x.type === 'carParked' && x.car === 'a').t),
    maxMs: 120000,
  },
  {
    id: 12, slug: 'second_chance', title: 'Unreadable plate: second chance', seed: 22, db: DB, laptopOnline: false,
    summary: 'The first plate read fails (no answer); the ESP32 retries once on its own and the car gets in.',
    cars: [{
      id: 'a', plate: 'AB123', color: COLORS.orange, script: [
        approach(),
        { do: 'waitFor', cond: st('REFUSED') },
        { do: 'call', fn: (c) => { c.laptop.online = true; } },
        { do: 'waitFor', cond: st('OPEN') },
        { do: 'call', fn: (c, car) => { car.assigned = c.fw.guideSpot; } }, { do: 'wait', ms: 700 },
        park((c, car) => car.assigned),
      ],
    }],
    captions: [
      { text: 'The camera is blocked for a moment (glare, a hand in front of the lens…).' },
      { when: st('CHECKING'), text: 'Car detected: buzzer, PLATE_REQ… no answer.' },
      { when: st('REFUSED'), text: '8 s without answer → "Plaque illisible". The camera is clear again, the car stays.' },
      { when: (c) => c.count('serial', (e) => e.line.startsWith('PLATE_REQ')) >= 2, text: '6 s later the ESP32 tries once more (MAX_CHECKS = 2): new buzzer, new PLATE_REQ.' },
      { when: st('OPEN'), text: (c) => `This time the plate is read: AB123 accepted → ${spotName(c.fw.guideSpot)}.` },
    ],
    end: (c) => c.seen('carParked', (e) => e.car === 'a') && c.seen('ledsReset'),
    maxMs: 120000,
  },
];

export const byId = (id) => SCENARIOS.find((s) => String(s.id) === String(id) || s.slug === id);
export { DB, C as FW_CONSTANTS, L as LAYOUT };
